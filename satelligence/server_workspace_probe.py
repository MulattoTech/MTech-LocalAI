"""Real no-message ConversationService qualification in one disposable container.

The original installed-package probe runs first and its report is retained. This
extension uses only fixed public inputs and a freshly owned workspace. Effect
guards invoke genuine kernel/SDK operations; they do not substitute successful
application results. The surrounding container remains the isolation boundary.
"""
from __future__ import annotations

import _socket
import argparse
import contextlib
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import socket
import stat
import sys
import time


_BASE_PATH = Path(__file__).with_name("installed_runtime_probe.py")
base = sys.modules.get("installed_runtime_probe")
if base is None:
    _BASE_SPEC = importlib.util.spec_from_file_location("installed_runtime_probe", _BASE_PATH)
    if _BASE_SPEC is None or _BASE_SPEC.loader is None:
        raise RuntimeError("BASE_PROBE_UNAVAILABLE")
    base = importlib.util.module_from_spec(_BASE_SPEC)
    sys.modules[_BASE_SPEC.name] = base
    _BASE_SPEC.loader.exec_module(base)
elif Path(base.__file__).resolve() != _BASE_PATH.resolve():
    raise RuntimeError("BASE_PROBE_ORIGIN_INVALID")

ENTRY_PATH = Path("/opt/pilot/server_workspace_probe.py")
CONTRACT_PATH = Path("/opt/pilot/server-source-pins.json")
CONTRACT_SHA256 = "0e4ed3cddb8e418ea19ab5b3079df14c71b474c4cb9faf74b326590cb3aa2bd8"
WORKSPACE = Path("/pilot/workspace")
SERVICE_ROOT = Path("/pilot/state/server-conversations")
SETTINGS_PATH = Path("/pilot/state/settings.json")
GIT_PATH = Path("/usr/bin/git")
GIT_BYTES = 4082768
GIT_SHA256 = "356db14e102d68a1a37d8a1ac577dfd678d45d46e92f468bef8b7154e7bfdc60"
GIT_SOURCE = "/usr/local/lib/python3.13/site-packages/openhands/sdk/git/utils.py"
EVENT_SOURCE = "/usr/local/lib/python3.13/site-packages/openhands/agent_server/event_service.py"
SELECTOR_SOURCE = "/usr/local/lib/python3.13/asyncio/selector_events.py"
SOCKET_SOURCE = "/usr/local/lib/python3.13/socket.py"
SELECTOR_SHA256 = "1938ac8e095741b3c1237c6d7b72ede732b9dcbbe7452d81c171e2e9e48bb259"
SOCKET_SHA256 = "382289c864b6a74abf0f411ec254a1dea596a45463746b05a590f9547db19d03"
GIT_FILES = {
    ".git/HEAD": b"ref: refs/heads/pilot\n",
    ".git/config": b"[core]\n\trepositoryformatversion = 0\n\tbare = false\n",
}
GIT_DIRECTORIES = (".git", ".git/objects", ".git/refs", ".git/refs/heads")
STAGES = (
    "extra_source_pins", "owned_workspace", "server_imports", "derived_request",
    "event_loop_creation", "server_factory", "server_cleanup",
    "event_loop_cleanup", "imported_module_inventory",
)
QUALIFICATIONS = (
    "extra_source_pins_matched", "owned_workspace_verified", "derived_request_validated",
    "no_message_service_factory_qualified", "service_cleanup_qualified",
    "event_loop_cleanup_qualified", "full_fastapi_application_qualified",
    "http_authentication_qualified", "conversation_lease_lifecycle_qualified",
    "full_agent_tool_initialization_qualified", "first_message_ambient_paths_qualified",
    "normal_interpreter_and_sdk_shutdown_qualified", "model_or_inference_qualified",
    "compiled_canvas_server_qualified", "live_application_admission_qualified",
)


def _require(value, code):
    base._require(value, code)


def _error_code(exc, fallback):
    # SDK/dependency exceptions can carry arbitrary .code values. Only our
    # fixed-code exception types may cross the public reporting boundary.
    return exc.code if isinstance(exc, (base.ProbeError, base.GuardDenied)) else fallback


def _frame_is(frame, module, name, path, line=None):
    return (frame is not None and frame.f_globals.get("__name__") == module
            and frame.f_code.co_name == name and frame.f_code.co_filename == path
            and (line is None or frame.f_code.co_firstlineno == line))


def _in_stack(target):
    if target is None:
        return False
    frame = sys._getframe(1)
    for _ in range(24):
        if frame is target:
            return True
        if frame is None:
            break
        frame = frame.f_back
    return False


def _image_git_bytes():
    """Read one fixed immutable image binary; do not broaden base image roots."""
    _require(GIT_PATH.resolve() == GIT_PATH and base._IMAGE_MOUNTS is not None,
             "GIT_BINARY_BOUNDARY_INVALID")
    mounts = [(path, info) for path, info in base._IMAGE_MOUNTS.items()
              if path == "/" or str(GIT_PATH) == path or str(GIT_PATH).startswith(path + "/")]
    _require(mounts and max(mounts, key=lambda item: len(item[0]))[1].get("read_only") is True,
             "GIT_BINARY_NOT_READONLY")
    before = GIT_PATH.lstat()
    _require(stat.S_ISREG(before.st_mode) and not stat.S_ISLNK(before.st_mode)
             and before.st_nlink >= 1 and before.st_size == GIT_BYTES
             and before.st_uid == 0 and before.st_gid == 0
             and stat.S_IMODE(before.st_mode) == 0o755, "GIT_BINARY_BOUNDARY_INVALID")
    descriptor = os.open(GIT_PATH, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(descriptor)
        _require(base._identity(before) == base._identity(opened), "GIT_BINARY_CHANGED")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(GIT_BYTES + 1)
        _require(len(raw) == GIT_BYTES and hashlib.sha256(raw).hexdigest() == GIT_SHA256
                 and base._identity(opened) == base._identity(os.fstat(descriptor))
                 == base._identity(GIT_PATH.lstat()), "GIT_BINARY_CHANGED")
    finally:
        os.close(descriptor)
    # The unmodified SDK invokes 'git'. Its fixed PATH must select this binary.
    import shutil
    _require(shutil.which("git") == str(GIT_PATH), "GIT_PATH_RESOLUTION_UNQUALIFIED")
    return raw


class ServerEffectGuard(base.EffectGuard):
    """Two additional source-bound effects, with the original refusals intact."""

    def __init__(self):
        super().__init__()
        self.entry_source = None
        self.sources_verified = False
        self._original_raw_pair = _socket.socketpair
        self._original_send = socket.socket.send
        self._original_recv = socket.socket.recv
        self._make_frame = None
        self._git_frame = None
        self._git_subprocess_frame = None
        self._loop = None
        self._ssock = None
        self._csock = None
        self._raw_sockets = ()
        self._wrapped_sockets = []
        self._loop_window = False
        self._pipe = {
            "source_verified": False, "loop_creations": 0, "raw_socketpair_attempts": 0,
            "socket_creation_attempts": 0, "socket_pair_observed": False,
            "wakeup_send_attempts": 0, "wakeup_bytes_sent": 0,
            "wakeup_read_attempts": 0, "wakeup_bytes_received": 0,
            "closed_or_never_opened": True, "window_closed": True, "completed": False,
        }
        self._git = {
            "source_verified": False, "binary_verified": False, "validation_calls": 0,
            "process_attempts": 0, "returncode": None, "expected_output_observed": False,
            "environment_rechecked": False, "completed": False, "window_closed": True,
        }

    def bind_entry_source(self):
        raw = base._read_regular(ENTRY_PATH, 131072)
        self.entry_source = {
            "origin": "probe/server_workspace_probe.py", "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "identity_verified_by_host_not_process": True,
        }
        return dict(self.entry_source)

    def additional_module_origins(self):
        _require(self.entry_source is not None, "EXTENSION_SOURCE_UNBOUND")
        base._read_regular(ENTRY_PATH, 131072, expected_bytes=self.entry_source["bytes"],
                           expected_sha256=self.entry_source["sha256"])
        return {str(ENTRY_PATH): self.entry_source["sha256"]}

    def mark_sources_verified(self):
        self.sources_verified = True
        self._pipe["source_verified"] = True
        self._git["source_verified"] = True
        self._git["binary_verified"] = True

    def open_loop_window(self):
        if not (self.active and self.sources_verified and not self._loop_window
                and self._pipe["loop_creations"] == 0 and self.stage == "event_loop_creation"):
            self.deny("SELF_PIPE_WINDOW_DENIED")
        self._loop_window = True
        self._pipe["window_closed"] = False

    def enter_make_self_pipe(self, frame):
        if not (self.active and self._loop_window and self.sources_verified
                and self.stage == "event_loop_creation" and self._pipe["loop_creations"] == 0
                and _frame_is(frame, "asyncio.selector_events", "_make_self_pipe", SELECTOR_SOURCE, 118)):
            self.deny("SELF_PIPE_CALLER_DENIED")
        self._make_frame = frame
        self._loop = frame.f_locals.get("self")
        self._pipe["loop_creations"] = 1

    def raw_socketpair(self, family=None, kind=socket.SOCK_STREAM, proto=0, **kwargs):
        caller = sys._getframe(1)
        # The installed socket.socketpair body remains unchanged. This guard
        # calls the genuine native primitive, which has no Python audit event.
        if not (_in_stack(self._make_frame) and self._loop_window and self.sources_verified
                and self.stage == "event_loop_creation"
                and _frame_is(caller, "socket", "socketpair", SOCKET_SOURCE, 657)
                and not kwargs and not isinstance(family, bool) and not isinstance(kind, bool)
                and family == socket.AF_UNIX and kind == socket.SOCK_STREAM and proto == 0
                and type(proto) is int and self._pipe["raw_socketpair_attempts"] == 0):
            self.deny("RAW_SOCKETPAIR_DENIED")
        self._pipe["raw_socketpair_attempts"] = 1
        self._pipe["closed_or_never_opened"] = False
        pair = self._original_raw_pair(family, kind, proto)
        if not (type(pair) is tuple and len(pair) == 2 and pair[0] is not pair[1]):
            self.deny("SELF_PIPE_PAIR_INVALID")
        self._raw_sockets = pair
        return pair

    def track_self_pipe_socket(self, args):
        if not (self._loop_window and _in_stack(self._make_frame) and self.stage == "event_loop_creation"
                and len(args) == 4 and self._pipe["raw_socketpair_attempts"] == 1
                and args[1] == socket.AF_UNIX and args[2] == socket.SOCK_STREAM
                and type(args[3]) is int and args[3] == 0
                and self._pipe["socket_creation_attempts"] < 2):
            self.deny("SELF_PIPE_SOCKET_DENIED")
        self._pipe["socket_creation_attempts"] += 1
        self._wrapped_sockets.append(args[0])

    def leave_make_self_pipe(self, frame, result):
        if frame is not self._make_frame or result is not None:
            self.deny("SELF_PIPE_RESULT_INVALID")
        self._ssock = getattr(self._loop, "_ssock", None)
        self._csock = getattr(self._loop, "_csock", None)
        pair = (self._ssock, self._csock)
        if not (self._pipe["raw_socketpair_attempts"] == 1
                and self._pipe["socket_creation_attempts"] == 2
                and len(self._raw_sockets) == 2 and all(s.fileno() == -1 for s in self._raw_sockets)
                and len(self._wrapped_sockets) == 2 and pair[0] is not pair[1]
                and all(any(s is observed for observed in self._wrapped_sockets) for s in pair)
                and all(s.fileno() >= 0 and s.family == socket.AF_UNIX
                        and s.type == socket.SOCK_STREAM and s.proto == 0
                        and s.getblocking() is False for s in pair)):
            self.deny("SELF_PIPE_RESULT_INVALID")
        self._pipe["socket_pair_observed"] = True
        self._make_frame = None

    def self_pipe_send(self, sock, data, flags=0):
        caller = sys._getframe(1)
        if caller.f_code.co_filename == __file__ and caller.f_code.co_name == "guarded_send":
            caller = caller.f_back
        if not (self.active and self._loop_window and self._pipe["socket_pair_observed"]
                and sock is self._csock and type(data) is bytes and data == b"\0"
                and type(flags) is int and flags == 0
                and _frame_is(caller, "asyncio.selector_events", "_write_to_self", SELECTOR_SOURCE, 141)
                and caller.f_locals.get("self") is self._loop
                and self._pipe["wakeup_send_attempts"] < 256):
            self.deny("SELF_PIPE_SEND_DENIED")
        self._pipe["wakeup_send_attempts"] += 1
        count = self._original_send(sock, data, flags)
        if count != 1:
            self.deny("SELF_PIPE_SEND_RESULT_INVALID")
        self._pipe["wakeup_bytes_sent"] += count
        return count

    def self_pipe_recv(self, sock, count, flags=0):
        caller = sys._getframe(1)
        if caller.f_code.co_filename == __file__ and caller.f_code.co_name == "guarded_recv":
            caller = caller.f_back
        if not (self.active and self._loop_window and self._pipe["socket_pair_observed"]
                and sock is self._ssock and type(count) is int and count == 4096
                and type(flags) is int and flags == 0
                and _frame_is(caller, "asyncio.selector_events", "_read_from_self", SELECTOR_SOURCE, 129)
                and caller.f_locals.get("self") is self._loop
                and self._pipe["wakeup_read_attempts"] < 512):
            self.deny("SELF_PIPE_READ_DENIED")
        self._pipe["wakeup_read_attempts"] += 1
        data = self._original_recv(sock, count, flags)
        if type(data) is not bytes or len(data) > count or any(data):
            self.deny("SELF_PIPE_READ_RESULT_INVALID")
        self._pipe["wakeup_bytes_received"] += len(data)
        return data

    def close_loop_window(self):
        self._loop_window = False
        self._pipe["window_closed"] = True
        sockets = list(self._raw_sockets) + self._wrapped_sockets
        closed = all(sock.fileno() == -1 for sock in sockets)
        self._pipe["closed_or_never_opened"] = closed
        self._pipe["completed"] = bool(closed and self._pipe["socket_pair_observed"]
                                       and self._loop is not None and self._loop.is_closed())
        if not self._pipe["completed"]:
            self.deny("SELF_PIPE_CLEANUP_UNCONFIRMED")

    def enter_git_validation(self, frame):
        parent = frame.f_back
        if not (self.active and self.stage == "server_factory" and self.sources_verified
                and self._git["validation_calls"] == 0
                and _frame_is(frame, "openhands.sdk.git.utils", "validate_git_repository", GIT_SOURCE, 501)
                and _frame_is(parent, "openhands.agent_server.event_service",
                              "_ensure_workspace_is_git_repo", EVENT_SOURCE, 1239)
                and Path(frame.f_locals.get("repo_dir", "")).resolve() == WORKSPACE):
            self.deny("GIT_VALIDATION_CALLER_DENIED")
        self._git["validation_calls"] = 1
        self._git["window_closed"] = False
        self._git_frame = frame

    def track_git_process(self, args):
        environment = dict(os.environ)
        protected = {"PATH", "HOME", "XDG_CONFIG_HOME", "TMPDIR", "TMP", "TEMP", "LANG", "LC_ALL"}
        protected.update(key for key in base.ENVIRONMENT if key.startswith("GIT_"))
        if (any(environment.get(key) != base.ENVIRONMENT[key] for key in protected)
                or any(key.startswith(("GIT_", "LD_", "DYLD_", "PYTHON"))
                       and (key not in base.ENVIRONMENT or environment[key] != base.ENVIRONMENT[key])
                       for key in environment)):
            self.deny("GIT_ENVIRONMENT_UNQUALIFIED")
        if not (self.active and self.stage == "server_factory" and self.sources_verified
                and _in_stack(self._git_frame) and self._git_subprocess_frame is not None
                and len(args) == 4 and args[0] == "git"
                and type(args[1]) is list and args[1] == ["git", "rev-parse", "--git-dir"]
                and Path(args[2]).resolve() == WORKSPACE and args[3] is None
                and self._git["process_attempts"] == 0):
            self.deny("GIT_PROCESS_DENIED")
        self._git["environment_rechecked"] = True
        self._git["process_attempts"] = 1

    def leave_git_subprocess(self, result):
        if not (type(result).__module__ == "subprocess" and type(result).__name__ == "CompletedProcess"
                and type(result.returncode) is int and result.returncode == 0
                and result.args == ["git", "rev-parse", "--git-dir"]
                and result.stdout == ".git\n" and result.stderr == ""):
            self.deny("GIT_VALIDATION_RESULT_INVALID")
        self._git["returncode"] = result.returncode
        self._git["expected_output_observed"] = True
        self._git_subprocess_frame = None

    def _path(self, value, write=False):
        if not write and isinstance(value, (str, bytes, os.PathLike)) and os.fsdecode(value) == str(GIT_PATH):
            return
        super()._path(value, write=write)

    def audit(self, event, args):
        if not self.active:
            return
        if event == "socket.__new__" and self._make_frame is not None:
            self.track_self_pipe_socket(args)
            return
        if event == "subprocess.Popen" and self._git_frame is not None:
            self.track_git_process(args)
            return
        super().audit(event, args)

    def profile(self, frame, event, arg):
        if event not in ("call", "return"):
            return super().profile(frame, event, arg)
        if event == "return" and frame is not self._make_frame and frame is not self._git_frame \
                and frame is not self._git_subprocess_frame:
            return super().profile(frame, event, arg)
        if self.active:
            module = frame.f_globals.get("__name__", "")
            name = frame.f_code.co_name
            if event == "call":
                if module == "asyncio.selector_events" and name == "_make_self_pipe":
                    self.enter_make_self_pipe(frame)
                elif module == "openhands.sdk.git.utils" and name == "validate_git_repository":
                    self.enter_git_validation(frame)
                elif module == "openhands.sdk.git.utils" and name == "_run_git_subprocess":
                    if not (_in_stack(self._git_frame) and self._git_subprocess_frame is None
                            and _frame_is(frame, module, name, GIT_SOURCE, 24)
                            and frame.f_locals.get("args") == ["git", "rev-parse", "--git-dir"]
                            and frame.f_locals.get("timeout") == 30):
                        self.deny("GIT_SUBPROCESS_CALLER_DENIED")
                    self._git_subprocess_frame = frame
                elif module == "openhands.agent_server.event_service" and name in {
                        "run", "send_message", "generate_title", "ask_agent", "condense", "start_goal_loop"}:
                    self.deny("SERVER_CONVERSATION_EXECUTION_DENIED")
            elif event == "return":
                if frame is self._make_frame:
                    self.leave_make_self_pipe(frame, arg)
                elif frame is self._git_subprocess_frame:
                    self.leave_git_subprocess(arg)
                elif frame is self._git_frame:
                    if not (isinstance(arg, Path) and arg == WORKSPACE and self._git["process_attempts"] == 1
                            and self._git["expected_output_observed"]):
                        self.deny("GIT_VALIDATION_RESULT_INVALID")
                    self._git["completed"] = True
                    self._git["window_closed"] = True
                    self._git_frame = None
        super().profile(frame, event, arg)

    def install(self):
        super().install()
        # These call the genuine primitives after source/frame/object checks.
        # The argument signatures match the reviewed callers exactly.
        _socket.socketpair = self.raw_socketpair
        def guarded_send(sock, data, flags=0):
            return self.self_pipe_send(sock, data, flags)
        def guarded_recv(sock, count, flags=0):
            return self.self_pipe_recv(sock, count, flags)
        socket.socket.send = guarded_send
        socket.socket.recv = guarded_recv

    def server_result(self):
        return {
            "unexpected_denials": sum(self.counts.values()), "counts": dict(sorted(self.counts.items())),
            "denied_process_attempts": list(self.process_attempts),
            "git_validation": dict(self._git), "asyncio_self_pipe": dict(self._pipe),
            "application_methods_stubbed_to_success": False,
            "python_interception_is_os_sandbox": False,
            "all_subprocess_internals_intercepted": False,
        }


def _server_pins(guard):
    raw = base._read_regular(CONTRACT_PATH, 65536, expected_sha256=CONTRACT_SHA256)
    contract = base._strict_json(raw)
    _require(type(contract) is dict and contract.get("schema_version") == 1
             and contract.get("base_contract_sha256") == base.CONTRACT_SHA256
             and contract.get("image_id") == base.IMAGE_ID, "SERVER_CONTRACT_INVALID")
    files = contract.get("files")
    _require(type(files) is list and len(files) == 13
             and sum(item["bytes"] for item in files) == 4378339,
             "SERVER_CONTRACT_INVALID")
    records = []
    for item in files:
        path = Path(item["path"])
        if path == GIT_PATH:
            data = _image_git_bytes()
        else:
            _require(path.is_relative_to(Path("/usr/local/lib/python3.13")),
                     "SERVER_SOURCE_PATH_INVALID")
            data = base._read_regular(path, 262144, expected_sha256=item["sha256"],
                                      expected_bytes=item["bytes"], image_file=True)
        _require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"],
                 "SERVER_SOURCE_PIN_MISMATCH")
        records.append({"path": item["path"], "bytes": len(data), "sha256": item["sha256"]})
    guard.mark_sources_verified()
    return {"contract_sha256": CONTRACT_SHA256, "matched_files": len(records),
            "matched_bytes": sum(item["bytes"] for item in records),
            "manifest_sha256": hashlib.sha256(base._canonical(records)).hexdigest(),
            "files": records, "full_native_library_closure_qualified": False}


def _workspace_manifest(candidate):
    _require(WORKSPACE.is_dir() and not WORKSPACE.is_symlink(), "WORKSPACE_BOUNDARY_INVALID")
    expected = {item["path"]: (item["bytes"], item["sha256"]) for item in candidate["corpus"]["files"]}
    expected.update({name: (len(data), hashlib.sha256(data).hexdigest()) for name, data in GIT_FILES.items()})
    required_dirs = {"docs", *GIT_DIRECTORIES}
    files, directories = set(), set()
    for path in WORKSPACE.rglob("*"):
        relative = path.relative_to(WORKSPACE).as_posix()
        mode = path.lstat().st_mode
        _require(not stat.S_ISLNK(mode), "WORKSPACE_LINK_DENIED")
        if stat.S_ISDIR(mode):
            directories.add(relative)
        elif stat.S_ISREG(mode):
            files.add(relative)
        else:
            raise base.ProbeError("WORKSPACE_MEMBER_TYPE_INVALID")
    _require(files == set(expected) and directories == required_dirs, "WORKSPACE_LAYOUT_INVALID")
    records = []
    for name in sorted(expected):
        size, digest = expected[name]
        path = WORKSPACE / name
        raw = base._read_regular(path, 32768, expected_bytes=size, expected_sha256=digest)
        _require(path.lstat().st_mode & 0o222 == 0, "WORKSPACE_MEMBER_WRITABLE")
        records.append({"path": name, "bytes": len(raw), "sha256": digest})
    return {"files": records, "directories": sorted(directories),
            "manifest_sha256": hashlib.sha256(base._canonical(records)).hexdigest(),
            "public_corpus_files": 4, "git_metadata_files": 2,
            "source_checkout_or_private_state_copied": False,
            "git_commits_or_remotes_created": False}


def _prepare_workspace(candidate):
    _require(not WORKSPACE.exists() and not WORKSPACE.is_symlink(), "WORKSPACE_NOT_FRESH")
    WORKSPACE.mkdir(mode=0o700)
    (WORKSPACE / "docs").mkdir(mode=0o700)
    for directory in GIT_DIRECTORIES:
        (WORKSPACE / directory).mkdir(mode=0o700)
    for item in candidate["corpus"]["files"]:
        data = base._read_regular(base.CORPUS / item["path"], 32768,
                                  expected_bytes=item["bytes"], expected_sha256=item["sha256"])
        with (WORKSPACE / item["path"]).open("xb") as stream:
            stream.write(data)
        (WORKSPACE / item["path"]).chmod(0o444)
    for name, data in GIT_FILES.items():
        with (WORKSPACE / name).open("xb") as stream:
            stream.write(data)
        (WORKSPACE / name).chmod(0o444)
    for directory in sorted(GIT_DIRECTORIES, key=len, reverse=True):
        (WORKSPACE / directory).chmod(0o555)
    return _workspace_manifest(candidate)


def _server_imports():
    # Actual modules with their real import graph. No FastAPI lifespan is run.
    service = importlib.import_module("openhands.agent_server.conversation_service")
    persistence = importlib.import_module("openhands.agent_server.persistence")
    telemetry = importlib.import_module("openhands.agent_server.telemetry")
    request = importlib.import_module("openhands.sdk.conversation.request")
    asyncio = importlib.import_module("asyncio")
    return service, persistence, telemetry, request, asyncio


def _derived_request(candidate, modules):
    data = json.loads(json.dumps(candidate["request"]))
    data["workspace"]["working_dir"] = str(WORKSPACE)
    request = modules[3].StartConversationRequest.model_validate(data)
    expected_keys = set(data)
    for key in ("agent", "agent_settings"):
        if data.get(key) is None:
            expected_keys.discard(key)
    _require(set(request.model_fields_set) == expected_keys
             and request.workspace.working_dir == str(WORKSPACE)
             and request.initial_message is None and request.agent is None
             and request.agent_profile_id is None and request.agent_launch_additions is None
             and request.autotitle is False and request.worktree is False
             and request.parent_conversation_id is None and request.hook_config is None
             and request.plugins == [] and request.client_tools == []
             and request.tool_module_qualnames == {} and not request.agent_definitions
             and request.secrets == {} and request.security_analyzer is None
             and type(request.confirmation_policy).__name__ == "AlwaysConfirm",
             "SERVER_REQUEST_READBACK_MISMATCH")
    normalized = json.loads(json.dumps(data))
    normalized["workspace"]["working_dir"] = candidate["request"]["workspace"]["working_dir"]
    _require(normalized == candidate["request"], "SERVER_REQUEST_DERIVATION_INVALID")
    return request, {"base_candidate_sha256": base.CANDIDATE_SHA256,
                     "derived_request_sha256": hashlib.sha256(base._canonical(data)).hexdigest(),
                     "changed_fields": ["workspace.working_dir"],
                     "conversation_id_preserved": True}


def _conversation_controls(service, event_service, conversation, request, created):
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
        "workspace_matches_owned_copy": state.workspace.working_dir == str(WORKSPACE),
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
        "lease_disabled_by_explicit_configuration": service.lease_ttl_seconds == 0
            and event_service._lease is None and event_service._lease_generation is None,
        "idle_eviction_disabled": service.conversation_idle_ttl_seconds is None
            and service._eviction_task is None,
        "central_renewal_task_created": service._lease_renewal_task is not None,
        "autotitle_disabled": event_service.stored.autotitle is False,
        "no_credentials_or_mcp_provider": event_service.credential_bindings == {}
            and event_service.mcp_tool_provider is None and event_service.cipher is None,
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


def _owned_persistence_readback(event_service):
    directory = event_service.conversation_dir
    _require(directory == SERVICE_ROOT / event_service.stored.id.hex
             and directory.is_dir() and not directory.is_symlink(), "SERVER_PERSISTENCE_BOUNDARY_INVALID")
    required = ("meta.json", "base_state.json")
    for name in required:
        path = directory / name
        raw = base._read_regular(path, 262144)
        _require(type(base._strict_json(raw)) is dict, "SERVER_PERSISTENCE_JSON_INVALID")
    return {"meta_json_present": True, "base_state_json_present": True,
            "fresh_owned_conversation_only": True, "contents_emitted": False}


async def _exercise_service(modules, request, candidate, guard, stage_items, controls, started):
    service_module, persistence, telemetry, _, asyncio = modules
    service = service_module.ConversationService(
        conversations_dir=SERVICE_ROOT, webhook_specs=[], session_api_key=None,
        cipher=None, runtime_cipher_resolver=None, mcp_tool_provider=None, secrets_store=None,
        max_concurrent_runs=1, lease_ttl_seconds=0, conversation_idle_ttl_seconds=None,
        conversation_worktree_root=Path("/pilot/state/worktrees"),
        acp_skill_sourcing="native", enable_browser=False,
    )
    enter_attempted, entered, event_service, conversation = False, False, None, None
    factory_error = None
    guard.stage = "server_factory"
    try:
        _require(time.monotonic() - started < base.TIMEOUT_SECONDS, "PROBE_DEADLINE")
        _require(not SETTINGS_PATH.exists() and not SETTINGS_PATH.is_symlink()
                 and not SERVICE_ROOT.exists(), "SERVER_STATE_NOT_FRESH")
        controls["fresh_state"] = {
            "settings_file_absent_before": True, "settings_store_empty": False,
            "default_memory_disabled": False, "process_telemetry_disabled": False,
            "settings_file_absent_after": False,
        }
        # This uses the real fresh settings store/default. Constructing its
        # default LLM is not a model request and remains guarded like all imports.
        settings_store = persistence.get_settings_store()
        _require(settings_store.load() is None, "SERVER_SETTINGS_NOT_EMPTY")
        controls["fresh_state"]["settings_store_empty"] = True
        default_settings = persistence.PersistedSettings()
        context = default_settings.agent_settings.agent_context
        _require(context is not None and context.load_memory is False, "SERVER_DEFAULT_MEMORY_UNQUALIFIED")
        controls["fresh_state"]["default_memory_disabled"] = True
        _require(telemetry.get_telemetry_sink().enabled is False, "SERVER_TELEMETRY_NOT_DISABLED")
        controls["fresh_state"]["process_telemetry_disabled"] = True
        enter_attempted = True
        await service.__aenter__()
        entered = True
        _require(service._conversation_records == {} and service._event_services == {},
                 "SERVER_CATALOG_NOT_EMPTY")
        info, created = await service.start_conversation(request)
        event_service = await service.get_event_service(request.conversation_id)
        _require(event_service is not None, "SERVER_EVENT_SERVICE_MISSING")
        conversation = event_service.get_conversation()
        controls["factory"] = _conversation_controls(service, event_service, conversation, request, created)
        controls["factory"]["returned_id_matches"] = info.id == request.conversation_id
        _require(controls["factory"]["returned_id_matches"], "SERVER_ID_MISMATCH")
        controls["persistence"] = _owned_persistence_readback(event_service)
        _require(not SETTINGS_PATH.exists() and not SETTINGS_PATH.is_symlink(), "SERVER_SETTINGS_CHANGED")
        controls["fresh_state"]["settings_file_absent_after"] = True
        _workspace_manifest(candidate)
        _require(guard._git["completed"] and not guard.counts, "LATCHED_EFFECT_REFUSAL")
        stage_items["server_factory"].update(status="PASS", code="COMPLETED")
    except BaseException as exc:
        factory_error = exc
        stage_items["server_factory"].update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                                              code=_error_code(exc, "SERVER_FACTORY_FAILED"),
                                              **base._safe_failure(exc))
    finally:
        guard.stage = "server_cleanup"
        if enter_attempted:
            try:
                await service.__aexit__(None, None, None)
                cleanup = {
                    "service_map_cleared": service._event_services is None,
                    "record_map_cleared": service._conversation_records == {},
                    "credential_map_cleared": service._credential_bindings == {},
                    "central_renewal_task_cancelled": service._lease_renewal_task is None,
                    "idle_eviction_task_absent": service._eviction_task is None,
                    "run_executor_released": service._run_executor is None,
                }
                _require(all(cleanup.values()), "SERVER_CLEANUP_UNCONFIRMED")
                cleanup["service_fully_entered"] = entered
                cleanup["event_service_closed"] = event_service is not None and event_service._conversation is None
                cleanup["local_conversation_closed"] = conversation is not None and conversation._cleanup_complete is True
                if event_service is not None or conversation is not None:
                    _require(cleanup["event_service_closed"] and cleanup["local_conversation_closed"],
                             "SERVER_CLEANUP_UNCONFIRMED")
                cleanup["normal_sdk_or_interpreter_shutdown_qualified"] = False
                controls["cleanup"] = cleanup
                stage_items["server_cleanup"].update(status="PASS", code="COMPLETED")
            except BaseException as exc:
                stage_items["server_cleanup"].update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                                                      code=_error_code(exc, "SERVER_CLEANUP_FAILED"),
                                                      **base._safe_failure(exc))
                if factory_error is None:
                    factory_error = exc
        else:
            stage_items["server_cleanup"].update(status="NOT_RUN", code="SERVICE_NOT_ENTERED")
        guard.stage = None
    if factory_error is not None:
        raise factory_error


async def _drain_loop(asyncio, loop, started):
    current = asyncio.current_task()
    _require(not [task for task in asyncio.all_tasks(loop) if task is not current and not task.done()],
             "SERVER_TASKS_LEFT_PENDING")
    await loop.shutdown_asyncgens()
    remaining = base.TIMEOUT_SECONDS - (time.monotonic() - started)
    _require(remaining > 0, "PROBE_DEADLINE")
    executor = loop._default_executor
    await loop.shutdown_default_executor(timeout=remaining)
    threads = tuple(executor._threads) if executor is not None else ()
    _require(not any(thread.is_alive() for thread in threads), "DEFAULT_EXECUTOR_THREADS_UNCONFIRMED")
    return {"other_asyncio_tasks_absent": True, "async_generators_shutdown_observed": True,
            "default_executor_threads_observed_joined": True,
            "default_executor_thread_count": len(threads),
            "all_sdk_threads_or_normal_shutdown_qualified": False}


def run_server_probe():
    started = time.monotonic()
    guard = ServerEffectGuard()
    entry = guard.bind_entry_source()
    baseline = base.run_probe(guard=guard)
    report = {
        "schema_version": 1, "scope": "installed_no_message_server_factory_owned_workspace",
        "admission": "BLOCKED", "activation_released": False, "completed": False,
        "baseline": baseline,
        "server": {
            "contract_sha256": CONTRACT_SHA256, "entry_source": entry,
            "stages": [{"name": name, "status": "NOT_RUN", "code": "PREVIOUS_STAGE_REQUIRED"}
                       for name in STAGES],
            "qualifications": {name: False for name in QUALIFICATIONS},
            "controls": {}, "provenance": {}, "error_code": None,
            "limits": {"overall_cooperative_seconds": base.TIMEOUT_SECONDS,
                       "report_bytes": base.REPORT_LIMIT, "python_log_bytes": base.LOG_LIMIT,
                       "separate_host_deadline_and_cleanup_required": True},
        },
        "error_code": None,
    }
    server = report["server"]
    stage_items = {item["name"]: item for item in server["stages"]}
    capture = base.BoundedCapture(cap=max(0, base.LOG_LIMIT - baseline["captured_output"]["observed_bytes"]))
    runner = None

    def stage(name, function):
        guard.stage = name
        try:
            _require(time.monotonic() - started < base.TIMEOUT_SECONDS, "PROBE_DEADLINE")
            result = function()
            _require(not guard.counts and not capture.overflow, "LATCHED_EFFECT_REFUSAL")
            stage_items[name].update(status="PASS", code="COMPLETED")
            return result
        except BaseException as exc:
            stage_items[name].update(status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                                     code=_error_code(exc, "SERVER_STAGE_FAILED"), **base._safe_failure(exc))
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
            remaining = base.TIMEOUT_SECONDS - (time.monotonic() - started)
            _require(remaining > 0, "PROBE_DEADLINE")
            signal.signal(signal.SIGALRM, alarm)
            signal.setitimer(signal.ITIMER_REAL, remaining)
            server["provenance"]["extra_source_pins"] = stage("extra_source_pins", lambda: _server_pins(guard))
            server["qualifications"]["extra_source_pins_matched"] = True
            candidate = base._strict_json(base._read_regular(base.CANDIDATE_PATH, 16384,
                                                             expected_sha256=base.CANDIDATE_SHA256))
            server["provenance"]["workspace"] = stage("owned_workspace", lambda: _prepare_workspace(candidate))
            server["qualifications"]["owned_workspace_verified"] = True
            modules = stage("server_imports", _server_imports)
            request, server["provenance"]["request"] = stage("derived_request",
                                                             lambda: _derived_request(candidate, modules))
            server["qualifications"]["derived_request_validated"] = True

            def make_loop():
                nonlocal runner
                guard.open_loop_window()
                runner = modules[4].Runner()
                runner.__enter__()
                _require(runner.get_loop() is guard._loop and guard._pipe["socket_pair_observed"],
                         "EVENT_LOOP_READBACK_MISMATCH")
                return None
            stage("event_loop_creation", make_loop)
            runner.run(_exercise_service(modules, request, candidate, guard, stage_items,
                                         server["controls"], started))
    except BaseException as exc:
        server["error_code"] = _error_code(exc, "SERVER_STAGE_FAILED")
        report["error_code"] = server["error_code"]
    finally:
        if runner is not None:
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                try:
                    guard.stage = "event_loop_cleanup"
                    loop = runner.get_loop()
                    server["controls"]["event_loop_cleanup"] = runner.run(_drain_loop(modules[4], loop, started))
                    runner.close()
                    guard.close_loop_window()
                    _require(not guard.counts and not capture.overflow, "LATCHED_EFFECT_REFUSAL")
                    stage_items["event_loop_cleanup"].update(status="PASS", code="COMPLETED")
                except BaseException as exc:
                    stage_items["event_loop_cleanup"].update(
                        status="REFUSED" if isinstance(exc, base.GuardDenied) else "FAILED",
                        code=_error_code(exc, "EVENT_LOOP_CLEANUP_FAILED"), **base._safe_failure(exc))
                    server["error_code"] = server["error_code"] or _error_code(exc, "EVENT_LOOP_CLEANUP_FAILED")
                    report["error_code"] = server["error_code"]
                finally:
                    guard.stage = None
        if server["error_code"] is None:
            with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
                try:
                    inventory = stage("imported_module_inventory",
                                      lambda: base._module_inventory(guard.additional_module_origins()))
                    old_names = {item["module"] for item in baseline["provenance"]["imported_modules"]
                                 ["sdk_server_tools_modules"]}
                    inventory["new_sdk_server_tools_modules"] = [
                        item for item in inventory.pop("sdk_server_tools_modules") if item["module"] not in old_names]
                    inventory["baseline_module_records_retained"] = True
                    server["provenance"]["imported_modules"] = inventory
                    _require(server["provenance"]["workspace"] == _workspace_manifest(candidate),
                             "WORKSPACE_CHANGED")
                except BaseException as exc:
                    server["error_code"] = _error_code(exc, "SERVER_INVENTORY_FAILED")
                    report["error_code"] = server["error_code"]
        signal.setitimer(signal.ITIMER_REAL, 0)
        successful = server["error_code"] is None and not guard.counts and not capture.overflow
        if successful:
            for key in ("no_message_service_factory_qualified", "service_cleanup_qualified",
                        "event_loop_cleanup_qualified"):
                server["qualifications"][key] = True
        else:
            for key in ("no_message_service_factory_qualified", "service_cleanup_qualified",
                        "event_loop_cleanup_qualified"):
                server["qualifications"][key] = False
        server["guard"] = guard.server_result()
        server["captured_output"] = capture.result()
        server["elapsed_ms"] = round((time.monotonic() - started) * 1000, 3)
        report["elapsed_ms"] = server["elapsed_ms"]
        report["completed"] = True
    _require(len(base._canonical(report)) <= base.REPORT_LIMIT, "REPORT_TOO_LARGE")
    return report


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "server_workspace_probe: invalid options\n")


def main(argv=None):
    parser = SafeArgumentParser(prog="server_workspace_probe", allow_abbrev=False)
    parser.add_argument("--json", action="store_true")
    parser.parse_args(argv)
    try:
        if __name__ == "__main__":
            # The host sets this with Python -X before any entry-module
            # stdlib imports. A later assignment would not attest socket.py.
            _require(sys._xoptions.get("pycache_prefix") == "/pilot/cache/pyc"
                     and sys.pycache_prefix == "/pilot/cache/pyc",
                     "ENTRY_PYCACHE_PREFIX_UNQUALIFIED")
        report = run_server_probe()
        sys.stdout.write(base._canonical(report).decode("ascii") + "\n")
        return 0
    except BaseException as exc:
        report = {"schema_version": 1, "admission": "BLOCKED", "activation_released": False,
                  "completed": False, "error_code": _error_code(exc, "SERVER_PROBE_FATAL"),
                  **base._safe_failure(exc)}
        sys.stdout.write(base._canonical(report).decode("ascii") + "\n")
        return 3


if __name__ == "__main__":
    code = main()
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except BaseException:
        os._exit(3)
    # Explicit service/loop cleanup is observed; general interpreter atexit
    # callbacks remain outside this disposable qualification route.
    os._exit(code)
