#!/usr/bin/env python3
"""Bounded, read-only HTTP observations of the local Satelligence services.

Exit 0 means a diagnostic report was produced, including unavailable services.
Exit 2 means invalid options or tracked deployment configuration. No model
inference, browser workflow, sandbox attestation, or autonomy is certified.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import datetime as dt
import errno
import http.client
import io
import json
import math
from pathlib import Path
import re
import socket
import sys
import time


CONFIG_PATH = Path(__file__).resolve().parents[1] / "config" / "deployment.json"
HOST = "127.0.0.1"
MAX_CONFIG_BYTES = 16 * 1024
MAX_WIRE_BYTES = 128 * 1024
MAX_BODY_BYTES = 64 * 1024
DEFAULT_TIMEOUT = 2.0
DEFAULT_TOTAL_TIMEOUT = 10.0
MAX_TIMEOUT = 5.0
MAX_TOTAL_TIMEOUT = 30.0


@dataclass(frozen=True)
class Endpoint:
    name: str
    port: int
    path: str
    kind: str

    @property
    def url(self):
        return f"http://{HOST}:{self.port}{self.path}"


ENDPOINTS = (
    Endpoint("lm_studio", 1234, "/api/v1/models", "models"),
    Endpoint("supervised_canvas", 18330, "/canvas", "html"),
    Endpoint("supervised_ready", 18330, "/ready", "ready"),
    Endpoint("management_health", 18331, "/health", "health"),
    Endpoint("management_ready", 18331, "/ready", "ready"),
)


class InvalidConfiguration(ValueError):
    pass


class ProbeFailure(Exception):
    def __init__(self, outcome):
        self.outcome = outcome
        super().__init__(outcome)


def strict_json(raw):
    def object_pairs(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("Duplicate JSON field")
            value[key] = item
        return value

    def nonfinite(_):
        raise ValueError("Nonfinite JSON number")

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise ValueError("Nonfinite JSON number")
        return number

    return json.loads(raw.decode("utf-8"), object_pairs_hook=object_pairs,
                      parse_constant=nonfinite, parse_float=finite_float)


def positive_integer(value):
    return type(value) is int and value > 0


def load_expected_model():
    """Read only the bounded, tracked configuration; never import a launcher."""
    message = ("Unsupported or unreadable config/deployment.json. Verify the tracked "
               "local-only configuration and expected model fields; no settings were changed.")
    try:
        with CONFIG_PATH.open("rb") as source:
            raw = source.read(MAX_CONFIG_BYTES + 1)
        if len(raw) > MAX_CONFIG_BYTES:
            raise ValueError("Configuration too large")
        config = strict_json(raw.removeprefix(b"\xef\xbb\xbf"))
        if (not isinstance(config, dict) or type(config.get("schema_version")) is not int
                or config["schema_version"] != 1 or config.get("host") != HOST
                or type(config.get("port")) is not int or config["port"] != 1234
                or config.get("cloud_fallback") is not False or config.get("public_access") is not False):
            raise ValueError("Unsupported deployment")
        for field in ("model_key", "identifier"):
            if (not isinstance(config.get(field), str)
                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/@:-]{0,127}", config[field])):
                raise ValueError("Invalid model identity")
        for field in ("context_length", "parallel"):
            if not positive_integer(config.get(field)):
                raise ValueError("Invalid expected model configuration")
        return {"key": config["model_key"], "identifier": config["identifier"],
                "context_length": config["context_length"], "parallel": config["parallel"]}
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        raise InvalidConfiguration(message) from None


def remaining_seconds(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ProbeFailure("timeout")
    return remaining


class DeadlineReader(io.RawIOBase):
    """Bound every underlying read, including HTTP headers and chunk trailers."""
    def __init__(self, connection, deadline):
        super().__init__()
        self.connection = connection
        self.deadline = deadline
        self.received = 0

    def readable(self):
        return True

    def readinto(self, buffer):
        self.connection.settimeout(remaining_seconds(self.deadline))
        allowance = MAX_WIRE_BYTES - self.received
        if allowance < 0:
            raise ProbeFailure("response_too_large")
        # The extra byte detects overflow without collecting an unbounded body.
        count = self.connection.recv_into(memoryview(buffer)[:min(len(buffer), allowance + 1)])
        self.received += count
        if self.received > MAX_WIRE_BYTES:
            raise ProbeFailure("response_too_large")
        return count


class ResponseSocket:
    def __init__(self, connection, deadline):
        self.reader = DeadlineReader(connection, deadline)

    def makefile(self, mode):
        if mode != "rb":
            raise ValueError("Read-only HTTP response required")
        return io.BufferedReader(self.reader, buffer_size=4096)


class StrictHTTPResponse(http.client.HTTPResponse):
    """Keep stdlib HTTP parsing, but require complete plain-chunk boundaries.

    Python's tolerant chunk reader accepts a missing final trailer terminator
    and discards chunk separators without checking CRLF. Neither can establish
    a complete diagnostic response. Unsupported chunk extensions fail closed.
    These narrow hooks are covered on the supported Python 3.12 platforms.
    """
    def _framing_line(self):
        line = self.fp.readline(65537)
        if len(line) > 65536:
            raise ProbeFailure("response_too_large")
        if not line:
            raise ProbeFailure("truncated_response")
        if not line.endswith(b"\r\n"):
            raise ProbeFailure("malformed_response")
        return line

    def _read_next_chunk_size(self):
        line = self._framing_line()
        if not re.fullmatch(rb"[0-9a-fA-F]+\r\n", line):
            raise ProbeFailure("malformed_response")
        size = int(line[:-2], 16)
        if size > MAX_BODY_BYTES:
            raise ProbeFailure("response_too_large")
        return size

    def _read_and_discard_trailer(self):
        while True:
            line = self._framing_line()
            if line == b"\r\n":
                return
            if not re.fullmatch(rb"[!#$%&'*+.^_`|~0-9A-Za-z-]+:[\t\x20-\x7e\x80-\xff]*\r\n", line):
                raise ProbeFailure("malformed_response")
            if line.split(b":", 1)[0].lower() in {
                b"content-length", b"transfer-encoding", b"content-encoding", b"content-type",
            }:
                raise ProbeFailure("malformed_response")

    def _get_chunk_left(self):
        chunk_left = self.chunk_left
        if not chunk_left:
            if chunk_left is not None and self._safe_read(2) != b"\r\n":
                raise ProbeFailure("malformed_response")
            chunk_left = self._read_next_chunk_size()
            if chunk_left == 0:
                self._read_and_discard_trailer()
                self._close_conn()
                chunk_left = None
            self.chunk_left = chunk_left
        return chunk_left


def validate_framing(response):
    """Use a strict bounded subset rather than ambiguous HTTP message framing."""
    headers = response.headers
    lengths = headers.get_all("Content-Length", [])
    transfers = headers.get_all("Transfer-Encoding", [])
    encodings = headers.get_all("Content-Encoding", [])
    if headers.defects or len(lengths) > 1 or len(transfers) > 1 or (lengths and transfers):
        raise ProbeFailure("malformed_response")
    if transfers and (transfers[0].strip().lower() != "chunked" or not response.chunked):
        raise ProbeFailure("malformed_response")
    if len(encodings) > 1 or (encodings and encodings[0].strip().lower() != "identity"):
        raise ProbeFailure("malformed_response")
    length = None
    if lengths:
        text = lengths[0].strip()
        if not re.fullmatch(r"[0-9]+", text):
            raise ProbeFailure("malformed_response")
        if len(text) > 10 or int(text) > MAX_BODY_BYTES:
            raise ProbeFailure("response_too_large")
        length = int(text)
    return length


def unknown_model():
    return {"state": "unknown", "context_length": None, "parallel": None, "configuration": "unknown"}


def model_observation(payload, expected):
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        raise ProbeFailure("malformed_response")
    models = payload["models"]
    aliases = []
    target = []
    for model in models:
        if (not isinstance(model, dict) or not isinstance(model.get("key"), str)
                or not model["key"] or not isinstance(model.get("type"), str)
                or not model["type"] or not isinstance(model.get("loaded_instances"), list)):
            raise ProbeFailure("malformed_response")
        for instance in model["loaded_instances"]:
            if (not isinstance(instance, dict) or not isinstance(instance.get("id"), str)
                    or not instance["id"]):
                raise ProbeFailure("malformed_response")
            config = instance.get("config", {})
            if not isinstance(config, dict):
                raise ProbeFailure("malformed_response")
            for field in ("context_length", "parallel"):
                if field in config and not positive_integer(config[field]):
                    raise ProbeFailure("malformed_response")
            if instance["id"] == expected["identifier"]:
                aliases.append((model, instance))
        if model["key"] == expected["key"]:
            target.append(model)
    result = unknown_model()
    if len(target) > 1 or len(aliases) > 1:
        result["state"] = "ambiguous"
    elif aliases and (aliases[0][0]["key"] != expected["key"] or aliases[0][0]["type"] != "llm"):
        result["state"] = "model_mismatch"
    elif not target:
        result["state"] = "not_listed"
    elif target[0]["type"] != "llm":
        result["state"] = "model_mismatch"
    elif not target[0]["loaded_instances"]:
        result["state"] = "unloaded"
    elif not aliases:
        result["state"] = "alias_mismatch"
    else:
        result["state"] = "loaded"
        config = aliases[0][1].get("config", {})
        for field in ("context_length", "parallel"):
            if field in config:
                result[field] = config[field]
        if any(result[field] is not None and result[field] != expected[field]
               for field in ("context_length", "parallel")):
            result["configuration"] = "differs"
        elif all(result[field] is not None for field in ("context_length", "parallel")):
            result["configuration"] = "matches"
    return result


def assess_body(endpoint, response, body, expected):
    types = response.headers.get_all("Content-Type", [])
    if len(types) != 1:
        raise ProbeFailure("malformed_response")
    media_type = types[0].split(";", 1)[0].strip().lower()
    if endpoint.kind == "html":
        if media_type not in {"text/html", "application/xhtml+xml"} or not body.strip():
            raise ProbeFailure("malformed_response")
        body.decode("utf-8")
        return "route_available", None
    if media_type != "application/json":
        raise ProbeFailure("malformed_response")
    payload = strict_json(body)
    if endpoint.kind == "models":
        model = model_observation(payload, expected)
        return "model_" + model["state"], model
    if not isinstance(payload, dict):
        raise ProbeFailure("malformed_response")
    if endpoint.kind == "health" and response.status == 200 and payload.get("status") == "ok":
        return "api_alive", None
    if endpoint.kind == "ready":
        if response.status == 200 and payload.get("status") == "ready":
            return "server_initialized", None
        if response.status == 503 and payload.get("status") == "initializing":
            return "initializing", None
    raise ProbeFailure("malformed_response")


def next_step(endpoint, result):
    outcome = result["outcome"]
    if outcome == "budget_exhausted":
        return "Rerun with a larger allowed total budget or inspect the preceding slow services."
    if outcome in {"authentication_required", "forbidden"}:
        return "Review this local service's authentication through the existing operator workflow."
    if outcome in {"malformed_response", "truncated_response", "response_too_large", "redirect_refused"}:
        return "Inspect the expected local service and API version; its response did not match this diagnostic contract."
    if outcome != "ok":
        if endpoint.kind == "models":
            return "Check the local LM Studio API; startup or model loading requires a separate authorized action."
        if endpoint.name.startswith("supervised_"):
            return "Inspect the existing supervised Canvas service and its logs before a separate startup action."
        return "Inspect the management ingress and isolated worker; task startup requires its existing approval and isolation gates."
    if endpoint.kind == "models":
        state = result["model"]["state"]
        if state == "loaded":
            if result["model"]["configuration"] == "differs":
                return "Review the reported context and parallel settings before an authorized workload; diagnostics do not change them."
            return "The expected loaded instance is reported; actual inference remains a separate authorized check."
        if state == "unloaded":
            return "Keep the model unloaded unless an inference workload and GPU use are authorized."
        if state in {"alias_mismatch", "model_mismatch", "ambiguous"}:
            return "Confirm the expected model and instance alias in LM Studio before starting a task."
        return "Inspect the managed model inventory before separately authorizing any download or model load."
    if result["signal"] == "initializing":
        return "Allow existing initialization to finish, then rerun diagnostics; inspect logs if it persists."
    if endpoint.kind == "html":
        return "The HTML route answered; verify the browser workflow separately."
    return "The API startup signal answered; task authorization, isolation and inference still need their own checks."


def probe(endpoint, expected, deadline):
    start = time.monotonic()
    result = {"name": endpoint.name, "endpoint": endpoint.url, "outcome": "ok",
              "http_status": None, "signal": "unknown", "elapsed_ms": 0}
    if endpoint.kind == "models":
        result["model"] = unknown_model()
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
            connection.settimeout(remaining_seconds(deadline))
            connection.connect((HOST, endpoint.port))
            connection.settimeout(remaining_seconds(deadline))
            request = (f"GET {endpoint.path} HTTP/1.1\r\nHost: {HOST}:{endpoint.port}\r\n"
                       "Accept: application/json, text/html\r\nAccept-Encoding: identity\r\n"
                       "Connection: close\r\n\r\n")
            connection.sendall(request.encode("ascii"))
            with StrictHTTPResponse(ResponseSocket(connection, deadline)) as response:
                response.begin()
                result["http_status"] = response.status
                if 300 <= response.status < 400:
                    raise ProbeFailure("redirect_refused")
                if response.status == 401:
                    raise ProbeFailure("authentication_required")
                if response.status == 403:
                    raise ProbeFailure("forbidden")
                if response.status != 200 and not (endpoint.kind == "ready" and response.status == 503):
                    raise ProbeFailure("http_error")
                expected_length = validate_framing(response)
                body = response.read(MAX_BODY_BYTES + 1)
                if len(body) > MAX_BODY_BYTES:
                    raise ProbeFailure("response_too_large")
                if expected_length is not None and len(body) != expected_length:
                    raise ProbeFailure("truncated_response")
                signal, model = assess_body(endpoint, response, body, expected)
                result["signal"] = signal
                if model is not None:
                    result["model"] = model
    except ProbeFailure as exc:
        result["outcome"] = exc.outcome
    except (socket.timeout, TimeoutError):
        result["outcome"] = "timeout"
    except ConnectionRefusedError:
        result["outcome"] = "connection_refused"
    except http.client.IncompleteRead:
        result["outcome"] = "truncated_response"
    except http.client.LineTooLong:
        result["outcome"] = "response_too_large"
    except (http.client.HTTPException, ValueError, TypeError, KeyError, RecursionError):
        result["outcome"] = "malformed_response"
    except OSError as exc:
        result["outcome"] = ("connection_refused" if exc.errno in {errno.ECONNREFUSED, 10061}
                             else "unreachable")
    result["elapsed_ms"] = round((time.monotonic() - start) * 1000)
    result["next_step"] = next_step(endpoint, result)
    return result


def collect_report(expected, timeout=DEFAULT_TIMEOUT, total_timeout=DEFAULT_TOTAL_TIMEOUT):
    start = time.monotonic()
    deadline = start + total_timeout
    report = {
        "schema_version": 1,
        "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "collection": "complete", "elapsed_ms": 0,
        "limits": {"per_probe_seconds": timeout, "total_network_seconds": total_timeout,
                   "wire_bytes_per_probe": MAX_WIRE_BYTES, "body_bytes_per_probe": MAX_BODY_BYTES},
        "expected_model": dict(expected), "probes": [],
        "verification": {name: "NOT_TESTED" for name in
                         ("inference", "browser_flow", "sandbox_isolation", "autonomous_coding")},
    }
    for endpoint in ENDPOINTS:
        now = time.monotonic()
        if now >= deadline:
            report["collection"] = "budget_exhausted"
            result = {"name": endpoint.name, "endpoint": endpoint.url, "outcome": "budget_exhausted",
                      "http_status": None, "signal": "unknown", "elapsed_ms": 0}
            if endpoint.kind == "models":
                result["model"] = unknown_model()
            result["next_step"] = next_step(endpoint, result)
        else:
            result = probe(endpoint, expected, min(deadline, now + timeout))
        report["probes"].append(result)
    report["elapsed_ms"] = round((time.monotonic() - start) * 1000)
    return report


def render_text(report):
    lines = ["Satelligence runtime observations", "Observed: " + report["observed_at"],
             "Collection: " + report["collection"] + " (exit 0 means a report was produced)"]
    for item in report["probes"]:
        status = "" if item["http_status"] is None else f"; HTTP {item['http_status']}"
        lines.append(f"{item['name']}: {item['outcome']}; {item['signal']}{status}")
        if "model" in item:
            model = item["model"]
            context = "unknown" if model["context_length"] is None else str(model["context_length"])
            parallel = "unknown" if model["parallel"] is None else str(model["parallel"])
            lines.append(f"  Reported context: {context}; parallel: {parallel}; configuration: {model['configuration']}")
        lines.append("  Next: " + item["next_step"])
    lines.append("Inference, browser workflow, sandbox isolation and autonomous coding: NOT_TESTED")
    lines.append(f"Elapsed: {report['elapsed_ms']} ms; total network budget: {report['limits']['total_network_seconds']:g} s")
    return "\n".join(lines)


def seconds_option(maximum):
    def parse(value):
        message = f"must be finite, greater than 0, and at most {maximum:g} seconds"
        try:
            number = float(value)
        except ValueError:
            raise argparse.ArgumentTypeError(message) from None
        if not math.isfinite(number) or not 0 < number <= maximum:
            raise argparse.ArgumentTypeError(message)
        return number
    return parse


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the versioned JSON observation report")
    parser.add_argument("--timeout", type=seconds_option(MAX_TIMEOUT), default=DEFAULT_TIMEOUT,
                        help="Per-probe network deadline in seconds (default 2, maximum 5)")
    parser.add_argument("--total-timeout", type=seconds_option(MAX_TOTAL_TIMEOUT), default=DEFAULT_TOTAL_TIMEOUT,
                        help="Total network budget in seconds (default 10, maximum 30)")
    args = parser.parse_args(argv)
    try:
        expected = load_expected_model()
    except InvalidConfiguration as exc:
        print(json.dumps({"error": "invalid_configuration", "detail": str(exc)}), file=sys.stderr)
        return 2
    report = collect_report(expected, args.timeout, args.total_timeout)
    print(json.dumps(report, indent=2) if args.json else render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
