#!/usr/bin/env python3
"""Local LM Studio + OpenHands protocol smoke tests. Never performs repository writes."""
from __future__ import annotations
import argparse
import json
import subprocess
import time
import urllib.request

MODEL_URL = "http://127.0.0.1:1234"
CANVAS_URL = "http://127.0.0.1:18330"


def request(base: str, path: str, *, key: str = "", payload: dict | None = None):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["X-Session-API-Key"] = key
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(base + path, data=data, headers=headers,
                                 method="POST" if payload is not None else "GET")
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)


def session_key() -> str:
    key = subprocess.check_output(
        ["docker", "exec", "mtech-qwen-agent-canvas", "cat",
         "/home/openhands/.openhands/agent-canvas/api-key.txt"],
        text=True, timeout=12).strip()
    if len(key) < 12:
        raise RuntimeError("Local OpenHands key unavailable")
    return key


def direct_check():
    print("DIRECT_CHECK")
    fn = [{"type": "function", "function": {
        "name": "get_project_status",
        "description": "Read the status of a named sandbox project",
        "parameters": {"type": "object", "properties": {
            "project": {"type": "string"}}, "required": ["project"]}}}]
    def chat(prompt, tools=None):
        body = {"model": "mtech-local", "messages": [
            {"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 512, "stream": False}
        if tools:
            body.update(tools=tools, tool_choice="auto")
        return request(MODEL_URL, "/v1/chat/completions", payload=body)["choices"][0]
    arithmetic = chat("What is four plus four? Reply with only the digit 8.")
    message = arithmetic["message"]
    answer = (message.get("content") or "").strip()
    calls = chat("Call get_project_status for MTerm-CLI. Do not narrate.", fn)
    tools_called = [x.get("function", {}).get("name")
                    for x in calls["message"].get("tool_calls", [])]
    result = {"arithmetic_pass": answer == "8",
              "tool_call_pass": "get_project_status" in tools_called,
              "arithmetic_finish_reason": arithmetic.get("finish_reason"),
              "tool_finish_reason": calls.get("finish_reason")}
    print(json.dumps(result))
    if not (result["arithmetic_pass"] and result["tool_call_pass"]):
        raise RuntimeError("Direct local API smoke test failed")


def canvas_check(long_response: bool = False):
    key = session_key()
    conf = request(CANVAS_URL, "/api/settings", key=key)["agent_settings"]
    if conf["llm"]["model"] != "openai/mtech-local":
        raise RuntimeError("OpenHands configured to use a different model")
    conf["llm"]["api_key"] = "local-llm"
    conf["llm"]["base_url"] = "http://host.docker.internal:1234/v1"
    prompts = (
        [("LONG", "Write six numbered paragraphs about file inspection, Git, diffs, "
                   "unit tests, reviews, and handoffs, each two sentences. "
                   "At least 140 words. Do not call tools. End with SATELE_HANDOFF_COMPLETE.")]
        if long_response else
        [("SHORT_A", "Do not use tools. Reply exactly: SATELE_AGENT_OK_A"),
         ("SHORT_B", "Do not use tools. Reply exactly: SATELE_AGENT_OK_B")])
    for name, prompt in prompts:
        payload = {
            "workspace": {"kind": "LocalWorkspace", "working_dir": "/projects/MTerm-CLI"},
            "agent_settings": conf, "max_iterations": 3, "autotitle": False,
            "stuck_detection": True,
            "confirmation_policy": {"kind": "ConfirmRisky", "threshold": "HIGH",
                                    "confirm_unknown": True},
            "initial_message": {"role": "user", "content": [
                {"type": "text", "text": prompt}], "run": True},
            "tags": {"project": "mterm", "test": "compat"}}
        conversation = request(CANVAS_URL, "/api/conversations", key=key,
                               payload=payload)
        cid = conversation["id"]
        started = time.monotonic()
        while time.monotonic() - started < 90:
            current = request(CANVAS_URL, "/api/conversations/" + cid, key=key)
            if current.get("execution_status") in (
                    "finished", "error", "stuck", "waiting_for_confirmation"):
                break
            time.sleep(1.5)
        events = request(CANVAS_URL, f"/api/conversations/{cid}/events/search?limit=100",
                         key=key)["items"]
        output = "".join(
            piece.get("text", "")
            for e in events
            if e.get("kind") == "MessageEvent" and e.get("source") == "agent"
            for piece in (e.get("llm_message", {}).get("content") or [])
            if isinstance(piece, dict) and piece.get("type") == "text")
        marker = ("SATELE_HANDOFF_COMPLETE" if long_response
                  else "SATELE_AGENT_OK_" + name[-1])
        passed = (current.get("execution_status") == "finished"
                  and output.strip().endswith(marker)
                  and (len(output.split()) >= 140 if long_response else True))
        print(json.dumps({"scenario": name, "conversation": cid,
                          "status": current.get("execution_status"),
                          "output_chars": len(output), "passed": passed,
                          "seconds": round(time.monotonic() - started, 2)}), flush=True)
        if not passed:
            raise RuntimeError(f"OpenHands response test failed: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario", choices=["direct", "short", "long"])
    args = parser.parse_args()
    if args.scenario == "direct":
        direct_check()
    else:
        canvas_check(long_response=args.scenario == "long")
