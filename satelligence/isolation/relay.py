#!/usr/bin/env python3
"""Fixed-upstream Satelligence gateways; no generic proxy, shell, or external deps.

Inference mode admits only text/native-function OpenAI requests to one model.
Ingress mode admits an explicit subset of the local OpenHands control API.
Configuration and the inference budget directory must not be worker mounts.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from checkpoint_gate import CheckpointGate, GateRefusal, checkpoint_message

MAX_BODY = 2 * 1024 * 1024
MAX_RESPONSE = 8 * 1024 * 1024
UUID = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
INGRESS_ROUTES = [
    ("GET", r"/(?:health|ready|server_info|openapi\.json)"),
    ("GET", r"/api/settings"), ("PATCH", r"/api/settings"),
    ("POST", r"/api/conversations"),
    ("GET", r"/api/conversations/(?:search|count)"),
    ("GET", rf"/api/conversations/{UUID}"),
    ("GET", rf"/api/conversations/{UUID}/(?:events/search|events/count|agent_final_response)"),
    ("POST", rf"/api/conversations/{UUID}/(?:events|run|pause|interrupt|events/respond_to_confirmation)"),
]
CHAT_FIELDS = {
    "model", "messages", "temperature", "top_p", "max_tokens", "max_completion_tokens",
    "stream", "stop", "tools", "tool_choice", "parallel_tool_calls", "response_format",
    "seed", "frequency_penalty", "presence_penalty", "reasoning_effort", "chat_template_kwargs", "prompt_cache_key",
}


class Rejected(Exception):
    def __init__(self, status: int, code: str):
        super().__init__(code)
        self.status, self.code = status, code


def decode_json(raw: bytes):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result
    def invalid_constant(_):
        raise ValueError("nonfinite number")
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise Rejected(400, "invalid_json") from None


def validate_chat(body: dict, cfg: dict) -> dict:
    if not isinstance(body, dict) or set(body) - CHAT_FIELDS:
        raise Rejected(400, "unsupported_request_field")
    if body.get("model") != cfg["model"]:
        raise Rejected(400, "model_not_allowed")
    # SDK 1.62 adds its conversation UUID as this benign cache hint.
    # Validate the exact observed shape, then omit it from the local model call.
    if "prompt_cache_key" in body and (not isinstance(body["prompt_cache_key"],str)
                                      or not re.fullmatch(UUID,body["prompt_cache_key"])):
        raise Rejected(400, "invalid_prompt_cache_key")
    if body.get("stream", False) is not False:
        raise Rejected(400, "streaming_not_supported")
    messages = body.get("messages")
    if not isinstance(messages, list) or not 1 <= len(messages) <= 512:
        raise Rejected(400, "invalid_messages")
    for message in messages:
        if not isinstance(message, dict) or message.get("role") not in {"system", "developer", "user", "assistant", "tool"}:
            raise Rejected(400, "invalid_message")
        if set(message) - {"role", "content", "name", "tool_calls", "tool_call_id", "reasoning_content"}:
            raise Rejected(400, "unsupported_message_field")
        content = message.get("content")
        if isinstance(content, list):
            if any(not isinstance(part, dict) or set(part) != {"type", "text"}
                   or part["type"] != "text" or not isinstance(part["text"], str) for part in content):
                raise Rejected(400, "text_content_only")
        elif content is not None and not isinstance(content, str):
            raise Rejected(400, "text_content_only")
        for call in message.get("tool_calls", []):
            if not isinstance(call, dict) or call.get("type") != "function":
                raise Rejected(400, "function_calls_only")
            function = call.get("function", {})
            if not isinstance(function, dict) or not isinstance(function.get("name"), str) or not isinstance(function.get("arguments"), str):
                raise Rejected(400, "invalid_function_call")
    tools = body.get("tools", [])
    if not isinstance(tools, list) or any(not isinstance(t, dict) or t.get("type") != "function"
                                       or set(t) != {"type", "function"} for t in tools):
        raise Rejected(400, "function_tools_only")
    choice = body.get("tool_choice", "auto")
    if isinstance(choice, dict):
        if set(choice) != {"type", "function"} or choice.get("type") != "function" or not isinstance(choice.get("function"), dict) or set(choice["function"]) != {"name"} or not isinstance(choice["function"]["name"], str):
            raise Rejected(400, "function_choice_only")
    elif choice not in {"auto", "none", "required"}:
        raise Rejected(400, "invalid_tool_choice")
    def inspect_schema(value):
        if isinstance(value, dict):
            if "$ref" in value and (not isinstance(value["$ref"], str) or not value["$ref"].startswith("#")):
                raise Rejected(400, "external_schema_reference")
            for child in value.values(): inspect_schema(child)
        elif isinstance(value, list):
            for child in value: inspect_schema(child)
    inspect_schema(tools)
    inspect_schema(body.get("response_format"))
    kwargs = body.get("chat_template_kwargs", {})
    if not isinstance(kwargs, dict) or set(kwargs) - {"enable_thinking"} or any(type(v) is not bool for v in kwargs.values()):
        raise Rejected(400, "unsupported_template_option")
    # No upstream URL-bearing content types, provider tools, plugins, or arbitrary extra body.
    for key in ("max_tokens", "max_completion_tokens"):
        if key in body and (type(body[key]) is not int or not 1 <= body[key] <= cfg["max_output_tokens"]):
            raise Rejected(400, "output_limit_exceeded")
    out = dict(body)
    out["max_tokens"] = min(body.get("max_tokens", cfg["max_output_tokens"]),
                            body.get("max_completion_tokens", cfg["max_output_tokens"]))
    out.pop("max_completion_tokens", None)
    out.pop("prompt_cache_key", None)
    out["stream"] = False
    out["model"] = cfg["model"]
    return out


class Budget:
    """Atomic persistent reservation before every upstream inference request."""
    def __init__(self, cfg: dict):
        run_id = cfg["run_id"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", run_id):
            raise ValueError("run_id must be 1-64 safe identifier characters")
        self.cfg = cfg
        self.path = Path(cfg["state_dir"]) / (run_id + ".json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.process_lock = self.path.with_suffix(".lock").open("a+b")
        try:
            if os.name == "posix":
                import fcntl
                fcntl.flock(self.process_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                import msvcrt
                self.process_lock.seek(0)
                if not self.process_lock.read(1):
                    self.process_lock.write(b"0")
                    self.process_lock.flush()
                self.process_lock.seek(0)
                msvcrt.locking(self.process_lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            self.process_lock.close()
            raise
        self.lock = threading.Lock()
        self.fingerprint = hashlib.sha256(json.dumps({k:cfg[k] for k in (
            "run_id", "model", "max_requests", "max_seconds", "max_output_tokens", "upstream_host", "upstream_port"
        )}, sort_keys=True).encode()).hexdigest()
        if self.path.exists():
            self.state = json.loads(self.path.read_text())
            if self.state.get("fingerprint") != self.fingerprint:
                self.process_lock.close()
                raise ValueError("budget configuration changed: use a new owner-issued run_id")
        else:
            self.state = {"version": 1, "run_id": run_id, "fingerprint": self.fingerprint,
                          "model": cfg["model"], "max_requests": cfg["max_requests"],
                          "max_seconds": cfg["max_seconds"], "max_output_tokens": cfg["max_output_tokens"],
                          "started_at": None, "last_seen": 0, "reserved": 0}
            self._save()

    def close(self):
        self.process_lock.close()

    def _save(self):
        temp = self.path.with_suffix(".tmp")
        with temp.open("w", encoding="utf-8") as stream:
            json.dump(self.state, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, self.path)

    def reserve(self) -> tuple[int, float]:
        with self.lock:
            now = time.time()
            if now + 1 < self.state["last_seen"]:
                raise Rejected(503, "clock_moved_backwards")
            if self.state["started_at"] is None:
                self.state["started_at"] = now
            deadline = self.state["started_at"] + self.cfg["max_seconds"]
            if now >= deadline or self.state["reserved"] >= self.cfg["max_requests"]:
                raise Rejected(429, "run_budget_exhausted")
            self.state["last_seen"] = now
            self.state["reserved"] += 1
            self._save()
            return self.state["reserved"], deadline


class Gateway(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 8

    def __init__(self, address, cfg):
        self.cfg = cfg
        if cfg["mode"] not in {"inference", "ingress"}:
            raise ValueError("invalid mode")
        if not re.fullmatch(r"[A-Za-z0-9.-]+", cfg["upstream_host"]):
            raise ValueError("invalid fixed upstream host")
        if type(cfg["upstream_port"]) is not int or not 1 <= cfg["upstream_port"] <= 65535:
            raise ValueError("invalid fixed upstream port")
        if not 1 <= cfg.get("request_timeout_seconds", 180) <= 300:
            raise ValueError("request timeout outside supported bounds")
        if cfg["mode"] == "inference":
            if not (1 <= cfg["max_output_tokens"] <= 4096 and 1 <= cfg["max_requests"] <= 1000
                    and 1 <= cfg["max_seconds"] <= 86400):
                raise ValueError("unsafe inference budget")
            self.budget = Budget(cfg)
            mode = cfg.get("checkpoint_mode", "disabled")
            if mode not in {"disabled", "host_file"}:
                raise ValueError("unsupported_checkpoint_mode")
            wait = cfg.get("checkpoint_wait_seconds", 60)
            if type(wait) is not int or not 0 <= wait <= 90:
                raise ValueError("invalid_checkpoint_wait")
            self.checkpoint_gate = (CheckpointGate(cfg["state_dir"], cfg["run_id"], wait_seconds=wait)
                                    if mode == "host_file" else None)
        else:
            if "checkpoint_mode" in cfg or "checkpoint_wait_seconds" in cfg:
                raise ValueError("ingress_has_no_inference_checkpoint")
            self.budget = None
            self.checkpoint_gate = None
        self.inflight = threading.BoundedSemaphore(1 if self.budget else 4)
        self.denied = [ipaddress.ip_network(s) for s in cfg.get("deny_client_subnets", [])]
        super().__init__(address, Handler)

    def server_close(self):
        super().server_close()
        if self.budget:
            self.budget.close()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "SatelligenceGateway/1"

    def log_message(self, *_):
        pass  # Never log request paths, query strings, bodies, or headers.

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def do_GET(self): self._handle()
    def do_POST(self): self._handle()
    def do_PATCH(self): self._handle()
    def do_CONNECT(self): self._reject(405, "method_not_allowed")
    def do_PUT(self): self._reject(405, "method_not_allowed")
    def do_DELETE(self): self._reject(405, "method_not_allowed")
    def do_OPTIONS(self): self._reject(405, "method_not_allowed")
    def do_HEAD(self): self._reject(405, "method_not_allowed")

    def _reply(self, status, body, content_type="application/json"):
        self.close_connection = True
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _reject(self, status, code):
        self._reply(status, json.dumps({"error": {"code": code}}).encode())

    def _handle(self):
        start = time.monotonic()
        status, code, acquired, request_number = 500, "internal_error", False, None
        cfg = self.server.cfg
        try:
            if any(ipaddress.ip_address(self.client_address[0]) in n for n in self.server.denied):
                raise Rejected(403, "client_network_denied")
            target = urlsplit(self.path)
            if not self.path.startswith("/") or self.path.startswith("//") or target.scheme or target.netloc or target.fragment:
                raise Rejected(400, "origin_form_required")
            if "%" in target.path or "\\" in target.path or ".." in target.path or "\x00" in self.path:
                raise Rejected(400, "noncanonical_path")
            if self.headers.get("Transfer-Encoding") or self.headers.get("Upgrade") or len(self.headers.get_all("Content-Length", [])) > 1:
                raise Rejected(400, "unsupported_http_framing")
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise Rejected(400, "invalid_content_length") from None
            if not 0 <= length <= MAX_BODY:
                raise Rejected(413, "body_too_large")
            if self.command == "GET" and length:
                raise Rejected(400, "get_body_not_allowed")
            if cfg["mode"] == "inference":
                if target.query or (self.command, target.path) not in {("GET", "/health"), ("GET", "/v1/models"), ("POST", "/v1/chat/completions")}:
                    raise Rejected(404, "route_not_allowed")
                if target.path == "/health":
                    status, code = 200, "healthy"
                    self._reply(status, b'{"status":"ready"}')
                    return
                if target.path == "/v1/models":
                    status, code = 200, "configured_model"
                    self._reply(status, json.dumps({"object":"list", "data":[{"id":cfg["model"],"object":"model","owned_by":"local"}]}).encode())
                    return
            elif not any(self.command == method and re.fullmatch(pattern, target.path) for method, pattern in INGRESS_ROUTES):
                raise Rejected(404, "route_not_allowed")
            if self.command in {"POST", "PATCH"} and self.headers.get_content_type() != "application/json":
                raise Rejected(415, "json_required")
            raw = self.rfile.read(length) if length else b""
            if len(raw) != length:
                raise Rejected(400, "incomplete_body")
            if raw:
                payload = decode_json(raw)
                if cfg["mode"] == "inference":
                    # Validate the SDK request before admission. Preserve the
                    # original prompt_cache_key only inside this trusted scope.
                    validate_chat(payload, cfg)
                    pending_checkpoint_payload = payload if self.server.checkpoint_gate is not None else None
                    payload = validate_chat(payload, cfg)
                raw = json.dumps(payload, allow_nan=False).encode()
            elif cfg["mode"] == "inference":
                raise Rejected(400, "body_required")
            acquired = self.server.inflight.acquire(blocking=False)
            if not acquired:
                raise Rejected(429, "concurrency_limit")
            # A blocked inference request holds the *single* inflight slot.
            # Never spawn unbounded threads waiting on a host checkpoint.
            if cfg["mode"] == "inference" and self.server.checkpoint_gate is not None:
                if target.path == "/v1/chat/completions":
                    if not raw or pending_checkpoint_payload is None:
                        raise Rejected(400, "checkpoint_body_required")
                    _, forwarded = checkpoint_message(self.server.checkpoint_gate, pending_checkpoint_payload)
                    raw = json.dumps(validate_chat(forwarded, cfg), allow_nan=False).encode()
            deadline = time.time() + cfg.get("request_timeout_seconds", 180)
            if self.server.budget:
                request_number, run_deadline = self.server.budget.reserve()
                deadline = min(deadline, run_deadline)
            upstream_headers = {"Content-Type":"application/json", "Accept":"application/json", "Connection":"close"}
            if cfg["mode"] == "ingress":
                session_key = self.headers.get("X-Session-API-Key")
                if session_key:
                    upstream_headers["X-Session-API-Key"] = session_key
            connection = http.client.HTTPConnection(cfg["upstream_host"], cfg["upstream_port"], timeout=max(.01, deadline-time.time()))
            try:
                connection.request(self.command, self.path, body=raw or None, headers=upstream_headers)
                upstream_socket = connection.sock
                response = connection.getresponse()
                if 300 <= response.status < 400:
                    raise Rejected(502, "upstream_redirect_refused")
                expected_length = response.length
                if expected_length is not None and expected_length > MAX_RESPONSE:
                    raise Rejected(502, "upstream_response_too_large")
                chunks, received = [], 0
                while True:
                    # read1() closes the response/socket after consuming a known
                    # Content-Length on Connection: close. Do not touch that
                    # socket again merely to discover an already-complete EOF.
                    if response.isclosed():
                        break
                    remaining = deadline - time.time()
                    if remaining <= 0:
                        raise Rejected(504, "upstream_deadline")
                    if upstream_socket:
                        upstream_socket.settimeout(remaining)
                    chunk = response.read1(min(65536, MAX_RESPONSE+1-received))
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > MAX_RESPONSE:
                        raise Rejected(502, "upstream_response_too_large")
                    chunks.append(chunk)
                if expected_length is not None and received != expected_length:
                    raise Rejected(502, "upstream_incomplete_response")
                answer = b"".join(chunks)
                status, code = response.status, "upstream_response"
                self._reply(status, answer)
            finally:
                connection.close()
        except GateRefusal as exc:
            status, code = 403, "checkpoint_" + exc.code
            self._reject(status, code)
        except Rejected as exc:
            status, code = exc.status, exc.code
            self._reject(status, code)
        except (OSError, TimeoutError, http.client.HTTPException):
            status, code = 502, "upstream_unavailable"
            self._reject(status, code)
        except (ValueError, TypeError, KeyError, RecursionError):
            status, code = 400, "invalid_request"
            self._reject(status, code)
        finally:
            if acquired:
                self.server.inflight.release()
            print(json.dumps({"mode":cfg["mode"],"status":status,"code":code,
                              "request_number":request_number,"elapsed_ms":round((time.monotonic()-start)*1000)}), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    with Gateway((cfg.get("listen_host", "0.0.0.0"), cfg.get("listen_port", 8080)), cfg) as server:
        server.serve_forever(poll_interval=.25)


if __name__ == "__main__":
    main()
