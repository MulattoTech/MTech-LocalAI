"""SAT-B01m2f-d: full-app nonzero lease and competing-owner no-run qualification.

The installed application, routing, dependencies and lifecycle are genuine.
This probe supplies bounded ASGI protocol messages, not successful application
substitutes. The separately inspected disposable container is the OS boundary.
"""
from __future__ import annotations

import sys

if __name__ == "__main__" and (
        sys._xoptions.get("pycache_prefix") != "/pilot/cache/pyc"
        or sys.pycache_prefix != "/pilot/cache/pyc"):
    sys.stderr.write("APPLICATION_BOOTSTRAP_UNQUALIFIED\n")
    raise SystemExit(3)

import argparse
import asyncio
import contextlib
import hashlib
import importlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import time


_SERVER_PATH = Path(__file__).with_name("server_workspace_probe.py")
server = sys.modules.get("server_workspace_probe")
if server is None:
    _SPEC = importlib.util.spec_from_file_location("server_workspace_probe", _SERVER_PATH)
    if _SPEC is None or _SPEC.loader is None:
        raise RuntimeError("SERVER_PROBE_UNAVAILABLE")
    server = importlib.util.module_from_spec(_SPEC)
    sys.modules[_SPEC.name] = server
    _SPEC.loader.exec_module(server)
elif Path(server.__file__).resolve() != _SERVER_PATH.resolve():
    raise RuntimeError("SERVER_PROBE_ORIGIN_INVALID")
base = server.base

ENTRY_PATH = Path("/opt/pilot/application_session_probe.py")
CONTRACT_PATH = Path("/opt/pilot/application-source-pins.json")
# Replaced only after the separately reviewed immutable contract is frozen.
CONTRACT_SHA256 = "b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad"
APP_CONFIG_PATH = Path("/pilot/application-config.json")
APP_ROOT = Path("/pilot/state/application")
CONVERSATIONS = APP_ROOT / "conversations"
CONFIG_ENV = "OPENHANDS_AGENT_SERVER_CONFIG_PATH"
SESSION_ENV = "OH_SESSION_API_KEYS_0"
COOKIE_NAME = b"oh_workspace_session_key"
AUTH_HEADER = b"x-session-api-key"
SOURCE_ROOT = "/usr/local/lib/python3.13/site-packages/openhands/agent_server/"
API_SOURCE = SOURCE_ROOT + "api.py"
DEPENDENCIES_SOURCE = SOURCE_ROOT + "dependencies.py"
AUTH_SOURCE = SOURCE_ROOT + "auth_router.py"
RESPONSE_BODY_LIMIT = 65536
RESPONSE_HEADER_LIMIT = 16384
REQUEST_BODY_LIMIT = 16384
RESPONSE_MESSAGE_LIMIT = 128
REQUEST_TIMEOUT_SECONDS = 3.0
LIFESPAN_TIMEOUT_SECONDS = 15.0
REQUEST_COUNT_LIMIT = 30
HTTP_CONTRACT_PATH = Path("/opt/pilot/http-route-source-contract.json")
HTTP_CONTRACT_SHA256 = "23c233d7429c28bb30aca367b3659e4b07212c7a8a3f7618e6363559ddb4d57f"
MESSAGE_CONTRACT_PATH = Path("/opt/pilot/server-message-source-contract.json")
MESSAGE_CONTRACT_SHA256 = "fb9aebed2ce6cdebce4e75a60c7ff8b0de7f79029d4b88b07bffcda004738e61"
TERMINAL_CONTRACT_PATH = Path("/opt/pilot/terminal-backend-source-contract.json")
TERMINAL_CONTRACT_SHA256 = "1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9"
LEASE_CONTRACT_PATH = Path("/opt/pilot/full-app-lease-source-contract.json")
LEASE_CONTRACT_SHA256 = "68fb4c5d743369a942fabca4c6797a3c7052f46a9509c01f60633cd4d328e423"

_HEADER_NAME = re.compile(rb"[!#$%&'*+.^_`|~0-9a-z-]+")

STAGES = (
    "preimport_source_and_config", "owned_workspace", "application_import",
    "event_loop_creation", "lifespan_startup", "auth_and_no_message_requests",
    "authenticated_no_run_message", "lifespan_shutdown",
    "event_loop_cleanup", "imported_module_inventory",
)
QUALIFICATIONS = (
    "preimport_source_and_config_qualified", "owned_workspace_verified",
    "actual_module_application_qualified", "asgi_lifespan_startup_qualified",
    "session_header_authentication_qualified", "workspace_cookie_authentication_qualified",
    "no_message_api_creation_qualified", "application_lifespan_cleanup_qualified",
    "event_loop_cleanup_qualified", "in_process_http_routes_qualified",
    "browser_cookie_or_tls_qualified", "public_listener_qualified",
    "conversation_lease_lifecycle_qualified", "full_agent_tool_initialization_qualified",
    "first_message_ambient_paths_qualified", "cumulative_inference_accounting_qualified",
    "normal_interpreter_and_sdk_shutdown_qualified", "model_or_inference_qualified",
    "compiled_canvas_server_qualified", "live_application_admission_qualified",
    "real_full_app_http_no_run_message_qualified",
    "real_full_app_nonzero_lease_competing_owner_qualified",
)
POSITIVE_QUALIFICATIONS = QUALIFICATIONS[:10]


def _require(value, code):
    base._require(value, code)


def _error_code(exc, fallback):
    return server._error_code(exc, fallback)


def _timeout(value):
    _require(type(value) in (int, float) and math.isfinite(value)
             and 0 < value <= LIFESPAN_TIMEOUT_SECONDS, "ASGI_TIMEOUT_INVALID")
    return float(value)


async def _cancel_task(task):
    """Cancel and observe one owned task; never silently leave it running."""
    if not task.done():
        task.cancel()
        done, _ = await asyncio.wait({task}, timeout=0.5)
        _require(task in done, "ASGI_CANCELLATION_UNCONFIRMED")
    if task.cancelled():
        return
    # Retrieve any exception without publishing its text, arguments or code.
    with contextlib.suppress(BaseException):
        task.result()


async def _await_task(task, timeout_seconds, code):
    timeout_seconds = _timeout(timeout_seconds)
    try:
        done, _ = await asyncio.wait({task}, timeout=timeout_seconds)
        if task not in done:
            await _cancel_task(task)
            raise base.ProbeError(code)
        return task.result()
    except BaseException:
        await _cancel_task(task)
        raise


def _headers(value, *, code):
    _require(type(value) in (list, tuple) and len(value) <= 64, code)
    result, total = [], 0
    for item in value:
        _require(type(item) in (list, tuple) and len(item) == 2, code)
        name, data = item
        _require(type(name) is bytes and type(data) is bytes
                 and _HEADER_NAME.fullmatch(name) is not None
                 and not any(byte in data for byte in (b"\r", b"\n", b"\0")), code)
        total += len(name) + len(data) + 4
        _require(total <= RESPONSE_HEADER_LIMIT, "ASGI_HEADERS_TOO_LARGE")
        result.append((name, data))
    return result


async def _asgi_request(app, method, path, *, headers=(), body=b"", timeout_seconds=3.0):
    """One actual ASGI HTTP exchange; raw output remains internal to the probe."""
    _timeout(timeout_seconds)
    _require(method in ("GET", "POST", "DELETE") and type(method) is str,
             "ASGI_REQUEST_INVALID")
    _require(type(path) is str and path.startswith("/") and len(path) <= 512
             and path.isascii() and not any(ord(ch) < 32 or ord(ch) == 127 for ch in path)
             and "?" not in path and "#" not in path, "ASGI_REQUEST_INVALID")
    _require(type(body) is bytes and len(body) <= REQUEST_BODY_LIMIT, "ASGI_REQUEST_TOO_LARGE")
    request_headers = _headers(headers, code="ASGI_REQUEST_HEADERS_INVALID")
    _require(not any(name in (b"host", b"x-forwarded-host", b"x-forwarded-proto")
                     for name, _ in request_headers), "ASGI_REQUEST_HEADERS_INVALID")
    request_headers = [(b"host", b"pilot.invalid"), *request_headers]
    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1", "method": method, "scheme": "https",
        "path": path, "raw_path": path.encode("ascii"), "query_string": b"",
        "root_path": "", "headers": request_headers, "client": ("127.0.0.1", 0),
        "server": ("pilot.invalid", 443), "state": {}, "extensions": {},
    }
    started = finished = delivered = False
    result = {"status": None, "headers": [], "body": bytearray()}
    messages = 0
    refused = False
    disconnected = asyncio.Event()

    async def receive():
        nonlocal delivered
        if not delivered:
            delivered = True
            return {"type": "http.request", "body": body, "more_body": False}
        await disconnected.wait()
        return {"type": "http.disconnect"}

    async def send_once(message):
        nonlocal started, finished, messages
        _require(type(message) is dict and not finished, "ASGI_RESPONSE_PROTOCOL_INVALID")
        kind = message.get("type")
        if kind == "http.response.start":
            _require(not started and set(message) <= {"type", "status", "headers", "trailers"}
                     and message.get("trailers", False) is False,
                     "ASGI_RESPONSE_PROTOCOL_INVALID")
            status = message.get("status")
            _require(type(status) is int and 200 <= status <= 599, "ASGI_RESPONSE_PROTOCOL_INVALID")
            result["status"] = status
            result["headers"] = _headers(message.get("headers", []), code="ASGI_RESPONSE_HEADERS_INVALID")
            started = True
            return
        _require(kind == "http.response.body" and started
                 and set(message) <= {"type", "body", "more_body"},
                 "ASGI_RESPONSE_PROTOCOL_INVALID")
        data, more = message.get("body", b""), message.get("more_body", False)
        _require(type(data) is bytes and type(more) is bool, "ASGI_RESPONSE_PROTOCOL_INVALID")
        messages += 1
        _require(messages <= RESPONSE_MESSAGE_LIMIT, "ASGI_RESPONSE_MESSAGE_LIMIT")
        _require(len(result["body"]) + len(data) <= RESPONSE_BODY_LIMIT, "ASGI_RESPONSE_TOO_LARGE")
        result["body"].extend(data)
        if not more:
            finished = True
            disconnected.set()

    async def send(message):
        nonlocal refused
        try:
            await send_once(message)
        except BaseException:
            refused = True
            raise

    task = asyncio.create_task(app(scope, receive, send), name="qualification-http")
    await _await_task(task, timeout_seconds, "ASGI_REQUEST_TIMEOUT")
    _require(not refused, "ASGI_LATCHED_REFUSAL")
    _require(started and finished, "ASGI_RESPONSE_INCOMPLETE")
    return {"status": result["status"], "headers": result["headers"], "body": bytes(result["body"])}


def _lifespan_frames(exception):
    """Apply the baseline sanitizer before selecting non-repeated origins."""
    frames, tb = [], exception.__traceback__
    while tb is not None:
        frame = tb.tb_frame
        module = frame.f_globals.get("__name__", "")
        function = frame.f_code.co_name
        basename = os.path.basename(frame.f_code.co_filename)
        if not isinstance(module, str) or not base.SAFE_IDENTIFIER.fullmatch(module):
            module = "unknown"
        if not re.fullmatch(r"[A-Za-z_<>][A-Za-z0-9_<>.]{0,99}", function):
            function = "unknown"
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", basename):
            basename = "unknown"
        own_guard = (
            basename in {"application_session_probe.py", "server_workspace_probe.py", "installed_runtime_probe.py"}
            and module in {"__main__", "application_session_probe", "server_workspace_probe", "installed_runtime_probe"}
            and function in {"audit", "_path", "deny"}
        )
        if not own_guard:
            frames.append({"module": module, "file": basename, "function": function, "line": tb.tb_lineno})
        tb = tb.tb_next
    return frames[-12:]


def _lifespan_failure(exception):
    """Keep bounded safe origins if a cleanup exception masks startup failure."""
    result = base._safe_failure(exception)
    result["frames"] = _lifespan_frames(exception)
    chain, seen, current = [], set(), exception
    while isinstance(current, BaseException) and id(current) not in seen and len(chain) < 3:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or (None if current.__suppress_context__ else current.__context__)
    if len(chain) > 1:
        frames = []
        for item in reversed(chain):
            frames.extend(_lifespan_frames(item)[-4:])
        result["frames"] = frames[-12:]
    return result


class _ASGILifespan:
    """Exercise real lifespan protocol messages without a server or listener."""

    def __init__(self, app):
        self.app = app
        self.incoming = asyncio.Queue(maxsize=2)
        self.outgoing = asyncio.Queue(maxsize=2)
        self.task = None
        self.phase = "new"
        self.startup_complete = False
        self.shutdown_complete = False
        self.messages = []
        self.protocol_refused = False
        self.failure = None

    async def _receive(self):
        return await self.incoming.get()

    async def _send_once(self, message):
        _require(type(message) is dict and set(message) <= {"type", "message"},
                 "ASGI_LIFESPAN_PROTOCOL_INVALID")
        kind = message.get("type")
        allowed = {"startup": {"lifespan.startup.complete", "lifespan.startup.failed"},
                   "shutdown": {"lifespan.shutdown.complete", "lifespan.shutdown.failed"}}
        _require(kind in allowed.get(self.phase, set()) and not self.outgoing.full(),
                 "ASGI_LIFESPAN_PROTOCOL_INVALID")
        # Lifespan failure text can contain sensitive config or exception values.
        # Keep only the fixed ASGI event identifier, never its message field.
        self.phase = "startup_sent" if self.phase == "startup" else "shutdown_sent"
        self.messages.append(kind)
        self.outgoing.put_nowait(kind)

    async def _send(self, message):
        try:
            await self._send_once(message)
        except BaseException:
            self.protocol_refused = True
            raise

    async def _event(self, expected, timeout_seconds):
        getter = asyncio.create_task(self.outgoing.get(), name="qualification-lifespan-receive")
        try:
            done, _ = await asyncio.wait({getter, self.task}, timeout=_timeout(timeout_seconds),
                                         return_when=asyncio.FIRST_COMPLETED)
            if getter not in done and not self.outgoing.empty():
                await asyncio.sleep(0)
            _require(getter.done(), "ASGI_LIFESPAN_TIMEOUT" if not done else "ASGI_LIFESPAN_EXITED")
            kind = getter.result()
            _require(not self.protocol_refused, "ASGI_LATCHED_REFUSAL")
            if kind != expected and kind.endswith(".failed"):
                # The framework's message is deliberately discarded. Observe
                # only its real task exception's bounded type/frame projection.
                finished, _ = await asyncio.wait({self.task}, timeout=0.5)
                if self.task in finished and not self.task.cancelled():
                    original = self.task.exception()
                    if isinstance(original, BaseException):
                        self.failure = _lifespan_failure(original)
            _require(kind == expected, "ASGI_STARTUP_FAILED" if expected.endswith("startup.complete")
                     else "ASGI_SHUTDOWN_FAILED")
        finally:
            await _cancel_task(getter)

    async def start(self, timeout_seconds=LIFESPAN_TIMEOUT_SECONDS):
        _require(self.phase == "new" and self.task is None, "ASGI_LIFESPAN_PROTOCOL_INVALID")
        self.phase = "startup"
        scope = {"type": "lifespan", "asgi": {"version": "3.0", "spec_version": "2.0"}, "state": {}}
        self.task = asyncio.create_task(self.app(scope, self._receive, self._send),
                                        name="qualification-lifespan")
        self.incoming.put_nowait({"type": "lifespan.startup"})
        await self._event("lifespan.startup.complete", timeout_seconds)
        _require(not self.task.done(), "ASGI_LIFESPAN_EXITED")
        self.startup_complete = True

    async def shutdown(self, timeout_seconds=LIFESPAN_TIMEOUT_SECONDS):
        if self.task is None:
            return
        if not self.startup_complete:
            await _cancel_task(self.task)
            return
        _require(self.phase == "startup_sent" and not self.task.done(), "ASGI_LIFESPAN_EXITED")
        self.phase = "shutdown"
        self.incoming.put_nowait({"type": "lifespan.shutdown"})
        try:
            await self._event("lifespan.shutdown.complete", timeout_seconds)
            await _await_task(self.task, timeout_seconds, "ASGI_SHUTDOWN_TIMEOUT")
            self.shutdown_complete = True
        finally:
            await _cancel_task(self.task)



TMUX_PATH = Path("/usr/bin/tmux")
TMUX_BYTES = 1094216
TMUX_SHA256 = "2967b531cb415b19afbc153bc19eff1c2e461726781a36c27c855a166bb36d4b"
LIBTMUX_ROOT = "/usr/local/lib/python3.13/site-packages/libtmux/"
SUBPROCESS_SOURCE = "/usr/local/lib/python3.13/subprocess.py"
CTYPES_UTIL_SOURCE = "/usr/local/lib/python3.13/ctypes/util.py"
DISPLAY_PROFILE_SOURCE = "/usr/local/lib/python3.13/site-packages/browser_use/browser/profile.py"
BROWSER_MCP_SOURCE = "/usr/local/lib/python3.13/site-packages/browser_use/mcp/server.py"
BROWSER_LOGGING_FIX_SOURCE = "/usr/local/lib/python3.13/site-packages/openhands/tools/browser_use/logging_fix.py"
BROWSER_LOGGING_WRITES = (
    ("BROWSER_USE_LOGGING_LEVEL", "critical", 30),
    ("BROWSER_USE_SETUP_LOGGING", "false", 31),
    ("BROWSER_USE_LOGGING_LEVEL", "warning", 64),
    ("BROWSER_USE_SETUP_LOGGING", "false", 65),
)
BROWSER_LOGGING_VALUES = {"BROWSER_USE_LOGGING_LEVEL": "warning", "BROWSER_USE_SETUP_LOGGING": "false"}
SCREENINFO_ROOT = "/usr/local/lib/python3.13/site-packages/screeninfo/"
LDCONFIG_PATH = Path("/sbin/ldconfig")
LDCONFIG_RESOLVED_PATH = Path("/usr/sbin/ldconfig")
LDCONFIG_BYTES = 988168
LDCONFIG_SHA256 = "3a5ca649454250c3b725f0a68f2bac65f929a2060d423ba9f9cbe1a62620cce1"
LOADER_CACHE_PATH = Path("/etc/ld.so.cache")
LOADER_CACHE_BYTES = 18071
LOADER_CACHE_SHA256 = "4b82f3d296a2ed70cd1eb13f4601c7a76e8e57509c1583a9b5ce4139c8a185fa"
LDCONFIG_ENVIRONMENT = {"LC_ALL": "C", "LANG": "C"}
DISPLAY_STDOUT_LIMIT = 65536
DISPLAY_DEVICE_ROOT = Path("/dev/dri")
DISPLAY_SOCKET_ROOT = Path("/tmp/.X11-unix")
DISPLAY_LOOKUPS = (
    ("xrandr", 7, 65, "X11"), ("xrandr", 7, 69, "Xrandr"),
    ("xinerama", 6, 20, "X11"), ("xinerama", 6, 26, "Xinerama"),
    ("drm", 7, 13, "drm"),
)
SETTINGS_PATH = Path("/pilot/state/settings.json")
SECRETS_PATH = Path("/pilot/state/secrets.json")
APP_CONFIG = {
    "session_api_keys": [], "secret_key": None, "previous_secret_keys": [],
    "conversations_path": str(CONVERSATIONS), "workspace_path": str(server.WORKSPACE),
    "conversation_worktree_root": str(APP_ROOT / "worktrees"),
    "bash_events_dir": str(APP_ROOT / "bash"), "bash_events_retention_seconds": None,
    "static_files_path": None, "webhooks": [], "enable_vscode": False,
    "preload_tools": False, "enable_browser": False, "max_concurrent_runs": 1,
    "lease_ttl_seconds": 60, "conversation_idle_ttl_seconds": None,
    "conversation_runtime": "local", "conversation_runtime_selectable": False,
    "deferred_init": False, "acp_skill_sourcing": "native",
    "telemetry": {"exporter": "none"},
    "web_url": None, "app_backend_public_url": None, "trust_forwarded_headers": False,
    "allow_cors_origins": [], "allow_cors_origin_regex": None, "registered_marketplaces": [],
}


def _image_tmux_bytes():
    _require(TMUX_PATH.resolve() == TMUX_PATH and base._IMAGE_MOUNTS is not None,
             "TMUX_BINARY_BOUNDARY_INVALID")
    mounts = [(path, info) for path, info in base._IMAGE_MOUNTS.items()
              if path == "/" or str(TMUX_PATH) == path or str(TMUX_PATH).startswith(path + "/")]
    _require(mounts and max(mounts, key=lambda item: len(item[0]))[1].get("read_only") is True,
             "TMUX_BINARY_NOT_READONLY")
    before = TMUX_PATH.lstat()
    _require(stat.S_ISREG(before.st_mode) and not stat.S_ISLNK(before.st_mode)
             and before.st_nlink >= 1 and before.st_size == TMUX_BYTES
             and before.st_uid == 0 and before.st_gid == 0
             and stat.S_IMODE(before.st_mode) == 0o755, "TMUX_BINARY_BOUNDARY_INVALID")
    descriptor = os.open(TMUX_PATH, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(descriptor)
        _require(base._identity(before) == base._identity(opened), "TMUX_BINARY_CHANGED")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(TMUX_BYTES + 1)
        _require(len(raw) == TMUX_BYTES and hashlib.sha256(raw).hexdigest() == TMUX_SHA256
                 and base._identity(opened) == base._identity(os.fstat(descriptor))
                 == base._identity(TMUX_PATH.lstat()), "TMUX_BINARY_CHANGED")
    finally:
        os.close(descriptor)
    import shutil
    _require(shutil.which("tmux") == str(TMUX_PATH), "TMUX_PATH_RESOLUTION_UNQUALIFIED")
    return raw


def _image_display_bytes(path):
    """Read one fixed image object, including the reviewed /sbin alias only."""
    if path == LDCONFIG_PATH:
        wanted, digest, permissions = LDCONFIG_BYTES, LDCONFIG_SHA256, 0o755
        allowed_resolutions = (LDCONFIG_PATH, LDCONFIG_RESOLVED_PATH)
    elif path == LOADER_CACHE_PATH:
        wanted, digest, permissions = LOADER_CACHE_BYTES, LOADER_CACHE_SHA256, 0o644
        allowed_resolutions = (LOADER_CACHE_PATH,)
    else:
        raise base.ProbeError("DISPLAY_IMAGE_PATH_INVALID")
    resolved = path.resolve()
    _require(resolved in allowed_resolutions and type(base._IMAGE_MOUNTS) is dict,
             "DISPLAY_IMAGE_BOUNDARY_INVALID")
    for candidate in (str(path), str(resolved)):
        points = [mount for mount in base._IMAGE_MOUNTS if mount == "/"
                  or candidate == mount or candidate.startswith(mount + "/")]
        _require(points and base._IMAGE_MOUNTS[max(points, key=len)].get("read_only") is True,
                 "DISPLAY_IMAGE_NOT_READONLY")
    before = path.lstat()
    _require(stat.S_ISREG(before.st_mode) and not stat.S_ISLNK(before.st_mode)
             and before.st_nlink >= 1 and before.st_size == wanted
             and before.st_uid == before.st_gid == 0 and stat.S_IMODE(before.st_mode) == permissions,
             "DISPLAY_IMAGE_BOUNDARY_INVALID")
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(descriptor)
        _require(base._identity(before) == base._identity(opened), "DISPLAY_IMAGE_CHANGED")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(wanted + 1)
        _require(len(raw) == wanted and hashlib.sha256(raw).hexdigest() == digest
                 and base._identity(opened) == base._identity(os.fstat(descriptor))
                 == base._identity(path.lstat()) and path.resolve() == resolved,
                 "DISPLAY_IMAGE_CHANGED")
    finally:
        os.close(descriptor)
    return raw


def _path_is_absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


def _browser_logging_caller():
    frame = sys._getframe(1)
    while frame is not None:
        if frame.f_code.co_filename == BROWSER_MCP_SOURCE:
            return frame
        frame = frame.f_back
    return None


class _BoundedDisplayReader:
    """Limit the genuine pipe read; accepted bytes are returned unchanged."""

    def __init__(self, guard, process, stream):
        self._guard, self._process, self._stream = guard, process, stream
        self._read = False

    @property
    def closed(self):
        return self._stream.closed

    def fileno(self):
        return self._stream.fileno()

    def close(self):
        return self._stream.close()

    def read(self, size=-1):
        guard = self._guard
        if not (type(size) is int and size == -1 and not self._read and guard.active
                and guard.stage == "lifespan_startup" and guard._display_process is self._process
                and self._process.stdout is self and server._in_stack(guard._display_frame)
                and server._in_stack(guard._display_ldconfig_frame)
                and server._frame_is(sys._getframe(1), "ctypes.util", "_findSoname_ldconfig",
                                     CTYPES_UTIL_SOURCE, 282)):
            guard.deny("DISPLAY_STDOUT_READ_DENIED")
        self._read = True
        guard._display["stdout_read_attempts"] += 1
        data = self._stream.read(DISPLAY_STDOUT_LIMIT + 1)
        if type(data) is not bytes:
            guard.deny("DISPLAY_STDOUT_RESULT_INVALID")
        guard._display["stdout_bytes_observed"] += len(data)
        if len(data) > DISPLAY_STDOUT_LIMIT:
            guard.deny("DISPLAY_STDOUT_LIMIT")
        return data


def _application_pins():
    raw = base._read_regular(CONTRACT_PATH, 131072, expected_sha256=CONTRACT_SHA256)
    contract = base._strict_json(raw)
    _require(type(contract) is dict and contract.get("schema_version") == 1
             and contract.get("id") == "canvas-1.40.0-application-session-v1"
             and contract.get("image_id") == base.IMAGE_ID
             and contract.get("base_contract_sha256") == base.CONTRACT_SHA256
             and contract.get("server_contract_sha256") == server.CONTRACT_SHA256,
             "APPLICATION_CONTRACT_INVALID")
    files = contract.get("files")
    _require(type(files) is list and len(files) == 73
             and sum(item["bytes"] for item in files) == 3686003,
             "APPLICATION_CONTRACT_INVALID")
    records = []
    for item in files:
        path = Path(item["path"])
        if path == TMUX_PATH:
            data = _image_tmux_bytes()
        elif path in (LDCONFIG_PATH, LOADER_CACHE_PATH):
            data = _image_display_bytes(path)
        else:
            _require(path.is_relative_to(base.SITE_PACKAGES)
                     or str(path) in (SUBPROCESS_SOURCE, CTYPES_UTIL_SOURCE),
                     "APPLICATION_SOURCE_PATH_INVALID")
            data = base._read_regular(path, 524288, expected_sha256=item["sha256"],
                                     expected_bytes=item["bytes"], image_file=True)
        _require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                 "APPLICATION_SOURCE_PIN_MISMATCH")
        records.append({"path": item["path"], "bytes": len(data), "sha256": item["sha256"]})
    metadata = importlib.import_module("importlib.metadata")
    versions = {name: metadata.version(name) for name in
                ("fastapi", "starlette", "libtmux", "browser-use", "screeninfo")}
    _require(versions == {"fastapi": "0.162.5", "starlette": "1.10.0", "libtmux": "0.62.0",
                         "browser-use": "0.11.13", "screeninfo": "0.8.1"},
             "APPLICATION_DISTRIBUTION_VERSION_MISMATCH")
    return {"contract_sha256": CONTRACT_SHA256, "matched_files": len(records),
            "matched_bytes": sum(item["bytes"] for item in records),
            "manifest_sha256": hashlib.sha256(base._canonical(records)).hexdigest(),
            "installed_versions": versions,
            "complete_import_closure_qualified": False}


class ApplicationGuard(server.ServerEffectGuard):
    """Additional exact startup observations; no successful application stubs."""

    def __init__(self):
        super().__init__()
        self._server_entry_source = None
        self.preimport_stage = {"name": "preimport_source_and_config", "status": "NOT_RUN",
                                "code": "PREVIOUS_STAGE_REQUIRED"}
        self.preimport_provenance = {}
        self._key = None
        self._initial_environment = None
        self._config_raw = None
        self._tmux_frame = self._tmux_command_frame = self._tmux_format_frame = None
        self._tmux_sessions_frame = None
        self._tmux_spawn_frame = self._tmux_spawn_parent_frame = None
        self._tmux_spawn_seen = set()
        self._tmux_format = None
        self._tmux_command_kind = None
        self._tmux_root = None
        self._tmux_socket = None
        self.active_case = None
        self.request_count = 0
        self.api_lifespan_observed = False
        self.provider_calls = 0
        self.secret_resolver_entered = self.secret_resolver_exited = False
        self.dependency_calls = {"session": 0, "workspace": 0, "mint": 0, "delete": 0}
        self._tmux = {
            "source_verified": False, "binary_verified": False, "cleanup_calls": 0,
            "version_queries": 0, "list_queries": 0, "version_result_valid": False,
            "list_result_expected_absence": False, "session_list_empty": False,
            "fresh_socket_directory": False, "socket_absent_after": False,
            "temporary_directory_removed": False, "completed": False, "window_closed": True,
            "new_sessions_requested": False, "raw_results_emitted": False,
            "subprocess_deadline_policy": "shared_probe_and_host_deadlines",
            "posix_spawn_source_verified": False, "posix_spawn_attempts": 0,
            "posix_spawn_children_observed": 0,
        }
        self._display_frame = self._display_library_frame = self._display_ldconfig_frame = None
        self._display_popen_frame = self._display_spawn_frame = self._display_spawn_parent_frame = None
        self._display_devnull_frame = None
        self._display_process = self._display_reader = None
        self._display_devnull_fd = None
        self._display_last_lookup = -1
        self._display_library_name = None
        self._display_spawn_seen = False
        self._display_devnull_seen = False
        self._display_devnull_closed = []
        self._display = {
            "source_verified": False, "binary_verified": False, "loader_cache_verified": False,
            "display_environment_absent": False, "display_device_and_socket_roots_absent": False,
            "devnull_handles_closed": True, "no_monitor_result_observed": False,
            "completed": False, "window_closed": True,
            "display_probe_calls": 0, "library_lookup_calls": 0, "ldconfig_queries": 0,
            "ldconfig_results_observed": 0, "posix_spawn_attempts": 0,
            "posix_spawn_children_observed": 0, "devnull_open_attempts": 0,
            "stdout_read_attempts": 0, "drm_absent_open_attempts": 0, "stdout_bytes_observed": 0,
            "stdout_limit_bytes_per_query": DISPLAY_STDOUT_LIMIT,
            "raw_library_output_emitted": False, "native_ffi_calls_intercepted": False,
            "gpu_or_browser_execution_qualified": False,
        }
        self._browser_logging_module_frame = self._browser_logging_configure_frame = None
        self._browser_logging_cleanup_frame = None
        self._browser_logging_owned_values = {}
        self._browser_logging = {
            "source_verified": False, "module_import_calls": 0, "configure_calls": 0,
            "expected_writes_observed": 0, "final_values_verified": False,
            "owned_values_removed": False, "completed": False, "window_closed": True,
        }

    def bind_entry_source(self):
        self._server_entry_source = super().bind_entry_source()
        raw = base._read_regular(ENTRY_PATH, 196608)
        self.entry_source = {"origin": "probe/application_session_probe.py", "bytes": len(raw),
                             "sha256": hashlib.sha256(raw).hexdigest(),
                             "identity_verified_by_host_not_process": True}
        return dict(self.entry_source)

    def additional_module_origins(self):
        _require(self.entry_source is not None and self._server_entry_source is not None,
                 "EXTENSION_SOURCE_UNBOUND")
        result = {}
        for path, record in ((ENTRY_PATH, self.entry_source), (server.ENTRY_PATH, self._server_entry_source)):
            base._read_regular(path, 196608 if path == ENTRY_PATH else 131072, expected_bytes=record["bytes"], expected_sha256=record["sha256"])
            result[str(path)] = record["sha256"]
        return result

    def before_application_imports(self):
        try:
            _require(not any(name.startswith("openhands.") for name in sys.modules)
                     and self._initial_environment is None, "APPLICATION_IMPORT_ORDER_INVALID")
            pins = server._server_pins(self)
            app_pins = _application_pins()
            self._tmux["source_verified"] = self._tmux["binary_verified"] = True
            self._tmux["posix_spawn_source_verified"] = True
            self._display["source_verified"] = self._display["binary_verified"] = True
            self._display["loader_cache_verified"] = True
            self._browser_logging["source_verified"] = True
            _require(CONFIG_ENV not in os.environ and SESSION_ENV not in os.environ
                     and "SESSION_API_KEY" not in os.environ and "TMUX_TMPDIR" not in os.environ
                     and not APP_CONFIG_PATH.exists() and not APP_ROOT.exists(),
                     "APPLICATION_STATE_NOT_FRESH")
            self._initial_environment = dict(os.environ)
            self._key = secrets.token_urlsafe(32)
            self._config_raw = base._canonical(APP_CONFIG)
            _require(self._key.encode("ascii") not in self._config_raw, "APPLICATION_CONFIG_SECRET_INVALID")
            with APP_CONFIG_PATH.open("xb") as stream:
                stream.write(self._config_raw)
            APP_CONFIG_PATH.chmod(0o600)
            APP_ROOT.mkdir(mode=0o700)
            os.environ[CONFIG_ENV] = str(APP_CONFIG_PATH)
            os.environ[SESSION_ENV] = self._key
            self.preimport_provenance = {"server_source_pins": pins, "application_source_pins": app_pins}
            self.preimport_stage.update(status="PASS", code="COMPLETED")
        except BaseException as exc:
            self.preimport_stage.update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                                       code=_error_code(exc, "APPLICATION_PREIMPORT_FAILED"),
                                       **base._safe_failure(exc))
            raise

    def _path(self, value, write=False):
        if not write and isinstance(value, (str, bytes, os.PathLike)) and os.fsdecode(value) in (
                str(TMUX_PATH), str(LDCONFIG_PATH), str(LDCONFIG_RESOLVED_PATH), str(LOADER_CACHE_PATH)):
            return
        super()._path(value, write=write)

    def _check_display_boundaries(self):
        self._check_tmux_environment()
        forbidden = ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET", "XDG_RUNTIME_DIR",
                     "DBUS_SESSION_BUS_ADDRESS", "LD_PRELOAD", "LD_LIBRARY_PATH")
        if any(name in os.environ for name in forbidden):
            self.deny("DISPLAY_ENVIRONMENT_UNQUALIFIED")
        roots = (DISPLAY_DEVICE_ROOT, DISPLAY_SOCKET_ROOT)
        if not (type(base._IMAGE_MOUNTS) is dict and all(_path_is_absent(path) for path in roots)
                and not any(mount == str(path) or mount.startswith(str(path) + "/")
                            for path in roots for mount in base._IMAGE_MOUNTS)):
            self.deny("DISPLAY_DEVICE_BOUNDARY_UNQUALIFIED")
        self._display["display_environment_absent"] = True
        self._display["display_device_and_socket_roots_absent"] = True

    def enter_display_probe(self, frame):
        parent = frame.f_back
        if not (self.active and self.stage == "lifespan_startup"
                and self._display["source_verified"] and self._display["binary_verified"]
                and self._display["loader_cache_verified"] and self._display["display_probe_calls"] == 0
                and self._display_frame is None and self._tmux["completed"]
                and server._frame_is(frame, "browser_use.browser.profile", "get_display_size",
                                     DISPLAY_PROFILE_SOURCE, 200)
                and server._frame_is(parent, "browser_use.browser.profile", "detect_display_configuration",
                                     DISPLAY_PROFILE_SOURCE, 1167)
                and server._frame_is(parent.f_back, "browser_use.browser.profile", "model_post_init",
                                     DISPLAY_PROFILE_SOURCE, 797)):
            self.deny("DISPLAY_PROBE_CALLER_DENIED")
        self._check_display_boundaries()
        self._display_frame = frame
        self._display.update(display_probe_calls=1, window_closed=False)

    def leave_display_probe(self, frame, result):
        self._display["window_closed"] = True
        if not (frame is self._display_frame and result is None and not self.counts
                and self._display_library_frame is None and self._display_ldconfig_frame is None
                and self._display_process is None):
            self.deny("DISPLAY_RESULT_UNQUALIFIED")
        self._check_display_boundaries()
        self._display["no_monitor_result_observed"] = True
        self._display_frame = None

    def enter_display_library(self, frame):
        parent = frame.f_back
        match = None
        for index, (module, firstline, callline, library) in enumerate(DISPLAY_LOOKUPS):
            if (frame.f_locals.get("name") == library
                    and server._frame_is(parent, "screeninfo.enumerators." + module, "enumerate_monitors",
                                         SCREENINFO_ROOT + "enumerators/" + module + ".py", firstline)
                    and parent.f_lineno == callline):
                match = index
                break
        if not (self.active and self.stage == "lifespan_startup" and server._in_stack(self._display_frame)
                and self._display["source_verified"] and self._display_library_frame is None
                and server._frame_is(frame, "screeninfo.util", "load_library", SCREENINFO_ROOT + "util.py", 7)
                and match is not None and match > self._display_last_lookup
                and self._display["library_lookup_calls"] < 5):
            self.deny("DISPLAY_LIBRARY_CALLER_DENIED")
        self._check_display_boundaries()
        self._display_last_lookup = match
        self._display_library_name = frame.f_locals["name"]
        self._display_library_frame = frame
        self._display["library_lookup_calls"] += 1

    def leave_display_library(self, frame):
        if not (frame is self._display_library_frame and self._display_ldconfig_frame is None
                and self._display_process is None and not self.counts):
            self.deny("DISPLAY_LIBRARY_RESULT_UNQUALIFIED")
        self._display_library_frame = None
        self._display_library_name = None

    def enter_ldconfig(self, frame):
        parent = frame.f_back
        if not (self.active and self.stage == "lifespan_startup"
                and server._in_stack(self._display_frame) and server._in_stack(self._display_library_frame)
                and self._display_ldconfig_frame is None
                and server._frame_is(frame, "ctypes.util", "_findSoname_ldconfig", CTYPES_UTIL_SOURCE, 282)
                and server._frame_is(parent, "ctypes.util", "find_library", CTYPES_UTIL_SOURCE, 338)
                and parent.f_back is self._display_library_frame
                and frame.f_locals.get("name") == parent.f_locals.get("name") == self._display_library_name):
            self.deny("DISPLAY_LDCONFIG_CALLER_DENIED")
        self._display_ldconfig_frame = frame
        self._display_spawn_seen = self._display_devnull_seen = False
        self._display_devnull_fd = None

    def enter_display_popen(self, frame):
        values = frame.f_locals
        if not (self.active and self.stage == "lifespan_startup"
                and server._in_stack(self._display_frame) and server._in_stack(self._display_library_frame)
                and frame.f_back is self._display_ldconfig_frame and self._display_popen_frame is None
                and server._frame_is(frame, "subprocess", "__init__", SUBPROCESS_SOURCE, 817)
                and values.get("args") == [str(LDCONFIG_PATH), "-p"]
                and values.get("env") == LDCONFIG_ENVIRONMENT and type(values.get("env")) is dict
                and values.get("stdin") == -3 and values.get("stderr") == -3 and values.get("stdout") == -1
                and values.get("cwd") is None and values.get("executable") is None
                and values.get("shell") is False and values.get("preexec_fn") is None
                and values.get("close_fds") is True and values.get("pass_fds") == ()
                and values.get("start_new_session") is False and values.get("process_group") is None
                and all(values.get(key) is None for key in
                        ("user", "group", "extra_groups", "text", "encoding", "errors", "universal_newlines", "startupinfo"))
                and values.get("creationflags") == 0 and values.get("umask") == -1
                and values.get("bufsize") == -1 and values.get("pipesize") == -1
                and values.get("restore_signals") is True and self._display_process is None):
            self.deny("DISPLAY_POPEN_ARGUMENTS_DENIED")
        self._check_display_boundaries()
        self._display_popen_frame = frame
        self._display_process = values["self"]

    def enter_display_devnull(self, frame):
        parent = frame.f_back
        if not (self.active and self.stage == "lifespan_startup"
                and server._in_stack(self._display_popen_frame) and server._in_stack(self._display_ldconfig_frame)
                and server._frame_is(frame, "subprocess", "_get_devnull", SUBPROCESS_SOURCE, 1148)
                and server._frame_is(parent, "subprocess", "_get_handles", SUBPROCESS_SOURCE, 1723)
                and parent.f_back is self._display_popen_frame
                and frame.f_locals.get("self") is parent.f_locals.get("self") is self._display_process
                and self._display_devnull_frame is None):
            self.deny("DISPLAY_DEVNULL_CALLER_DENIED")
        self._display_devnull_frame = frame

    def track_display_devnull_open(self, args):
        if not (self.active and self.stage == "lifespan_startup"
                and server._in_stack(self._display_devnull_frame)
                and server._in_stack(self._display_popen_frame) and server._in_stack(self._display_ldconfig_frame)
                and not self._display_devnull_seen and len(args) == 3 and args[0] == "/dev/null"
                and args[1] is None and type(args[2]) is int
                and args[2] & ~getattr(os, "O_CLOEXEC", 0) == os.O_RDWR):
            self.deny("DISPLAY_DEVNULL_OPEN_DENIED")
        info = os.lstat("/dev/null")
        if not (stat.S_ISCHR(info.st_mode) and os.major(info.st_rdev) == 1 and os.minor(info.st_rdev) == 3
                and os.path.realpath("/dev/null") == "/dev/null"):
            self.deny("DISPLAY_DEVNULL_DEVICE_UNQUALIFIED")
        self._display_devnull_seen = True
        self._display["devnull_open_attempts"] += 1
        self._display["devnull_handles_closed"] = False

    def leave_display_devnull(self, frame, result):
        if not (frame is self._display_devnull_frame and self._display_devnull_seen
                and type(result) is int and result > 2 and self._display_process._devnull == result
                and (self._display_devnull_fd is None or result == self._display_devnull_fd)):
            self.deny("DISPLAY_DEVNULL_RESULT_INVALID")
        info, wanted = os.fstat(result), os.lstat("/dev/null")
        if not (stat.S_ISCHR(info.st_mode) and info.st_dev == wanted.st_dev and info.st_ino == wanted.st_ino
                and info.st_rdev == wanted.st_rdev and os.major(info.st_rdev) == 1 and os.minor(info.st_rdev) == 3):
            self.deny("DISPLAY_DEVNULL_IDENTITY_INVALID")
        self._display_devnull_fd = result
        self._display_devnull_frame = None

    def track_display_process(self, args):
        if not (self.active and self.stage == "lifespan_startup"
                and server._in_stack(self._display_popen_frame) and server._in_stack(self._display_ldconfig_frame)
                and server._in_stack(self._display_frame) and self._display_devnull_fd is not None
                and len(args) == 4 and args[0] == str(LDCONFIG_PATH)
                and type(args[1]) is list and args[1] == [str(LDCONFIG_PATH), "-p"]
                and args[2] is None and type(args[3]) is dict and args[3] == LDCONFIG_ENVIRONMENT
                and self._display["ldconfig_queries"] == self._display["library_lookup_calls"] - 1
                and self._display["ldconfig_queries"] < 5):
            self.deny("DISPLAY_PROCESS_DENIED")
        self._check_display_boundaries()
        self._display["ldconfig_queries"] += 1

    def enter_display_spawn(self, frame):
        parent = frame.f_back
        wanted = [str(LDCONFIG_PATH), "-p"]
        if not (self.active and self.stage == "lifespan_startup" and self._display["source_verified"]
                and server._in_stack(self._display_popen_frame) and server._in_stack(self._display_ldconfig_frame)
                and self._display_spawn_frame is None and not self._display_spawn_seen
                and server._frame_is(frame, "subprocess", "_posix_spawn", SUBPROCESS_SOURCE, 1787)
                and server._frame_is(parent, "subprocess", "_execute_child", SUBPROCESS_SOURCE, 1827)
                and parent.f_back is self._display_popen_frame
                and frame.f_locals.get("self") is parent.f_locals.get("self") is self._display_process
                and frame.f_locals.get("args") == parent.f_locals.get("args") == wanted
                and frame.f_locals.get("executable") == parent.f_locals.get("executable") == str(LDCONFIG_PATH)
                and type(frame.f_locals.get("env")) is dict and type(parent.f_locals.get("env")) is dict
                and frame.f_locals.get("env") == parent.f_locals.get("env") == LDCONFIG_ENVIRONMENT
                and parent.f_locals.get("cwd") is None and parent.f_locals.get("preexec_fn") is None
                and parent.f_locals.get("pass_fds") == () and parent.f_locals.get("shell") is False
                and parent.f_locals.get("start_new_session") is False and parent.f_locals.get("process_group") == -1
                and all(parent.f_locals.get(key) is None for key in ("gid", "gids", "uid"))
                and parent.f_locals.get("umask") == -1 and frame.f_locals.get("restore_signals") is True
                and frame.f_locals.get("close_fds") is True
                and frame.f_locals.get("p2cread") == frame.f_locals.get("errwrite") == self._display_devnull_fd
                and frame.f_locals.get("p2cwrite") == frame.f_locals.get("errread") == -1
                and self._display["ldconfig_queries"] == self._display["posix_spawn_attempts"] + 1):
            self.deny("DISPLAY_SPAWN_CALLER_DENIED")
        self._check_display_boundaries()
        self._display_spawn_frame, self._display_spawn_parent_frame = frame, parent

    def track_display_spawn(self, args):
        if not (self.active and self.stage == "lifespan_startup" and server._in_stack(self._display_spawn_frame)
                and server._in_stack(self._display_spawn_parent_frame) and server._in_stack(self._display_popen_frame)
                and server._in_stack(self._display_ldconfig_frame) and not self._display_spawn_seen
                and len(args) == 3 and args[0] == str(LDCONFIG_PATH) and type(args[1]) is list
                and args[1] == [str(LDCONFIG_PATH), "-p"] and type(args[2]) is dict
                and args[2] == LDCONFIG_ENVIRONMENT and self._display["posix_spawn_attempts"] < 5):
            self.deny("DISPLAY_SPAWN_PROCESS_DENIED")
        self._check_display_boundaries()
        self._display_spawn_seen = True
        self._display["posix_spawn_attempts"] += 1

    def leave_display_spawn(self, frame, result):
        instance = frame.f_locals.get("self")
        if not (frame is self._display_spawn_frame and result is None and self._display_spawn_seen
                and instance is self._display_process and type(getattr(instance, "pid", None)) is int
                and instance.pid > 0 and instance._child_created is True
                and self._display["posix_spawn_children_observed"] + 1 == self._display["posix_spawn_attempts"]):
            self.deny("DISPLAY_SPAWN_RESULT_INVALID")
        self._display["posix_spawn_children_observed"] += 1
        self._display_spawn_frame = self._display_spawn_parent_frame = None

    def leave_display_popen(self, frame, result):
        instance = frame.f_locals.get("self")
        if not (frame is self._display_popen_frame and result is None and instance is self._display_process
                and instance._child_created is True and self._display_spawn_seen
                and isinstance(instance.stdout, io.BufferedReader) and not instance.stdout.closed
                and stat.S_ISFIFO(os.fstat(instance.stdout.fileno()).st_mode)
                and instance.stdin is None and instance.stderr is None and self._display_devnull_fd is not None):
            self.deny("DISPLAY_POPEN_RESULT_INVALID")
        try:
            os.fstat(self._display_devnull_fd)
        except OSError as exc:
            if exc.errno != 9:
                self.deny("DISPLAY_DEVNULL_CLOSURE_UNQUALIFIED")
        else:
            self.deny("DISPLAY_DEVNULL_LEFT_OPEN")
        self._display_devnull_closed.append(True)
        self._display["devnull_handles_closed"] = True
        self._display_reader = _BoundedDisplayReader(self, instance, instance.stdout)
        instance.stdout = self._display_reader
        self._display_popen_frame = None

    def leave_ldconfig(self, frame, result):
        instance, reader = self._display_process, self._display_reader
        if not (frame is self._display_ldconfig_frame and instance is not None and reader is not None
                and type(result) is str and re.fullmatch(r"lib(?:X11|Xrandr|Xinerama|drm)\.so(?:\.[0-9]+)*", result)
                and result.startswith("lib" + self._display_library_name + ".so")
                and type(instance.returncode) is int and instance.returncode == 0
                and instance.stdout is reader and reader._read and reader.closed
                and self._display["devnull_handles_closed"] and not self.counts
                and self._display["ldconfig_results_observed"] + 1 == self._display["ldconfig_queries"]):
            self.deny("DISPLAY_LDCONFIG_RESULT_INVALID")
        self._display["ldconfig_results_observed"] += 1
        self._display_process = self._display_reader = None
        self._display_ldconfig_frame = None
        self._display_devnull_fd = None

    def track_display_drm_open(self, args):
        frame = sys._getframe(1)
        while frame is not None and not server._frame_is(frame, "screeninfo.enumerators.drm",
                "enumerate_monitors", SCREENINFO_ROOT + "enumerators/drm.py", 7):
            frame = frame.f_back
        index = self._display["drm_absent_open_attempts"]
        wanted = str(DISPLAY_DEVICE_ROOT / ("card" + str(index)))
        if not (self.active and self.stage == "lifespan_startup" and server._in_stack(self._display_frame)
                and frame is not None and index < 16 and frame.f_locals.get("card_no") == index
                and frame.f_locals.get("card_path") == wanted and len(args) == 3
                and args[0] == wanted and args[1] is None and type(args[2]) is int
                and args[2] & ~getattr(os, "O_CLOEXEC", 0) == os.O_RDONLY
                and self._display_last_lookup == 4 and self._display_library_frame is None):
            self.deny("DISPLAY_DRM_OPEN_DENIED")
        self._check_display_boundaries()
        self._display["drm_absent_open_attempts"] += 1
        # Returning admits the unchanged os.open. The absent parent makes the
        # genuine kernel operation fail; no result or OSError is synthesized.

    def finish_display_discovery(self):
        self._check_display_boundaries()
        module = sys.modules.get("browser_use.browser.profile")
        info = module.get_display_size.cache_info() if module is not None else None
        count = self._display["ldconfig_queries"]
        if not (self._display["display_probe_calls"] == 1 and self._display["no_monitor_result_observed"]
                and self._display["window_closed"] and self._display_frame is None
                and info is not None and info.misses == 1 and info.currsize == 1
                and 1 <= count <= 5 and all(self._display[key] == count for key in (
                    "library_lookup_calls", "ldconfig_results_observed", "posix_spawn_attempts",
                    "posix_spawn_children_observed", "devnull_open_attempts", "stdout_read_attempts"))
                and self._display["stdout_bytes_observed"] <= count * DISPLAY_STDOUT_LIMIT
                and self._display["drm_absent_open_attempts"] == 16
                and self._display["devnull_handles_closed"] and len(self._display_devnull_closed) == count
                and not self.counts):
            self.deny("DISPLAY_DISCOVERY_INCOMPLETE")
        self._display["completed"] = True

    def close_display_window(self):
        self._display["window_closed"] = True
        self._display_frame = None
        if self.counts:
            self._display["completed"] = self._display["no_monitor_result_observed"] = False

    def enter_browser_logging_import(self, frame):
        parent = frame.f_back
        while parent is not None and not server._frame_is(parent,
                "openhands.tools.browser_use.logging_fix", "<module>", BROWSER_LOGGING_FIX_SOURCE, 1):
            parent = parent.f_back
        if not (self.active and self.stage == "lifespan_startup"
                and self._browser_logging["source_verified"] and self._browser_logging["module_import_calls"] == 0
                and self._browser_logging_module_frame is None and parent is not None
                and server._frame_is(frame, "browser_use.mcp.server", "<module>", BROWSER_MCP_SOURCE, 1)
                and self._display["no_monitor_result_observed"] and self._display["window_closed"]
                and self._initial_environment is not None
                and all(name not in self._initial_environment and name not in os.environ
                        for name in BROWSER_LOGGING_VALUES)):
            self.deny("BROWSER_LOGGING_IMPORT_DENIED")
        self._check_tmux_environment()
        self._browser_logging_module_frame = frame
        self._browser_logging.update(module_import_calls=1, window_closed=False)

    def enter_browser_logging_configure(self, frame):
        if not (self.active and self.stage == "lifespan_startup" and self._browser_logging["source_verified"]
                and self._browser_logging["configure_calls"] == 0
                and self._browser_logging["expected_writes_observed"] == 2
                and server._in_stack(self._browser_logging_module_frame)
                and frame.f_back is self._browser_logging_module_frame and frame.f_back.f_lineno == 87
                and server._frame_is(frame, "browser_use.mcp.server", "_configure_mcp_server_logging",
                                     BROWSER_MCP_SOURCE, 61)):
            self.deny("BROWSER_LOGGING_CONFIGURE_DENIED")
        self._check_tmux_environment()
        self._browser_logging_configure_frame = frame
        self._browser_logging["configure_calls"] = 1

    def track_browser_logging_write(self, args):
        index = self._browser_logging["expected_writes_observed"]
        caller = _browser_logging_caller()
        if not (self.active and self.stage == "lifespan_startup" and self._browser_logging["source_verified"]
                and not self._browser_logging["window_closed"] and 0 <= index < 4
                and server._in_stack(self._browser_logging_module_frame) and len(args) == 2
                and type(args[0]) is bytes and type(args[1]) is bytes):
            self.deny("BROWSER_LOGGING_WRITE_DENIED")
        name, value, line = BROWSER_LOGGING_WRITES[index]
        expected_frame = self._browser_logging_module_frame if index < 2 else self._browser_logging_configure_frame
        if not (caller is expected_frame and caller is not None and caller.f_lineno == line
                and (index < 2 or server._in_stack(self._browser_logging_configure_frame))
                and args == (name.encode("ascii"), value.encode("ascii"))
                and name not in self._initial_environment):
            self.deny("BROWSER_LOGGING_WRITE_DENIED")
        # putenv's audit event precedes the real environment update. The exact
        # source return checks below verify it actually completed; no mutation
        # or successful result is synthesized by this observation.
        previous = self._browser_logging_owned_values.get(name)
        if (previous is None and name in os.environ) or (
                previous is not None and os.environ.get(name) != previous):
            self.deny("BROWSER_LOGGING_OWNERSHIP_INVALID")
        self._browser_logging_owned_values[name] = value
        self._browser_logging["expected_writes_observed"] += 1

    def leave_browser_logging_configure(self, frame, result):
        if not (frame is self._browser_logging_configure_frame and result is None
                and self._browser_logging["expected_writes_observed"] == 4
                and self._browser_logging_owned_values == BROWSER_LOGGING_VALUES
                and all(os.environ.get(name) == value for name, value in BROWSER_LOGGING_VALUES.items())):
            self.deny("BROWSER_LOGGING_RESULT_INVALID")
        self._check_tmux_environment()
        self._browser_logging_configure_frame = None

    def leave_browser_logging_import(self, frame, result):
        self._browser_logging["window_closed"] = True
        if not (frame is self._browser_logging_module_frame and result is None
                and self._browser_logging["configure_calls"] == 1
                and self._browser_logging["expected_writes_observed"] == 4
                and self._browser_logging_configure_frame is None
                and self._browser_logging_owned_values == BROWSER_LOGGING_VALUES
                and all(os.environ.get(name) == value for name, value in BROWSER_LOGGING_VALUES.items())
                and not self.counts):
            self.deny("BROWSER_LOGGING_RESULT_INVALID")
        self._check_tmux_environment()
        self._browser_logging["final_values_verified"] = True
        self._browser_logging_module_frame = None

    def restore_browser_logging_environment(self):
        for name in BROWSER_LOGGING_VALUES:
            if (name in self._initial_environment or
                    (name in os.environ and (name not in self._browser_logging_owned_values
                     or os.environ[name] != self._browser_logging_owned_values[name])) or
                    (name in self._browser_logging_owned_values and name not in os.environ)):
                self.deny("BROWSER_LOGGING_CLEANUP_OWNERSHIP_INVALID")
        self._browser_logging_cleanup_frame = sys._getframe()
        try:
            for name in tuple(self._browser_logging_owned_values):
                del os.environ[name]
                del self._browser_logging_owned_values[name]
        finally:
            self._browser_logging_cleanup_frame = None
        self._browser_logging["owned_values_removed"] = all(name not in os.environ for name in BROWSER_LOGGING_VALUES)
        self._browser_logging["window_closed"] = True
        self._browser_logging_module_frame = self._browser_logging_configure_frame = None
        self._browser_logging["completed"] = bool(
            self._browser_logging["source_verified"] and self._browser_logging["module_import_calls"] == 1
            and self._browser_logging["configure_calls"] == 1 and self._browser_logging["expected_writes_observed"] == 4
            and self._browser_logging["final_values_verified"] and self._browser_logging["owned_values_removed"]
            and not self.counts)

    def enter_tmux_cleanup(self, frame):
        if not (self.active and self.stage == "lifespan_startup" and self._tmux["source_verified"]
                and self._tmux["binary_verified"] and self._tmux["cleanup_calls"] == 0
                and server._frame_is(frame, "openhands.agent_server.api", "_cleanup_stale_tmux_sessions",
                                     API_SOURCE, 243)
                and server._frame_is(frame.f_back, "openhands.agent_server.api", "api_lifespan", API_SOURCE, 302)):
            self.deny("TMUX_CLEANUP_CALLER_DENIED")
        expected = Path("/pilot/tmp") / ("openhands-agent-server-" + str(os.getpid()))
        if os.environ.get("TMUX_TMPDIR") != str(expected) or expected.resolve() != expected:
            self.deny("TMUX_DIRECTORY_INVALID")
        info = expected.lstat()
        if not (stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
                and info.st_uid == os.getuid() and not list(expected.iterdir())):
            self.deny("TMUX_DIRECTORY_NOT_FRESH")
        self._tmux_root = expected
        self._tmux_socket = expected / ("tmux-" + str(os.getuid())) / "openhands"
        self._tmux_frame = frame
        self._tmux.update(cleanup_calls=1, fresh_socket_directory=True, window_closed=False)

    def enter_tmux_command(self, frame):
        if not (self.active and self.stage == "lifespan_startup" and server._in_stack(self._tmux_frame)
                and self._tmux_command_frame is None
                and server._frame_is(frame, "libtmux.common", "__init__", LIBTMUX_ROOT + "common.py", 312)):
            self.deny("TMUX_COMMAND_CALLER_DENIED")
        args = frame.f_locals.get("args")
        parent = frame.f_back
        if (args == ("-V",) and self._tmux["version_queries"] == 0
                and server._frame_is(parent, "libtmux.common", "_query_version", LIBTMUX_ROOT + "common.py", 400)):
            self._tmux_command_kind = "version"
        elif (args == ("-Lopenhands", "list-sessions", "-F" + (self._tmux_format or ""))
              and self._tmux_format and self._tmux["version_result_valid"]
              and self._tmux["list_queries"] == 0
              and server._frame_is(parent, "libtmux.neo", "fetch_objs", LIBTMUX_ROOT + "neo.py", 661)):
            self._tmux_command_kind = "list"
        else:
            self.deny("TMUX_COMMAND_ARGUMENTS_DENIED")
        self._tmux_command_frame = frame

    def _check_tmux_environment(self):
        expected_environment = dict(base.ENVIRONMENT)
        expected_environment.update({CONFIG_ENV: str(APP_CONFIG_PATH), SESSION_ENV: self._key,
                                     "TMUX_TMPDIR": str(self._tmux_root)})
        expected_environment.update(self._browser_logging_owned_values)
        if dict(os.environ) != expected_environment:
            self.deny("TMUX_ENVIRONMENT_UNQUALIFIED")

    def track_tmux_process(self, args):
        self._check_tmux_environment()
        kind = self._tmux_command_kind
        wanted = [str(TMUX_PATH), "-V"] if kind == "version" else [
            str(TMUX_PATH), "-Lopenhands", "list-sessions", "-F" + (self._tmux_format or "")]
        if not (self.active and self.stage == "lifespan_startup" and server._in_stack(self._tmux_frame)
                and server._in_stack(self._tmux_command_frame) and kind in ("version", "list")
                and len(args) == 4 and args[0] == str(TMUX_PATH) and type(args[1]) is list
                and args[1] == wanted and args[2] is None and args[3] is None
                and self._tmux[kind + "_queries"] == 0):
            self.deny("TMUX_PROCESS_DENIED")
        self._tmux[kind + "_queries"] = 1

    def enter_tmux_spawn(self, frame):
        parent = frame.f_back
        kind = self._tmux_command_kind
        wanted = [str(TMUX_PATH), "-V"] if kind == "version" else [
            str(TMUX_PATH), "-Lopenhands", "list-sessions", "-F" + (self._tmux_format or "")]
        if not (self.active and self.stage == "lifespan_startup"
                and self._tmux["posix_spawn_source_verified"]
                and server._in_stack(self._tmux_frame) and server._in_stack(self._tmux_command_frame)
                and self._tmux_spawn_frame is None and kind in ("version", "list")
                and self._tmux[kind + "_queries"] == 1 and kind not in self._tmux_spawn_seen
                and server._frame_is(frame, "subprocess", "_posix_spawn", SUBPROCESS_SOURCE, 1787)
                and server._frame_is(parent, "subprocess", "_execute_child", SUBPROCESS_SOURCE, 1827)
                and frame.f_locals.get("self") is parent.f_locals.get("self")
                and frame.f_locals.get("args") == wanted and parent.f_locals.get("args") == wanted
                and frame.f_locals.get("executable") == str(TMUX_PATH)
                and parent.f_locals.get("executable") == str(TMUX_PATH)
                and frame.f_locals.get("env") is None and parent.f_locals.get("env") is None
                and parent.f_locals.get("cwd") is None and parent.f_locals.get("preexec_fn") is None
                and parent.f_locals.get("pass_fds") == () and parent.f_locals.get("shell") is False
                and parent.f_locals.get("start_new_session") is False
                and parent.f_locals.get("process_group") == -1
                and parent.f_locals.get("gid") is None and parent.f_locals.get("gids") is None
                and parent.f_locals.get("uid") is None and parent.f_locals.get("umask") == -1
                and frame.f_locals.get("restore_signals") is True
                and frame.f_locals.get("close_fds") is True):
            self.deny("TMUX_SPAWN_CALLER_DENIED")
        self._check_tmux_environment()
        self._tmux_spawn_frame, self._tmux_spawn_parent_frame = frame, parent

    def track_tmux_spawn(self, args):
        self._check_tmux_environment()
        kind = self._tmux_command_kind
        wanted = [str(TMUX_PATH), "-V"] if kind == "version" else [
            str(TMUX_PATH), "-Lopenhands", "list-sessions", "-F" + (self._tmux_format or "")]
        if not (self.active and self.stage == "lifespan_startup"
                and self._tmux["posix_spawn_source_verified"]
                and server._in_stack(self._tmux_frame) and server._in_stack(self._tmux_command_frame)
                and server._in_stack(self._tmux_spawn_frame) and server._in_stack(self._tmux_spawn_parent_frame)
                and kind in ("version", "list") and kind not in self._tmux_spawn_seen
                and self._tmux[kind + "_queries"] == 1 and self._tmux["posix_spawn_attempts"] < 2
                and len(args) == 3 and args[0] == str(TMUX_PATH)
                and type(args[1]) is list and args[1] == wanted and args[2] is None):
            self.deny("TMUX_SPAWN_PROCESS_DENIED")
        self._tmux_spawn_seen.add(kind)
        self._tmux["posix_spawn_attempts"] += 1

    def leave_tmux_spawn(self, frame, result):
        instance = frame.f_locals.get("self")
        if not (frame is self._tmux_spawn_frame and result is None
                and self._tmux_command_kind in self._tmux_spawn_seen
                and instance is not None and type(getattr(instance, "pid", None)) is int
                and instance.pid > 0 and getattr(instance, "_child_created", None) is True
                and self._tmux["posix_spawn_children_observed"] < self._tmux["posix_spawn_attempts"]):
            self.deny("TMUX_SPAWN_RESULT_INVALID")
        self._tmux["posix_spawn_children_observed"] += 1
        self._tmux_spawn_frame = self._tmux_spawn_parent_frame = None

    def leave_tmux_command(self, frame):
        instance = frame.f_locals.get("self")
        kind = self._tmux_command_kind
        if not (frame is self._tmux_command_frame and instance is not None
                and type(getattr(instance, "returncode", None)) is int
                and type(getattr(instance, "stdout", None)) is list
                and type(getattr(instance, "stderr", None)) is list):
            self.deny("TMUX_RESULT_INVALID")
        if kind == "version":
            valid = (self._tmux["version_queries"] == 1 and instance.returncode == 0
                     and instance.stderr == [] and len(instance.stdout) == 1
                     and type(instance.stdout[0]) is str and len(instance.stdout[0]) <= 128
                     and re.fullmatch(r"tmux [0-9]+\.[0-9]+[a-z]?", instance.stdout[0]) is not None)
            if not valid:
                self.deny("TMUX_VERSION_RESULT_INVALID")
            self._tmux["version_result_valid"] = True
        else:
            expected_errors = {
                "error connecting to " + str(self._tmux_socket) + " (No such file or directory)",
                "no server running on " + str(self._tmux_socket),
            }
            if not (kind == "list" and self._tmux["list_queries"] == 1 and instance.returncode == 1
                    and instance.stdout == [] and len(instance.stderr) == 1
                    and instance.stderr[0] in expected_errors
                    and not os.path.lexists(self._tmux_socket)):
                self.deny("TMUX_LIST_RESULT_INVALID")
            self._tmux["list_result_expected_absence"] = True
        self._tmux_command_frame = None
        self._tmux_command_kind = None

    def leave_tmux_cleanup(self, frame, result):
        self._tmux["window_closed"] = True
        absent = self._tmux_socket is not None and not os.path.lexists(self._tmux_socket)
        self._tmux["socket_absent_after"] = absent
        if not (frame is self._tmux_frame and result is None and absent
                and self._tmux["version_result_valid"] and self._tmux["list_result_expected_absence"]
                and self._tmux["session_list_empty"]
                and self._tmux["posix_spawn_attempts"] == self._tmux["posix_spawn_children_observed"] == 2
                and not self.counts):
            self.deny("TMUX_CLEANUP_UNQUALIFIED")
        self._tmux["completed"] = True
        self._tmux_frame = None

    def enter_git_validation(self, frame):
        if not (self.stage == "auth_and_no_message_requests" and self.active_case == "create_valid_header"):
            self.deny("APPLICATION_GIT_CALLER_DENIED")
        previous = self.stage
        try:
            self.stage = "server_factory"
            return super().enter_git_validation(frame)
        finally:
            self.stage = previous

    def track_git_process(self, args):
        if not (self.stage == "auth_and_no_message_requests" and self.active_case == "create_valid_header"):
            self.deny("APPLICATION_GIT_PROCESS_DENIED")
        previous = self.stage
        try:
            self.stage = "server_factory"
            return super().track_git_process(args)
        finally:
            self.stage = previous

    def audit(self, event, args):
        if self.active and event in ("os.putenv", "os.unsetenv") and args and args[0] in (
                "BROWSER_USE_LOGGING_LEVEL", "BROWSER_USE_SETUP_LOGGING",
                b"BROWSER_USE_LOGGING_LEVEL", b"BROWSER_USE_SETUP_LOGGING"):
            if event == "os.putenv":
                self.track_browser_logging_write(args)
            else:
                if not (len(args) == 1 and type(args[0]) is bytes
                        and self._browser_logging_cleanup_frame is not None
                        and server._in_stack(self._browser_logging_cleanup_frame)
                        and args[0].decode("ascii") in self._browser_logging_owned_values):
                    self.deny("BROWSER_LOGGING_REMOVAL_DENIED")
            return
        if self.active and event == "open" and self._display_popen_frame is not None and args[0] == "/dev/null":
            self.track_display_devnull_open(args)
            return
        if (self.active and event == "open" and self._display_frame is not None
                and isinstance(args[0], str) and args[0].startswith(str(DISPLAY_DEVICE_ROOT) + "/")):
            self.track_display_drm_open(args)
            return
        if self.active and event == "os.posix_spawn" and self._display_spawn_frame is not None:
            self.track_display_spawn(args)
            return
        if self.active and event == "subprocess.Popen" and self._display_popen_frame is not None:
            self.track_display_process(args)
            return
        if self.active and event == "os.posix_spawn" and self._tmux_spawn_frame is not None:
            self.track_tmux_spawn(args)
            return
        if self.active and event == "subprocess.Popen" and self._tmux_command_frame is not None:
            self.track_tmux_process(args)
            return
        super().audit(event, args)

    def profile(self, frame, event, arg):
        if event not in ("call", "return"):
            # Both inherited implementations ignore C events. Keep this hot
            # path equally inert without two redundant Python dispatches.
            return
        if self.active and event == "return" and not self._browser_logging["window_closed"]:
            if frame is self._browser_logging_configure_frame:
                self.leave_browser_logging_configure(frame, arg)
                return super().profile(frame, event, arg)
            if frame is self._browser_logging_module_frame:
                self.leave_browser_logging_import(frame, arg)
                return super().profile(frame, event, arg)
        if self.active and event == "return" and not self._display["window_closed"]:
            if frame is self._display_devnull_frame:
                self.leave_display_devnull(frame, arg)
                return super().profile(frame, event, arg)
            if frame is self._display_spawn_frame:
                self.leave_display_spawn(frame, arg)
                return super().profile(frame, event, arg)
            if frame is self._display_popen_frame:
                self.leave_display_popen(frame, arg)
                return super().profile(frame, event, arg)
            if frame is self._display_ldconfig_frame:
                self.leave_ldconfig(frame, arg)
                return super().profile(frame, event, arg)
            if frame is self._display_library_frame:
                self.leave_display_library(frame)
                return super().profile(frame, event, arg)
            if frame is self._display_frame:
                self.leave_display_probe(frame, arg)
                return super().profile(frame, event, arg)
        if (event == "return" and frame is not self._tmux_frame and frame is not self._tmux_command_frame
                and frame is not self._tmux_format_frame and frame is not self._tmux_sessions_frame
                and frame is not self._tmux_spawn_frame):
            return super().profile(frame, event, arg)
        if self.active:
            module, name = frame.f_globals.get("__name__", ""), frame.f_code.co_name
            if event == "call":
                if module == "browser_use.mcp.server" and name == "<module>":
                    self.enter_browser_logging_import(frame)
                elif module == "browser_use.mcp.server" and name == "_configure_mcp_server_logging":
                    self.enter_browser_logging_configure(frame)
                elif module == "browser_use.browser.profile" and name == "get_display_size":
                    self.enter_display_probe(frame)
                elif module == "screeninfo.util" and name == "load_library":
                    self.enter_display_library(frame)
                elif module == "ctypes.util" and name == "_findSoname_ldconfig":
                    self.enter_ldconfig(frame)
                elif module == "subprocess" and name == "__init__" and self._display_ldconfig_frame is not None:
                    self.enter_display_popen(frame)
                elif module == "subprocess" and name == "_get_devnull" and self._display_popen_frame is not None:
                    self.enter_display_devnull(frame)
                elif module == "subprocess" and name == "_posix_spawn":
                    if self._display_popen_frame is not None:
                        self.enter_display_spawn(frame)
                    else:
                        self.enter_tmux_spawn(frame)
                elif module == "openhands.agent_server.api" and name == "_cleanup_stale_tmux_sessions":
                    self.enter_tmux_cleanup(frame)
                elif module == "libtmux.common" and name == "__init__" and frame.f_code.co_firstlineno == 312:
                    self.enter_tmux_command(frame)
                elif module == "libtmux.neo" and name == "get_output_format":
                    if not (server._in_stack(self._tmux_frame) and self._tmux_format_frame is None
                            and self._tmux_format is None and frame.f_code.co_filename == LIBTMUX_ROOT + "neo.py"
                            and frame.f_code.co_firstlineno == 530
                            and frame.f_locals.get("list_cmd") == "list-sessions"):
                        self.deny("TMUX_FORMAT_CALLER_DENIED")
                    self._tmux_format_frame = frame
                elif module == "libtmux.server" and name == "sessions":
                    if not (server._in_stack(self._tmux_frame) and self._tmux_sessions_frame is None
                            and server._frame_is(frame, module, name, LIBTMUX_ROOT + "server.py", 2399)):
                        self.deny("TMUX_SESSION_CALLER_DENIED")
                    self._tmux_sessions_frame = frame
                elif module == "openhands.agent_server.api" and name == "api_lifespan":
                    if not server._frame_is(frame, module, name, API_SOURCE, 302):
                        self.deny("APPLICATION_LIFESPAN_SOURCE_INVALID")
                    self.api_lifespan_observed = True
                elif module == "openhands.agent_server.dependencies" and name in ("check_session_api_key", "check_workspace_session"):
                    if not (self.active_case is not None and frame.f_code.co_filename == DEPENDENCIES_SOURCE):
                        self.deny("APPLICATION_DEPENDENCY_CALLER_DENIED")
                    key = "session" if name == "check_session_api_key" else "workspace"
                    self.dependency_calls[key] += 1
                elif module == "openhands.agent_server.auth_router" and name in ("create_workspace_session", "delete_workspace_session"):
                    if not (self.active_case in ("mint_valid_header", "delete_valid_header")
                            and frame.f_code.co_filename == AUTH_SOURCE):
                        self.deny("APPLICATION_AUTH_HANDLER_DENIED")
                    self.dependency_calls["mint" if name == "create_workspace_session" else "delete"] += 1
                elif module == "openhands.agent_server.mcp_oauth_store" and name == "create_tools":
                    self.provider_calls += 1
                    self.deny("APPLICATION_MCP_EXECUTION_DENIED")
                elif module == "openhands.agent_server.local_secret_resolver" and name in ("__enter__", "__exit__"):
                    if name == "__enter__":
                        self.secret_resolver_entered = True
                    else:
                        self.secret_resolver_exited = True
            else:
                if frame is self._tmux_spawn_frame:
                    self.leave_tmux_spawn(frame, arg)
                elif frame is self._tmux_command_frame:
                    self.leave_tmux_command(frame)
                elif frame is self._tmux_format_frame:
                    if not (type(arg) is tuple and len(arg) == 2 and type(arg[1]) is str
                            and type(arg[0]) is tuple and 0 < len(arg[0]) <= 512
                            and all(type(name) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name)
                                    for name in arg[0])
                            and 0 < len(arg[1]) <= 16384
                            and arg[1] == "".join("#{" + name + "}\u241e" for name in arg[0])):
                        self.deny("TMUX_FORMAT_INVALID")
                    self._tmux_format = arg[1]
                    self._tmux_format_frame = None
                elif frame is self._tmux_sessions_frame:
                    if not (type(arg).__module__ == "libtmux._internal.query_list" and len(arg) == 0
                            and self._tmux["list_result_expected_absence"]):
                        self.deny("TMUX_SESSIONS_UNQUALIFIED")
                    self._tmux["session_list_empty"] = True
                    self._tmux_sessions_frame = None
                elif frame is self._tmux_frame:
                    self.leave_tmux_cleanup(frame, arg)
        super().profile(frame, event, arg)

    def restore_environment(self):
        if self._initial_environment is None:
            return False
        self.restore_browser_logging_environment()
        for key in (CONFIG_ENV, SESSION_ENV):
            if key in self._initial_environment:
                os.environ[key] = self._initial_environment[key]
            else:
                os.environ.pop(key, None)
        _require(dict(os.environ) == self._initial_environment, "APPLICATION_ENVIRONMENT_CLEANUP_UNCONFIRMED")
        return True

    def application_result(self):
        self.close_display_window()
        self._browser_logging["window_closed"] = True
        if self.counts:
            self._browser_logging["completed"] = False
        result = self.server_result()
        result.update(tmux_cleanup=dict(self._tmux), dependency_calls=dict(self.dependency_calls),
                      display_discovery=dict(self._display), request_count=self.request_count,
                      browser_logging_environment=dict(self._browser_logging),
                      raw_http_values_emitted=False)
        return result


class FullNoRunApplicationGuard(ApplicationGuard):
    """Permit only the new source-pinned no-run path, while retaining all
    existing startup, filesystem, import, model, hook and tool denials.
    """
    _allowed_source_frames = {
        ("openhands.agent_server.event_service","send_message"):
            (SOURCE_ROOT+"event_service.py",{909}),
        ("openhands.sdk.conversation.impl.local_conversation","send_message"):
            ("/usr/local/lib/python3.13/site-packages/openhands/sdk/conversation/impl/local_conversation.py",
             {2040,2041}),
        ("openhands.sdk.conversation.impl.local_conversation","_ensure_agent_ready"):
            ("/usr/local/lib/python3.13/site-packages/openhands/sdk/conversation/impl/local_conversation.py",
             {1689}),
        ("openhands.sdk.agent.base","_initialize"):
            ("/usr/local/lib/python3.13/site-packages/openhands/sdk/agent/base.py",
             {560}),
    }
    _allowed_tmux_commands = {
        "-V","has-session","new-session","set-option","set-environment",
        "unset-environment","show-options","show-environment",
        "display-message","list-sessions","list-windows","list-panes",
        "kill-session","kill-server",
    }
    def __init__(self):
        super().__init__()
        self._message_method_calls = {}
        self._message_tmux_subcommands = []
        self._message_tmux_argv = []
        self._message_tmux_spawn_calls = 0
        self._message_run_calls = 0
        self._lease_hostname_calls = 0

    def profile(self, frame, event, arg):
        if (self.active and event=="call"
                and self.stage=="authenticated_no_run_message"
                and self.active_case in ("message_valid_header","message_owned_cleanup")):
            module=frame.f_globals.get("__name__","")
            if (module=="subprocess"
                    and frame.f_code.co_name=="_posix_spawn"
                    and frame.f_code.co_filename=="/usr/local/lib/python3.13/subprocess.py"):
                # The old startup guard associates every posix_spawn with
                # its one-shot stale-tmux cleanup. For this separate message
                # stage, the audit hook binds the exact command to an
                # already-approved, source-pinned tmux Popen.
                return
            # The old startup guard traces libtmux only inside its one-shot
            # startup cleanup. The actual owned terminal has a different,
            # explicitly source-pinned call path. Its subprocesses still pass
            # the separate strict Popen/spawn audit below.
            if (isinstance(module,str) and module.startswith("libtmux.")
                    and frame.f_code.co_filename.startswith(
                      "/usr/local/lib/python3.13/site-packages/libtmux/")):
                return
            key=(module,frame.f_code.co_name)
            allowed=self._allowed_source_frames.get(key)
            if allowed is not None:
                path,starts=allowed
                if not (frame.f_code.co_filename==path
                        and frame.f_code.co_firstlineno in starts
                        and (key[1]!="send_message"
                             or key[0]!="openhands.agent_server.event_service"
                             or frame.f_locals.get("run") is False)):
                    self.deny("NO_RUN_MESSAGE_METHOD_SOURCE_CHANGED")
                self._message_method_calls[key[0]+"."+key[1]]=(
                  self._message_method_calls.get(key[0]+"."+key[1],0)+1)
                if self._message_method_calls[key[0]+"."+key[1]]>4:
                    self.deny("NO_RUN_MESSAGE_METHOD_REPEATED")
                return
        return super().profile(frame,event,arg)

    def audit(self,event,args):
        # A real nonzero ConversationLease source calls socket.gethostname()
        # only to label its *local* synthetic lease file. That C function
        # performs no network I/O; the isolated Docker network remains none.
        # Do not generalize this to DNS, bind, connect or any other socket call.
        if self.active and event=="socket.gethostname":
            frame=sys._getframe(1)
            origin=False
            for _ in range(11):
                if frame is None:break
                if (frame.f_globals.get("__name__")==
                        "openhands.agent_server.conversation_lease"
                        and frame.f_code.co_name=="_current_host"
                        and frame.f_code.co_firstlineno==40
                        and frame.f_code.co_filename==
                        "/usr/local/lib/python3.13/site-packages/openhands/agent_server/conversation_lease.py"):
                    origin=True
                    break
                frame=frame.f_back
            if not (origin and len(args)==0
                    and self.stage in ("auth_and_no_message_requests",
                                       "authenticated_no_run_message",
                                       "lifespan_shutdown")
                    and self._lease_hostname_calls<12):
                self.deny("FULL_APP_UNQUALIFIED_HOSTNAME_CALL")
            self._lease_hostname_calls+=1
            return
        if (self.active and self.stage=="authenticated_no_run_message"
                and self.active_case in ("message_valid_header","message_owned_cleanup")):
            if event=="subprocess.Popen":
                argv=args[1] if len(args)>1 else None
                valid=(len(args)==4 and args[0] in ("tmux","/usr/bin/tmux")
                       and type(argv) in (list,tuple) and 2<=len(argv)<=25
                       and argv[0] in ("tmux","/usr/bin/tmux")
                       and args[2] is None
                       and (args[3] is None or type(args[3]) is dict)
                       and len(self._message_tmux_subcommands)<64)
                if not valid:
                    self.deny("NO_RUN_UNQUALIFIED_PROCESS")
                commands=[token for token in argv[1:]
                          if isinstance(token,str) and token in self._allowed_tmux_commands]
                if len(commands)!=1 or any(str(token) in {
                    "send-keys","run-shell","source-file","respawn-pane",
                    "new-window","split-window","attach-session"} for token in argv):
                    self.deny("NO_RUN_UNQUALIFIED_TMUX_COMMAND")
                frame=sys._getframe(1)
                caller_ok=False
                for _ in range(15):
                    if frame is None:break
                    if frame.f_globals.get("__name__","").startswith("libtmux."):
                        caller_ok=True
                        break
                    frame=frame.f_back
                # Bare -V also comes from OpenHands terminal factory.
                if commands[0]=="-V" and not caller_ok:
                    frame=sys._getframe(1)
                    for _ in range(15):
                        if frame is None:break
                        if (frame.f_globals.get("__name__")==
                                "openhands.tools.terminal.terminal.factory"
                            and frame.f_code.co_name=="_is_tmux_available"):
                            caller_ok=True
                            break
                        frame=frame.f_back
                if not caller_ok or (commands[0]=="-V" and
                                      self._message_tmux_subcommands.count("-V")>=4):
                    self.deny("NO_RUN_TMUX_CALLER_UNQUALIFIED")
                self._message_tmux_subcommands.append(commands[0])
                self._message_tmux_argv.append(tuple(argv))
                return
            if event=="os.posix_spawn":
                frame=sys._getframe(1)
                caller_ok=False
                for _ in range(8):
                    if frame is None:break
                    if (frame.f_globals.get("__name__")=="subprocess"
                            and frame.f_code.co_name=="_posix_spawn"
                            and frame.f_code.co_filename=="/usr/local/lib/python3.13/subprocess.py"):
                        caller_ok=True
                        break
                    frame=frame.f_back
                valid=(len(args)==3 and args[0]=="/usr/bin/tmux"
                       and type(args[1]) is list and args[2] is None
                       and bool(self._message_tmux_argv)
                       and tuple(args[1])==self._message_tmux_argv[-1]
                       and self._message_tmux_spawn_calls<len(self._message_tmux_argv)
                       and caller_ok)
                if not valid:
                    self.deny("NO_RUN_UNQUALIFIED_PROCESS_SPAWN")
                self._message_tmux_spawn_calls+=1
                return
        return super().audit(event,args)

    def application_result(self):
        result=super().application_result()
        result["no_run_source_bounded_method_calls"]=dict(self._message_method_calls)
        result["no_run_tmux_commands"]=list(self._message_tmux_subcommands)[:64]
        result["no_run_tmux_posix_spawns"]=self._message_tmux_spawn_calls
        result["no_run_agent_run_branch_attempts"]=self._message_run_calls
        result["full_app_bounded_lease_hostname_calls"]=self._lease_hostname_calls
        return result


def _lease_additional_source_pins():
    doc=base._strict_json(base._read_regular(
        LEASE_CONTRACT_PATH,16384,expected_sha256=LEASE_CONTRACT_SHA256))
    _require(type(doc) is dict
             and doc.get("parent_commit")=="b490e0612cc9794299d60514a806be0af536f480"
             and doc.get("image_id")==
               "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
             and len(doc.get("files",[]))==5
             and doc.get("target_full_app_lease_ttl_seconds")==60
             and doc.get("agent_runs_allowed") is False
             and doc.get("model_requests_allowed") is False
             and doc.get("sdk_tool_actions_allowed") is False
             and doc.get("application_admission")=="BLOCKED",
             "FULL_APP_LEASE_SOURCE_CONTRACT_INVALID")
    for record in doc["files"]:
        file=Path(record["path"])
        actual=base._read_regular(file,262144,expected_bytes=record["bytes"],
                                  expected_sha256=record["sha256"],image_file=True)
        _require(len(actual)==record["bytes"],"FULL_APP_LEASE_INSTALLED_SOURCE_CHANGED")
    return {"additional_pinned_files":5,
            "exact_manifest_sha256":LEASE_CONTRACT_SHA256,
            "lease_policy_ttl_seconds":60}


def _claim_and_competing_owner_refusal(service,event_service,request,guard):
    """Real same-process competing owner refusal, no lease mutation."""
    pin=_lease_additional_source_pins()
    from openhands.agent_server.conversation_lease import (
        ConversationLease,ConversationLeaseHeldError,ConversationOwnershipLostError,
    )
    lease=event_service._lease
    expected=CONVERSATIONS/request.conversation_id.hex
    _require(service.lease_ttl_seconds==event_service.lease_ttl_seconds==60
             and event_service.conversation_dir==expected
             and type(lease) is ConversationLease
             and event_service._lease_generation==1
             and lease._owner_instance_id==service.owner_instance_id
             and lease._ttl_seconds==60
             and lease._conversation_dir==expected
             and lease._lease_path.parent==expected
             and lease._lease_path.is_file()
             and not lease._lease_path.is_symlink()
             and lease._lease_path.stat().st_uid==os.getuid()
             and service._lease_renewal_task is not None
             and not service._lease_renewal_task.done()
             and event_service._external_lease_renewal is True
             and event_service._lease_task is None,
             "FULL_APP_NONZERO_LEASE_NOT_CLAIMED")
    data=base._read_regular(lease._lease_path,8192)
    payload=base._strict_json(data)
    _require(type(payload) is dict
             and payload.get("owner_instance_id")==service.owner_instance_id
             and payload.get("generation")==1
             and type(payload.get("expires_at")) in (int,float)
             and time.time()<payload["expires_at"]<=time.time()+61,
             "FULL_APP_LEASE_FILE_PAYLOAD_INVALID")
    contestant=ConversationLease(
        conversation_dir=expected,
        owner_instance_id="sat-b01m2f-d-synthetic-competing-owner",
        ttl_seconds=60,
    )
    refused=False
    try:
        contestant.claim()
    except ConversationLeaseHeldError as caught:
        _require(caught.owner_instance_id==service.owner_instance_id
                 and caught.conversation_dir==expected
                 and caught.expires_at>=payload["expires_at"]-1,
                 "FULL_APP_COMPETING_CLAIM_EXCEPTION_INVALID")
        refused=True
    else:
        raise base.ProbeError("FULL_APP_COMPETING_OWNER_UNEXPECTEDLY_CLAIMED")
    _require(refused and base._read_regular(lease._lease_path,8192)==data,
             "FULL_APP_COMPETING_CLAIM_CHANGED_LEASE_BYTES")
    invalid_guard_refused=False
    try:
        with contestant.guarded_write(1):
            raise base.ProbeError("FULL_APP_WRONG_OWNER_WRITE_ACCEPTED")
    except ConversationOwnershipLostError as lost:
        _require(lost.owner_instance_id==contestant._owner_instance_id
                 and lost.generation==1,"FULL_APP_WRONG_OWNER_GUARD_ERROR_INVALID")
        invalid_guard_refused=True
    contestant.release(1)  # Wrong owner must never remove the lease.
    _require(invalid_guard_refused
             and base._read_regular(lease._lease_path,8192)==data,
             "FULL_APP_WRONG_OWNER_RELEASE_MUTATED_LEASE")
    with event_service._write_guard():
        _require(base._read_regular(lease._lease_path,8192)==data,
                 "FULL_APP_CURRENT_OWNER_WRITE_GUARD_LOST")
    _require(not guard.counts,"FULL_APP_LEASE_GUARD_EFFECT_DENIAL")
    return ({
        "ttl_seconds":60,
        "generation_one":True,
        "original_owner_lease_file_present":True,
        "central_renewal_task_alive":True,
        "competing_owner_claim_refused":True,
        "wrong_owner_guarded_write_refused":True,
        "wrong_owner_release_is_noop":True,
        "lease_payload_unchanged":True,
        "original_owner_guarded_write_succeeded":True,
        "source_pins":pin,
        "application_admission":"BLOCKED",
        "ready_for_unattended_coding":False,
    }, {"contestant":contestant,"lease_file":lease._lease_path,
        "conversation_dir":expected,"original_owner":service.owner_instance_id})


def _release_and_reclaim_after_lifespan(service,event_service,ctx,guard):
    """Prove original teardown releases ownership before the new claim."""
    from openhands.agent_server.conversation_lease import ConversationLease
    _require(type(ctx) is dict and service._lease_renewal_task is None
             and event_service._lease is None
             and event_service._lease_generation is None
             and event_service._lease_task is None
             and service._event_services is None
             and not ctx["lease_file"].exists()
             and ctx["conversation_dir"].is_dir(),
             "FULL_APP_NONZERO_LEASE_NOT_RELEASED_AT_SHUTDOWN")
    contestant=ctx["contestant"]
    _require(type(contestant) is ConversationLease
             and contestant._owner_instance_id!=ctx["original_owner"]
             and contestant._conversation_dir==ctx["conversation_dir"],
             "FULL_APP_COMPETING_CLAIM_CONTEXT_CHANGED")
    claim=contestant.claim()
    _require(claim.generation==1 and claim.takeover is False
             and ctx["lease_file"].is_file(),
             "FULL_APP_COMPETITOR_AFTER_CLOSE_CLAIM_INVALID")
    contestant.release(claim.generation)
    _require(not ctx["lease_file"].exists()
             and not guard.counts,"FULL_APP_COMPETING_OWNER_RELEASE_FAILED")
    return {
       "original_service_lease_released":True,
       "central_renewal_task_cancelled":True,
       "original_EventService_lease_generation_cleared":True,
       "competing_owner_claim_after_release":True,
       "competing_owner_release_cleared_file":True,
       "normal_sdk_or_interpreter_shutdown_qualified":False,
       "application_admission":"BLOCKED",
    }


def _conversation_controls(service, event_service, conversation, request, created, guard):
    state = conversation._state
    agent = conversation.agent
    context = agent.agent_context
    controls = {
        "real_conversation_service": type(service).__name__ == "ConversationService",
        "real_event_service": type(event_service).__name__ == "EventService",
        "real_local_conversation": type(conversation).__name__ == "LocalConversation",
        "created_new_conversation": created is True,
        "one_owned_conversation": len(service._conversation_records) == 1
                                  and len(service._event_services) == 1,
        "conversation_id_matches": event_service.stored.id == request.conversation_id,
        "workspace_matches_owned_copy": state.workspace.working_dir == str(server.WORKSPACE),
        "always_confirm": type(state.confirmation_policy).__name__ == "AlwaysConfirm",
        "security_analyzer_none": state.security_analyzer is None,
        "max_iterations_eight": type(state.max_iterations) is int and state.max_iterations == 8
            and conversation.max_iteration_per_run == 8 and event_service.stored.max_iterations == 8,
        "stuck_detection_enabled": state.stuck_detection is True
            and event_service.stored.stuck_detection is True and conversation._stuck_detector is not None,
        "event_log_empty": len(state.events) == 0,
        "agent_not_ready": conversation._agent_ready is False,
        "plugins_not_loaded": conversation._plugins_loaded is False,
        "hook_processor_not_created": conversation._hook_processor is None,
        "tools_not_initialized": agent._initialized is False,
        "run_task_absent": event_service._run_task is None,
        "goal_task_absent": event_service._goal_loop_task is None,
        "bash_service_absent": event_service.bash_event_service is None,
        "webhooks_empty": service.webhook_specs == [] and service._conversation_webhook_subscribers == [],
        "browser_disabled": service.enable_browser is False,
        "single_concurrent_run": service.max_concurrent_runs == 1,
         "bounded_nonzero_lease_claimed": service.lease_ttl_seconds == 60
            and event_service.lease_ttl_seconds == 60
            and event_service._lease is not None
            and event_service._lease_generation == 1
            and event_service._external_lease_renewal is True
            and event_service._lease_task is None
            and event_service._lease._owner_instance_id == service.owner_instance_id
            and event_service._lease._lease_path.is_file(),
        "idle_eviction_disabled": service.conversation_idle_ttl_seconds is None
            and service._eviction_task is None,
        "central_renewal_task_created": service._lease_renewal_task is not None,
        "autotitle_disabled": event_service.stored.autotitle is False,
        "settings_backed_mcp_provider_present": type(event_service.mcp_tool_provider).__name__ == "SettingsBackedMCPToolProvider"
            and event_service.mcp_tool_provider is service.mcp_tool_provider
            and event_service.credential_bindings == {} and event_service.cipher is None,
        "empty_owned_secrets_store_present": type(service.secrets_store).__name__ == "FileSecretsStore"
            and service.secrets_store._path == SECRETS_PATH,
        "settings_and_secrets_absent": not os.path.lexists(SETTINGS_PATH) and not os.path.lexists(SECRETS_PATH),
        "provider_not_invoked": guard.provider_calls == 0,
        "skill_loading_flags_and_memory_disabled": all(getattr(context, key) is False for key in
            ("load_user_skills", "load_public_skills", "load_project_skills", "load_memory")),
        "explicit_skills_and_context_secrets_empty": context.skills == [] and context.secrets == {},
        "condenser_and_critic_disabled": agent.condenser is None and agent.critic is None,
        "one_terminal_spec": len(agent.tools) == 1 and agent.tools[0].name in ("terminal", "TerminalTool"),
        "finish_only_default_control": agent.include_default_tools == ["FinishTool"],
        "mcp_empty": agent.mcp_config == {}, "tool_concurrency_one": agent.tool_concurrency_limit == 1,
        "candidate_llm_retained": agent.llm.model == "openai/mtech-local"
            and str(agent.llm.base_url) == "http://host.docker.internal:1234/v1"
            and agent.llm.max_input_tokens == 24576 and agent.llm.max_output_tokens == 4096
            and agent.llm.num_retries == 0 and agent.llm.stream is False and agent.llm.is_subscription is False,
    }
    _require(all(controls.values()), "SERVER_FACTORY_READBACK_MISMATCH")
    controls["initial_state_subscription_activity_expected"] = True
    controls["final_materialized_tool_map_qualified"] = False
    controls["conversation_lease_lifecycle_qualified"] = False
    return controls


def _configuration_controls(api_module, guard):
    app = api_module.api
    config = app.state.config
    config_module = importlib.import_module("openhands.agent_server.config")
    raw = base._read_regular(APP_CONFIG_PATH, 16384)
    _require(all(getattr(config, name) == APP_CONFIG[name] for name in (
        "web_url", "app_backend_public_url", "trust_forwarded_headers", "allow_cors_origins",
        "allow_cors_origin_regex", "registered_marketplaces")), "APPLICATION_CONFIG_READBACK_MISMATCH")
    result = {
        "actual_cached_config_is_module_config": config_module.get_default_config() is config,
        "fresh_session_key_bound": config.session_api_keys == [guard._key]
            and os.environ.get(SESSION_ENV) == guard._key,
        "session_keys_nonempty": len(config.session_api_keys) == 1 and bool(config.session_api_keys[0]),
        "explicit_cipher_none": config.secret_key is None and config.cipher is None,
        "previous_keys_empty": config.previous_secret_keys == [],
        "paths_fixed": config.conversations_path == CONVERSATIONS
            and config.workspace_path == server.WORKSPACE
            and config.conversation_worktree_root == APP_ROOT / "worktrees"
            and config.bash_events_dir == APP_ROOT / "bash",
        "webhooks_empty": config.webhooks == [], "vscode_disabled": config.enable_vscode is False,
        "preload_disabled": config.preload_tools is False, "browser_disabled": config.enable_browser is False,
        "local_runtime_only": config.conversation_runtime == "local" and config.conversation_runtime_selectable is False,
        "deferred_init_disabled": config.deferred_init is False,
        "retention_disabled": config.bash_events_retention_seconds is None,
        "idle_eviction_disabled": config.conversation_idle_ttl_seconds is None,
         "bounded_lease_enabled": config.lease_ttl_seconds == 60, "max_runs_one": config.max_concurrent_runs == 1,
        "telemetry_exporter_none": config.telemetry.exporter == "none",
        "static_files_disabled": config.static_files_path is None,
        "config_file_unchanged": raw == guard._config_raw,
        "config_file_contains_no_session_key": guard._key.encode("ascii") not in raw,
    }
    _require(all(result.values()), "APPLICATION_CONFIG_READBACK_MISMATCH")
    return result


def _cookie_projection(response, key, *, deletion=False):
    """Compare one private cookie in memory; emit only fixed public predicates."""
    _require(type(key) is str and key and key.isascii() and type(deletion) is bool,
             "APPLICATION_COOKIE_INPUT_INVALID")
    values = [value for name, value in response["headers"] if name == b"set-cookie"]
    _require(len(values) == 1 and type(values[0]) is bytes and len(values[0]) <= 4096,
             "APPLICATION_COOKIE_INVALID")
    pieces = values[0].split(b";")
    _require(len(pieces) == 7, "APPLICATION_COOKIE_INVALID")
    expected_value = b'""' if deletion else key.encode("ascii")
    _require(pieces[0] == COOKIE_NAME + b"=" + expected_value, "APPLICATION_COOKIE_VALUE_MISMATCH")
    attributes = {}
    for piece in pieces[1:]:
        name, separator, value = piece.strip().partition(b"=")
        name = name.lower()
        _require(name not in attributes, "APPLICATION_COOKIE_DUPLICATE_ATTRIBUTE")
        attributes[name] = value if separator else None
    expected = {b"httponly": None, b"max-age": b"0" if deletion else b"315360000",
                b"path": b"/api/conversations", b"samesite": b"none",
                b"secure": None, b"partitioned": None}
    _require(attributes == expected, "APPLICATION_COOKIE_ATTRIBUTES_INVALID")
    return {"value_matches_fresh_key": not deletion, "value_empty": deletion,
            "max_age_seconds": 0 if deletion else 315360000, "path_matches_expected": True,
            "secure": True, "httponly": True, "samesite_none": True, "partitioned": True}


CASE_SPECS = (
    ("ready_before_startup", 503), ("ready_after_startup", 200),
    ("count_missing_header", 401), ("count_wrong_header", 401), ("count_valid_header", 200),
    ("mint_missing_header", 401), ("mint_wrong_header", 401), ("mint_valid_header", 204),
    ("count_cookie_only", 401), ("create_missing_header", 401), ("create_wrong_header", 401),
    ("create_valid_header", 201), ("count_after_creation", 200), ("workspace_missing_auth", 401),
    ("workspace_wrong_cookie", 401), ("workspace_valid_header", 200), ("workspace_valid_cookie", 200),
    ("workspace_wrong_header_valid_cookie", 200), ("delete_missing_header", 401),
    ("delete_valid_header", 204), ("workspace_retained_cookie", 200), ("count_retained_header", 200),
)


async def _case(app, guard, results, case_id, method, path, *, headers=(), body=b""):
    expected = dict(CASE_SPECS).get(case_id)
    _require(expected is not None and case_id not in {item["id"] for item in results}
             and guard.active_case is None and guard.request_count < REQUEST_COUNT_LIMIT,
             "APPLICATION_REQUEST_BUDGET_INVALID")
    before = dict(guard.dependency_calls)
    guard.request_count += 1
    guard.active_case = case_id
    try:
        response = await _asgi_request(app, method, path, headers=headers, body=body,
                                       timeout_seconds=REQUEST_TIMEOUT_SECONDS)
        session = guard.dependency_calls["session"] - before["session"]
        workspace = guard.dependency_calls["workspace"] - before["workspace"]
        wanted = (0, 0) if case_id.startswith("ready_") else (
            (0, 1) if case_id.startswith("workspace_") else (1, 0))
        record = {"id": case_id, "status": response["status"], "passed": False,
                  "session_dependency_calls": session, "workspace_dependency_calls": workspace}
        results.append(record)
        _require(response["status"] == expected and (session, workspace) == wanted
                 and not guard.counts, "APPLICATION_REQUEST_READBACK_MISMATCH")
        record["passed"] = True
        return response
    finally:
        guard.active_case = None


def _persistence_readback(event_service):
    directory = event_service.conversation_dir
    _require(directory == CONVERSATIONS / event_service.stored.id.hex
             and directory.is_dir() and not directory.is_symlink(), "APPLICATION_PERSISTENCE_BOUNDARY_INVALID")
    for name in ("meta.json", "base_state.json"):
        _require(type(base._strict_json(base._read_regular(directory / name, 262144))) is dict,
                 "APPLICATION_PERSISTENCE_JSON_INVALID")
    return {"meta_json_present": True, "base_state_json_present": True,
            "fresh_owned_conversation_only": True, "contents_emitted": False}


def _lifecycle_controls(api_module, guard, lifespan):
    app, config = api_module.api, api_module.api.state.config
    service = getattr(app.state, "conversation_service", None)
    registry = getattr(app.state, "conversation_registry", None)
    result = {
        "actual_module_app": type(app) is api_module.AgentServerApp
            and type(app).__module__ == "openhands.agent_server.api",
        "dependency_overrides_empty": app.dependency_overrides == {},
        "startup_complete": lifespan.startup_complete, "shutdown_complete": lifespan.shutdown_complete,
        "real_configured_service": service is not None and type(service).__name__ == "ConversationService"
            and service.conversations_dir == config.conversations_path
            and service.session_api_key == guard._key and service.cipher is None,
        "real_local_registry": type(registry).__name__ == "ConversationRegistry"
            and type(registry).__module__ == "openhands.agent_server.conversation_registry"
            and registry.config is config,
        "actual_api_lifespan_observed": guard.api_lifespan_observed,
        "optionals_not_started": api_module.get_vscode_service() is None
            and api_module.get_tool_preload_service() is None,
        "normal_interpreter_shutdown_qualified": False,
    }
    return result


def _cleanup_controls(api_module, guard, lifespan, service, event_service, conversation):
    app = api_module.api
    backend = app.state.canvas_extension_backend_manager
    session_store = app.state.app_backend_session_store
    secret_module = importlib.import_module("openhands.sdk.secret.secrets")
    tool_module = importlib.import_module("openhands.sdk.tool.registry")
    telemetry = importlib.import_module("openhands.agent_server.telemetry.service")
    tmux_removed = guard._tmux_root is not None and not os.path.lexists(guard._tmux_root)
    guard._tmux["temporary_directory_removed"] = tmux_removed
    environment_restored = guard.restore_environment()
    result = {
        "service_map_cleared": service is not None and service._event_services is None,
        "record_map_cleared": service is not None and service._conversation_records == {},
        "credential_map_cleared": service is not None and service._credential_bindings == {},
        "central_renewal_task_cancelled": service is not None and service._lease_renewal_task is None,
        "run_executor_released": service is not None and service._run_executor is None,
        "local_conversation_closed": conversation is not None and conversation._cleanup_complete is True,
        "event_service_closed": event_service is not None and event_service._conversation is None,
        "backend_runtime_map_empty": backend._runtimes == {} and backend._locks == {},
        "backend_session_map_empty": session_store._sessions == {},
        "backend_reaper_absent": session_store._reaper is None,
        "local_secret_resolver_removed": guard.secret_resolver_entered and guard.secret_resolver_exited
            and secret_module._local_secret_resolvers == [],
        "tool_catalog_unsealed": tool_module._SEALED_CATALOG is None,
        "telemetry_stopped": telemetry._telemetry_sink is None,
        "tmux_directory_removed": tmux_removed, "owned_environment_restored": environment_restored,
    }
    _require(lifespan.shutdown_complete and all(result.values()), "APPLICATION_CLEANUP_UNCONFIRMED")
    result["normal_sdk_or_interpreter_shutdown_qualified"] = False
    return result


def _message_source_pins():
    """Verify the exact installed server/router/terminal sources before use."""
    manifests = []
    for path, expected, count in (
        (HTTP_CONTRACT_PATH,HTTP_CONTRACT_SHA256,7),
        (MESSAGE_CONTRACT_PATH,MESSAGE_CONTRACT_SHA256,6),
        (TERMINAL_CONTRACT_PATH,TERMINAL_CONTRACT_SHA256,10),
    ):
        doc=base._strict_json(base._read_regular(path,131072,expected_sha256=expected))
        _require(type(doc) is dict and len(doc.get("files",[]))==count
                 and doc.get("application_admission","BLOCKED")=="BLOCKED"
                 if path!=TERMINAL_CONTRACT_PATH
                 else type(doc) is dict and len(doc.get("files",[]))==count,
                 "FULL_APP_MESSAGE_CONTRACT_CHANGED")
        for record in doc["files"]:
            item=Path(record["path"])
            expected_bytes=record.get("bytes",record.get("length"))
            raw=base._read_regular(item,524288,expected_bytes=expected_bytes,
                                   expected_sha256=record["sha256"],image_file=True)
            _require(len(raw)==expected_bytes,"FULL_APP_MESSAGE_SOURCE_CHANGED")
        manifests.append({"manifest_sha256":expected,"verified_files":count})
    return manifests


def _owned_new_tmux_cleanup(conversation,guard):
    """Kill only the new, exact server in this owned /pilot tmpfs fixture.

    This is a test-only recovery, not live SDK-only shutdown qualification.
    """
    tools=conversation.agent.tools_map
    _require(type(tools) is dict and sorted(tools)==["finish","terminal"]
             and type(tools["finish"]).__name__=="FinishTool"
             and type(tools["terminal"]).__name__=="TerminalTool",
             "FULL_APP_EFFECTIVE_TOOLS_UNQUALIFIED")
    terminal=tools["terminal"]
    executor=terminal.executor
    pool=getattr(executor,"_pool",None)
    _require(type(executor).__name__=="TerminalExecutor"
             and type(pool).__name__=="TmuxPanePool"
             and pool._initialized is True and pool._closed is False
             and pool._session is not None and pool._server is not None
             and not pool._all_panes and not pool._available,
             "FULL_APP_TERMINAL_POOL_UNQUALIFIED")
    owned_root=Path(os.environ.get("TMUX_TMPDIR",""))
    _require(owned_root.parent==Path("/pilot/tmp")
             and owned_root.name==f"openhands-agent-server-{os.getpid()}"
             and owned_root.is_dir() and not owned_root.is_symlink()
             and owned_root.lstat().st_uid==os.getuid(),
             "FULL_APP_TMUX_ROOT_UNQUALIFIED")
    name=pool._server.socket_name
    _require(type(name) is str and re.fullmatch(r"openhands-[0-9a-f]{32}",name)
             and pool._server.socket_path is None
             and pool._server.kill.__func__.__code__.co_filename==
                 "/usr/local/lib/python3.13/site-packages/libtmux/server.py"
             and pool._server.kill.__func__.__code__.co_firstlineno==454,
             "FULL_APP_TMUX_SERVER_SOURCE_CHANGED")
    socket_dir=owned_root/f"tmux-{os.getuid()}"
    socket_file=socket_dir/name
    info=socket_file.lstat()
    _require(stat.S_ISSOCK(info.st_mode) and info.st_uid==os.getuid()
             and info.st_nlink==1 and not socket_dir.is_symlink()
             and socket_dir.parent==owned_root
             and stat.S_IMODE(socket_dir.lstat().st_mode)==0o700,
             "FULL_APP_TMUX_SOCKET_IDENTITY_CHANGED")
    server_obj=pool._server
    executor.close()
    _require(pool._closed is True,"FULL_APP_SDK_TERMINAL_CLOSE_FAILED")
    server_obj.kill()
    _require(guard._message_tmux_subcommands.count("kill-server")==1,
             "FULL_APP_OWNER_SERVER_KILL_MISSING")
    # This fixture has its own mount/PID namespace; never remove a socket
    # if the actual identity differs from the captured device/inode.
    if socket_file.exists():
        after=socket_file.lstat()
        _require(after.st_dev==info.st_dev and after.st_ino==info.st_ino
                 and after.st_uid==os.getuid() and stat.S_ISSOCK(after.st_mode),
                 "FULL_APP_TMUX_SOCKET_CHANGED_BEFORE_REMOVAL")
        socket_file.unlink()
    _require(not socket_file.exists(),"FULL_APP_STALE_SOCKET_REMAINS")
    return {"real_effective_tools":["finish","terminal"],
            "actual_terminal_pool_initialized":True,
            "sdk_only_shutdown_qualified":False,
            "explicit_owned_server_kill":True,
            "same_owned_socket_removed":True,
            "owned_socket_leftover":False}


async def _exercise_authenticated_message(app,event_service,conversation,request,guard,controls):
    _require(guard.stage=="authenticated_no_run_message"
             and guard.active_case is None
             and guard._message_method_calls=={},
             "FULL_APP_MESSAGE_STAGE_INVALID")
    pinned=_message_source_pins()
    from openhands.sdk.event import MessageEvent
    from openhands.sdk.io import LocalFileStore
    from openhands.sdk.conversation.event_store import EventLog
    _require(event_service._run_task is None and event_service._goal_loop_task is None
             and conversation.agent._initialized is False
             and conversation._agent_ready is False
             and conversation._plugins_loaded is False
             and not any(isinstance(e,MessageEvent) and e.source=="user"
                         for e in conversation._state.events),
             "FULL_APP_MESSAGE_INITIAL_STATE_CHANGED")
    key=guard._key.encode("ascii")
    path="/api/conversations/"+str(request.conversation_id)+"/events"
    message=base._canonical({"role":"user","run":False,
       "content":[{"type":"text",
                   "text":"SAT-B01m2f-c synthetic full AgentServerApp no-run message"}]})
    matrix=[]
    before_session=guard.dependency_calls["session"]
    for name,headers,expected in (
        ("message_no_header",(),401),
        ("message_wrong_header",((AUTH_HEADER,b"synthetic-wrong-key"),),401),
        ("message_cookie_only",((b"cookie",COOKIE_NAME+b"="+key),),401),
        ("message_wrong_plus_cookie",
         ((AUTH_HEADER,b"synthetic-wrong-key"),(b"cookie",COOKIE_NAME+b"="+key)),401),
        ("message_valid_header",((AUTH_HEADER,key),),200),
    ):
        _require(guard.request_count<REQUEST_COUNT_LIMIT
                 and guard.active_case is None,"FULL_APP_MESSAGE_BUDGET_INVALID")
        guard.request_count+=1
        guard.active_case=name
        try:
            response=await _asgi_request(app,"POST",path,
                 headers=((b"content-type",b"application/json"),*headers),
                 body=message,timeout_seconds=7.0 if expected==200 else REQUEST_TIMEOUT_SECONDS)
            _require(response["status"]==expected,
                     "FULL_APP_MESSAGE_HTTP_STATUS_CHANGED")
            if expected==401:
                _require(not any(isinstance(e,MessageEvent) and e.source=="user"
                                 for e in conversation._state.events),
                         "FULL_APP_UNAUTHORIZED_MESSAGE_PERSISTED")
            else:
                _require(type(base._strict_json(response["body"])) is dict,
                         "FULL_APP_MESSAGE_RESPONSE_CHANGED")
            matrix.append([name,expected])
        finally:
            guard.active_case=None
    _require(guard.dependency_calls["session"]==before_session+5,
             "FULL_APP_MESSAGE_AUTH_DEPENDENCY_COUNT_CHANGED")
    _require(guard._message_run_calls==0
             and event_service._run_task is None
             and event_service._goal_loop_task is None,
             "FULL_APP_UNEXPECTED_AGENT_RUN")
    user=[e for e in conversation._state.events
          if isinstance(e,MessageEvent) and e.source=="user"]
    _require(len(user)==1 and user[0].llm_message.role=="user",
             "FULL_APP_USER_EVENT_COUNT_CHANGED")
    root=Path(conversation._state.persistence_dir)
    _require(root==CONVERSATIONS/request.conversation_id.hex
             and root.is_dir() and (root/"base_state.json").is_file(),
             "FULL_APP_MESSAGE_PERSISTENCE_BOUNDARY_CHANGED")
    cold=EventLog(LocalFileStore(str(root)),dir_path="events")
    matches=[e for e in cold if isinstance(e,MessageEvent) and e.source=="user"]
    _require(len(matches)==1 and matches[0].id==user[0].id
             and matches[0].llm_message.role=="user",
             "FULL_APP_DURABLE_MESSAGE_READBACK_FAILED")
    _require(guard.active_case is None,"FULL_APP_CLEANUP_CASE_NOT_IDLE")
    guard.active_case="message_owned_cleanup"
    try:
        cleanup=_owned_new_tmux_cleanup(conversation,guard)
    finally:
        guard.active_case=None
    methods=guard._message_method_calls
    expected_methods={
        "openhands.agent_server.event_service.send_message":2,
        "openhands.sdk.conversation.impl.local_conversation.send_message":1,
        "openhands.sdk.conversation.impl.local_conversation._ensure_agent_ready":1,
        "openhands.sdk.agent.base._initialize":2,
    }
    _require(methods==expected_methods
             and guard._message_tmux_subcommands.count("new-session")==1
             and guard._message_tmux_subcommands.count("kill-session")==1
             and guard._message_tmux_subcommands.count("kill-server")==1,
             "FULL_APP_MESSAGE_TOOL_INITIALIZATION_UNQUALIFIED")
    controls["authenticated_message"]={
        "http_status_matrix":matrix,
        "real_AgentServerApp_type":True,
        "real_ConversationService_lookup":True,
        "header_only_authorization_qualified":True,
        "workspace_cookie_rejected":True,
        "synthetic_user_messages_persisted":1,
        "independent_EventLog_disk_readback":True,
        "server_run_branch_calls":0,
        "sdk_tool_actions":0,
        "model_requests":0,
        "agent_runs":0,
        "pinned_additional_sources":pinned,
        "source_checked_method_calls":dict(methods),
        "tmux_subprocess_count":len(guard._message_tmux_subcommands),
        "tmux_low_level_spawns":guard._message_tmux_spawn_calls,
        "terminal_cleanup":cleanup,
        "actual_full_http_lifespan_exercised":True,
        "full_browser_TLS_or_proxy_qualified":False,
        "normal_SDK_shutdown_qualified":False,
        "application_admission":"BLOCKED",
        "ready_for_unattended_coding":False,
    }
    return controls["authenticated_message"]


async def _exercise_application(api_module, modules, request, candidate, guard, stages, controls, started):
    app = api_module.api
    lifespan = _ASGILifespan(app)
    service = event_service = conversation = None
    lease_ctx = None
    failure = None
    results = controls.setdefault("request_cases", [])
    try:
        guard.stage = "lifespan_startup"
        before = await _case(app, guard, results, "ready_before_startup", "GET", "/ready")
        _require(base._strict_json(before["body"]) == {
            "status": "initializing", "message": "Server is still initializing"},
            "APPLICATION_READY_PAYLOAD_INVALID")
        await lifespan.start()
        guard.finish_display_discovery()
        controls["lifecycle"] = _lifecycle_controls(api_module, guard, lifespan)
        _require(all(value for key, value in controls["lifecycle"].items()
                     if key not in ("shutdown_complete", "normal_interpreter_shutdown_qualified"))
                 and guard._tmux["completed"] and guard._display["completed"] and not guard.counts,
                 "APPLICATION_STARTUP_READBACK_MISMATCH")
        service = app.state.conversation_service
        _require(service._event_services == {} and service._conversation_records == {}
                 and not os.path.lexists(SETTINGS_PATH) and not os.path.lexists(SECRETS_PATH),
                 "APPLICATION_STATE_NOT_FRESH")
        stages["lifespan_startup"].update(status="PASS", code="COMPLETED")
        guard.stage = "auth_and_no_message_requests"
        key = guard._key.encode("ascii")
        valid_header = [(AUTH_HEADER, key)]
        wrong_header = [(AUTH_HEADER, b"qualification-wrong-key")]
        cookie_header = [(b"cookie", COOKIE_NAME + b"=" + key)]
        wrong_cookie = [(b"cookie", COOKIE_NAME + b"=qualification-wrong-key")]
        count_path, auth_path = "/api/conversations/count", "/api/auth/workspace-session"
        ready = await _case(app, guard, results, "ready_after_startup", "GET", "/ready")
        _require(base._strict_json(ready["body"]) == {"status": "ready"}, "APPLICATION_READY_PAYLOAD_INVALID")
        await _case(app, guard, results, "count_missing_header", "GET", count_path)
        await _case(app, guard, results, "count_wrong_header", "GET", count_path, headers=wrong_header)
        count = await _case(app, guard, results, "count_valid_header", "GET", count_path, headers=valid_header)
        _require(base._strict_json(count["body"]) == 0, "APPLICATION_CATALOG_NOT_EMPTY")
        await _case(app, guard, results, "mint_missing_header", "POST", auth_path)
        await _case(app, guard, results, "mint_wrong_header", "POST", auth_path, headers=wrong_header)
        mint = await _case(app, guard, results, "mint_valid_header", "POST", auth_path, headers=valid_header)
        mint_projection = _cookie_projection(mint, guard._key)
        _require(mint["body"] == b"", "APPLICATION_COOKIE_BODY_INVALID")
        await _case(app, guard, results, "count_cookie_only", "GET", count_path, headers=cookie_header)
        data = json.loads(json.dumps(candidate["request"]))
        data["workspace"]["working_dir"] = str(server.WORKSPACE)
        body = base._canonical(data)
        content = [(b"content-type", b"application/json")]
        await _case(app, guard, results, "create_missing_header", "POST", "/api/conversations", headers=content, body=body)
        await _case(app, guard, results, "create_wrong_header", "POST", "/api/conversations", headers=content + wrong_header, body=body)
        created = await _case(app, guard, results, "create_valid_header", "POST", "/api/conversations", headers=content + valid_header, body=body)
        created_data = base._strict_json(created["body"])
        _require(type(created_data) is dict and created_data.get("id") == str(request.conversation_id),
                 "APPLICATION_RETURNED_ID_MISMATCH")
        event_service = await service.get_event_service(request.conversation_id)
        _require(event_service is not None, "APPLICATION_EVENT_SERVICE_MISSING")
        conversation = event_service.get_conversation()
        controls["factory"] = _conversation_controls(service, event_service, conversation, request, True, guard)
        controls["factory"]["returned_id_matches"] = True
        controls["persistence"] = _persistence_readback(event_service)
        controls["full_app_lease_claim"], lease_ctx = _claim_and_competing_owner_refusal(
            service,event_service,request,guard)
        count = await _case(app, guard, results, "count_after_creation", "GET", count_path, headers=valid_header)
        _require(base._strict_json(count["body"]) == 1, "APPLICATION_CATALOG_COUNT_INVALID")
        workspace_path = "/api/conversations/" + str(request.conversation_id) + "/workspace/AGENTS.md"
        await _case(app, guard, results, "workspace_missing_auth", "GET", workspace_path)
        await _case(app, guard, results, "workspace_wrong_cookie", "GET", workspace_path, headers=wrong_cookie)
        expected_public = base._read_regular(server.WORKSPACE / "AGENTS.md", 65536)
        for case_id, headers in (("workspace_valid_header", valid_header),
                                 ("workspace_valid_cookie", cookie_header),
                                 ("workspace_wrong_header_valid_cookie", wrong_header + cookie_header)):
            response = await _case(app, guard, results, case_id, "GET", workspace_path, headers=headers)
            _require(response["body"] == expected_public, "APPLICATION_PUBLIC_FILE_MISMATCH")
        controls["public_file"] = {"bytes": len(expected_public), "sha256": hashlib.sha256(expected_public).hexdigest(),
                                   "source_manifest_match": True}
        await _case(app, guard, results, "delete_missing_header", "DELETE", auth_path)
        deletion = await _case(app, guard, results, "delete_valid_header", "DELETE", auth_path, headers=valid_header)
        deletion_projection = _cookie_projection(deletion, guard._key, deletion=True)
        _require(deletion["body"] == b"", "APPLICATION_COOKIE_BODY_INVALID")
        retained = await _case(app, guard, results, "workspace_retained_cookie", "GET", workspace_path, headers=cookie_header)
        _require(retained["body"] == expected_public, "APPLICATION_PUBLIC_FILE_MISMATCH")
        count = await _case(app, guard, results, "count_retained_header", "GET", count_path, headers=valid_header)
        _require(base._strict_json(count["body"]) == 1, "APPLICATION_CATALOG_COUNT_INVALID")
        controls["cookie"] = {key: value for key, value in mint_projection.items() if key != "value_empty"}
        controls["cookie"].update(deletion_value_empty=deletion_projection["value_empty"],
            deletion_max_age_zero=deletion_projection["max_age_seconds"] == 0,
            deletion_attributes_match=all(deletion_projection[key] == mint_projection[key]
                for key in ("path_matches_expected", "secure", "httponly", "samesite_none", "partitioned")),
            retained_cookie_still_accepted=True, retained_header_still_accepted=True,
            server_key_revocation_qualified=False, browser_tls_or_proxy_qualified=False)
        _require([(item["id"], item["status"]) for item in results] == list(CASE_SPECS)
                 and all(item["passed"] for item in results) and guard._git["completed"]
                 and guard.dependency_calls == {"session": 14, "workspace": 6, "mint": 1, "delete": 1}
                 and not guard.counts, "APPLICATION_REQUEST_MATRIX_INCOMPLETE")
        server._workspace_manifest(candidate)
        stages["auth_and_no_message_requests"].update(status="PASS", code="COMPLETED")
        guard.stage="authenticated_no_run_message"
        original_run=event_service.__class__.run
        async def deny_run(self,*args,**kwargs):
            guard._message_run_calls+=1
            raise base.GuardDenied("NO_RUN_MODEL_OR_AGENT_EXECUTION_DENIED")
        event_service.__class__.run=deny_run
        try:
            controls["authenticated_message"] = await _exercise_authenticated_message(
                app,event_service,conversation,request,guard,controls)
        finally:
            event_service.__class__.run=original_run
        stages["authenticated_no_run_message"].update(status="PASS",code="COMPLETED")
        _require(event_service._lease is not None and event_service._lease_generation==1
                 and event_service._lease._lease_path.is_file(),
                 "FULL_APP_LEASE_LOST_AFTER_MESSAGE")
        with event_service._write_guard():
            _require(event_service._lease._lease_path.is_file(),
                     "FULL_APP_LEASE_GUARDED_POST_MESSAGE_WRITE_FAILED")
        controls["full_app_lease_claim"]["original_owner_post_message_guarded_write"]=True
        guard.stage="auth_and_no_message_requests"
    except BaseException as exc:
        failure = exc
        name = "lifespan_startup" if stages["lifespan_startup"]["status"] != "PASS" else "auth_and_no_message_requests"
        stages[name].update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                            code=_error_code(exc, "APPLICATION_REQUEST_STAGE_FAILED"),
                            **(getattr(lifespan, "failure", None) or base._safe_failure(exc)))
    finally:
        guard.stage = "lifespan_shutdown"
        try:
            await lifespan.shutdown()
            if lifespan.startup_complete:
                controls["lifecycle"] = _lifecycle_controls(api_module, guard, lifespan)
                controls["cleanup"] = _cleanup_controls(api_module, guard, lifespan, service, event_service, conversation)
                if lease_ctx is not None:
                    controls["full_app_lease_release"] = _release_and_reclaim_after_lifespan(
                        service,event_service,lease_ctx,guard)
                _require(not guard.counts, "LATCHED_EFFECT_REFUSAL")
                stages["lifespan_shutdown"].update(status="PASS", code="COMPLETED")
            else:
                guard.restore_environment()
                stages["lifespan_shutdown"].update(status="NOT_RUN", code="STARTUP_NOT_COMPLETED")
        except BaseException as exc:
            stages["lifespan_shutdown"].update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                code=_error_code(exc, "APPLICATION_SHUTDOWN_FAILED"),
                **(getattr(lifespan, "failure", None) or base._safe_failure(exc)))
            failure = failure or exc
        finally:
            guard.stage = None
    if failure is not None:
        raise failure


def _application_imports(guard, candidate, controls, provenance):
    _require("openhands.agent_server.api" not in sys.modules, "APPLICATION_MODULE_IMPORTED_EARLY")
    api_module = importlib.import_module("openhands.agent_server.api")
    controls["configuration"] = _configuration_controls(api_module, guard)
    app = api_module.api
    _require(type(app) is api_module.AgentServerApp and type(app).__module__ == "openhands.agent_server.api"
             and app.dependency_overrides == {}, "APPLICATION_MODULE_READBACK_MISMATCH")
    controls["lifecycle"] = {
        "actual_module_app": True, "dependency_overrides_empty": True,
        "startup_complete": False, "shutdown_complete": False, "real_configured_service": False,
        "real_local_registry": False, "actual_api_lifespan_observed": False,
        "optionals_not_started": False, "normal_interpreter_shutdown_qualified": False,
    }
    modules = server._server_imports()
    request, provenance["request"] = server._derived_request(candidate, modules)
    return api_module, modules, request


def run_application_probe():
    _require(base.TIMEOUT_SECONDS==60.0,"BASELINE_BUDGET_SOURCE_CHANGED")
    base.TIMEOUT_SECONDS=125.0
    started = time.monotonic()
    guard = FullNoRunApplicationGuard()
    entry = guard.bind_entry_source()
    baseline = base.run_probe(guard=guard)
    report = {
        "schema_version": 1, "scope": "full_AgentServerApp_ASGI_no_run_message_owned_fixture",
        "admission": "BLOCKED", "activation_released": False, "completed": False,
        "baseline": baseline,
        "application": {
            "contract_sha256": CONTRACT_SHA256, "entry_source": entry,
            "stages": [{"name": name, "status": "NOT_RUN", "code": "PREVIOUS_STAGE_REQUIRED"}
                       for name in STAGES],
            "qualifications": {name: False for name in QUALIFICATIONS}, "controls": {},
            "provenance": {}, "error_code": None,
            "limits": {"overall_cooperative_seconds": base.TIMEOUT_SECONDS,
                       "report_bytes": base.REPORT_LIMIT, "python_log_bytes": base.LOG_LIMIT,
                       "http_request_seconds": REQUEST_TIMEOUT_SECONDS,
                       "lifespan_phase_seconds": LIFESPAN_TIMEOUT_SECONDS,
                       "request_body_bytes": REQUEST_BODY_LIMIT, "response_body_bytes": RESPONSE_BODY_LIMIT,
                       "response_header_bytes": RESPONSE_HEADER_LIMIT,
                       "response_body_messages": RESPONSE_MESSAGE_LIMIT,
                       "maximum_requests": REQUEST_COUNT_LIMIT,
                       "separate_host_deadline_and_cleanup_required": True},
        },
        "error_code": None,
    }
    application = report["application"]
    stages = {item["name"]: item for item in application["stages"]}
    stages["preimport_source_and_config"].update(guard.preimport_stage)
    if guard.preimport_stage["status"] == "PASS":
        application["provenance"].update(guard.preimport_provenance)
        application["qualifications"]["preimport_source_and_config_qualified"] = True
    capture = base.BoundedCapture(cap=max(0, base.LOG_LIMIT - baseline["captured_output"]["observed_bytes"]))
    runner = None
    candidate = None

    def stage(name, function):
        guard.stage = name
        try:
            _require(time.monotonic() - started < base.TIMEOUT_SECONDS, "PROBE_DEADLINE")
            value = function()
            _require(not guard.counts and not capture.overflow, "LATCHED_EFFECT_REFUSAL")
            stages[name].update(status="PASS", code="COMPLETED")
            return value
        except BaseException as exc:
            stages[name].update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                                code=_error_code(exc, "APPLICATION_STAGE_FAILED"), **base._safe_failure(exc))
            raise
        finally:
            guard.stage = None

    def alarm(signum, frame):
        raise base.ProbeError("PROBE_DEADLINE")

    try:
        with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
            _require(baseline.get("error_code") is None
                     and baseline["qualifications"]["direct_local_conversation_qualified"] is True
                     and baseline["guard"]["unexpected_denials"] == 0,
                     "BASELINE_QUALIFICATION_REQUIRED")
            _require(stages["preimport_source_and_config"]["status"] == "PASS", "APPLICATION_CONFIG_REQUIRED")
            remaining = base.TIMEOUT_SECONDS - (time.monotonic() - started)
            _require(remaining > 0, "PROBE_DEADLINE")
            signal.signal(signal.SIGALRM, alarm)
            signal.setitimer(signal.ITIMER_REAL, remaining)
            candidate = base._strict_json(base._read_regular(base.CANDIDATE_PATH, 16384,
                                                             expected_sha256=base.CANDIDATE_SHA256))
            application["provenance"]["workspace"] = stage("owned_workspace", lambda: server._prepare_workspace(candidate))
            application["qualifications"]["owned_workspace_verified"] = True
            api_module, modules, request = stage("application_import", lambda: _application_imports(
                guard, candidate, application["controls"], application["provenance"]))
            application["qualifications"]["actual_module_application_qualified"] = True

            def make_loop():
                nonlocal runner
                guard.open_loop_window()
                runner = asyncio.Runner()
                runner.__enter__()
                _require(runner.get_loop() is guard._loop and guard._pipe["socket_pair_observed"],
                         "EVENT_LOOP_READBACK_MISMATCH")
            stage("event_loop_creation", make_loop)
            runner.run(_exercise_application(api_module, modules, request, candidate, guard, stages,
                                               application["controls"], started))
    except BaseException as exc:
        application["error_code"] = _error_code(exc, "APPLICATION_STAGE_FAILED")
        report["error_code"] = application["error_code"]
    finally:
        if runner is not None:
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                try:
                    guard.stage = "event_loop_cleanup"
                    loop = runner.get_loop()
                    application["controls"]["event_loop_cleanup"] = runner.run(server._drain_loop(asyncio, loop, started))
                    runner.close()
                    guard.close_loop_window()
                    _require(not guard.counts and not capture.overflow, "LATCHED_EFFECT_REFUSAL")
                    stages["event_loop_cleanup"].update(status="PASS", code="COMPLETED")
                except BaseException as exc:
                    stages["event_loop_cleanup"].update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                        code=_error_code(exc, "EVENT_LOOP_CLEANUP_FAILED"), **base._safe_failure(exc))
                    application["error_code"] = application["error_code"] or _error_code(exc, "EVENT_LOOP_CLEANUP_FAILED")
                    report["error_code"] = application["error_code"]
                finally:
                    guard.stage = None
        if application["error_code"] is None:
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                try:
                    inventory = stage("imported_module_inventory", lambda: base._module_inventory(guard.additional_module_origins()))
                    old_names = {item["module"] for item in baseline["provenance"]["imported_modules"]["sdk_server_tools_modules"]}
                    inventory["new_sdk_server_tools_modules"] = [item for item in inventory.pop("sdk_server_tools_modules")
                                                                 if item["module"] not in old_names]
                    inventory["baseline_module_records_retained"] = True
                    application["provenance"]["imported_modules"] = inventory
                    _require(application["provenance"]["workspace"] == server._workspace_manifest(candidate)
                             and base._read_regular(APP_CONFIG_PATH, 16384) == guard._config_raw,
                             "APPLICATION_OWNED_INPUT_CHANGED")
                except BaseException as exc:
                    application["error_code"] = _error_code(exc, "APPLICATION_INVENTORY_FAILED")
                    report["error_code"] = application["error_code"]
        if guard._initial_environment is not None:
            try:
                guard.restore_environment()
            except BaseException as exc:
                application["error_code"] = application["error_code"] or _error_code(exc, "APPLICATION_ENVIRONMENT_CLEANUP_UNCONFIRMED")
                report["error_code"] = application["error_code"]
        signal.setitimer(signal.ITIMER_REAL, 0)
        successful = (application["error_code"] is None and not guard.counts and not capture.overflow
                      and all(item["status"] == "PASS" for item in stages.values()))
        for name in POSITIVE_QUALIFICATIONS[3:]:
            application["qualifications"][name] = bool(successful)
        new_message = application["controls"].get("authenticated_message", {})
        application["qualifications"]["real_full_app_http_no_run_message_qualified"] = bool(
            successful and type(new_message) is dict
            and new_message.get("real_AgentServerApp_type") is True
            and new_message.get("real_ConversationService_lookup") is True
            and new_message.get("synthetic_user_messages_persisted") == 1
            and new_message.get("independent_EventLog_disk_readback") is True
            and new_message.get("server_run_branch_calls") == 0
            and new_message.get("model_requests") == 0
            and new_message.get("sdk_tool_actions") == 0
            and new_message.get("application_admission") == "BLOCKED"
            and new_message.get("terminal_cleanup", {}).get("owned_socket_leftover") is False)
        claimed=application["controls"].get("full_app_lease_claim",{})
        released=application["controls"].get("full_app_lease_release",{})
        application["qualifications"]["real_full_app_nonzero_lease_competing_owner_qualified"]=bool(
            successful and
            application["qualifications"]["real_full_app_http_no_run_message_qualified"]
            and type(claimed) is dict and type(released) is dict
            and claimed.get("ttl_seconds")==60
            and claimed.get("generation_one") is True
            and claimed.get("competing_owner_claim_refused") is True
            and claimed.get("wrong_owner_guarded_write_refused") is True
            and claimed.get("wrong_owner_release_is_noop") is True
            and claimed.get("lease_payload_unchanged") is True
            and claimed.get("original_owner_guarded_write_succeeded") is True
            and claimed.get("original_owner_post_message_guarded_write") is True
            and released.get("original_service_lease_released") is True
            and released.get("central_renewal_task_cancelled") is True
            and released.get("competing_owner_claim_after_release") is True
            and released.get("competing_owner_release_cleared_file") is True)
        application["guard"] = guard.application_result()
        application["captured_output"] = capture.result()
        application["elapsed_ms"] = round((time.monotonic() - started) * 1000, 3)
        report["elapsed_ms"] = application["elapsed_ms"]
        report["completed"] = True
    _require(len(base._canonical(report)) <= base.REPORT_LIMIT, "REPORT_TOO_LARGE")
    return report


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise base.ProbeError("INVALID_OPTIONS")


def main(argv=None):
    parser = SafeArgumentParser(prog="full_app_http_no_run_probe.py", allow_abbrev=False)
    parser.add_argument("--json", action="store_true")
    try:
        parser.parse_args(argv)
        report = run_application_probe()
        sys.stdout.write(json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")
        return 0
    except BaseException as exc:
        code = _error_code(exc, "APPLICATION_PROBE_FATAL")
        sys.stdout.write(json.dumps({"schema_version": 1, "admission": "BLOCKED", "activation_released": False,
                                    "completed": False, "error_code": code, **base._safe_failure(exc)},
                                   sort_keys=True, separators=(",", ":")) + "\n")
        return 2 if code == "INVALID_OPTIONS" else 3


if __name__ == "__main__":
    _exit_code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    # Explicit lifespan/loop cleanup is observed. General SDK atexit is not.
    os._exit(_exit_code)

