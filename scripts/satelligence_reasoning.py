"""Slice 07: bounded local reasoning profiles and deterministic routing.

Profiles are host-owned prompt guidance plus execution budgets, not new model
weights or a provider-native reasoning-effort control. The local worker is
explicitly invoked by trusted host code; it cannot execute tools, select an
endpoint from a request, start a model, retry, or use a cloud provider.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
import hashlib
import json
import os
import re
import subprocess
import sys
import time

_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = Path(__file__).resolve()
_PROVIDER = "lm-studio-local"
_MODEL = "mtech-local"
_MAX_BODY = 32768
_MAX_VISIBLE = 131072
_MAX_EVENTS = 8192
_TEMPLATE_HEADROOM = 1024
_ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", re.ASCII)
# Existing, separately verified Windows deployment; any revision requires review.
_CONFIG_SHA256 = "3ae61a579c03acd3223f2bb3354dfc210dedb51258faeb29b3f0599ccd1a5455"
_TRANSPORT_SHA256 = "043d0a5a0e228200434841cec381d83769c1607856ed0cec39f0db39bba3d3b5"


class RouteDenied(RuntimeError):
    """Sanitized, fail-closed routing or local execution error."""


def _need(condition, reason):
    if not condition:
        raise RouteDenied(reason)


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _alias(value):
    return type(value) is str and _ALIAS.fullmatch(value) is not None


def _canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False).encode("ascii")
    except (ValueError, TypeError, OverflowError, RecursionError, UnicodeError):
        raise RouteDenied("invalid bounded JSON") from None


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate JSON member")
        result[key] = value
    return result


def _invalid_constant(_):
    raise RouteDenied("invalid JSON number")


def _decode(raw):
    try:
        return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_pairs,
                          parse_constant=_invalid_constant)
    except (ValueError, UnicodeError, TypeError, OverflowError, RecursionError):
        raise RouteDenied("malformed bounded JSON") from None


def _text_size(value):
    _need(type(value) is str and "\0" not in value, "invalid text")
    try:
        return len(value.encode("utf-8", "strict"))
    except UnicodeError:
        raise RouteDenied("invalid Unicode text") from None


@dataclass(frozen=True)
class Profile:
    input_bytes: int
    output_tokens: int
    deadline_seconds: int
    guidance: str


PROFILES = MappingProxyType({
    "fast": Profile(4096, 256, 20,
        "Answer directly and concisely. Respect the requested format and state important uncertainty."),
    "balanced": Profile(8192, 768, 45,
        "Give a useful, clear answer. Consider relevant alternatives and check the main assumptions."),
    "deep": Profile(12000, 1536, 90,
        "Consider dependencies, edge cases and competing explanations. Check the result and give a clear answer with useful rationale."),
    "intensive": Profile(16000, 3072, 180,
        "Evaluate the problem carefully, check constraints and counterexamples, and provide a well-supported final answer. Do not invent evidence."),
})
_ORDER = tuple(PROFILES)
_KIND_MINIMUM = MappingProxyType({
    "general": 0, "planning": 1, "coding": 2, "analysis": 2, "verification": 3,
})
_DEEP_WORDS = re.compile(r"\b(audit|analy[sz]e|debug|refactor|dependencies|architecture|edge cases)\b", re.I)
_BALANCED_WORDS = re.compile(r"\b(explain|compare|plan|summari[sz]e|recommend|options)\b", re.I)


@dataclass(frozen=True)
class Candidate:
    alias: str
    context_tokens: int
    max_output_tokens: int
    ready: bool
    capabilities: tuple[str, ...]
    provider: str = _PROVIDER

    def __post_init__(self):
        _need(_alias(self.alias) and self.provider == _PROVIDER and
              _int(self.context_tokens, 1024, 1_000_000) and
              _int(self.max_output_tokens, 1, 3072) and
              type(self.ready) is bool and type(self.capabilities) is tuple and
              1 <= len(self.capabilities) <= 8 and
              all(type(x) is str and x in ("text", "vision") for x in self.capabilities) and
              len(set(self.capabilities)) == len(self.capabilities),
              "invalid host-owned local candidate")


@dataclass(frozen=True)
class Policy:
    candidates: tuple[Candidate, ...]
    preferred_model: str
    allow_local_fallback: bool = False
    max_profile: str = "intensive"

    def __post_init__(self):
        _need(type(self.candidates) is tuple and 1 <= len(self.candidates) <= 16 and
              all(type(c) is Candidate for c in self.candidates) and
              len({c.alias for c in self.candidates}) == len(self.candidates) and
              _alias(self.preferred_model) and
              self.preferred_model in {c.alias for c in self.candidates} and
              type(self.allow_local_fallback) is bool and
              type(self.max_profile) is str and self.max_profile in PROFILES,
              "invalid owner routing policy")


@dataclass(frozen=True)
class Request:
    messages: tuple[tuple[str, str], ...]
    profile: str = "auto"
    kind: str = "general"
    required_capabilities: tuple[str, ...] = ("text",)


def _validate_request(q):
    _need(type(q) is Request and type(q.profile) is str and
          (q.profile == "auto" or q.profile in PROFILES) and
          type(q.kind) is str and q.kind in _KIND_MINIMUM and
          type(q.required_capabilities) is tuple and q.required_capabilities == ("text",),
          "unsupported request profile, task kind, or capabilities")
    _need(type(q.messages) is tuple and 1 <= len(q.messages) <= 63 and
          len(q.messages) % 2 == 1, "bounded alternating conversation required")
    msgs = []
    size = 0
    for i, m in enumerate(q.messages):
        _need(type(m) is tuple and len(m) == 2 and
              m[0] == ("user" if i % 2 == 0 else "assistant"),
              "unsupported conversation role or order")
        size += _text_size(m[1])
        _need(size <= PROFILES["intensive"].input_bytes and m[1].strip(),
              "empty or over-budget conversation")
        msgs.append({"role": m[0], "content": m[1]})
    raw = _canonical(msgs)
    _need(len(raw) <= PROFILES["intensive"].input_bytes,
          "serialized conversation exceeds largest profile budget")
    return msgs, len(raw)


def choose_profile(q):
    """Deterministic heuristic, not a learned complexity or capability score."""
    msgs, size = _validate_request(q)
    if q.profile != "auto":
        return q.profile
    rank = _KIND_MINIMUM[q.kind]
    latest = msgs[-1]["content"]
    if _DEEP_WORDS.search(latest):
        rank = max(rank, 2)
    elif _BALANCED_WORDS.search(latest):
        rank = max(rank, 1)
    for i, name in enumerate(_ORDER):
        if size > PROFILES[name].input_bytes:
            rank = max(rank, i + 1)
    return _ORDER[min(rank, len(_ORDER) - 1)]


@dataclass(frozen=True)
class Plan:
    profile: str
    requested_profile: str
    model: str
    max_tokens: int
    deadline_seconds: int
    input_bytes: int
    fallback_selected: bool
    body: bytes
    sha256: str

    def metadata(self):
        return {"profile": self.profile, "requested_profile": self.requested_profile,
                "model": self.model, "max_tokens": self.max_tokens,
                "deadline_seconds": self.deadline_seconds, "input_bytes": self.input_bytes,
                "fallback_selected": self.fallback_selected, "plan_sha256": self.sha256,
                "native_reasoning_effort": False, "external_api_used": False}


def plan_request(q, policy):
    _need(type(policy) is Policy, "trusted routing policy required")
    msgs, size = _validate_request(q)
    name = choose_profile(q)
    profile = PROFILES[name]
    _need(_ORDER.index(name) <= _ORDER.index(policy.max_profile),
          "requested or classified profile exceeds owner ceiling")
    _need(size <= profile.input_bytes, "conversation exceeds selected profile budget; no trimming")
    full = [{"role": "system", "content": profile.guidance}] + msgs
    serialized = len(_canonical(full))

    def eligible(candidate):
        # Conservative serialized-byte proxy and template headroom, NOT a
        # provider tokenizer or proof of actual prompt-template token usage.
        return (candidate.ready and "text" in candidate.capabilities and
                profile.output_tokens <= candidate.max_output_tokens and
                serialized + profile.output_tokens + _TEMPLATE_HEADROOM <= candidate.context_tokens)

    by_id = {c.alias: c for c in policy.candidates}
    selected = by_id[policy.preferred_model]
    fallback = False
    if not eligible(selected):
        _need(policy.allow_local_fallback, "preferred local model cannot satisfy selected budget")
        choices = sorted((c for c in policy.candidates if c.alias != selected.alias and eligible(c)),
                         key=lambda c: c.alias)
        _need(bool(choices), "no authorized eligible local model")
        selected, fallback = choices[0], True
    # Match the actual existing transport request's size before any dispatch.
    wire = json.dumps({"model": selected.alias, "messages": full, "stream": True,
                       "max_tokens": profile.output_tokens}, ensure_ascii=False).encode("utf-8")
    _need(len(wire) <= _MAX_BODY, "local transport input bound exceeded")
    body = _canonical({"profile": name, "model": selected.alias, "messages": full,
                       "max_tokens": profile.output_tokens, "deadline_seconds": profile.deadline_seconds})
    _need(len(body) <= _MAX_BODY, "plan body exceeds transport budget")
    return Plan(name, q.profile, selected.alias, profile.output_tokens, profile.deadline_seconds,
                size, fallback, body, hashlib.sha256(body).hexdigest())


def _pinned_bytes(path, expected, cap):
    try:
        _need(path.is_file() and not path.is_symlink() and path.stat().st_size <= cap,
              "trusted local source unavailable")
        with path.open("rb") as f:
            raw = f.read(cap + 1)
        _need(len(raw) <= cap and hashlib.sha256(raw).hexdigest() == expected,
              "trusted local source pin changed; review required")
        return raw
    except OSError:
        raise RouteDenied("trusted local source unavailable") from None


def _deployment():
    raw = _pinned_bytes(_ROOT / "config" / "deployment.json", _CONFIG_SHA256, 65536)
    cfg = _decode(raw.removeprefix(b"\xef\xbb\xbf"))
    _need(type(cfg) is dict and cfg.get("identifier") == _MODEL and
          cfg.get("host") == "127.0.0.1" and type(cfg.get("port")) is int and
          cfg["port"] == 1234 and cfg.get("model_key") == "qwen3.8-27b" and
          cfg.get("context_length") == 24576 and cfg.get("max_output_tokens") == 3072 and
          cfg.get("parallel") == 1, "reviewed deployment identity or bounds changed")
    _pinned_bytes(_SCRIPT.parent / "satelligence_local_chat.py", _TRANSPORT_SHA256, 1048576)
    return cfg


def configured_policy():
    """Reviewed configured local profile only; readiness requires host lifecycle checks."""
    cfg = _deployment()
    # ready describes host admission, not an independently authenticated live
    # service health assertion. run_local never starts or probes another model.
    return Policy((Candidate(cfg["identifier"], cfg["context_length"],
                             cfg["max_output_tokens"], True, ("text",)),), cfg["identifier"])


def _terminal(plan, value, visible):
    fields = {"type", "status", "finish_reason", "provider", "model",
              "first_text_ms", "elapsed_ms", "external_api_used"}
    _need(type(value) is dict and set(value) == fields and value["type"] == "result" and
          value["provider"] == _PROVIDER and value["model"] == plan.model and
          value["external_api_used"] is False and
          (value["status"], value["finish_reason"]) in (("complete", "stop"), ("incomplete", "length")) and
          _int(value["elapsed_ms"], 0, plan.deadline_seconds * 1000),
          "invalid local terminal result")
    first = value["first_text_ms"]
    _need((bool(visible) and _int(first, 0, value["elapsed_ms"])) or
          (not visible and first is None and value["status"] == "incomplete"),
          "missing or inconsistent visible answer")
    _need(value["status"] != "complete" or bool(visible.strip()),
          "empty complete answer")
    return {"profile": plan.profile, "model": plan.model, "provider": _PROVIDER,
            "status": value["status"], "finish_reason": value["finish_reason"],
            "first_text_ms": first, "elapsed_ms": value["elapsed_ms"],
            "text": visible, "usage": None, "plan_sha256": plan.sha256,
            "external_api_used": False, "native_reasoning_effort": False}


def collect_stream(plan, events):
    """Accept visible normalized deltas and exactly one verified terminal."""
    _need(type(plan) is Plan and hashlib.sha256(plan.body).hexdigest() == plan.sha256,
          "invalid plan digest")
    chunks = []
    total = count = 0
    terminal = None
    for event in events:
        count += 1
        _need(count <= _MAX_EVENTS and terminal is None and type(event) is dict,
              "stream event budget or terminal ordering violated")
        if event.get("type") == "delta":
            _need(set(event) == {"type", "text"}, "unsupported visible event")
            size = _text_size(event["text"])
            total += size
            _need(size > 0 and total <= _MAX_VISIBLE, "visible text bound exceeded")
            chunks.append(event["text"])
        else:
            _need(event.get("type") == "result", "unsupported terminal event")
            terminal = event
    _need(terminal is not None, "local stream ended without terminal result")
    return _terminal(plan, terminal, "".join(chunks))


def _environment():
    if os.name == "nt":
        root = os.environ.get("SystemRoot", "")
        _need(bool(root) and Path(root).is_absolute(), "Windows system root unavailable")
        return {"SystemRoot": root, "WINDIR": root, "PATH": str(Path(root) / "System32")}
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}


def _validate_worker_result(plan, raw):
    _need(type(raw) is bytes and 0 < len(raw) <= 1024 * 1024, "worker output bound violated")
    value = _decode(raw)
    keys = {"profile", "model", "provider", "status", "finish_reason", "first_text_ms",
            "elapsed_ms", "text", "usage", "plan_sha256", "external_api_used", "native_reasoning_effort"}
    _need(type(value) is dict and set(value) == keys and value["profile"] == plan.profile and
          value["plan_sha256"] == plan.sha256 and value["usage"] is None and
          value["native_reasoning_effort"] is False and _text_size(value["text"]) <= _MAX_VISIBLE,
          "worker result does not match exact plan")
    terminal = {k: value[k] for k in ("status","finish_reason","provider","model",
                                      "first_text_ms","elapsed_ms","external_api_used")}
    terminal["type"] = "result"
    return _terminal(plan, terminal, value["text"])


def run_local(q, policy):
    """Host-only explicit run, no retry or fallback after a child starts.

    The subprocess deadline bounds the trusted client, not server-side
    cancellation. The caller owns the pre-started, verified local runtime.
    """
    plan = plan_request(q, policy)
    configured = configured_policy()
    _need(plan.model == configured.preferred_model and
          any(c == configured.candidates[0] for c in policy.candidates),
          "selected model has no verified local execution binding")
    started = time.monotonic()
    try:
        result = subprocess.run([sys.executable, "-I", "-S", "-B", str(_SCRIPT), "--worker"],
                                input=plan.body, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=plan.deadline_seconds, shell=False, cwd=str(_SCRIPT.parent),
                                env=_environment(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                check=False)
    except subprocess.TimeoutExpired:
        raise RouteDenied("local reasoning client deadline exceeded; no retry") from None
    except OSError:
        raise RouteDenied("local reasoning worker unavailable; no retry") from None
    _need(result.returncode == 0, "local reasoning worker failed; no retry")
    data = _validate_worker_result(plan, result.stdout)
    data["wall_ms"] = round((time.monotonic() - started) * 1000)
    data["requested_profile"] = plan.requested_profile
    data["max_tokens"] = plan.max_tokens
    data["deadline_seconds"] = plan.deadline_seconds
    data["input_bytes"] = plan.input_bytes
    data["fallback_selected"] = plan.fallback_selected
    return data


def _worker():
    """Private local worker. Reconstruct the plan from trusted deployment."""
    try:
        raw = sys.stdin.buffer.read(_MAX_BODY + 1)
        _need(0 < len(raw) <= _MAX_BODY, "invalid worker request")
        value = _decode(raw)
        _need(type(value) is dict and set(value) == {"profile","model","messages","max_tokens","deadline_seconds"},
              "invalid worker request shape")
        messages = value["messages"]
        _need(type(messages) is list and 2 <= len(messages) <= 64 and
              all(type(x) is dict and set(x) == {"role","content"} for x in messages),
              "invalid worker message shape")
        q = Request(tuple((x["role"],x["content"]) for x in messages[1:]), value["profile"])
        plan = plan_request(q, configured_policy())
        _need(raw == plan.body, "worker plan differs from local policy")
        cfg = _deployment()
        # Isolated interpreter excludes caller-controlled import paths.
        # Only the reviewed sibling transport is added deliberately.
        sys.path.insert(0, str(_SCRIPT.parent))
        from satelligence_local_chat import stream_chat, LocalChatError
        try:
            data = collect_stream(plan, stream_chat(messages, port=cfg["port"], model=plan.model,
                max_tokens=plan.max_tokens, idle_timeout=min(30, plan.deadline_seconds),
                total_timeout=plan.deadline_seconds))
        except LocalChatError:
            raise RouteDenied("local transport failed") from None
        out = _canonical(data)
        _need(len(out) <= 1024*1024, "worker output exceeds bound")
        sys.stdout.buffer.write(out + b"\n")
        sys.stdout.buffer.flush()
        return 0
    except (RouteDenied, OSError, ValueError, TypeError, KeyError, ImportError, RecursionError):
        return 1


if __name__ == "__main__":
    # No general command-line provider selector or auto-start mode.
    raise SystemExit(_worker() if sys.argv[1:] == ["--worker"] else 2)
