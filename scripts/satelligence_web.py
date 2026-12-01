"""Bounded loopback-only browser chat. Never starts models or selects fallback."""
from __future__ import annotations

import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib
import json
from pathlib import Path
import socket
import threading

from satelligence_local_chat import MAX_INPUT_BYTES, MAX_TOKENS, stream_chat

ROOT = Path(__file__).resolve().parents[1]
MAX_BODY = MAX_INPUT_BYTES
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/style.css": ("style.css", "text/css; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/chat/style.css": ("style.css", "text/css; charset=utf-8"),
          "/chat/app.js": ("app.js", "text/javascript; charset=utf-8")}


def validate_request(value):
    if (not isinstance(value, dict) or set(value) - {"provider", "messages", "max_tokens", "model"}
            or not {"provider", "messages", "max_tokens"} <= set(value)):
        raise ValueError("Invalid chat request.")
    if value["provider"] not in ("local", "openai"):
        raise ValueError("Select a supported provider.")
    messages = value["messages"]
    if not isinstance(messages, list) or not 1 <= len(messages) <= 64:
        raise ValueError("Conversation exceeds the message limit.")
    for index, message in enumerate(messages):
        if (not isinstance(message, dict) or set(message) != {"role", "content"}
                or message["role"] != ("user" if index % 2 == 0 else "assistant")
                or not isinstance(message["content"], str) or not message["content"].strip()):
            raise ValueError("Conversation must contain alternating user and assistant text.")
    if messages[-1]["role"] != "user":
        raise ValueError("Conversation must end with a user message.")
    if type(value["max_tokens"]) is not int or not 1 <= value["max_tokens"] <= MAX_TOKENS:
        raise ValueError("Invalid output token limit.")
    if "model" in value and (not isinstance(value["model"], str) or not value["model"]
                              or len(value["model"]) > 256):
        raise ValueError("Invalid model selection.")
    # The transport envelope also consumes part of its byte budget.
    from satelligence_local_chat import _request_body
    _request_body(messages, value.get("model", "mtech-local"), value["max_tokens"])
    return value


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate request field.")
        result[key] = value
    return result


class Application:
    def __init__(self, root=ROOT, *, access_host=None, access_guard=None):
        self.root = Path(root)
        self.config = json.loads((self.root / "config/deployment.json").read_text(encoding="utf-8-sig"))
        self.access_host = access_host
        self.access_guard = access_guard
        if bool(access_host) != bool(access_guard):
            raise ValueError("External host requires an Access guard.")
        self.chat_slot = threading.BoundedSemaphore(1)

    def byok(self):
        try:
            return importlib.import_module("satelligence_web_byok")
        except ImportError:
            return None

    def local_ready(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.config["port"], timeout=2)
        try:
            connection.request("GET", "/api/v1/models")
            response = connection.getresponse()
            if response.status != 200:
                return False
            raw = response.read(262145)
            if len(raw) > 262144:
                return False
            models = json.loads(raw).get("models", [])
            return any(isinstance(model, dict) and model.get("type") == "llm" and
                       any(isinstance(instance, dict) and
                           (instance.get("id") or instance.get("identifier")) == self.config["identifier"]
                           for instance in model.get("loaded_instances", [])) for model in models)
        except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
            return False
        finally:
            connection.close()

    def status(self):
        byok = self.byok()
        try:
            external = byok.status() if byok else {}
        except Exception:
            external = {}
        return {"local_model": self.config["identifier"], "local_ready": self.local_ready(),
                "byok_available": external.get("available") is True,
                "byok_model": external.get("model", "")}

    def stream(self, request):
        if request["provider"] == "openai":
            backend = self.byok()
            if not backend or backend.status().get("available") is not True:
                raise ValueError("OpenAI is not configured on this host.")
            if request.get("model", backend.status()["model"]) != backend.status()["model"]:
                raise ValueError("The selected model is not configured.")
            iterator = backend.stream(request["messages"], request["max_tokens"])
        else:
            if request.get("model", self.config["identifier"]) != self.config["identifier"]:
                raise ValueError("The selected model is not configured.")
            iterator = stream_chat(request["messages"], port=self.config["port"],
                                   model=self.config["identifier"], max_tokens=request["max_tokens"])
        try:
            completed = False
            for item in iterator:
                if request["provider"] == "openai":
                    if not isinstance(item, str):
                        raise ValueError("Invalid provider response.")
                    yield {"type": "delta", "text": item}
                elif item["type"] == "delta":
                    yield item
                elif item["type"] == "result":
                    if item["status"] != "complete":
                        raise ValueError("Response reached the output limit; increase the limit and retry.")
                    completed = True
            if request["provider"] == "local" and not completed:
                raise ValueError("The local response did not complete.")
            yield {"type": "done"}
        finally:
            close = getattr(iterator, "close", None)
            if close:
                close()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 8
    allow_reuse_address = False

    def __init__(self, port, application):
        self.application = application
        self.slots = threading.BoundedSemaphore(8)
        super().__init__(("127.0.0.1", port), Handler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        def expire():
            try:
                request.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        timer = threading.Timer(240, expire)
        timer.daemon = True
        timer.start()
        try:
            super().process_request_thread(request, client_address)
        finally:
            timer.cancel()
            self.slots.release()

    def handle_error(self, request, client_address):
        pass  # Never log request data or provider exceptions.


class Handler(BaseHTTPRequestHandler):
    server_version = "Satelligence"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, *args):
        pass

    def send_error(self, code, message=None, explain=None):
        self.reply(code, {"error": "Request rejected."})

    def headers_for(self, status, mime, length=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.send_header("Connection", "close")
        self.close_connection = True
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.end_headers()

    def reply(self, status, value):
        raw = json.dumps(value, ensure_ascii=True).encode("utf-8")
        self.headers_for(status, "application/json; charset=utf-8", len(raw))
        self.wfile.write(raw)

    def permitted(self, *, post=False):
        app = self.server.application
        hosts = self.headers.get_all("Host", [])
        origins = self.headers.get_all("Origin", [])
        if len(hosts) != 1 or len(origins) > 1:
            return False
        host = hosts[0]
        local = host in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")
        if local:
            # A gateway that rewrites Host must not turn remote requests into
            # unauthenticated local requests. Forwarded identity is not authority.
            if any(self.headers.get_all(name) for name in (
                    "CF-Connecting-IP", "CF-Access-Jwt-Assertion", "Forwarded",
                    "X-Forwarded-For", "X-Forwarded-Host", "X-Forwarded-Proto")):
                return False
            expected_origin = "http://" + host
        elif app.access_host and host == app.access_host:
            try:
                if not app.access_guard.authorize(self.headers):
                    return False
            except Exception:
                return False
            expected_origin = "https://" + host
        else:
            return False
        if origins and origins[0] != expected_origin:
            return False
        site = self.headers.get("Sec-Fetch-Site")
        if site not in (None, "same-origin", "none"):
            # Browser links and Access redirects may enter from another site.
            # Only the landing document gets this exception, after Host/Access
            # validation; it grants no API or cross-origin resource access.
            navigation = (not post and self.command == "GET"
                          and self.path in ("/", "/index.html")
                          and site in ("cross-site", "same-site")
                          and self.headers.get_all("Sec-Fetch-Mode", []) == ["navigate"]
                          and self.headers.get_all("Sec-Fetch-Dest", []) == ["document"])
            if not navigation:
                return False
        return not post or (origins == [expected_origin] and
                            self.headers.get_all("X-Satelligence-Client", []) == ["web"])

    def do_GET(self):
        if not self.permitted():
            self.reply(403, {"error": "Request origin denied."})
            return
        if self.path == "/api/status":
            self.reply(200, self.server.application.status())
            return
        asset = ASSETS.get(self.path)
        if asset is None:
            self.reply(404, {"error": "Not found."})
            return
        root = self.server.application.root / "web/chat"
        path = root / asset[0]
        try:
            if path.resolve() != root.resolve() / asset[0] or path.is_symlink():
                raise OSError()
            raw = path.read_bytes()
            if len(raw) > 2 * 1024 * 1024:
                raise OSError()
        except OSError:
            self.reply(404, {"error": "Asset unavailable."})
            return
        self.headers_for(200, asset[1], len(raw))
        self.wfile.write(raw)

    def do_POST(self):
        if not self.permitted(post=True):
            self.reply(403, {"error": "Request origin denied."})
            return
        if self.path != "/api/chat":
            self.reply(404, {"error": "Not found."})
            return
        lengths = self.headers.get_all("Content-Length", [])
        if (len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                or self.headers.get_all("Transfer-Encoding")
                or self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json"):
            self.reply(400, {"error": "Expected a bounded JSON request."})
            return
        if not 1 <= int(lengths[0]) <= MAX_BODY:
            self.reply(413, {"error": "Conversation exceeds the request limit."})
            return
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                raise ValueError()
            request = validate_request(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs))
        except (ValueError, TypeError, KeyError, RecursionError, OSError, RuntimeError):
            self.reply(400, {"error": "Invalid or oversized conversation. Start a new chat if the history is full."})
            return
        app = self.server.application
        if not app.chat_slot.acquire(blocking=False):
            self.reply(409, {"error": "Another response is still running. Try again shortly."})
            return
        iterator = None
        try:
            self.event_stream = any(value.strip().lower() == "text/event-stream"
                                    for value in self.headers.get("Accept", "").split(","))
            mime = "text/event-stream" if self.event_stream else "application/x-ndjson; charset=utf-8"
            self.headers_for(200, mime)
            if self.event_stream:
                # Establish the SSE response before waiting for the first token.
                # SSE comments carry no application data and are safe to ignore.
                self.wfile.write(b": connected\n\n")
                self.wfile.flush()
            iterator = app.stream(request)
            for event in iterator:
                self.write_event(event)
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            pass
        except Exception:
            try:
                self.write_event({"type": "error", "message": "The response could not complete. Check the selected provider and try again."})
            except OSError:
                pass
        finally:
            if iterator is not None:
                iterator.close()
            app.chat_slot.release()

    def write_event(self, event):
        payload = json.dumps(event, ensure_ascii=True)
        frame = "data: " + payload + "\n\n" if self.event_stream else payload + "\n"
        self.wfile.write(frame.encode("utf-8"))
        self.wfile.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--access-host")
    parser.add_argument("--access-team")
    parser.add_argument("--access-aud")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Invalid port.")
    guard = None
    if any((args.access_host, args.access_team, args.access_aud)):
        if not all((args.access_host, args.access_team, args.access_aud)):
            parser.error("All three Access options are required.")
        from satelligence_web_access import AccessGuard
        guard = AccessGuard(args.access_host, args.access_team, args.access_aud)
    application = Application(access_host=args.access_host, access_guard=guard)
    with Server(args.port, application) as server:
        print(f"Satelligence browser chat: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
