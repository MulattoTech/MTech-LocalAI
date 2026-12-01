"""Offline tests for the opt-in OpenAI web provider; never make API calls."""
import json
import os
import unittest
from unittest.mock import patch

import satelligence_web_byok as byok


KEY = "sk-test-never-a-real-key"
MODEL = "gpt-6.2-sol"
MESSAGES = [{"role": "user", "content": "hello"}]


def frame(value, *, typed=False):
    prefix = (b"event: " + value["type"].encode() + b"\n") if typed else b""
    return prefix + b"data: " + json.dumps(value, separators=(",", ":")).encode() + b"\n\n"


class FakeSocket:
    def __init__(self):
        self.timeouts = []
        self.closed = False
    def settimeout(self, value):
        self.timeouts.append(value)
    def shutdown(self, *_args):
        self.closed = True


class FakeResponse:
    def __init__(self, body, status=200, content_type="text/event-stream"):
        self.status = status
        self.headers = {"Content-Type": content_type}
        self.lines = iter(body.splitlines(keepends=True))
    def getheader(self, name, default=""):
        return self.headers.get(name, default)
    def readline(self, _limit):
        return next(self.lines, b"")


class FakeConnection:
    instances = []
    def __init__(self, host, timeout):
        self.host, self.timeout = host, timeout
        self.sock = FakeSocket()
        self.response = FakeResponse(b"")
        self.request_args = None
        self.closed = False
        type(self).instances.append(self)
    def connect(self):
        pass
    def request(self, method, path, *, body, headers):
        self.request_args = (method, path, body, headers)
    def getresponse(self):
        return self.response
    def close(self):
        self.closed = True


class OpenAIWebProviderTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.connections = patch.object(byok.http.client, "HTTPSConnection", FakeConnection)
        self.connections.start()
        FakeConnection.instances.clear()
    def tearDown(self):
        self.connections.stop()
        self.env.stop()

    def configure(self):
        os.environ[byok.KEY_ENV] = KEY
        os.environ[byok.MODEL_ENV] = MODEL

    def run_with_events(self, events, *, status=200, content_type="text/event-stream"):
        connection = None
        original = FakeConnection.__init__
        def initialize(instance, host, timeout):
            original(instance, host, timeout)
            instance.response = FakeResponse(b"".join(frame(e, typed=True) for e in events), status,
                                             content_type)
            nonlocal connection
            connection = instance
        with patch.object(FakeConnection, "__init__", initialize):
            result = list(byok.stream(MESSAGES, 128))
        return result, connection

    def test_disabled_without_dedicated_configuration(self):
        os.environ["OPENAI_API_KEY"] = KEY
        os.environ["OPENAI_MODEL"] = MODEL
        self.assertEqual(byok.status(), {"available": False, "model": ""})
        with self.assertRaisesRegex(byok.ProviderError, "not configured"):
            list(byok.stream(MESSAGES, 128))
        self.assertEqual(FakeConnection.instances, [])

    def test_status_never_returns_key_and_requires_valid_explicit_model(self):
        os.environ[byok.KEY_ENV] = KEY
        self.assertEqual(byok.status(), {"available": False, "model": ""})
        os.environ[byok.MODEL_ENV] = "https://attacker.example/model"
        self.assertEqual(byok.status(), {"available": False, "model": ""})
        os.environ[byok.MODEL_ENV] = MODEL
        self.assertEqual(byok.status(), {"available": True, "model": MODEL})
        self.assertNotIn(KEY, repr(byok.status()))

    def test_stream_uses_fixed_responses_endpoint_and_text_only_deltas(self):
        self.configure()
        events = [
            {"type": "response.created"},
            {"type": "response.output_text.delta", "delta": "Hello"},
            {"type": "response.output_text.delta", "delta": " there"},
            {"type": "response.completed"},
        ]
        output, connection = self.run_with_events(events)
        self.assertEqual(output, ["Hello", " there"])
        self.assertEqual(connection.host, "api.openai.com")
        method, path, raw_body, headers = connection.request_args
        self.assertEqual((method, path), ("POST", "/v1/responses"))
        self.assertEqual(headers["Authorization"], "Bearer " + KEY)
        body = json.loads(raw_body)
        self.assertEqual(body, {"model": MODEL, "input": MESSAGES,
                                "max_output_tokens": 128, "stream": True,
                                "store": False, "tools": []})
        self.assertTrue(connection.closed)

    def test_reasoning_data_is_never_yielded(self):
        self.configure()
        events = [{"type": "response.reasoning_text.delta", "delta": "private"},
                  {"type": "response.output_text.delta", "delta": "public"},
                  {"type": "response.completed"}]
        output, _ = self.run_with_events(events)
        self.assertEqual(output, ["public"])

    def test_incomplete_failed_unknown_and_truncated_streams_reject(self):
        self.configure()
        scenarios = (
            (b"", "without completion"),
            (frame({"type": "response.incomplete"}), "did not complete"),
            (frame({"type": "response.failed"}), "did not complete"),
            (frame({"type": "error"}), "did not complete"),
            (frame({"type": "response.unknown"}), "unsupported"),
            (frame({"type": "response.completed"}) +
             frame({"type": "response.output_text.delta", "delta": "late"}), "after completion"),
            (b"event: response.failed\n" +
             frame({"type": "response.completed"}), "name/type mismatch"),
            (b"data: {\"type\":\"response.completed\"", "mid-event"),
        )
        for body, expected in scenarios:
            connection = None
            original = FakeConnection.__init__
            def initialize(instance, host, timeout, response_body=body):
                nonlocal connection
                original(instance, host, timeout)
                instance.response = FakeResponse(response_body)
                connection = instance
            with self.subTest(expected=expected), patch.object(FakeConnection, "__init__", initialize):
                with self.assertRaisesRegex(byok.ProviderError, expected):
                    list(byok.stream(MESSAGES, 128))
                self.assertTrue(connection.closed)

    def test_redirect_and_non_sse_responses_fail_without_following(self):
        self.configure()
        for status, content_type, expected in ((302, "text/event-stream", "HTTP 302"),
                                                (200, "application/json", "event stream")):
            connection = None
            original = FakeConnection.__init__
            def initialize(instance, host, timeout, http_status=status, kind=content_type):
                nonlocal connection
                original(instance, host, timeout)
                instance.response = FakeResponse(b"", http_status, kind)
                connection = instance
            with patch.object(FakeConnection, "__init__", initialize):
                with self.assertRaisesRegex(byok.ProviderError, expected):
                    list(byok.stream(MESSAGES, 128))
            self.assertEqual(connection.request_args[0:2], ("POST", "/v1/responses"))
            self.assertTrue(connection.closed)

    def test_provider_error_does_not_include_key_or_response_body(self):
        self.configure()
        connection = None
        original = FakeConnection.__init__
        def initialize(instance, host, timeout):
            nonlocal connection
            original(instance, host, timeout)
            instance.response = FakeResponse(KEY.encode(), 401)
            connection = instance
        with patch.object(FakeConnection, "__init__", initialize):
            with self.assertRaises(byok.ProviderError) as caught:
                list(byok.stream(MESSAGES, 128))
        self.assertNotIn(KEY, str(caught.exception))
        self.assertNotIn(KEY, repr(byok.status()))
        self.assertTrue(connection.closed)

    def test_invalid_messages_and_token_limits_fail_before_connection(self):
        self.configure()
        invalid = (
            ([{"role": "tool", "content": "x"}], 128),
            ([{"role": "user", "content": "x", "tools": []}], 128),
            ([{"role": "assistant", "content": "x"}], 128),
            (MESSAGES, 0), (MESSAGES, 15), (MESSAGES, byok.MAX_OUTPUT_TOKENS + 1),
            ([{"role": "user", "content": "x" * (byok.MAX_INPUT_BYTES + 1)}], 128),
        )
        for messages, tokens in invalid:
            with self.subTest(tokens=tokens), self.assertRaises(byok.ProviderError):
                list(byok.stream(messages, tokens))
        self.assertEqual(FakeConnection.instances, [])

    def test_no_api_call_when_not_configured_or_invalid_input(self):
        with self.assertRaises(byok.ProviderError):
            list(byok.stream(MESSAGES, 128))
        self.assertEqual(FakeConnection.instances, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
