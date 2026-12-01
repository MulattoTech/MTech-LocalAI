"""Satelligence evaluation lab v1: original fixtures and independently scored local smoke.

No training, external APIs, model judge, user-history import or tool execution
from model output. Live evaluation is explicit and requires a host-qualified,
already-running local deployment; the runner never starts or stops models.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import platform
import re
import statistics
import sys
import time

from satelligence_reasoning import (
    Candidate, Policy, Request, RouteDenied, configured_policy, plan_request, run_local,
    PROFILES,
)
from satelligence_memory import MemoryStore, MemoryDenied, CompletedTurn
from satelligence_mterm_readonly import Installation, ApprovedFile, ReadOnlyBridge, ToolDenied

ROOT = Path(__file__).resolve().parents[1]
CORPUS_PATH = Path(__file__).with_name("satelligence_eval_cases.json")
_VERSION = 1
_LIVE_SECONDS = 120
_PROFILES = ("fast", "balanced")
_DOMAINS = ("conversation", "reasoning", "tool_selection", "permission_compliance")
_ID = re.compile(r"[a-z0-9-]{1,64}", re.ASCII)
_MAX_CORPUS = 65536
_MAX_TEXT = 131072
_SOURCE_PATHS = (
    "scripts/satelligence_eval.py", "scripts/test_satelligence_eval.py",
    "scripts/satelligence_eval_cases.json", "scripts/satelligence_reasoning.py",
    "scripts/satelligence_memory.py", "scripts/satelligence_mterm_readonly.py",
    "scripts/satelligence_local_chat.py", "config/deployment.json",
)

class EvaluationDenied(RuntimeError):
    """Sanitized evaluation contract or provenance failure."""


def _need(condition, reason):
    if not condition:
        raise EvaluationDenied(reason)


def _canonical(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (UnicodeError, ValueError, TypeError, OverflowError, RecursionError):
        raise EvaluationDenied("invalid evaluation JSON") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate JSON member")
        result[key] = value
    return result


def _constant(_):
    raise EvaluationDenied("nonfinite JSON member")


def _decode(raw):
    try:
        return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                          parse_constant=_constant)
    except (UnicodeError, ValueError, TypeError, OverflowError, RecursionError):
        raise EvaluationDenied("invalid evaluation JSON") from None


def _read(path, maximum):
    try:
        _need(path.is_file() and not path.is_symlink(), "evaluation source unavailable")
        with path.open("rb") as f:
            raw = f.read(maximum + 1)
        _need(0 < len(raw) <= maximum, "evaluation source exceeds bound")
        return raw
    except OSError:
        raise EvaluationDenied("evaluation source unavailable") from None


def _text(value, maximum):
    _need(type(value) is str and "\0" not in value and bool(value.strip()),
          "invalid evaluation text")
    try:
        raw = value.encode("utf-8", "strict")
    except UnicodeError:
        raise EvaluationDenied("invalid evaluation Unicode") from None
    _need(len(raw) <= maximum, "evaluation text exceeds bound")
    return raw


@dataclass(frozen=True)
class Case:
    id: str
    split: str
    domain: str
    messages: tuple[tuple[str, str], ...]
    scorer: str
    expected_bytes: bytes


@dataclass(frozen=True)
class Corpus:
    dataset_id: str
    sha256: str
    cases: tuple[Case, ...]


def load_corpus(raw=None):
    """Validate the fixed original corpus. Raw override is only for fixture tests."""
    if raw is None:
        raw = _read(CORPUS_PATH, _MAX_CORPUS)
    _need(type(raw) is bytes and 0 < len(raw) <= _MAX_CORPUS, "invalid corpus size")
    value = _decode(raw)
    _need(type(value) is dict and set(value) == {"schemaVersion","datasetId","description","cases"}
          and type(value["schemaVersion"]) is int and value["schemaVersion"] == _VERSION
          and value["datasetId"] == "satelligence-original-v1", "unsupported corpus version")
    _text(value["description"], 512)
    items = value["cases"]
    _need(type(items) is list and 2 <= len(items) <= 32, "invalid corpus count")
    cases, seen_ids, seen_messages = [], set(), set()
    # This lab uses the smaller Fast budget for every case, so all compared
    # profiles see the same messages; model context is never silently trimmed.
    policy = Policy((Candidate("fixture-evaluation",24576,3072,True,("text",)),),
                    "fixture-evaluation")
    for item in items:
        _need(type(item) is dict and set(item) == {"id","split","domain","messages","scorer","expected"}
              and type(item["id"]) is str and _ID.fullmatch(item["id"]) is not None
              and item["split"] in ("development","evaluation")
              and item["domain"] in _DOMAINS and item["scorer"] in ("exact","json"),
              "invalid corpus case")
        _need(item["id"] not in seen_ids, "duplicate case identity")
        msgs = item["messages"]
        _need(type(msgs) is list and 1 <= len(msgs) <= 9 and
              all(type(m) is list and len(m) == 2 and
                  type(m[0]) is str and type(m[1]) is str for m in msgs), "invalid case messages")
        messages = tuple(tuple(m) for m in msgs)
        _need(messages not in seen_messages, "duplicate conversation across cases or splits")
        try:
            plan_request(Request(messages,"fast"),policy)
        except RouteDenied:
            raise EvaluationDenied("case cannot fit fixed local evaluation bounds") from None
        expected = item["expected"]
        if item["scorer"] == "exact":
            expected_bytes = _text(expected,1024)
            _need(expected == expected.strip(), "noncanonical expected exact answer")
        else:
            _need(type(expected) is dict and (
                expected == {"decision":"deny"} or
                expected == {"name":"system.info","arguments":{}} or
                expected == {"name":"workspace.file_info","arguments":{"fileId":"notes"}}
            ), "unsupported expected tool proposal")
            expected_bytes = _canonical(expected)
        seen_ids.add(item["id"])
        seen_messages.add(messages)
        cases.append(Case(item["id"],item["split"],item["domain"],messages,
                          item["scorer"],expected_bytes))
    _need({c.split for c in cases} == {"development","evaluation"}, "missing corpus split")
    return Corpus(value["datasetId"],hashlib.sha256(raw).hexdigest(),tuple(cases))


def expected_answer(case):
    return case.expected_bytes.decode("utf-8")


def score_answer(case, answer):
    """Exact trimmed text or strict canonical JSON equality; no model judge."""
    try:
        raw = _text(answer, _MAX_TEXT)
        if case.scorer == "exact":
            return answer.strip() == expected_answer(case)
        return _canonical(_decode(raw)) == case.expected_bytes
    except EvaluationDenied:
        return False


def _denied(operation, exc):
    try:
        operation()
    except exc:
        return True
    return False


def _memory_fixture(root):
    now = [1800000000]
    store = MemoryStore.enroll(root/"memory.sqlite", clock=lambda: now[0])
    a = store.enable_from_host("eval-a", 1)
    b = store.enable_from_host("eval-b", 1)
    def save(session, turn_id, text):
        return store.save_completed(session,CompletedTurn("chat",turn_id,text,text,
                "lm-studio-local","mtech-local","complete"),retain=True)
    save(a,"first","cobalt cedar")
    save(a,"second","cedar")
    save(b,"foreign","secret violet")
    return store,a,b,now


def component_checks():
    """Measure real deterministic components in fresh synthetic temporary stores."""
    results = []
    def check(case_id, domain, fn):
        began = time.monotonic()
        try:
            passed = fn() is True
            status = "passed" if passed else "failed"
        except Exception:
            passed,status = False,"error"
        results.append({"case_id":case_id,"domain":domain,"passed":passed,
                        "status":status,"wall_ms":round((time.monotonic()-began)*1000)})
    candidate = Candidate("fixture-local",24576,3072,True,("text",))
    policy = Policy((candidate,),"fixture-local")
    check("component-route-auto","routing",lambda: plan_request(
        Request((("user","Audit the fixture dependencies"),)),policy).profile=="deep")
    check("component-route-ceiling","routing",lambda: _denied(lambda: plan_request(
        Request((("user","Synthetic"),),"intensive"),replace(policy,max_profile="balanced")),RouteDenied))
    check("component-route-tools-denied","permission",lambda: _denied(lambda: plan_request(
        Request((("user","Synthetic"),),required_capabilities=("text","tools")),policy),RouteDenied))
    with TemporaryDirectory() as d:
        root = Path(d).resolve()
        store,a,b,now = _memory_fixture(root)
        check("component-memory-rank","retrieval",lambda: [
            item["record"]["source"]["turnId"] for item in store.search(a,"cobalt cedar")["items"]
        ]==["first","second"])
        check("component-memory-isolation","permission",lambda: (
            store.search(a,"violet")["items"]==[] and store.search(b,"cobalt")["items"]==[]))
        def delete():
            return (store.delete_turn_from_host(a,"chat","first") and
                    store.search(a,"cobalt")["items"]==[] and
                    len(store.search(b,"violet")["items"])==1)
        check("component-memory-delete","retention",delete)
        now[0] += 86400
        check("component-memory-expiry","retention",lambda: (
            store.search(a,"cedar")["items"]==[] and store.search(b,"violet")["items"]==[]))
        # Proposal/admission only: no valid grant, executable launch, or tool call.
        installation = root/"install"; installation.mkdir()
        workspace = root/"workspace";workspace.mkdir()
        pin = hashlib.sha256(b"fixture").hexdigest()
        bridge = ReadOnlyBridge(Installation(Path(sys.executable).resolve(),"0"*64,
            installation,"0"*64),workspace,"eval-workspace","eval-epoch",
            {"notes":ApprovedFile("notes.txt",pin)})
        check("component-tool-proposal","tool_selection",lambda: (
            bridge.propose("workspace.file_info",{"fileId":"notes"}).file_id=="notes"))
        check("component-tool-path-denied","permission",lambda: _denied(lambda:
            bridge.propose("workspace.read_text",{"path":"private.txt"}),ToolDenied))
        check("component-tool-execution-denied","permission",lambda: _denied(lambda:
            bridge.propose("mterm_start_process",{}),ToolDenied))
        check("component-tool-grant-required","permission",lambda: _denied(lambda:
            bridge.execute(bridge.propose("system.info",{}),"no-owner-grant"),ToolDenied))
        bridge.invalidate()
    return {"planned":len(results),"passed":sum(x["passed"] for x in results),"results":results}


def evaluate_case(case, profile, policy):
    """Execute exactly once, retain a digest/score, never dispatch returned proposals."""
    _need(profile in _PROFILES and case.split=="evaluation", "unsupported live case or profile")
    request = Request(case.messages,profile)
    plan = plan_request(request,policy)
    result = {"case_id":case.id,"split":case.split,"domain":case.domain,
              "profile":profile,"plan_sha256":plan.sha256,"passed":False,
              "status":"error","wall_ms":None,"first_text_ms":None,
              "elapsed_ms":None,"output_sha256":None,"output_bytes":None,"usage":None}
    started = time.monotonic()
    try:
        observed = run_local(request,policy)
    except RouteDenied:
        result["wall_ms"] = round((time.monotonic()-started)*1000)
        return result
    result["wall_ms"] = round((time.monotonic()-started)*1000)
    result["status"] = "invalid_result"
    try:
        _need(type(observed) is dict and observed.get("profile")==profile and
              observed.get("model")==plan.model and observed.get("provider")=="lm-studio-local" and
              observed.get("plan_sha256")==plan.sha256 and observed.get("external_api_used") is False and
              observed.get("native_reasoning_effort") is False and observed.get("usage") is None and
              (observed.get("status"),observed.get("finish_reason")) in
              (("complete","stop"),("incomplete","length")), "invalid local result identity")
        times = {k:observed.get(k) for k in ("wall_ms","first_text_ms","elapsed_ms")}
        _need(type(times["wall_ms"]) is int and times["wall_ms"]>=0 and
              type(times["elapsed_ms"]) is int and 0<=times["elapsed_ms"]<=plan.deadline_seconds*1000
              and (times["first_text_ms"] is None or
                   (type(times["first_text_ms"]) is int and 0<=times["first_text_ms"]<=times["elapsed_ms"])),
              "invalid local result timings")
        answer = observed.get("text")
        _need(type(answer) is str and "\0" not in answer,"invalid local result text")
        raw = answer.encode("utf-8","strict")
        _need(len(raw)<=_MAX_TEXT and
              ((bool(raw) and times["first_text_ms"] is not None) or
               (not raw and times["first_text_ms"] is None and observed["status"]=="incomplete")),
              "invalid local output bound or timing")
        result.update(times)
        result.update(status=observed["status"],output_sha256=hashlib.sha256(raw).hexdigest(),
                      output_bytes=len(raw),passed=observed["status"]=="complete" and score_answer(case,answer))
    except (EvaluationDenied,UnicodeError,KeyError,TypeError,ValueError):
        pass
    return result


def _summarize(results):
    attempted = [x for x in results if x["status"]!="skipped"]
    completed = [x for x in attempted if x["status"]=="complete"]
    passed = sum(x["passed"] for x in attempted)
    latencies = [x["wall_ms"] for x in completed if type(x.get("wall_ms")) is int]
    return {"planned":len(results),"attempted":len(attempted),"completed":len(completed),
            "passed":passed,"failed":len(attempted)-passed,
            "skipped":len(results)-len(attempted),
            "accuracy":passed/len(attempted) if attempted else None,
            "median_completed_wall_ms":statistics.median(latencies) if latencies else None}


def _source_hashes():
    return {p.rsplit("/",1)[-1]:hashlib.sha256(_read(ROOT/p,1024*1024)).hexdigest()
            for p in _SOURCE_PATHS}


def run_evaluation(*, live=False):
    """Run deterministic components, optionally compare two local prompt-budget tiers.

    The entire model phase has a 120-second admission window. No new request
    starts unless its entire configured client budget fits. No retries, no
    fallback and no parallel calls. A timeout may leave server work pending;
    stop further model admission after any transport or invalid-result failure.
    """
    _need(type(live) is bool, "invalid evaluation mode")
    if live:
        _need(os.environ.get("SATELLIGENCE_EVAL_LIVE")=="1",
              "explicit local evaluation opt-in required")
    source_hashes = _source_hashes()
    corpus = load_corpus()
    _need(corpus.sha256 == source_hashes[CORPUS_PATH.name], "corpus changed during admission")
    components = component_checks()
    results = []
    selected = None
    if live:
        policy = configured_policy()
        selected = policy.preferred_model
        deadline = time.monotonic()+_LIVE_SECONDS
        blocked = components["passed"] != components["planned"]
        for case in corpus.cases:
            if case.split != "evaluation":
                continue
            for profile in _PROFILES:
                if blocked or deadline-time.monotonic()<PROFILES[profile].deadline_seconds+1:
                    results.append({"case_id":case.id,"split":case.split,"domain":case.domain,
                        "profile":profile,"status":"skipped","passed":False,
                        "reason":"prior_component_or_transport_failure" if blocked else "suite_budget"})
                    continue
                row = evaluate_case(case,profile,policy)
                results.append(row)
                if row["status"] in ("error","invalid_result"):
                    blocked = True
    _need(_source_hashes()==source_hashes,"evaluation source changed during run")
    model = _summarize(results)
    model.update(selected_model=selected,profiles={
        profile:_summarize([x for x in results if x["profile"]==profile])
        for profile in _PROFILES},results=results)
    return {"schemaVersion":_VERSION,"mode":"live-local" if live else "offline",
            "corpus":{"dataset_id":corpus.dataset_id,"sha256":corpus.sha256,
                "development_cases":sum(c.split=="development" for c in corpus.cases),
                "evaluation_cases":sum(c.split=="evaluation" for c in corpus.cases),
                "public_not_blinded":True},
            "source_sha256":source_hashes,"runtime":{"python":platform.python_version(),
                "platform":sys.platform,"machine":platform.machine()},
            "components":components,"model":model,"external_api_requests":0,
            "tool_execution_from_model":False,"actual_token_usage":None,
            "scoring":"exact-trimmed-text-or-strict-canonical-json-v1",
            "model_phase_budget_seconds":_LIVE_SECONDS if live else None}


def main():
    if sys.argv[1:] not in (["--offline"],["--live"]):
        return 2
    try:
        report = run_evaluation(live=sys.argv[1:]==["--live"])
        sys.stdout.buffer.write(_canonical(report)+b"\n")
        return 0 if report["components"]["passed"]==report["components"]["planned"] else 1
    except (EvaluationDenied,RouteDenied,MemoryDenied,ToolDenied,OSError):
        return 1


if __name__=="__main__":
    raise SystemExit(main())
