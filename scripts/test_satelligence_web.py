"""Offline browser-server contract tests; no model startup or external requests."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import satelligence_web as web

MESSAGE = [{"role": "user", "content": "Synthetic hello"}]


class WebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        (root / "config").mkdir()
        (root / "config/deployment.json").write_text(json.dumps({"identifier": "fixture", "port": 1234}))
        (root / "web/chat").mkdir(parents=True)
        for name in ("index.html", "style.css", "app.js"):
            (root / "web/chat" / name).write_text("synthetic " + name)
        self.app = web.Application(root)
        self.app.local_ready = Mock(return_value=False)
        self.app.byok = Mock(return_value=None)
        self.server = web.Server(0, self.app)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def request(self, path="/api/status", method="GET", body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        default = {}
        if method == "POST":
            default = {"Content-Type": "application/json", "X-Satelligence-Client": "web",
                       "Origin": f"http://127.0.0.1:{self.server.server_port}"}
        default.update(headers or {})
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        connection.request(method, path, body, default)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result

    def chat(self, **changes):
        value = {"provider": "local", "messages": MESSAGE, "max_tokens": 512}
        value.update(changes)
        return self.request("/api/chat", "POST", value)

    def test_status_is_explicit_and_does_not_start_model(self):
        status, headers, body = self.request()
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"local_model": "fixture", "local_ready": False,
                                          "byok_available": False, "byok_model": ""})
        self.assertNotIn("Access-Control-Allow-Origin", headers)
        self.assertEqual(headers["Cache-Control"], "no-store")

    def test_readiness_requires_loaded_configured_instance(self):
        for instances, ready in (([], False), ([{"id": "other"}], False),
                                 ([{"id": "fixture"}], True)):
            response = Mock(status=200)
            response.read.return_value = json.dumps({"models": [
                {"type": "llm", "key": "fixture", "loaded_instances": instances}]}).encode()
            connection = Mock()
            connection.getresponse.return_value = response
            with patch.object(web.http.client, "HTTPConnection", return_value=connection) as factory:
                self.assertEqual(web.Application.local_ready(self.app), ready)
            factory.assert_called_once_with("127.0.0.1", 1234, timeout=2)
            connection.request.assert_called_once_with("GET", "/api/v1/models")
            connection.close.assert_called_once()

    def test_only_allowlisted_assets_and_security_headers(self):
        for path in ("/", "/index.html", "/style.css", "/app.js", "/chat/style.css", "/chat/app.js"):
            status, headers, _ = self.request(path)
            self.assertEqual(status, 200)
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        for path in ("/config/deployment.json", "/scripts/satelligence_web.py", "/missing"):
            self.assertEqual(self.request(path)[0], 404)

    def test_host_origin_and_client_header_contract(self):
        self.assertEqual(self.request(headers={"Host": "unconfigured.example"})[0], 403)
        self.assertEqual(self.request(headers={"Origin": "https://other.example"})[0], 403)
        body = {"provider": "local", "messages": MESSAGE, "max_tokens": 512}
        for headers in ({"Origin": "null"}, {"X-Satelligence-Client": ""},
                        {"Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self.request("/api/chat", "POST", body, headers)[0], 403)

    def test_gateway_headers_cannot_use_localhost_bypass(self):
        for name in ("CF-Connecting-IP", "CF-Access-Jwt-Assertion", "Forwarded",
                     "X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto"):
            self.assertEqual(self.request(headers={name: "synthetic"})[0], 403)

    def test_nonlocal_host_requires_guard_for_all_content(self):
        self.app.access_host = "chat.example"
        self.app.access_guard = Mock()
        self.app.access_guard.authorize.return_value = False
        for path in ("/", "/style.css", "/api/status"):
            self.assertEqual(self.request(path, headers={"Host": "chat.example"})[0], 403)
        self.app.access_guard.authorize.return_value = True
        self.assertEqual(self.request(headers={"Host": "chat.example"})[0], 200)
        self.assertEqual(self.request(headers={"Host": "chat.example", "Origin": "http://chat.example"})[0], 403)
        self.app.access_guard.authorize.side_effect = RuntimeError("private detail")
        self.assertEqual(self.request(headers={"Host": "chat.example"})[0], 403)

    def test_authenticated_landing_navigation_and_refresh_without_origin(self):
        self.app.access_host = "chat.example"
        self.app.access_guard = Mock()
        self.app.access_guard.authorize.return_value = True
        headers = {"Host": "chat.example", "Sec-Fetch-Mode": "navigate",
                   "Sec-Fetch-Dest": "document"}
        for site in ("cross-site", "same-site", "none"):
            for path in ("/", "/index.html"):
                self.assertEqual(self.request(path, headers={**headers, "Sec-Fetch-Site": site})[0], 200)
        self.assertEqual(self.request("/", headers={"Host": "chat.example"})[0], 200)
        self.app.access_guard.authorize.return_value = False
        self.assertEqual(self.request("/", headers={**headers, "Sec-Fetch-Site": "cross-site"})[0], 403)

    def test_navigation_exception_does_not_allow_resources_api_or_post(self):
        headers = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate",
                   "Sec-Fetch-Dest": "document"}
        self.assertEqual(self.request("/", headers=headers)[0], 200)
        for path in ("/style.css", "/app.js", "/api/status"):
            self.assertEqual(self.request(path, headers=headers)[0], 403)
        for changes in ({"Sec-Fetch-Mode": "cors"}, {"Sec-Fetch-Dest": "iframe"},
                        {"Sec-Fetch-Dest": "empty"}, {"Sec-Fetch-Site": "unknown"}):
            self.assertEqual(self.request("/", headers={**headers, **changes})[0], 403)
        body = {"provider": "local", "messages": MESSAGE, "max_tokens": 512}
        self.assertEqual(self.request("/api/chat", "POST", body, headers)[0], 403)

    def test_local_stream_translates_and_closes(self):
        closed = []
        def events(*args, **kwargs):
            try:
                yield {"type": "delta", "text": "caf\u00e9"}
                yield {"type": "result", "status": "complete"}
            finally:
                closed.append(True)
        with patch.object(web, "stream_chat", events):
            status, headers, body = self.chat()
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/x-ndjson; charset=utf-8")
        self.assertEqual([json.loads(line) for line in body.splitlines()],
                         [{"type": "delta", "text": "caf\u00e9"}, {"type": "done"}])
        self.assertEqual(closed, [True])

    def test_sse_content_type_framing_and_terminal_event(self):
        body = {"provider": "local", "messages": MESSAGE, "max_tokens": 512}
        events = [{"type": "delta", "text": "caf\u00e9\nnext"}, {"type": "result", "status": "complete"}]
        with patch.object(web, "stream_chat", return_value=iter(events)):
            status, headers, raw = self.request("/api/chat", "POST", body, {"Accept": "text/event-stream"})
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "text/event-stream")
        self.assertTrue(raw.startswith(b": connected\n\n"))
        frames = raw.decode("utf-8").split("\n\n")
        self.assertEqual([json.loads(frame[6:]) for frame in frames if frame.startswith("data: ")],
                         [{"type": "delta", "text": "caf\u00e9\nnext"}, {"type": "done"}])
        with patch.object(web, "stream_chat", side_effect=RuntimeError("private provider detail")):
            _, _, raw = self.request("/api/chat", "POST", body, {"Accept": "text/event-stream"})
        errors = [json.loads(frame[6:]) for frame in raw.decode().split("\n\n") if frame.startswith("data: ")]
        self.assertEqual([event["type"] for event in errors], ["error"])
        self.assertNotIn(b"private provider detail", raw)

    def test_stream_flushes_before_generation_finishes_in_both_formats(self):
        for sse in (False, True):
            with self.subTest(sse=sse):
                first_token = threading.Event()
                completion = threading.Event()
                def events(*args, **kwargs):
                    first_token.wait(3)
                    yield {"type": "delta", "text": "first"}
                    completion.wait(3)
                    yield {"type": "result", "status": "complete"}
                connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
                headers = {"Content-Type": "application/json", "X-Satelligence-Client": "web",
                           "Origin": f"http://127.0.0.1:{self.server.server_port}"}
                if sse:
                    headers["Accept"] = "text/event-stream"
                body = json.dumps({"provider": "local", "messages": MESSAGE, "max_tokens": 512})
                try:
                    with patch.object(web, "stream_chat", events):
                        connection.request("POST", "/api/chat", body, headers)
                        response = connection.getresponse()
                        self.assertEqual(response.status, 200)
                        if sse:
                            # This arrives while the provider is still waiting
                            # for permission to generate even its first token.
                            self.assertEqual(response.readline(), b": connected\n")
                            self.assertEqual(response.readline(), b"\n")
                        first_token.set()
                        line = response.readline()
                        self.assertEqual(json.loads(line[6:] if sse else line),
                                         {"type": "delta", "text": "first"})
                        self.assertFalse(completion.is_set())
                        if sse:
                            self.assertEqual(response.readline(), b"\n")
                        completion.set()
                        terminal = response.readline()
                        self.assertEqual(json.loads(terminal[6:] if sse else terminal), {"type": "done"})
                        response.read()
                finally:
                    first_token.set()
                    completion.set()
                    connection.close()

    def test_incomplete_stream_errors_without_done_or_raw_detail(self):
        with patch.object(web, "stream_chat", return_value=iter([
                {"type": "delta", "text": "partial"}, {"type": "result", "status": "incomplete"}])):
            _, _, body = self.chat()
        events = [json.loads(line) for line in body.splitlines()]
        self.assertEqual([item["type"] for item in events], ["delta", "error"])
        with patch.object(web, "stream_chat", side_effect=RuntimeError("PRIVATE KEY AND PROMPT")):
            _, _, body = self.chat()
        self.assertNotIn(b"PRIVATE", body)
        self.assertEqual(json.loads(body)["type"], "error")

    def test_explicit_byok_only_and_no_fallback(self):
        backend = Mock()
        backend.status.return_value = {"available": True, "model": "configured"}
        backend.stream.return_value = iter(["external fixture"])
        self.app.byok.return_value = backend
        with patch.object(web, "stream_chat", side_effect=RuntimeError("offline")):
            self.chat()
        backend.stream.assert_not_called()
        _, _, body = self.chat(provider="openai", model="configured")
        self.assertEqual(json.loads(body.splitlines()[-1]), {"type": "done"})
        backend.stream.assert_called_once_with(MESSAGE, 512)

    def test_invalid_inputs_do_not_dispatch(self):
        with patch.object(web, "stream_chat") as transport:
            for changes in ({"provider": "other"}, {"max_tokens": True}, {"max_tokens": 0},
                            {"messages": []}, {"messages": [{"role": "system", "content": "x"}]},
                            {"messages": MESSAGE + MESSAGE}, {"extra": "unsupported"}):
                self.assertEqual(self.chat(**changes)[0], 400)
            transport.assert_not_called()
        self.assertEqual(self.request("/api/chat", "POST", b"x" * (web.MAX_BODY + 1))[0], 413)

    def test_busy_is_bounded(self):
        self.app.chat_slot.acquire()
        try:
            self.assertEqual(self.chat()[0], 409)
        finally:
            self.app.chat_slot.release()

    def test_iterator_close_releases_upstream_and_transcript_unchanged(self):
        closed = []
        history = MESSAGE + [{"role": "assistant", "content": "prior"},
                             {"role": "user", "content": "next"}]
        def events(*args, **kwargs):
            try:
                yield {"type": "delta", "text": "partial"}
                yield {"type": "result", "status": "complete"}
            finally:
                closed.append(True)
        value = {"provider": "local", "messages": history, "max_tokens": 512}
        original = json.dumps(value)
        with patch.object(web, "stream_chat", events):
            iterator = self.app.stream(value)
            next(iterator)
            iterator.close()
        self.assertEqual(closed, [True])
        self.assertEqual(json.dumps(value), original)
        web.validate_request(value)


if __name__ == "__main__":
    unittest.main()
