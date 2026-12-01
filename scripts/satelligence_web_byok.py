"""Opt-in, server-side OpenAI Responses streaming provider.

The provider is disabled unless both its dedicated environment key and an
explicit model ID are configured. It never searches for credentials, follows
redirects, logs provider data, or falls back to another service.
"""
from __future__ import annotations

import http.client
import json
import os
import re
import socket
import threading
import time
from typing import Iterator

PROVIDER = "openai-responses"
API_HOST = "api.openai.com"
API_PATH = "/v1/responses"
KEY_ENV = "SATELLIGENCE_OPENAI_API_KEY"
MODEL_ENV = "SATELLIGENCE_OPENAI_MODEL"
MAX_INPUT_BYTES = 32768
MAX_LINE_BYTES = 65536
MAX_STREAM_BYTES = 2 * 1024 * 1024
MAX_MESSAGES = 64
MIN_OUTPUT_TOKENS = 16  # Responses API minimum.
MAX_OUTPUT_TOKENS = 3072
IDLE_TIMEOUT_SECONDS = 30
TOTAL_TIMEOUT_SECONDS = 180
_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z", re.ASCII)
_ALLOWED_ROLES = frozenset(("system", "developer", "user", "assistant"))
_NON_TERMINAL_EVENTS = frozenset((
    "response.created", "response.queued", "response.in_progress",
    "response.output_item.added", "response.output_item.done",
    "response.content_part.added", "response.content_part.done",
    "response.output_text.done", "response.reasoning_text.delta",
    "response.reasoning_text.done", "response.reasoning_summary_text.delta",
    "response.reasoning_summary_text.done", "response.refusal.delta",
    "response.refusal.done", "response.output_text.annotation.added",
    "response.completed", "response.incomplete", "response.failed",
))


class ProviderError(RuntimeError):
    """Sanitized transport or provider-protocol error."""


def _configuration() -> tuple[str, str] | None:
    key = os.environ.get(KEY_ENV)
    model = os.environ.get(MODEL_ENV)
    if not key or not model:
        return None
    try:
        key.encode("ascii", "strict")
    except UnicodeError:
        return None
    if (len(key) > 4096 or not key.strip() or
            any(ord(char) < 0x20 or ord(char) == 0x7F for char in key)):
        return None
    if not _MODEL_ID.fullmatch(model):
        return None
    return key, model


def status() -> dict:
    """Return configuration readiness without exposing credential material."""
    configured = _configuration()
    return {"available": configured is not None,
            "model": configured[1] if configured is not None else ""}


def _request_body(messages: list[dict], max_tokens: int, model: str) -> bytes:
    if type(max_tokens) is not int or not MIN_OUTPUT_TOKENS <= max_tokens <= MAX_OUTPUT_TOKENS:
        raise ProviderError("invalid output token budget")
    if not isinstance(messages, list) or not 1 <= len(messages) <= MAX_MESSAGES:
        raise ProviderError("invalid conversation size")
    clean: list[dict[str, str]] = []
    input_bytes = 0
    for message in messages:
        if (not isinstance(message, dict) or set(message) != {"role", "content"}
                or not isinstance(message["role"], str)
                or message["role"] not in _ALLOWED_ROLES
                or not isinstance(message["content"], str)):
            raise ProviderError("unsupported conversation message")
        try:
            input_bytes += len(message["content"].encode("utf-8", "strict"))
        except UnicodeError:
            raise ProviderError("invalid conversation encoding") from None
        if input_bytes > MAX_INPUT_BYTES:
            raise ProviderError("conversation exceeds byte budget")
        clean.append({"role": message["role"], "content": message["content"]})
    if clean[-1]["role"] != "user":
        raise ProviderError("conversation must end with user text")
    try:
        body = json.dumps({"model": model, "input": clean,
                           "max_output_tokens": max_tokens,
                           "stream": True, "store": False, "tools": []},
                          ensure_ascii=False, separators=(",", ":"),
                          allow_nan=False).encode("utf-8", "strict")
    except (UnicodeError, ValueError, TypeError):
        raise ProviderError("invalid conversation encoding") from None
    if len(body) > MAX_INPUT_BYTES:
        raise ProviderError("serialized conversation exceeds byte budget")
    return body


def _read_event(response, deadline: float, socket_obj: socket.socket,
                deadline_expired: threading.Event, total_bytes: int,
                event_lines: list[bytes]) -> tuple[dict | None, int]:
    event_name: str | None = None
    while True:
        remaining = deadline - time.monotonic()
        if deadline_expired.is_set() or remaining <= 0:
            raise ProviderError("OpenAI request deadline exceeded")
        socket_obj.settimeout(min(IDLE_TIMEOUT_SECONDS, remaining))
        try:
            line = response.readline(MAX_LINE_BYTES + 1)
        except (OSError, http.client.HTTPException, TimeoutError):
            if deadline_expired.is_set() or time.monotonic() >= deadline:
                raise ProviderError("OpenAI request deadline exceeded") from None
            raise ProviderError("OpenAI stream read failed") from None
        if deadline_expired.is_set() or time.monotonic() >= deadline:
            raise ProviderError("OpenAI request deadline exceeded")
        total_bytes += len(line)
        if len(line) > MAX_LINE_BYTES or total_bytes > MAX_STREAM_BYTES:
            raise ProviderError("OpenAI stream exceeds byte budget")
        if not line:
            if event_lines or event_name is not None:
                raise ProviderError("OpenAI stream ended mid-event")
            return None, total_bytes
        line = line.rstrip(b"\r\n")
        if not line:
            if not event_lines:
                if event_name is not None:
                    raise ProviderError("incomplete OpenAI stream event")
                continue
            raw = b"\n".join(event_lines)
            event_lines.clear()
            try:
                value = json.loads(raw.decode("utf-8", "strict"))
            except (UnicodeError, ValueError, TypeError, RecursionError):
                raise ProviderError("invalid OpenAI stream event") from None
            if not isinstance(value, dict) or not isinstance(value.get("type"), str):
                raise ProviderError("invalid OpenAI stream event")
            if event_name is not None and event_name != value["type"]:
                raise ProviderError("OpenAI event name/type mismatch")
            return value, total_bytes
        if line.startswith(b":"):
            continue
        name, separator, value = line.partition(b":")
        if not separator:
            raise ProviderError("unsupported OpenAI stream framing")
        if value.startswith(b" "):
            value = value[1:]
        if name == b"event":
            if event_name is not None or not value or len(value) > 128:
                raise ProviderError("invalid OpenAI event name")
            try:
                event_name = value.decode("ascii", "strict")
            except UnicodeError:
                raise ProviderError("invalid OpenAI event name") from None
            continue
        if name != b"data":
            raise ProviderError("unsupported OpenAI stream framing")
        if (len(event_lines) >= 4096 or
                sum(map(len, event_lines)) + len(value) > MAX_LINE_BYTES):
            raise ProviderError("OpenAI stream event exceeds byte budget")
        event_lines.append(value)


def stream(messages: list[dict], max_tokens: int) -> Iterator[str]:
    """Yield visible Responses API text deltas as plain strings only."""
    configured = _configuration()
    if configured is None:
        raise ProviderError("OpenAI provider is not configured")
    key, model = configured
    body = _request_body(messages, max_tokens, model)
    started = time.monotonic()
    deadline = started + TOTAL_TIMEOUT_SECONDS
    connection = http.client.HTTPSConnection(API_HOST, timeout=IDLE_TIMEOUT_SECONDS)
    deadline_expired = threading.Event()
    deadline_timer: threading.Timer | None = None
    try:
        connection.connect()
        sock = connection.sock
        if sock is None:
            raise ProviderError("OpenAI connection unavailable")
        # The connection is pinned to the official HTTPS host and uses the
        # platform CA store. A timer closes it if a body read stalls.
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProviderError("OpenAI request deadline exceeded")
        sock.settimeout(min(IDLE_TIMEOUT_SECONDS, remaining))

        def expire() -> None:
            deadline_expired.set()
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        deadline_timer = threading.Timer(remaining, expire)
        deadline_timer.daemon = True
        deadline_timer.start()
        connection.request("POST", API_PATH, body=body, headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
        })
        remaining = deadline - time.monotonic()
        if deadline_expired.is_set() or remaining <= 0:
            raise ProviderError("OpenAI request deadline exceeded")
        sock.settimeout(min(IDLE_TIMEOUT_SECONDS, remaining))
        try:
            response = connection.getresponse()
        except (OSError, http.client.HTTPException, TimeoutError):
            if deadline_expired.is_set() or time.monotonic() >= deadline:
                raise ProviderError("OpenAI request deadline exceeded") from None
            raise ProviderError("OpenAI response unavailable") from None
        if response.status != 200:
            # Intentionally do not read or surface a provider error body.
            raise ProviderError(f"OpenAI returned HTTP {response.status}")
        if response.getheader("Content-Type", "").split(";", 1)[0].strip().lower() != "text/event-stream":
            raise ProviderError("OpenAI did not return an event stream")
        total_bytes = 0
        event_lines: list[bytes] = []
        terminal = False
        while True:
            event, total_bytes = _read_event(response, deadline, sock,
                                              deadline_expired, total_bytes,
                                              event_lines)
            if event is None:
                break
            kind = event["type"]
            if terminal:
                raise ProviderError("OpenAI sent data after completion")
            if kind == "response.output_text.delta":
                delta = event.get("delta")
                if not isinstance(delta, str) or not delta:
                    raise ProviderError("invalid OpenAI text delta")
                try:
                    encoded_len = len(delta.encode("utf-8", "strict"))
                except UnicodeError:
                    raise ProviderError("invalid OpenAI text delta") from None
                if encoded_len > MAX_STREAM_BYTES:
                    raise ProviderError("OpenAI text delta exceeds byte budget")
                yield delta
            elif kind in ("response.failed", "response.incomplete", "error"):
                raise ProviderError("OpenAI response did not complete")
            elif kind == "response.completed":
                terminal = True
            elif kind in _NON_TERMINAL_EVENTS:
                continue
            else:
                raise ProviderError("unsupported OpenAI stream event")
        if not terminal:
            raise ProviderError("OpenAI stream ended without completion")
    except ProviderError:
        raise
    except (OSError, http.client.HTTPException, TimeoutError):
        if deadline_expired.is_set() or time.monotonic() >= deadline:
            raise ProviderError("OpenAI request deadline exceeded") from None
        raise ProviderError("OpenAI transport failed") from None
    finally:
        if deadline_timer is not None:
            deadline_timer.cancel()
        connection.close()
