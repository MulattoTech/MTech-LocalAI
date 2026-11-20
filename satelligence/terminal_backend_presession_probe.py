"""SAT-B01m2c-a: source-bound terminal auto-detection and pre-session gate.

Execute only in a new, owned, network-none, read-only, nonroot CPU container.
Calls the *real* installed TerminalExecutor initializer until the exact
TmuxPanePool._new_owned_session boundary, which is trapped before any tmux
server/session/shell is created. Exactly one pinned tmux -V check is permitted.
This does not qualify backend startup, the effective tool map, or agent actions.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import stat
import sys

INPUT = Path("/opt/b01c-input")
CONTRACT = INPUT / "terminal-backend-source-contract-20261120.json"
CONTRACT_SHA256 = "1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9"
IMAGE_ID = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
OWNED = Path("/tmp/b01c-owned")
WORKSPACE = OWNED / "workspace"
TMUX_TMPDIR = OWNED / "tmux"
IPV6_SOURCE = Path("/usr/local/lib/python3.13/site-packages/urllib3/util/connection.py")
IPV6_SHA256 = "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74"

AUDIT_BLOCKED = {
    "os.system", "os.forkpty", "os.exec", "os.posix_spawn", "os.posix_spawnp",
    "os.spawn", "socket.connect", "socket.connect_ex", "socket.bind",
    "socket.listen",
}
process_calls = []
forbidden_effects = []
ipv6_socket = None
ipv6_created = 0
ipv6_bind = 0
availability_calls = 0
session_trap_calls = 0
captured_pool = None
source_checks = 0


class Refused(Exception):
    pass


class SessionTrap(BaseException):
    pass


def require(check, code):
    if not check:
        raise Refused(code)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, limit, expected_sha):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not path.is_symlink()
            and 0 < info.st_size <= limit, "INPUT_FILE_INVALID")
    raw = path.read_bytes()
    require(len(raw) == info.st_size and digest(raw) == expected_sha,
            "PINNED_INPUT_CHANGED")
    return raw


def ipv6_source_caller():
    frame = sys._getframe(2)
    for _ in range(9):
        if frame is None:
            break
        if (frame.f_code.co_name == "_has_ipv6"
                and frame.f_code.co_firstlineno == 114
                and frame.f_code.co_filename == str(IPV6_SOURCE)
                and frame.f_globals.get("__name__") == "urllib3.util.connection"
                and frame.f_locals.get("host") == "::1"):
            return True
        frame = frame.f_back
    return False


def audit(event, args):
    global ipv6_created, ipv6_bind, ipv6_socket
    if event == "subprocess.Popen":
        require(len(args) == 4 and type(args[0]) is str
                and args[0] in ("tmux", "/usr/bin/tmux")
                and type(args[1]) in (list, tuple)
                and list(args[1]) in (["tmux", "-V"], ["/usr/bin/tmux", "-V"])
                and len(process_calls) == 0 and args[2] is None
                and type(args[3]) is dict, "PROCESS_ARGV_NOT_QUALIFIED")
        process_calls.append({"name": "tmux", "args": ["-V"], "child_expected_exit": True})
        return
    if event == "socket.__new__":
        valid = (len(args) == 4 and ipv6_created == 0
                 and ipv6_source_caller() and args[1] == socket.AF_INET6
                 and args[2] == socket.SOCK_STREAM and args[3] == 0)
        if valid:
            ipv6_created = 1
            ipv6_socket = args[0]
            return
    if event == "socket.bind":
        valid = (len(args) == 2 and ipv6_created == 1 and ipv6_bind == 0
                 and args[0] is ipv6_socket and ipv6_source_caller()
                 and type(args[1]) is tuple and args[1] == ("::1", 0))
        if valid:
            ipv6_bind = 1
            return
    if event in AUDIT_BLOCKED or event == "socket.__new__" or event == "subprocess.Popen":
        forbidden_effects.append(event)
        raise Refused("UNQUALIFIED_PROCESS_OR_NETWORK_EFFECT")


def deadline(signal_number, frame):
    raise Refused("DEADLINE_REACHED")


def perform():
    global availability_calls, session_trap_calls, captured_pool, source_checks
    require(os.getuid() == os.geteuid() == 10001
            and os.getgid() == os.getegid() == 10001, "USER_OR_GROUP_UNQUALIFIED")
    require(os.environ.get("HOME") == str(OWNED / "home")
            and os.environ.get("TMUX_TMPDIR") == str(TMUX_TMPDIR)
            and os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP") == "true"
            and os.environ.get("HF_HUB_OFFLINE") == "1",
            "ENVIRONMENT_UNQUALIFIED")
    require(not OWNED.exists() and not Path("/var/run/docker.sock").exists()
            and not Path("/projects/MTerm-CLI").exists(), "EXISTING_STATE_VISIBLE")
    contract = json.loads(read_regular(CONTRACT, 16384, CONTRACT_SHA256))
    require(contract["image"] == IMAGE_ID
            and contract["parent"] == "bc283e02dc190dd001108b4842ac43fffc8fd2d8"
            and contract["model_requests_authorized"] is False
            and contract["agent_commands_authorized"] is False
            and len(contract["files"]) == 10, "SOURCE_CONTRACT_INVALID")
    for item in contract["files"]:
        path = Path(item["path"])
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and not path.is_symlink()
                and 0 < before.st_size == item["length"] <= 262144
                and digest(path.read_bytes()) == item["sha256"], "INSTALLED_SOURCE_CHANGED")
        source_checks += 1
    tmux = contract["tmux_binary"]
    require(tmux["path"] == "/usr/bin/tmux" and tmux["length"] == 1094216
            and tmux["sha256"] ==
            "2967b531cb415b19afbc153bc19eff1c2e461726781a36c27c855a166bb36d4b",
            "BINARY_CONTRACT_INVALID")
    read_regular(Path(tmux["path"]), 1200000, tmux["sha256"])
    require(IPV6_SOURCE.is_file() and IPV6_SOURCE.stat().st_size == 4444
            and digest(IPV6_SOURCE.read_bytes()) == IPV6_SHA256,
            "PINNED_IPV6_SOURCE_CHANGED")

    OWNED.mkdir(mode=0o700)
    WORKSPACE.mkdir(mode=0o700)
    (OWNED / "home").mkdir(mode=0o700)
    TMUX_TMPDIR.mkdir(mode=0o700)
    sys.addaudithook(audit)

    import openhands.tools.terminal.impl as impl
    import openhands.tools.terminal.terminal.tmux_pane_pool as pane_pool
    import openhands.tools.terminal.terminal.factory as factory

    actual_availability = impl._is_tmux_available
    actual_session = pane_pool._new_owned_session
    require(actual_availability is factory._is_tmux_available
            and actual_availability.__code__.co_filename ==
              "/usr/local/lib/python3.13/site-packages/openhands/tools/terminal/terminal/factory.py"
            and actual_availability.__code__.co_firstlineno == 17
            and actual_session.__code__.co_filename ==
              "/usr/local/lib/python3.13/site-packages/openhands/tools/terminal/terminal/tmux_terminal.py"
            and actual_session.__code__.co_firstlineno == 119,
            "BACKEND_SOURCE_ORIGIN_CHANGED")

    def observe_availability():
        global availability_calls
        availability_calls += 1
        require(availability_calls == 1, "VERSION_CHECK_REPEATED")
        real_result = actual_availability()
        require(real_result is True, "PINNED_TMUX_VERSION_CHECK_FAILED")
        return real_result

    def stop_before_session(env, *, session_name, start_directory, x, y):
        global session_trap_calls, captured_pool
        session_trap_calls += 1
        frame = sys._getframe(1)
        require(frame.f_code is pane_pool.TmuxPanePool.initialize.__code__
                and session_trap_calls == 1
                and isinstance(env, dict)
                and session_name.startswith("openhands-pool-None-")
                and start_directory == str(WORKSPACE)
                and type(x) is int and type(y) is int and x > 0 and y > 0,
                "TMUX_SESSION_SCOPE_CHANGED")
        captured_pool = frame.f_locals.get("self")
        require(isinstance(captured_pool, pane_pool.TmuxPanePool)
                and captured_pool._session is None
                and captured_pool._server is None
                and not captured_pool._initialized,
                "TMUX_PRESESSION_STATE_INVALID")
        raise SessionTrap()

    impl._is_tmux_available = observe_availability
    pane_pool._new_owned_session = stop_before_session
    try:
        try:
            impl.TerminalExecutor(working_dir=str(WORKSPACE), username=None,
                                  terminal_type=None, shell_path=None, env=None)
        except SessionTrap:
            pass
        else:
            raise Refused("TERMINAL_CONSTRUCTOR_FAILED_TO_TRAP")
    finally:
        impl._is_tmux_available = actual_availability
        pane_pool._new_owned_session = actual_session

    require(availability_calls == session_trap_calls == 1
            and len(process_calls) == 1 and not forbidden_effects,
            "TMUX_PRESESSION_CALLS_INVALID")
    require(captured_pool is not None and captured_pool._server is None
            and captured_pool._session is None and not captured_pool._initialized
            and not captured_pool._all_panes and not captured_pool._available,
            "TMUX_PRESESSION_RESOURCE_UNQUALIFIED")
    require(not list(TMUX_TMPDIR.iterdir()), "TMUX_SESSION_SOCKET_EXISTS")
    require(ipv6_created == ipv6_bind == 1
            and ipv6_socket is not None and ipv6_socket.fileno() == -1,
            "IPV6_CAPABILITY_CLEANUP_MISSING")
    return {
        "schema_version": 1,
        "milestone": "SAT-B01m2c",
        "scope": "installed_terminal_autodetection_and_pre_session_trap",
        "result": "TMUX_VERSION_AND_PRESESSION_BOUNDARY_QUALIFIED",
        "source_files_verified": source_checks,
        "tmux_binary_verified": True,
        "actual_tmux_version_check": True,
        "tmux_version_child_process_calls": len(process_calls),
        "real_terminal_constructor_entered": True,
        "tmux_pane_pool_session_boundary_trapped": session_trap_calls == 1,
        "tmux_session_created": False,
        "shell_backend_started": False,
        "user_shell_commands": 0,
        "initialized_tool_map_qualified": False,
        "actual_first_message_persisted": False,
        "model_requests": 0,
        "sdk_tool_actions": 0,
        "unauthorized_process_or_network_effects": len(forbidden_effects),
        "pins_matched": True,
        "runtime_admission": "BLOCKED",
        "ready_for_unattended_coding": False,
    }


def main():
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 60)
    code = 3
    try:
        report = perform()
        code = 0
    except BaseException as exc:
        report = {
            "schema_version": 1, "milestone": "SAT-B01m2c",
            "result": "BLOCKED",
            "error_code": str(exc.args[0]) if type(exc) is Refused and exc.args and
                          type(exc.args[0]) is str and str(exc.args[0]).isupper()
                          else "PROBE_REFUSED",
            "version_check_events": len(process_calls),
            "session_trap_events": session_trap_calls,
            "unsafe_events": sorted(set(forbidden_effects))[:8],
            "model_requests": 0, "sdk_tool_actions": 0,
            "runtime_admission": "BLOCKED", "ready_for_unattended_coding": False,
        }
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    sys.stdout.write(json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    # Normal interpreter shutdown is not yet qualified.
    os._exit(code)


if __name__ == "__main__":
    main()
