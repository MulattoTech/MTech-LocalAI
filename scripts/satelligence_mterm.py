"""Owner-invoked, fixed-function MTerm calculator over its local managed MCP gateway.

The caller is responsible for enforcing the manual owner action. No model-facing
registration or generic MCP dispatch is provided here. The installed gateway's
shared policy and tool implementation remain authoritative.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time

import satelligence_mterm_readonly as bridge

_NODE = Path(r"C:\Program Files\nodejs\node.exe")
_DEFAULT_HOME = Path(r"H:\MTechLabs\MCP")
_TOOL = "mterm_math_evaluate"
_PROTOCOL = "2025-03-26"


class MTermUnavailable(RuntimeError):
    """Sanitized failure without provider output or local credentials."""


def _installation_paths():
    # This is trusted host configuration, never accepted from the web request.
    home = Path(os.environ.get("SATELLIGENCE_MTERM_HOME", str(_DEFAULT_HOME)))
    if not home.is_absolute() or str(home).startswith(("\\\\", "//")):
        raise MTermUnavailable("MTerm home must be an absolute local installation directory.")
    try:
        home = home.resolve(strict=True)
        gateway = home / "runtime" / "gateway.mjs"
        config = home / "state" / "manager.json"
        if not home.is_dir() or not gateway.is_file() or not config.is_file():
            raise OSError("missing installation files")
        return gateway, config
    except (OSError, ValueError, RuntimeError):
        raise MTermUnavailable("Local MTerm installation is unavailable.") from None


class _Gateway(bridge._Rpc):
    def __init__(self):
        self.deadline = time.monotonic() + 20
        self.cancelled = threading.Event()
        self._queue = queue.Queue(maxsize=16)
        self._overflow = threading.Event()
        self._next = 0
        gateway, config = _installation_paths()
        try:
            self.p = subprocess.Popen(
                [str(_NODE), str(gateway), "--config", str(config),
                 "--client", "satelligence"], shell=False,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=bridge._environment(),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError:
            raise MTermUnavailable("Local MTerm gateway is unavailable.") from None
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def call(self, method, params):
        self._next += 1
        expected = self._next
        self.send({"jsonrpc": "2.0", "id": expected, "method": method, "params": params})
        # The upstream server sends informational notifications at startup.
        for _ in range(33):
            raw = self._receive()
            bridge._need(raw is not None, "gateway exited before response")
            response = bridge._decode(raw)
            bridge._need(type(response) is dict and response.get("jsonrpc") == "2.0",
                         "invalid gateway response")
            if "id" not in response:
                bridge._need(type(response.get("method")) is str and
                             response["method"].startswith("notifications/"),
                             "unexpected gateway message")
                continue
            bridge._need(type(response["id"]) is int and response["id"] == expected and
                         type(response.get("result")) is dict and "error" not in response,
                         "gateway request failed")
            return response["result"]
        raise bridge.ToolDenied("too many gateway notifications")

    def finish(self):
        self.p.stdin.close()
        try:
            bridge._need(self.p.wait(timeout=self._remaining()) == 0,
                         "gateway did not exit cleanly")
        except subprocess.TimeoutExpired:
            raise bridge.ToolDenied("gateway shutdown timed out") from None


def _exchange(expression):
    rpc = _Gateway()
    try:
        init = rpc.call("initialize", {"protocolVersion": _PROTOCOL, "capabilities": {},
                                      "clientInfo": {"name": "satelligence", "version": "0.1"}})
        bridge._need(init.get("protocolVersion") == _PROTOCOL and
                     type(init.get("serverInfo")) is dict and
                     init["serverInfo"].get("name") == "desktop-commander",
                     "unexpected gateway identity")
        rpc.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        listing = rpc.call("tools/list", {})
        tools = listing.get("tools")
        bridge._need(type(tools) is list and len(tools) <= 256 and
                     not listing.get("nextCursor"), "invalid tool catalog")
        if expression == "project":
            matches = [x for x in tools if type(x) is dict and x.get("name") == "read_file"]
            bridge._need(len(matches) == 1, "project overview unavailable")
            schema = matches[0].get("inputSchema")
            bridge._need(type(schema) is dict and schema.get("type") == "object" and
                         schema.get("additionalProperties") is False and
                         schema.get("required") == ["path"] and
                         type(schema.get("properties")) is dict and
                         schema["properties"].get("path", {}).get("type") == "string" and
                         schema["properties"].get("length", {}).get("type") == "number" and
                         schema["properties"].get("offset", {}).get("type") == "number",
                         "project overview schema changed")
            # Fixed relative to the running deployment, never selected by the caller.
            readme = Path(__file__).resolve().parent.parent / "README.md"
            answer = rpc.call("tools/call", {"name": "read_file", "arguments": {
                "path": str(readme), "offset": 0, "length": 25}})
            bridge._need(answer.get("isError") is not True and
                         type(answer.get("content")) is list and len(answer["content"]) == 1 and
                         type(answer["content"][0]) is dict and
                         answer["content"][0].get("type") == "text" and
                         type(answer["content"][0].get("text")) is str and
                         0 < len(answer["content"][0]["text"]) <= 8192,
                         "project overview denied or too large")
            result = "Satelligence overview - README, first 25 lines:\n\n" + answer["content"][0]["text"]
            rpc.finish()
            return result
        matches = [x for x in tools if type(x) is dict and x.get("name") == _TOOL]
        bridge._need(len(matches) == 1, "calculator not available")
        schema = matches[0].get("inputSchema")
        bridge._need(type(schema) is dict and schema.get("type") == "object" and
                     schema.get("additionalProperties") is False and
                     schema.get("required") == ["expression"] and
                     type(schema.get("properties")) is dict and
                     schema["properties"].get("expression", {}).get("type") == "string" and
                     schema["properties"]["expression"].get("maxLength") == 500,
                     "calculator schema changed")
        answer = rpc.call("tools/call", {"name": _TOOL, "arguments": {"expression": expression or "0"}})
        bridge._need(answer.get("isError") is not True and
                     type(answer.get("content")) is list and len(answer["content"]) == 1 and
                     type(answer["content"][0]) is dict and
                     answer["content"][0].get("type") == "text" and
                     type(answer["content"][0].get("text")) is str and
                     len(answer["content"][0]["text"]) <= 8192,
                     "calculator returned an error")
        data = json.loads(answer["content"][0]["text"])
        bridge._need(type(data) is dict and set(data) == {"exact", "approximate", "precision"} and
                     type(data["exact"]) is str and len(data["exact"]) <= 2048 and
                     type(data["approximate"]) is str and len(data["approximate"]) <= 2048 and
                     type(data["precision"]) is int and 8 <= data["precision"] <= 100,
                     "invalid calculator result")
        result = (f"Exact: {data['exact']}\nApproximate: {data['approximate']}" if expression else
                  "MTerm local gateway connected; calculator available (mterm_math_evaluate).")
        rpc.finish()
        return result
    finally:
        rpc.close()


def run(value: str) -> str:
    """Return live status, the fixed project overview, or an arithmetic result."""
    if type(value) is not str or len(value) > 500 or "\x00" in value:
        raise MTermUnavailable("Enter a mathematical expression of at most 500 characters.")
    try:
        return _exchange(value.strip())
    except (bridge.ToolDenied, OSError, ValueError, RecursionError, KeyError, TypeError):
        raise MTermUnavailable("MTerm could not complete the requested local operation.") from None
