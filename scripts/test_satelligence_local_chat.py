"""Synthetic, loopback-only transport regression tests; no model or paid APIs."""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from satelligence_local_chat import LocalChatError, stream_chat

MESSAGES = [{"role": "user", "content": "Synthetic hello"}]

def event(delta=None, finish=None):
    return "data: " + json.dumps({"choices": [{"index": 0,
        "delta": delta or {}, "finish_reason": finish}]}) + "\n\n"

class Fixture:
    def __init__(self, body, status=200, chunk_size=None, interval=0,
                 header_delay=0, keep_alive=False):
        self.request = None
        self.connection_closed = threading.Event()
        fixture = self
        self.chunk_size = chunk_size
        self.interval = interval
        self.header_delay = header_delay
        self.keep_alive = keep_alive
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def finish(self):
                try:
                    super().finish()
                finally:
                    fixture.connection_closed.set()
            def do_POST(self):
                fixture.request = (self.path, json.loads(
                    self.rfile.read(int(self.headers["Content-Length"]))))
                if fixture.header_delay:
                    time.sleep(fixture.header_delay)
                self.protocol_version = "HTTP/1.1" if fixture.keep_alive else "HTTP/1.0"
                self.send_response(status)
                self.send_header("Content-Type", "text/event-stream")
                if status == 302:
                    self.send_header("Location", "https://example.invalid/")
                if fixture.keep_alive:
                    self.send_header("Content-Length", str(len(body.encode())))
                    self.send_header("Connection", "keep-alive")
                self.end_headers()
                encoded = body.encode()
                size = fixture.chunk_size or max(1, len(encoded))
                try:
                    for offset in range(0, len(encoded), size):
                        self.wfile.write(encoded[offset:offset + size])
                        self.wfile.flush()
                        if fixture.interval:
                            time.sleep(fixture.interval)
                except OSError:
                    pass  # The deadline test intentionally closes this response.
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
    def __enter__(self):
        self.thread.start()
        return self
    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
    def run(self, **kwargs):
        return list(stream_chat(MESSAGES, port=self.server.server_port,
                                model="fixture", **kwargs))

class TransportTests(unittest.TestCase):
    def test_stream_and_provenance(self):
        with Fixture(event({"reasoning_content": "not displayed"}) +
                     event({"content": "Hello"}) + event({"content": "!"}) +
                     event(finish="stop") + "data: [DONE]\n\n") as f:
            result = f.run()
            self.assertEqual([e["text"] for e in result if e["type"] == "delta"],
                             ["Hello", "!"])
            self.assertEqual(result[-1]["status"], "complete")
            self.assertEqual(result[-1]["provider"], "lm-studio-local")
            self.assertGreaterEqual(result[-1]["first_text_ms"], 0)
            self.assertEqual(f.request[0], "/v1/chat/completions")
            self.assertTrue(f.request[1]["stream"])
            self.assertNotIn("tools", f.request[1])
            self.assertNotIn("not displayed", json.dumps(result))
    def test_truncated_stream(self):
        with Fixture(event({"content": "partial"})) as f:
            with self.assertRaises(LocalChatError):
                f.run()
    def test_length_is_incomplete(self):
        with Fixture(event({"content": "partial"}) + event(finish="length") +
                     "data: [DONE]\n\n") as f:
            self.assertEqual(f.run()[-1]["status"], "incomplete")
    def test_redirect_denied(self):
        with Fixture("", 302) as f:
            with self.assertRaises(LocalChatError):
                f.run()
    def test_tool_call_denied(self):
        with Fixture(event({"tool_calls": [{"index": 0}]})) as f:
            with self.assertRaises(LocalChatError):
                f.run()
    def test_invalid_input_before_connect(self):
        with self.assertRaises(LocalChatError):
            list(stream_chat([{"role": "tool", "content": "x"}], port=1, model="fixture"))
        with self.assertRaises(LocalChatError):
            list(stream_chat(MESSAGES, port=1, model="fixture", max_tokens=0))
    def test_oversized_stream_denied(self):
        with Fixture("data: " + "x" * 70000 + "\n\n") as f:
            with self.assertRaises(LocalChatError):
                f.run()
    def test_total_timeout_bounds_a_trickled_event_line(self):
        payload = event({"content": "slow"}) + event(finish="stop") + "data: [DONE]\n\n"
        with Fixture(payload, chunk_size=1, interval=0.01) as f:
            started = time.monotonic()
            with self.assertRaises(LocalChatError):
                f.run(idle_timeout=0.5, total_timeout=0.08)
            self.assertLess(time.monotonic() - started, 0.2)
    def test_total_timeout_interrupts_delayed_response_headers(self):
        with Fixture(event(finish="stop") + "data: [DONE]\n\n",
                      header_delay=0.3) as f:
            started = time.monotonic()
            with self.assertRaises(LocalChatError):
                f.run(idle_timeout=0.5, total_timeout=0.08)
            self.assertLess(time.monotonic() - started, 0.2)
    def test_completion_closes_keep_alive_response(self):
        with Fixture(event({"content": "done"}) + event(finish="stop") +
                     "data: [DONE]\n\n", keep_alive=True) as f:
            result = f.run()
            self.assertEqual(result[-1]["status"], "complete")
            self.assertTrue(f.connection_closed.wait(1))
    def test_cancel_does_not_complete(self):
        with Fixture(event({"content": "one"}) + event(finish="stop") +
                     "data: [DONE]\n\n") as f:
            stream = stream_chat(MESSAGES, port=f.server.server_port, model="fixture")
            self.assertEqual(next(stream)["type"], "delta")
            stream.close()
            self.assertEqual(list(stream), [])

if __name__ == "__main__":
    unittest.main()
