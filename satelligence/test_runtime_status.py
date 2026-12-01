"""Deterministic socket fixtures for read-only runtime observations."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

import runtime_status as rs


PRIVATE = "private-response-secret-do-not-print"
EXPECTED = {"key": "qwen3.8-27b", "identifier": "mtech-local", "context_length": 24576, "parallel": 1}
CONFIG = {"schema_version": 1, "model_key": EXPECTED["key"], "identifier": EXPECTED["identifier"],
          "host": "127.0.0.1", "port": 1234, "context_length": 24576, "parallel": 1,
          "cloud_fallback": False, "public_access": False}


def inventory():
    return {"models": [{"key": EXPECTED["key"], "type": "llm", "display_name": PRIVATE,
                        "max_context_length": 999999,
                        "loaded_instances": [{"id": EXPECTED["identifier"],
                                              "config": {"context_length": 24576, "parallel": 1}}]}]}


def response(body=b"", *, status=200, content_type="application/json", headers=()):
    if not isinstance(body, bytes):
        body = json.dumps(body).encode("utf-8")
    lines = [f"HTTP/1.1 {status} Test"]
    if content_type is not None:
        lines.append("Content-Type: " + content_type)
    lines.extend(headers)
    if not any(line.lower().startswith(("content-length:", "transfer-encoding:")) for line in headers):
        lines.append("Content-Length: " + str(len(body)))
    return ("\r\n".join(lines) + "\r\n\r\n").encode("ascii") + body


class LocalServer:
    """Owned loopback fixture; every thread/socket is closed and joined."""
    def __init__(self, handler):
        self.handler = handler
        self.stop = threading.Event()
        self.requests = []
        self.connection = None
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.port = self.listener.getsockname()[1]
        self.listener.listen(8)
        self.listener.settimeout(0.05)
        self.thread = threading.Thread(target=self.serve, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def serve(self):
        while not self.stop.is_set():
            try:
                connection, _ = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            self.connection = connection
            try:
                with connection:
                    connection.settimeout(0.5)
                    request = b""
                    while b"\r\n\r\n" not in request and len(request) < 8192:
                        part = connection.recv(1024)
                        if not part:
                            break
                        request += part
                    self.requests.append(request)
                    self.handler(connection, request, self.stop)
            except OSError:
                pass  # A client deadline or rejection can close its socket.
            finally:
                self.connection = None

    def __exit__(self, *_):
        self.stop.set()
        self.listener.close()
        connection = self.connection
        if connection is not None:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()
        self.thread.join(timeout=2)
        if self.thread.is_alive():
            raise AssertionError("Socket fixture thread did not stop")


def send_bytes(raw):
    return lambda connection, _request, _stop: connection.sendall(raw)


def fixture_endpoint(port, kind="models"):
    original = next(item for item in rs.ENDPOINTS if item.kind == kind)
    return rs.Endpoint(original.name, port, original.path, kind)


class RuntimeStatusTests(unittest.TestCase):
    def observe(self, raw, *, kind="models", timeout=0.5):
        with LocalServer(send_bytes(raw)) as server:
            result = rs.probe(fixture_endpoint(server.port, kind), EXPECTED, time.monotonic() + timeout)
        self.assertNotIn(PRIVATE, json.dumps(result))
        return result

    def test_native_inventory_proves_exact_loaded_pair_only(self):
        result = self.observe(response(inventory()))
        self.assertEqual(result["outcome"], "ok")
        self.assertEqual(result["signal"], "model_loaded")
        self.assertEqual(result["model"], {"state": "loaded", "context_length": 24576,
                                           "parallel": 1, "configuration": "matches"})

    def test_model_identity_and_loaded_state_classifications(self):
        cases = []
        unloaded = inventory()
        unloaded["models"][0]["loaded_instances"] = []
        cases.append((unloaded, "unloaded"))
        cases.append(({"models": []}, "not_listed"))
        alias = inventory()
        alias["models"][0]["loaded_instances"][0]["id"] = "different-alias"
        cases.append((alias, "alias_mismatch"))
        different = inventory()
        different["models"][0]["key"] = "different-model"
        cases.append((different, "model_mismatch"))
        wrong_type = inventory()
        wrong_type["models"][0]["type"] = "embedding"
        cases.append((wrong_type, "model_mismatch"))
        collision = copy.deepcopy(unloaded)
        collision["models"].append(different["models"][0])
        cases.append((collision, "model_mismatch"))
        duplicate = inventory()
        duplicate["models"].append(copy.deepcopy(duplicate["models"][0]))
        cases.append((duplicate, "ambiguous"))
        duplicate_alias = inventory()
        duplicate_alias["models"][0]["loaded_instances"] *= 2
        cases.append((duplicate_alias, "ambiguous"))
        for payload, state in cases:
            with self.subTest(state=state):
                result = self.observe(response(payload))
                self.assertEqual(result["outcome"], "ok")
                self.assertEqual(result["model"]["state"], state)
                self.assertIsNone(result["model"]["context_length"])
                self.assertIsNone(result["model"]["parallel"])

    def test_missing_optional_instance_config_is_unknown_not_model_capability(self):
        payload = inventory()
        del payload["models"][0]["loaded_instances"][0]["config"]
        result = self.observe(response(payload))
        self.assertEqual(result["model"], {"state": "loaded", "context_length": None,
                                           "parallel": None, "configuration": "unknown"})
        payload["models"][0]["loaded_instances"][0]["config"] = {"parallel": 1}
        result = self.observe(response(payload))
        self.assertIsNone(result["model"]["context_length"])
        self.assertEqual(result["model"]["configuration"], "unknown")
        payload["models"][0]["loaded_instances"][0]["config"] = {"context_length": 4096, "parallel": 2}
        result = self.observe(response(payload))
        self.assertEqual(result["model"]["configuration"], "differs")
        self.assertEqual(result["model"]["context_length"], 4096)

    def test_catalog_only_and_malformed_inventory_leave_model_unknown(self):
        cases = [{"data": [{"id": "mtech-local"}]}, {}, [], {"models": None}, {"models": [None]}]
        for key, value in (("loaded_instances", None), ("loaded_instances", "loaded"), ("type", None)):
            payload = inventory()
            payload["models"][0][key] = value
            cases.append(payload)
        for key, value in (("id", None), ("id", ""), ("config", None), ("config", {"context_length": True})):
            payload = inventory()
            payload["models"][0]["loaded_instances"][0][key] = value
            cases.append(payload)
        for payload in cases:
            with self.subTest(payload_type=type(payload).__name__):
                result = self.observe(response(payload))
                self.assertEqual(result["outcome"], "malformed_response")
                self.assertEqual(result["model"]["state"], "unknown")

    def test_health_ready_and_initializing_have_distinct_meanings(self):
        for kind, status, payload, signal in (
            ("health", 200, {"status": "ok"}, "api_alive"),
            ("ready", 200, {"status": "ready"}, "server_initialized"),
            ("ready", 503, {"status": "initializing", "message": PRIVATE}, "initializing"),
        ):
            with self.subTest(kind=kind, status=status):
                result = self.observe(response(payload, status=status), kind=kind)
                self.assertEqual(result["outcome"], "ok")
                self.assertEqual(result["signal"], signal)
                self.assertEqual(result["http_status"], status)
        for kind, status, payload in (("health", 200, {"status": "ready"}),
                                      ("ready", 200, {"status": "initializing"}),
                                      ("ready", 503, {"status": "ready"})):
            result = self.observe(response(payload, status=status), kind=kind)
            self.assertEqual(result["outcome"], "malformed_response")
            self.assertEqual(result["signal"], "unknown")

    def test_canvas_is_only_an_html_route_observation(self):
        result = self.observe(response(("<html>" + PRIVATE + "</html>").encode(), content_type="text/html"), kind="html")
        self.assertEqual(result["signal"], "route_available")
        self.assertEqual(result["outcome"], "ok")
        for raw in (response(b"", content_type="text/html"), response({"status": "ok"}),
                    response(b"\xff", content_type="text/html")):
            self.assertEqual(self.observe(raw, kind="html")["outcome"], "malformed_response")

    def test_real_connection_refusal_is_not_reported_as_stopped(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as unused:
            unused.bind(("127.0.0.1", 0))
            port = unused.getsockname()[1]
        result = rs.probe(fixture_endpoint(port), EXPECTED, time.monotonic() + 5)
        self.assertEqual(result["outcome"], "connection_refused")
        self.assertEqual(result["model"]["state"], "unknown")
        self.assertNotIn("stopped", json.dumps(result).lower())

    def test_silent_stall_has_absolute_deadline_and_closes_connection(self):
        closed = threading.Event()
        def handler(connection, _request, _stop):
            if connection.recv(1) == b"":
                closed.set()
        with LocalServer(handler) as server:
            start = time.monotonic()
            result = rs.probe(fixture_endpoint(server.port), EXPECTED, start + 0.12)
            self.assertEqual(result["outcome"], "timeout")
            self.assertLess(time.monotonic() - start, 0.8)
            self.assertTrue(closed.wait(0.5), "Deadline left its client connection open")

    def test_trickling_status_and_headers_cannot_extend_deadline(self):
        for prefix, trickle in ((b"", b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"),
                                (b"HTTP/1.1 200 OK\r\n", b"X-Fill: " + b"x" * 80)):
            def handler(connection, _request, stop):
                connection.sendall(prefix)
                for byte in trickle:
                    if stop.wait(0.02):
                        break
                    connection.sendall(bytes([byte]))
            with self.subTest(prefix=prefix), LocalServer(handler) as server:
                start = time.monotonic()
                result = rs.probe(fixture_endpoint(server.port), EXPECTED, start + 0.12)
                self.assertEqual(result["outcome"], "timeout")
                self.assertLess(time.monotonic() - start, 0.8)

    def test_trickling_body_cannot_extend_deadline(self):
        body = json.dumps(inventory()).encode()
        header = response(body)[:-len(body)]
        def handler(connection, _request, stop):
            connection.sendall(header)
            for byte in body:
                if stop.wait(0.02):
                    break
                connection.sendall(bytes([byte]))
        with LocalServer(handler) as server:
            start = time.monotonic()
            result = rs.probe(fixture_endpoint(server.port), EXPECTED, start + 0.12)
            self.assertEqual(result["outcome"], "timeout")
            self.assertLess(time.monotonic() - start, 0.8)

    def test_wire_and_body_limits_cover_headers_interim_responses_and_trailers(self):
        body = json.dumps(inventory()).encode()
        oversized_headers = b"HTTP/1.1 200 OK\r\n" + (b"X-Pad: " + b"x" * 4000 + b"\r\n") * 40 + b"\r\n"
        interim = (b"HTTP/1.1 100 Continue\r\n" + (b"X-Pad: " + b"x" * 30000 + b"\r\n") * 2 + b"\r\n") * 3 + response(body)
        trailers = (f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n"
                    + (b"X-Pad: " + b"x" * 4000 + b"\r\n") * 40 + b"\r\n")
        cases = [oversized_headers, interim,
                 response(trailers, headers=("Transfer-Encoding: chunked",)),
                 response(b"", headers=(f"Content-Length: {rs.MAX_BODY_BYTES + 1}",)),
                 response(b"x" * (rs.MAX_BODY_BYTES + 1), headers=("Transfer-Encoding: chunked",))]
        # A valid chunk larger than the decoded cap must also be refused.
        large = b"x" * (rs.MAX_BODY_BYTES + 1)
        cases[-1] = response(f"{len(large):x}\r\n".encode() + large + b"\r\n0\r\n\r\n",
                             headers=("Transfer-Encoding: chunked",))
        for raw in cases:
            with self.subTest(size=len(raw)):
                self.assertEqual(self.observe(raw)["outcome"], "response_too_large")

    def test_valid_chunked_response_and_trailer_are_supported(self):
        body = json.dumps(inventory()).encode()
        wire_body = f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\nX-End: " + PRIVATE.encode() + b"\r\n\r\n"
        result = self.observe(response(wire_body, headers=("Transfer-Encoding: chunked",)))
        self.assertEqual(result["outcome"], "ok")
        self.assertEqual(result["model"]["state"], "loaded")

    def test_ambiguous_or_unsupported_http_framing_is_rejected(self):
        for headers in (("Content-Length: 2", "Content-Length: 2"),
                        ("Content-Length: -2",), ("Content-Length: 2, 2",),
                        ("Content-Length: abc",), ("Content-Length: 2", "Transfer-Encoding: chunked"),
                        ("Transfer-Encoding: gzip",), ("Transfer-Encoding: chunked", "Transfer-Encoding: chunked"),
                        ("Content-Encoding: gzip",)):
            with self.subTest(headers=headers):
                self.assertEqual(self.observe(response(b"{}", headers=headers))["outcome"], "malformed_response")

    def test_truncated_known_length_and_chunked_bodies_are_explicit(self):
        for raw in (response(b"{}", headers=("Content-Length: 15",)),
                    response(b"f\r\n{}", headers=("Transfer-Encoding: chunked",))):
            self.assertEqual(self.observe(raw)["outcome"], "truncated_response")

    def test_chunk_encoding_must_agree_with_standard_library_parser(self):
        raw = response(inventory(), headers=("Transfer-Encoding: chunked ",))
        result = self.observe(raw)
        self.assertEqual(result["outcome"], "malformed_response")
        self.assertEqual(result["model"]["state"], "unknown")

    def test_chunk_boundaries_and_terminal_trailer_are_complete(self):
        body = json.dumps(inventory()).encode()
        chunk = f"{len(body):x}\r\n".encode() + body
        for wire_body, outcome in (
            (chunk + b"\r\n0\r\n", "truncated_response"),
            (chunk + b"XX0\r\n\r\n", "malformed_response"),
            (chunk + b"\r\n0\r\nInvalid trailer\r\n\r\n", "malformed_response"),
            (chunk + b"\r\n0\r\nContent-Length: 2\r\n\r\n", "malformed_response"),
            (b"+" + chunk + b"\r\n0\r\n\r\n", "malformed_response"),
            (f"{len(body):x};unsupported=yes\r\n".encode() + body + b"\r\n0\r\n\r\n", "malformed_response"),
        ):
            with self.subTest(expected=outcome):
                result = self.observe(response(wire_body, headers=("Transfer-Encoding: chunked",)))
                self.assertEqual(result["outcome"], outcome)
                self.assertEqual(result["model"]["state"], "unknown")

    def test_overflowing_json_number_is_rejected_in_body_and_config(self):
        body = json.dumps(inventory()).encode()[:-1] + b', "private_numeric_field":1e999}'
        result = self.observe(response(body))
        self.assertEqual(result["outcome"], "malformed_response")
        self.assertEqual(result["model"]["state"], "unknown")
        raw = json.dumps(CONFIG).encode()[:-1] + b', "private_numeric_field":1e999}'
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "deployment.json"
            config.write_bytes(raw)
            with mock.patch.object(rs, "CONFIG_PATH", config), self.assertRaises(rs.InvalidConfiguration):
                rs.load_expected_model()

    def test_malformed_status_headers_json_and_private_payloads_are_not_echoed(self):
        cases = [b"NOT HTTP " + PRIVATE.encode() + b"\r\n\r\n",
                 response(PRIVATE.encode()), response(b"\xff"),
                 response(b'{"models":[],"models":[]}'), response(b'{"models":NaN}'),
                 response(b"[" * 1500 + b"0" + b"]" * 1500),
                 response({"models": []}, content_type="text/plain"),
                 response({"models": []}, content_type=None)]
        for raw in cases:
            with self.subTest(size=len(raw)):
                result = self.observe(raw)
                self.assertEqual(result["outcome"], "malformed_response")
                self.assertEqual(result["model"]["state"], "unknown")

    def test_redirect_is_never_followed_or_disclosed(self):
        with LocalServer(send_bytes(response(inventory()))) as trap:
            result = self.observe(response(b"", status=302,
                                           headers=(f"Location: http://127.0.0.1:{trap.port}/{PRIVATE}",)))
            self.assertEqual(result["outcome"], "redirect_refused")
            self.assertEqual(trap.requests, [])
            self.assertNotIn(str(trap.port), json.dumps(result))

    def test_proxy_environment_is_ignored_and_only_get_is_sent(self):
        with LocalServer(send_bytes(response(inventory()))) as trap, \
                LocalServer(send_bytes(response(inventory()))) as server:
            proxy = f"http://127.0.0.1:{trap.port}"
            env = {key: proxy for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")}
            env.update(NO_PROXY="", no_proxy="")
            with mock.patch.dict(os.environ, env):
                result = rs.probe(fixture_endpoint(server.port), EXPECTED, time.monotonic() + 0.5)
            self.assertEqual(result["outcome"], "ok")
            self.assertEqual(trap.requests, [])
            self.assertEqual(len(server.requests), 1)
            self.assertTrue(server.requests[0].startswith(b"GET /api/v1/models HTTP/1.1\r\n"))
            self.assertNotIn(b"Authorization", server.requests[0])
            self.assertIn(b"Accept-Encoding: identity", server.requests[0])

    def test_http_errors_are_separate_from_payload_or_inference(self):
        for status, outcome in ((401, "authentication_required"), (403, "forbidden"),
                                (404, "http_error"), (500, "http_error"), (502, "http_error")):
            result = self.observe(response(PRIVATE.encode(), status=status, content_type="text/html"))
            self.assertEqual(result["outcome"], outcome)
            self.assertEqual(result["http_status"], status)
            self.assertEqual(result["model"]["state"], "unknown")

    def test_total_network_budget_skips_probes_after_clock_reaches_deadline(self):
        clock = [50.0]
        attempted = []

        def consume_budget(endpoint, _expected, deadline):
            attempted.append(endpoint.name)
            clock[0] = deadline
            return {"name": endpoint.name, "endpoint": endpoint.url, "outcome": "timeout",
                    "http_status": None, "signal": "unknown", "elapsed_ms": 120}

        with mock.patch.object(rs, "time", SimpleNamespace(monotonic=lambda: clock[0])), \
                mock.patch.object(rs, "probe", side_effect=consume_budget):
            report = rs.collect_report(EXPECTED, timeout=1, total_timeout=0.12)

        self.assertEqual(attempted, [rs.ENDPOINTS[0].name])
        self.assertEqual(len(report["probes"]), len(rs.ENDPOINTS))
        self.assertEqual(report["collection"], "budget_exhausted")
        self.assertEqual(report["probes"][0]["outcome"], "timeout")
        self.assertTrue(all(item["outcome"] == "budget_exhausted" for item in report["probes"][1:]))

    def test_stalled_probe_respects_wall_clock_budget(self):
        with LocalServer(lambda _connection, _request, stop: stop.wait(1)) as server:
            endpoints = (rs.Endpoint(rs.ENDPOINTS[0].name, server.port,
                                     rs.ENDPOINTS[0].path, rs.ENDPOINTS[0].kind),)
            with mock.patch.object(rs, "ENDPOINTS", endpoints):
                start = time.monotonic()
                report = rs.collect_report(EXPECTED, timeout=1, total_timeout=0.12)
                elapsed = time.monotonic() - start
            self.assertEqual(len(server.requests), 1)
        self.assertLess(elapsed, 0.8)
        self.assertEqual(len(report["probes"]), 1)
        self.assertEqual(report["collection"], "complete")
        self.assertEqual(report["probes"][0]["outcome"], "timeout")

    def test_failed_component_does_not_skip_other_independent_probes(self):
        def handler(connection, request, _stop):
            path = request.split(b" ")[1]
            if path == b"/api/v1/models":
                raw = response(PRIVATE.encode(), status=500)
            elif path == b"/canvas":
                raw = response(b"<html></html>", content_type="text/html")
            else:
                raw = response({"status": "ok" if path == b"/health" else "ready"})
            connection.sendall(raw)
        with LocalServer(handler) as server:
            endpoints = tuple(rs.Endpoint(item.name, server.port, item.path, item.kind) for item in rs.ENDPOINTS)
            with mock.patch.object(rs, "ENDPOINTS", endpoints):
                report = rs.collect_report(EXPECTED)
            self.assertEqual(len(server.requests), 5)
        self.assertEqual(report["collection"], "complete")
        self.assertEqual(report["probes"][0]["outcome"], "http_error")
        self.assertTrue(all(item["outcome"] == "ok" for item in report["probes"][1:]))
        self.assertEqual(set(report["verification"].values()), {"NOT_TESTED"})
        self.assertNotIn(PRIVATE, json.dumps(report))

    def test_cli_options_reject_nonfinite_nonpositive_and_excessive_values(self):
        for flag, values in (("--timeout", ["nan", "inf", "-inf", "0", "-1", "5.01", PRIVATE]),
                             ("--total-timeout", ["NaN", "Infinity", "0", "-1", "30.01"])):
            for value in values:
                with self.subTest(flag=flag, value=value), contextlib.redirect_stderr(io.StringIO()) as error, \
                        mock.patch.object(rs, "load_expected_model", side_effect=AssertionError("Invalid options reached configuration")):
                    with self.assertRaises(SystemExit) as raised:
                        rs.main([f"{flag}={value}"])
                    self.assertEqual(raised.exception.code, 2)
                    self.assertNotIn(PRIVATE, error.getvalue())

    def test_fixed_endpoint_registry_has_no_cli_override(self):
        self.assertEqual([(item.port, item.path) for item in rs.ENDPOINTS],
                         [(1234, "/api/v1/models"), (18330, "/canvas"), (18330, "/ready"),
                          (18331, "/health"), (18331, "/ready")])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            rs.main(["--url", "https://example.invalid/"])
        self.assertEqual(raised.exception.code, 2)

    def test_config_is_bounded_local_only_and_errors_do_not_echo_contents(self):
        invalid = [PRIVATE.encode(), b"\xff", b"x" * (rs.MAX_CONFIG_BYTES + 1),
                   b'{"schema_version":1,"schema_version":1}', b'{"port":NaN}']
        for field, value in (("host", "example.invalid"), ("port", 1235), ("port", True),
                             ("cloud_fallback", True), ("public_access", True),
                             ("model_key", ""), ("identifier", "\n" + PRIVATE),
                             ("identifier", "x" * 129), ("context_length", True), ("parallel", 0)):
            config = {**CONFIG, field: value, "private_field": PRIVATE}
            invalid.append(json.dumps(config).encode())
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "deployment.json"
            for raw in invalid:
                config_path.write_bytes(raw)
                with self.subTest(size=len(raw)), mock.patch.object(rs, "CONFIG_PATH", config_path), \
                        mock.patch.object(rs, "collect_report", side_effect=AssertionError("Invalid configuration was probed")), \
                        contextlib.redirect_stderr(io.StringIO()) as error, contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(rs.main(["--json"]), 2)
                    self.assertEqual(output.getvalue(), "")
                    self.assertNotIn(PRIVATE, error.getvalue())
                    self.assertLess(len(error.getvalue()), 400)
                    self.assertEqual(json.loads(error.getvalue())["error"], "invalid_configuration")

    def test_missing_configuration_does_not_create_files(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing" / "deployment.json"
            with mock.patch.object(rs, "CONFIG_PATH", missing), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(rs.main(["--json"]), 2)
            self.assertFalse(missing.parent.exists())

    def test_read_only_cli_reports_unavailability_with_exit_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "deployment.json"
            config_path.write_text(json.dumps(CONFIG), encoding="utf-8")
            (root / "private-controller-evidence").write_text(PRIVATE, encoding="utf-8")
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
            opened = []
            original_open = Path.open
            def config_read_only(path, mode="r", *args, **kwargs):
                self.assertEqual(path, config_path, "Diagnostics tried to read private state")
                self.assertEqual(mode, "rb", "Diagnostics tried to write a file")
                opened.append(path)
                return original_open(path, mode, *args, **kwargs)
            with LocalServer(send_bytes(response(PRIVATE.encode(), status=500))) as server:
                endpoints = tuple(rs.Endpoint(item.name, server.port, item.path, item.kind) for item in rs.ENDPOINTS)
                with mock.patch.object(rs, "ENDPOINTS", endpoints), mock.patch.object(rs, "CONFIG_PATH", config_path), \
                        mock.patch.object(Path, "open", config_read_only), \
                        mock.patch("subprocess.Popen", side_effect=AssertionError("Diagnostics started a process")), \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(rs.main(["--json"]), 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["schema_version"], 1)
            self.assertEqual(report["expected_model"], EXPECTED)
            self.assertEqual(report["collection"], "complete")
            self.assertEqual(len(report["probes"]), 5)
            self.assertEqual({item["outcome"] for item in report["probes"]}, {"http_error"})
            self.assertEqual(set(report["verification"].values()), {"NOT_TESTED"})
            self.assertNotIn(PRIVATE, output.getvalue())
            self.assertEqual(opened, [config_path])
            self.assertEqual({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}, before)
            text = rs.render_text(report)
            self.assertIn("exit 0 means a report was produced", text)
            self.assertIn("NOT_TESTED", text)
            self.assertNotIn(PRIVATE, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
