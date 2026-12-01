"""Local-only Satelligence text streaming transport for future MTerm clients.

No cloud fallback, proxy, redirect, credential lookup, tool execution, or server
startup. The caller owns the conversation and the managed LM Studio lifecycle.
"""
from __future__ import annotations

import argparse
import http.client
import json
from pathlib import Path
import socket
import sys
import threading
import time
from typing import Iterator

PROVIDER = "lm-studio-local"
MAX_INPUT_BYTES = 32768
MAX_LINE_BYTES = 65536
MAX_STREAM_BYTES = 2 * 1024 * 1024
MAX_TOKENS = 3072
ROOT = Path(__file__).resolve().parents[1]

class LocalChatError(RuntimeError):
    """A sanitized transport or contract failure; never includes raw responses."""

def _request_body(messages: list[dict], model: str, max_tokens: int) -> bytes:
    if type(max_tokens) is not int or not 1 <= max_tokens <= MAX_TOKENS:
        raise LocalChatError("invalid output token budget")
    if not isinstance(model, str) or not model.strip() or len(model) > 256:
        raise LocalChatError("invalid local model identifier")
    if not isinstance(messages, list) or not 1 <= len(messages) <= 64:
        raise LocalChatError("invalid conversation size")
    for message in messages:
        if (not isinstance(message, dict) or set(message) != {"role", "content"}
                or message["role"] not in ("system", "user", "assistant")
                or not isinstance(message["content"], str)):
            raise LocalChatError("unsupported message shape")
    if messages[-1]["role"] != "user":
        raise LocalChatError("conversation must end with a user message")
    try:
        body = json.dumps({"model": model, "messages": messages, "stream": True,
                           "max_tokens": max_tokens}, ensure_ascii=False).encode("utf-8")
    except (UnicodeError, ValueError, TypeError):
        raise LocalChatError("invalid conversation encoding") from None
    if len(body) > MAX_INPUT_BYTES:
        raise LocalChatError("conversation exceeds byte budget")
    return body

def stream_chat(messages: list[dict], *, port: int, model: str,
                max_tokens: int = 512, idle_timeout: float = 60.0,
                total_timeout: float = 180.0) -> Iterator[dict]:
    """Yield text deltas and one terminal result, or raise on incomplete transport.

    This transport only connects to IPv4 loopback. No tool definitions or
    credentials are sent. Closing the iterator closes the connection; server
    cancellation is not independently guaranteed. The total deadline interrupts
    stalled reads, while the idle timeout bounds time between received bytes.
    """
    if type(port) is not int or not 1 <= port <= 65535:
        raise LocalChatError("invalid local port")
    if not (0 < idle_timeout <= 120 and 0 < total_timeout <= 300):
        raise LocalChatError("invalid timeout budget")
    body = _request_body(messages, model, max_tokens)
    start = time.monotonic()
    first_text_ms = None
    finish = None
    total_bytes = 0
    event_lines: list[bytes] = []
    connection = http.client.HTTPConnection("127.0.0.1", port,
        timeout=min(idle_timeout, total_timeout))
    deadline_timer = None
    try:
        connection.connect()
        sock = connection.sock
        if sock is None:
            raise LocalChatError("local inference connection unavailable")
        sock.settimeout(idle_timeout)
        remaining = total_timeout - (time.monotonic() - start)
        if remaining <= 0:
            raise LocalChatError("local inference deadline exceeded")
        deadline_expired = threading.Event()
        def expire_socket() -> None:
            deadline_expired.set()
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        deadline_timer = threading.Timer(remaining, expire_socket)
        deadline_timer.daemon = True
        deadline_timer.start()
        connection.request("POST", "/v1/chat/completions", body=body,
                           headers={"Content-Type": "application/json",
                                    "Accept": "text/event-stream"})
        remaining = total_timeout - (time.monotonic() - start)
        if remaining <= 0:
            raise LocalChatError("local inference deadline exceeded")
        sock.settimeout(min(idle_timeout, remaining))
        with connection.getresponse() as response:
            if deadline_expired.is_set() or time.monotonic() - start >= total_timeout:
                raise LocalChatError("local inference deadline exceeded")
            if response.status != 200:
                raise LocalChatError(f"local inference HTTP status {response.status}")
            if response.getheader("Content-Type", "").split(";")[0].strip().lower() != "text/event-stream":
                raise LocalChatError("expected local event stream")
            while True:
                remaining = total_timeout - (time.monotonic() - start)
                if deadline_expired.is_set() or remaining <= 0:
                    raise LocalChatError("local inference deadline exceeded")
                sock.settimeout(min(idle_timeout, remaining))
                line = response.readline(MAX_LINE_BYTES + 1)
                if deadline_expired.is_set() or time.monotonic() - start >= total_timeout:
                    raise LocalChatError("local inference deadline exceeded")
                total_bytes += len(line)
                if len(line) > MAX_LINE_BYTES or total_bytes > MAX_STREAM_BYTES:
                    raise LocalChatError("local event stream exceeds byte budget")
                if not line:
                    raise LocalChatError("local event stream ended without completion")
                line = line.rstrip(b"\r\n")
                if line.startswith(b"data:"):
                    event_lines.append(line[5:].lstrip(b" "))
                    continue
                if line or not event_lines:
                    continue
                data = b"\n".join(event_lines)
                event_lines.clear()
                if data == b"[DONE]":
                    if finish not in ("stop", "length"):
                        raise LocalChatError("missing supported finish reason")
                    yield {"type": "result", "status": "complete" if finish == "stop" else "incomplete",
                           "finish_reason": finish, "provider": PROVIDER, "model": model,
                           "first_text_ms": first_text_ms,
                           "elapsed_ms": round((time.monotonic() - start) * 1000),
                           "external_api_used": False}
                    return
                chunk = json.loads(data)
                if not isinstance(chunk, dict) or "error" in chunk:
                    raise LocalChatError("local model returned an error")
                choices = chunk.get("choices")
                if not isinstance(choices, list) or len(choices) > 1:
                    raise LocalChatError("invalid local stream choices")
                if not choices:
                    continue  # Optional usage-only frame; do not invent token counts.
                choice = choices[0]
                if not isinstance(choice, dict) or choice.get("index") != 0:
                    raise LocalChatError("invalid local stream choice")
                delta = choice.get("delta")
                if not isinstance(delta, dict):
                    raise LocalChatError("invalid local stream delta")
                if delta.get("tool_calls") or delta.get("function_call"):
                    raise LocalChatError("tool proposals are disabled in local text transport")
                reason = choice.get("finish_reason")
                if finish is not None or reason not in (None, "stop", "length"):
                    raise LocalChatError("unexpected local stream termination")
                if reason is not None:
                    finish = reason
                # Deliberately ignore provider reasoning metadata and other fields.
                text = delta.get("content")
                if text is not None and not isinstance(text, str):
                    raise LocalChatError("invalid local text delta")
                if text:
                    if first_text_ms is None:
                        first_text_ms = round((time.monotonic() - start) * 1000)
                    yield {"type": "delta", "text": text}
    except (OSError, http.client.HTTPException, UnicodeError, ValueError, RecursionError):
        raise LocalChatError("local inference unavailable or malformed stream") from None
    finally:
        if deadline_timer is not None:
            deadline_timer.cancel()
        connection.close()

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-tokens", type=int, default=512)
    args = parser.parse_args()
    try:
        config = json.loads((ROOT / "config" / "deployment.json").read_text(encoding="utf-8-sig"))
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            raise LocalChatError("conversation exceeds byte budget")
        messages = json.loads(raw)
        for item in stream_chat(messages, port=config["port"],
                                model=config["identifier"], max_tokens=args.max_tokens):
            print(json.dumps(item, ensure_ascii=True), flush=True)
        return 0 if item["status"] == "complete" else 2
    except KeyboardInterrupt:
        print(json.dumps({"type": "error", "code": "cancelled"}), flush=True)
        return 130
    except (LocalChatError, OSError, ValueError, KeyError, TypeError, RecursionError):
        print(json.dumps({"type": "error", "code": "local_chat_failed"}), flush=True)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
