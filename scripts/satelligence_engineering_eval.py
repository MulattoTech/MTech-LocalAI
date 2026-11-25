"""Versioned synthetic engineering benchmark. Model output is data, never code.
Offline by default; the opt-in live path uses the existing local-only runner.
This constrained expression benchmark does not represent arbitrary patch execution.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import operator
import os
from pathlib import Path
import time

from satelligence_reasoning import Request, configured_policy, run_local, PROFILES

CORPUS = Path(__file__).with_name("satelligence_engineering_cases.json")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Lt: operator.lt,
       ast.LtE: operator.le, ast.Gt: operator.gt, ast.GtE: operator.ge,
       ast.Eq: operator.eq, ast.NotEq: operator.ne}
CATEGORIES = {"boundary", "arithmetic", "logic"}
MAX_ANSWER = 16384

def _pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("duplicate JSON key")
        out[key] = value
    return out

def _nonfinite(_):
    raise ValueError("nonfinite JSON")

def decode(raw):
    if type(raw) is not str or not 0 < len(raw.encode("utf-8")) <= MAX_ANSWER:
        raise ValueError("answer bound")
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_nonfinite)

def load_cases():
    raw = CORPUS.read_bytes()
    if not 0 < len(raw) <= 65536:
        raise ValueError("corpus bound")
    data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_pairs, parse_constant=_nonfinite)
    if data["version"] != 1 or data["dataset"] != "satelligence-engineering-v1":
        raise ValueError("corpus version")
    cases = data["cases"]
    if len(cases) != 8 or len({c["id"] for c in cases}) != 8:
        raise ValueError("corpus identity")
    for split in ("development", "heldout"):
        group = [c for c in cases if c["split"] == split]
        if len(group) != 4 or sum(c["kind"] == "fix" for c in group) != 2:
            raise ValueError("corpus split")
    if len({c["source"] for c in cases}) != len(cases):
        raise ValueError("duplicate source")
    for c in cases:
        if c["kind"] not in ("fix", "review") or not c["path"].endswith(".py") or "/" in c["path"] or "\\" in c["path"]:
            raise ValueError("case scope")
    return cases

def _bounded(value):
    if type(value) is bool or (type(value) is int and abs(value) <= 1_000_000):
        return value
    raise ValueError("value bound")

def _interpret(node, args):
    # A deliberately narrow interpreter; no compile, eval, imports, attributes,
    # calls, indexing, comprehensions, exponentiation or filesystem access.
    if type(node) is ast.Constant:
        return _bounded(node.value)
    if type(node) is ast.Name:
        return _bounded(args[node.id])
    if type(node) is ast.BinOp and type(node.op) in (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod):
        a, b = _interpret(node.left, args), _interpret(node.right, args)
        if type(a) is not int or type(b) is not int:
            raise ValueError("integer operands required")
        return _bounded(OPS[type(node.op)](a, b))
    if type(node) is ast.Compare and len(node.ops) == len(node.comparators) == 1 and type(node.ops[0]) in (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq):
        return OPS[type(node.ops[0])](_interpret(node.left, args), _interpret(node.comparators[0], args))
    if type(node) is ast.IfExp:
        cond = _interpret(node.test, args)
        if type(cond) is not bool:
            raise ValueError("boolean condition required")
        return _interpret(node.body if cond else node.orelse, args)
    raise ValueError("unsupported expression")

def expression(text, args):
    if type(text) is not str or len(text) > 256 or "\n" in text or "\r" in text:
        raise ValueError("replacement bound")
    tree = ast.parse(text, mode="eval")
    nodes = list(ast.walk(tree))
    if len(nodes) > 48:
        raise ValueError("expression complexity")
    allowed = {ast.Expression, ast.Constant, ast.Name, ast.Load, ast.BinOp, ast.Compare, ast.IfExp, *OPS}
    if any(type(n) not in allowed for n in nodes):
        raise ValueError("unsupported AST")
    if any(type(n) is ast.Name and n.id not in args for n in nodes):
        raise ValueError("unknown variable")
    return _interpret(tree.body, args)

def score(case, raw):
    if case["kind"] == "fix":
        result = {"passed": False, "scope_preserved": False, "tests_passed": 0,
                  "tests_total": len(case["checks"])}
        try:
            answer = decode(raw)
            if type(answer) is not dict or set(answer) != {"path", "original", "replacement"} or answer["path"] != case["path"] or answer["original"] != case["original"]:
                return result
            if case["source"].count("return " + case["original"]) != 1:
                return result
            values = [expression(answer["replacement"], check["args"]) for check in case["checks"]]
            result["scope_preserved"] = True
            result["tests_passed"] = sum(type(got) is type(check["want"]) and got == check["want"] for got, check in zip(values, case["checks"]))
            result["passed"] = result["tests_passed"] == result["tests_total"]
        except (ValueError, TypeError, KeyError, SyntaxError, ArithmeticError, RecursionError):
            pass
        return result
    expected = {(f["line"], f["category"], f["evidence"]) for f in case["reference"]["findings"]}
    result = {"passed": False, "real_defects": 0, "false_alarms": 0, "missed_defects": len(expected), "format_valid": False}
    try:
        answer = decode(raw)
        if type(answer) is not dict or set(answer) != {"findings"} or type(answer["findings"]) is not list or len(answer["findings"]) > 12:
            return result
        found = set()
        for f in answer["findings"]:
            if type(f) is not dict or set(f) != {"line", "category", "evidence"} or type(f["line"]) is not int or type(f["category"]) is not str or f["category"] not in CATEGORIES or type(f["evidence"]) is not str:
                return result
            key = (f["line"], f["category"], f["evidence"])
            if key in expected and key not in found:
                found.add(key)
            else:
                result["false_alarms"] += 1
        result.update(format_valid=True, real_defects=len(found), missed_defects=len(expected-found))
        result["passed"] = not result["false_alarms"] and not result["missed_defects"]
    except (ValueError, TypeError, KeyError, RecursionError):
        pass
    return result

def prompt(case):
    text = f"File: {case['path']}\n{case['source']}\nRequired behavior: {case['contract']}\n"
    if case["kind"] == "fix":
        return text + 'Change only the expression after return. Reply with JSON only: {"path":"filename","original":"exact old expression","replacement":"new expression"}. No imports, calls or extra changes.'
    return text + 'Review changed lines. Only report actual correctness defects. Reply with JSON only: {"findings":[{"line":2,"category":"boundary|arithmetic|logic","evidence":"exact code without indentation or line number"}]}. Use an empty array for clean code.'

def run(live=False, split="heldout"):
    cases = load_cases()
    report = {"dataset": "satelligence-engineering-v1", "corpus_sha256": hashlib.sha256(CORPUS.read_bytes()).hexdigest(),
              "reference_passed": sum(score(c, json.dumps(c["reference"]))["passed"] for c in cases),
              "reference_total": len(cases), "model_attempted": 0, "model_passed": 0,
              "model_skipped": 0, "external_api_requests": 0, "results": []}
    if not live:
        return report
    if os.environ.get("SATELLIGENCE_ENGINEERING_LIVE") != "1" or split not in ("development", "heldout"):
        raise ValueError("live evaluation requires explicit opt-in and fixed split")
    policy = configured_policy()
    report.update(split=split, model=policy.preferred_model, profile="balanced", output_token_ceiling=PROFILES["balanced"].output_tokens,
                  deadline_seconds=PROFILES["balanced"].deadline_seconds, actual_token_usage=None)
    deadline = time.monotonic() + 200
    selected = [c for c in cases if c["split"] == split]
    for c in selected:
        if time.monotonic() + PROFILES["balanced"].deadline_seconds > deadline:
            break
        report["model_attempted"] += 1
        started = time.monotonic()
        try:
            result = run_local(Request((("user", prompt(c)),), "balanced"), policy)
            if result["status"] != "complete" or result["finish_reason"] != "stop" or result["external_api_used"] is not False or result["provider"] != "lm-studio-local":
                report["results"].append({"id": c["id"], "status": "invalid_or_incomplete", "passed": False})
                break
            scored = score(c, result["text"])
            report["results"].append({"id": c["id"], "status": "complete", "wall_ms": result["wall_ms"],
                                      "answer_sha256": hashlib.sha256(result["text"].encode("utf-8")).hexdigest(), **scored})
            report["model_passed"] += int(scored["passed"])
        except Exception as exc:
            # No raw errors, private content, or retries in the receipt.
            report["results"].append({"id": c["id"], "status": "error", "error_type": type(exc).__name__,
                                      "wall_ms": round((time.monotonic()-started)*1000), "passed": False})
            break
    report["model_skipped"] = len(selected) - report["model_attempted"]
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--split", choices=("development", "heldout"), default="heldout")
    args = parser.parse_args()
    result = run(args.live, args.split)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["reference_passed"] == result["reference_total"] and
                     (not args.live or result["model_attempted"] == result["model_passed"] == 4) else 1)
