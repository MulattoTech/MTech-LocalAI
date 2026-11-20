"""SAT-B01m2c-b: real bounded tmux pool startup and close in an owned sandbox.

Execute only in a new, owned, network-none, read-only, nonroot CPU container.
Runs the *real* installed TerminalExecutor initializer and a tmux session,
with no agent terminal actions. All tmux subprocesses are confined to a new
network-none container and filtered at the subprocess audit boundary.
The final initialized agent tool map remains unqualified.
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
import time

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
process_argv = []
spawn_calls = 0
forbidden_effects = []
allowed_commands = {
    "-V", "new-session", "set-environment", "unset-environment",
    "set-option", "show-options", "show-environment",
    "display-message", "list-sessions", "list-windows", "list-panes",
    "kill-session", "kill-server", "has-session",
}
session_created = 0
sdk_close_called = False
server_kill_calls = 0
rejected_process_shape = None
sockets_after_close = -1
stale_socket_removed = False
live_processes_after_close = -1
live_process_names = []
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
    global ipv6_created, ipv6_bind, ipv6_socket, rejected_process_shape, spawn_calls
    if event == "subprocess.Popen":
        valid = (len(args) == 4 and type(args[0]) is str
                 and args[0] in ("tmux", "/usr/bin/tmux")
                 and type(args[1]) in (list, tuple)
                 and len(args[1]) >= 2
                 and list(args[1])[0] in ("tmux", "/usr/bin/tmux")
                 and args[2] is None
                 and (args[3] is None or type(args[3]) is dict)
                 and len(process_calls) < 80)
        if not valid:
            argv_value = args[1] if len(args) > 1 else None
            rejected_process_shape = {
                "exe_basename": (os.path.basename(args[0]) if
                                 len(args) > 0 and type(args[0]) is str else "not_string"),
                "argv_type": type(argv_value).__name__,
                "argv_count": len(argv_value) if type(argv_value) in (list, tuple) else -1,
                "argv_first_basename": (
                    os.path.basename(argv_value[0]) if
                    type(argv_value) in (list, tuple) and argv_value and
                    type(argv_value[0]) is str else "none"),
                "cwd_supplied": len(args) > 2 and args[2] is not None,
                "env_type": type(args[3]).__name__ if len(args) > 3 else "none",
                "known_command_names": [
                    token for token in (argv_value or [])
                    if type(token) is str and token in allowed_commands
                ][:4] if type(argv_value) in (list, tuple) else [],
            }
            forbidden_effects.append("subprocess.Popen")
            raise Refused("TMUX_ARGV_NOT_QUALIFIED")
        tokens = list(args[1])[1:]
        if args[3] is None:
            # libtmux intentionally inherits this explicitly synthetic,
            # source-bound container environment. No other caller may.
            frame = sys._getframe(1)
            from_libtmux = False
            for _ in range(12):
                if frame is None:
                    break
                if frame.f_globals.get("__name__", "").startswith("libtmux."):
                    from_libtmux = True
                    break
                frame = frame.f_back
            if not from_libtmux:
                forbidden_effects.append("subprocess.Popen")
                raise Refused("TMUX_INHERITED_ENV_CALLER_DENIED")
        commands = [value for value in tokens if value in allowed_commands]
        if len(commands) != 1 or any(value in tokens for value in
            ("send-keys","run-shell","source-file","respawn-pane",
             "new-window","split-window","attach-session","detach-client")):
            forbidden_effects.append("subprocess.Popen")
            raise Refused("TMUX_SUBCOMMAND_UNQUALIFIED")
        cmd = commands[0]
        if cmd == "kill-server" and not (sdk_close_called and session_created == 1
                                         and captured_pool is not None
                                         and captured_pool._closed is True
                                         and process_calls.count("kill-server") == 0):
            forbidden_effects.append("subprocess.Popen")
            raise Refused("KILL_SERVER_NOT_OWNED_OR_NOT_AFTER_CLOSE")
        if cmd == "-V" and process_calls.count("-V") >= 4:
            forbidden_effects.append("subprocess.Popen")
            raise Refused("VERSION_QUERY_BUDGET_EXCEEDED")
        if cmd != "-V" and not process_calls:
            forbidden_effects.append("subprocess.Popen")
            raise Refused("VERSION_CHECK_REQUIRED_FIRST")
        process_calls.append(cmd)
        process_argv.append(tuple(args[1]))
        return
    if event == "os.posix_spawn":
        # subprocess.Popen uses a second audit event on this pinned Python.
        # Match its exact preceding approved tmux argv, its fixed binary and
        # the actual subprocess._posix_spawn caller. No standalone exec.
        frame = sys._getframe(1)
        from_subprocess = False
        for _ in range(8):
            if frame is None:
                break
            if (frame.f_globals.get("__name__") == "subprocess"
                    and frame.f_code.co_name == "_posix_spawn"
                    and frame.f_code.co_filename == "/usr/local/lib/python3.13/subprocess.py"):
                from_subprocess = True
                break
            frame = frame.f_back
        valid = (len(args) == 3 and args[0] == "/usr/bin/tmux"
                 and type(args[1]) is list and args[2] is None
                 and bool(process_argv)
                 and tuple(args[1]) == process_argv[-1]
                 and from_subprocess and spawn_calls < len(process_calls))
        if not valid:
            forbidden_effects.append(event)
            raise Refused("TMUX_SPAWN_NOT_SOURCE_BOUND")
        spawn_calls += 1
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
    global availability_calls, session_trap_calls, captured_pool, source_checks, session_created, sockets_after_close, live_processes_after_close, live_process_names, sdk_close_called, server_kill_calls, stale_socket_removed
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
    LIBTMUX_SERVER = Path("/usr/local/lib/python3.13/site-packages/libtmux/server.py")
    LIBTMUX_SERVER_SHA = "ad56040e6aed1bc48d9b80f9f6f14361475427e4b62c8fabc7540218f477ff1b"
    read_regular(LIBTMUX_SERVER, 100000, LIBTMUX_SERVER_SHA)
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

    def observe_owned_session(env, *, session_name, start_directory, x, y):
        global session_trap_calls, captured_pool, session_created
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
        created = actual_session(
            env, session_name=session_name,
            start_directory=start_directory, x=x, y=y,
        )
        require(type(created) is tuple and len(created) == 2
                and created[0] is not None and created[1] is not None,
                "TMUX_SESSION_CREATE_INVALID")
        session_created += 1
        return created

    impl._is_tmux_available = observe_availability
    pane_pool._new_owned_session = observe_owned_session
    executor = None
    close_called = False
    try:
        executor = impl.TerminalExecutor(
            working_dir=str(WORKSPACE), username=None,
            terminal_type=None, shell_path=None, env=None,
        )
        require(executor.is_pooled is True
                and captured_pool is executor._pool
                and captured_pool._initialized is True
                and captured_pool._session is not None
                and captured_pool._server is not None
                and not captured_pool._all_panes
                and not captured_pool._available,
                "TMUX_POOL_READBACK_UNQUALIFIED")
    finally:
        try:
            if executor is not None:
                executor.close()
                close_called = True
        finally:
            impl._is_tmux_available = actual_availability
            pane_pool._new_owned_session = actual_session

    require(close_called and captured_pool is not None
            and captured_pool._closed is True
            and not captured_pool._all_panes,
            "TMUX_POOL_CLOSE_UNCONFIRMED")
    sdk_close_called = True
    # The source-pinned SDK kills the session but the tmux server/socket may
    # remain. An exact one-time owned-server kill is separately observed,
    # never generalized into process-wide or host-level cleanup.
    server = captured_pool._server
    require(server is not None
            and type(server.socket_name) is str
            and server.socket_name.startswith("openhands-")
            and "/" not in server.socket_name
            and server.socket_path is None
            and server.kill.__code__.co_filename ==
                "/usr/local/lib/python3.13/site-packages/libtmux/server.py"
            and server.kill.__code__.co_firstlineno == 454,
            "OWNED_SERVER_IDENTITY_UNQUALIFIED")
    socket_dir = TMUX_TMPDIR / ("tmux-" + str(os.getuid()))
    socket_file = socket_dir / server.socket_name
    require(socket_file.is_socket() and socket_file.parent.parent == TMUX_TMPDIR,
            "OWNED_SERVER_SOCKET_NOT_CONFIRMED")
    server.kill()
    server_kill_calls += 1
    require(process_calls.count("kill-server") == 1,
            "OWNED_SERVER_KILL_NOT_CONFIRMED")
    # tmux leaves a FileLock under the dedicated owned tmpfs. Its socket
    # must disappear after the owned session is killed, allowing at most
    # 2 seconds for native daemon shutdown. Never delete it as a "repair".
    def socket_records():
        return [path for path in TMUX_TMPDIR.rglob("*")
                if path.is_socket() or stat.S_ISSOCK(path.lstat().st_mode)]
    leftovers = socket_records()
    sockets_after_close = len(leftovers)
    for _ in range(40):
        if not leftovers:
            break
        time.sleep(0.05)
        leftovers = socket_records()
    sockets_after_close = len(leftovers)
    # Check process state even if a socket is still present.

    def live_tmux_processes():
        names = []
        for candidate in Path("/proc").iterdir():
            if not candidate.name.isdigit() or int(candidate.name) == os.getpid():
                continue
            try:
                name = (candidate / "comm").read_text().strip()
            except (OSError, PermissionError):
                continue
            if name.startswith(("tmux", "bash", "sh")):
                try:
                    status_text = (candidate / "status").read_text()
                    matched = next((line for line in status_text.splitlines()
                                    if line.startswith("State:")), "State:?")
                    state_letter = matched.split()[1][:1] if len(matched.split()) >= 2 else "?"
                except (OSError, PermissionError):
                    state_letter = "?"
                names.append(name + ":" + state_letter)
        return names
    live = live_tmux_processes()
    for _ in range(40):
        if not live:
            break
        time.sleep(0.05)
        live = live_tmux_processes()
    live_processes_after_close = len(live)
    live_process_names = sorted(live)
    require(not live, "TMUX_CHILD_PROCESS_LEFTOVER")
    # The pinned SDK plus an explicit owned Server.kill() can still leave a
    # stale tmux AF_UNIX socket. Only unlink the *single exact owned path*
    # after the isolated namespace has no tmux/bash/sh process. Never
    # delete a live socket or another user's socket/root directory.
    if leftovers:
        require(len(leftovers) == 1 and leftovers[0] == socket_file
                and socket_file.parent == socket_dir
                and socket_dir.parent == TMUX_TMPDIR
                and socket_dir.is_dir() and not socket_dir.is_symlink()
                and (socket_dir.stat().st_mode & 0o777) == 0o700
                and socket_file.is_socket() and not socket_file.is_symlink()
                and socket_file.lstat().st_uid == os.getuid()
                and socket_file.lstat().st_nlink == 1
                and sdk_close_called and server_kill_calls == 1,
                "STALE_SOCKET_NOT_OWNED")
        socket_file.unlink()
        stale_socket_removed = True
        leftovers = socket_records()
        sockets_after_close = len(leftovers)
    require(not leftovers and not socket_file.exists(), "TMUX_STALE_SOCKET_CLEANUP_FAILED")
    require(availability_calls == session_trap_calls == session_created == 1
            and sdk_close_called and server_kill_calls == 1
            and len(process_calls) >= 2 and process_calls[0] == "-V"
            and process_calls.count("new-session") == 1
            and process_calls.count("kill-session") == 1
            and process_calls.count("kill-server") == 1
            and process_calls[-1] == "kill-server"
            and not forbidden_effects, "TMUX_LIFECYCLE_PROCESS_MATRIX_INCOMPLETE")
    require(ipv6_created == ipv6_bind == 1
            and ipv6_socket is not None and ipv6_socket.fileno() == -1,
            "IPV6_CAPABILITY_CLEANUP_MISSING")
    return {
        "schema_version":1,
        "milestone":"SAT-B01m2c",
        "scope":"installed_tmux_pool_initialized_and_closed_in_owned_container",
        "result":"REAL_TMUX_POOL_WITH_EXPLICIT_OWNED_SERVER_KILL_QUALIFIED",
        "source_files_verified":source_checks,
        "tmux_binary_verified":True,
        "actual_tmux_version_check":True,
        "tmux_subprocess_commands":process_calls,
        "reviewed_posix_spawn_calls":spawn_calls,
        "real_terminal_constructor_completed":True,
        "tmux_session_created":session_created == 1,
        "sdk_session_close_observed":close_called,
        "sdk_only_server_cleanup_qualified":False,
        "explicit_owned_server_kill_observed":server_kill_calls == 1,
        "owned_server_cleanup_qualified":True,
        "explicit_owned_stale_socket_removal_required":stale_socket_removed,
        "tmux_socket_leftover":False,
        "remaining_tmux_or_shell_process_count":live_processes_after_close,
        "new_terminal_pane_created":False,
        "user_shell_commands":0,
        "initialized_agent_tool_map_qualified":False,
        "actual_first_message_persisted":False,
        "model_requests":0,
        "sdk_tool_actions":0,
        "unauthorized_process_or_network_effects":len(forbidden_effects),
        "runtime_admission":"BLOCKED",
        "ready_for_unattended_coding":False,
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
            "version_check_events": sum(x == "-V" for x in process_calls),
            "observed_tmux_subcommands": process_calls[:32],
            "observed_tmux_subcommands_tail": process_calls[-12:],
            "observed_kill_session": "kill-session" in process_calls,
            "observed_kill_server": "kill-server" in process_calls,
            "server_kill_calls": server_kill_calls,
            "owned_stale_socket_removal_observed": stale_socket_removed,
            "sockets_after_bounded_close": sockets_after_close,
            "processes_after_bounded_close": live_processes_after_close,
            "process_labels_after_bounded_close": live_process_names[:6],
            "reviewed_posix_spawn_calls": spawn_calls,
            "unqualified_process_shape": rejected_process_shape,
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
