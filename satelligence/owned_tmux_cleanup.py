"""SAT-B01m2d: strict owned tmux cleanup for an isolated synthetic fixture.

NOT A GENERAL HOST CLEANUP UTILITY. This code refuses all roots other than the
fixed tmpfs inside the B01m2d disposable container, all non-owned sessions,
nonroot state outside the exact UID, and every live tmux/shell process before
socket unlink. It does NOT launch commands, start tools or load models.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import stat
import time
from typing import Any

OWNED_ROOT = Path("/tmp/b01d-owned")
TMUX_ROOT = OWNED_ROOT / "tmux"
EXPECTED_UID = 10001
EXPECTED_GID = 10001
SERVER_PATTERN = re.compile(r"openhands-[0-9a-f]{32}\Z")
LIBTMUX_SERVER = Path("/usr/local/lib/python3.13/site-packages/libtmux/server.py")
LIBTMUX_SHA = "ad56040e6aed1bc48d9b80f9f6f14361475427e4b62c8fabc7540218f477ff1b"
TERMINAL_IMPL = Path("/usr/local/lib/python3.13/site-packages/openhands/tools/terminal/impl.py")
TERMINAL_SHA = "e2a9aa8414e2f604bf9b6f06d463df7233ed68e7225d1958920badb885dec599"
POOL_SOURCE = Path("/usr/local/lib/python3.13/site-packages/openhands/tools/terminal/terminal/tmux_pane_pool.py")
POOL_SHA = "69d8886a27477a1712d45ed7e0f2c41e775243f64c7832e1524ca2fd5642b794"


class CleanupRefused(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(ok, code):
    if not ok:
        raise CleanupRefused(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _pinned_source(path: Path, expected_sha: str, max_bytes: int = 150000):
    require(path.is_file() and not path.is_symlink(), "PINNED_SOURCE_MISSING")
    raw = path.read_bytes()
    require(0 < len(raw) <= max_bytes and sha(raw) == expected_sha,
            "PINNED_SOURCE_CHANGED")


def validate_fixture():
    """Fail closed unless running as the exact synthetic container identity."""
    require(os.name == "posix" and
            os.getuid() == os.geteuid() == EXPECTED_UID and
            os.getgid() == os.getegid() == EXPECTED_GID,
            "WRONG_PROCESS_IDENTITY")
    require(os.environ.get("HOME") == str(OWNED_ROOT / "home") and
            os.environ.get("TMUX_TMPDIR") == str(TMUX_ROOT) and
            os.environ.get("SAT_B01D_OWNED_FIXTURE") == "sat-b01d-synthetic-only",
            "WRONG_FIXTURE_ENVIRONMENT")
    require(not Path("/var/run/docker.sock").exists()
            and not Path("/projects/MTerm-CLI").exists(),
            "EXTERNAL_RUNTIME_MOUNT_VISIBLE")
    for path in (OWNED_ROOT, TMUX_ROOT):
        require(path.is_dir() and not path.is_symlink(),
                "OWNED_ROOT_INVALID")
        mode = path.lstat()
        require(mode.st_uid == EXPECTED_UID and
                stat.S_IMODE(mode.st_mode) == 0o700,
                "OWNED_ROOT_PERMISSIONS_INVALID")
    _pinned_source(LIBTMUX_SERVER, LIBTMUX_SHA)
    _pinned_source(TERMINAL_IMPL, TERMINAL_SHA)
    _pinned_source(POOL_SOURCE, POOL_SHA)


@dataclass(frozen=True)
class OwnedHandle:
    executor: Any
    pool: Any
    server: Any
    server_name: str
    socket_dir: Path
    socket_file: Path
    socket_dev: int
    socket_ino: int


def _socket_info(path: Path, code="OWNED_SOCKET_INVALID"):
    try:
        info = path.lstat()
    except OSError as exc:
        raise CleanupRefused(code) from exc
    require(stat.S_ISSOCK(info.st_mode) and
            info.st_uid == EXPECTED_UID and info.st_nlink == 1 and
            not path.is_symlink(),
            code)
    return info


def _session_name_valid(pool):
    session = pool._session
    # Do not interpolate or emit this user-controllable property.
    name = getattr(session, "name", None)
    return isinstance(name, str) and name.startswith("openhands-pool-None-") and len(name) < 85


def capture_owned_pool(executor):
    """Capture identity *before* closing; never discover a socket by globbing."""
    validate_fixture()
    require(type(executor).__name__ == "TerminalExecutor" and
            type(executor).__module__ == "openhands.tools.terminal.impl" and
            executor.close.__func__.__code__.co_filename == str(TERMINAL_IMPL) and
            executor.close.__func__.__code__.co_firstlineno == 626,
            "UNQUALIFIED_EXECUTOR_IDENTITY")
    pool = getattr(executor, "_pool", None)
    require(pool is not None and
            type(pool).__name__ == "TmuxPanePool" and
            type(pool).__module__ == "openhands.tools.terminal.terminal.tmux_pane_pool" and
            pool._initialized is True and pool._closed is False and
            pool.work_dir == str(OWNED_ROOT / "workspace") and
            pool.username is None and
            pool._server is not None and pool._session is not None and
            not pool._all_panes and not pool._available and
            _session_name_valid(pool),
            "UNQUALIFIED_POOL_IDENTITY")
    server = pool._server
    server_name = getattr(server, "socket_name", None)
    require(type(server_name) is str and SERVER_PATTERN.fullmatch(server_name)
            and getattr(server, "socket_path", None) is None and
            server.kill.__func__.__code__.co_filename == str(LIBTMUX_SERVER) and
            server.kill.__func__.__code__.co_firstlineno == 454,
            "UNQUALIFIED_SERVER_IDENTITY")
    sock_dir = TMUX_ROOT / f"tmux-{EXPECTED_UID}"
    require(sock_dir.parent == TMUX_ROOT and sock_dir.is_dir() and
            not sock_dir.is_symlink(), "UNQUALIFIED_SOCKET_PARENT")
    mode = sock_dir.lstat()
    require(stat.S_ISDIR(mode.st_mode) and mode.st_uid == EXPECTED_UID and
            stat.S_IMODE(mode.st_mode) == 0o700,
            "UNQUALIFIED_SOCKET_PARENT")
    sock = sock_dir / server_name
    data = _socket_info(sock)
    return OwnedHandle(executor, pool, server, server_name, sock_dir,
                       sock, data.st_dev, data.st_ino)


def _process_labels():
    """Return every tmux/shell entry, including zombies and inaccessible state."""
    labels = []
    for path in Path("/proc").iterdir():
        if not path.name.isdigit() or int(path.name) == os.getpid():
            continue
        try:
            comm = (path / "comm").read_text().strip()
        except (OSError, PermissionError):
            # Processes outside our UID may be inaccessible. Because this is a
            # fixture-only, isolated PID namespace, don't silently pass.
            raise CleanupRefused("PROCESS_LIST_UNVERIFIABLE")
        if not comm.startswith(("tmux", "bash", "sh")):
            continue
        try:
            lines = (path / "status").read_text().splitlines()
            state = next(line for line in lines if line.startswith("State:"))
            parts = state.split()
            require(len(parts) >= 2, "PROCESS_STATE_UNVERIFIABLE")
            labels.append(f"{comm}:{parts[1][:1]}")
        except (OSError, StopIteration) as exc:
            raise CleanupRefused("PROCESS_STATE_UNVERIFIABLE") from exc
    return labels


def _wait_no_processes(max_polls=40, delay=0.05):
    """Refuse both running and zombie tmux/shell processes after bounded wait."""
    require(type(max_polls) is int and 1 <= max_polls <= 40 and
            type(delay) is float and 0.0 <= delay <= 0.05, "POLL_BUDGET_INVALID")
    labels = []
    for attempt in range(max_polls):
        labels = _process_labels()
        if not labels:
            return 0
        if attempt < max_polls - 1:
            time.sleep(delay)
    raise CleanupRefused("TMUX_OR_SHELL_PROCESS_LEFTOVER")


def _unlink_exact_stale_socket(handle: OwnedHandle, *, process_count: int):
    """Race-resistant unlink using an already-validated exact directory FD."""
    validate_fixture()
    require(process_count == 0 and
            handle.socket_dir == TMUX_ROOT / f"tmux-{EXPECTED_UID}" and
            handle.socket_file == handle.socket_dir / handle.server_name and
            SERVER_PATTERN.fullmatch(handle.server_name),
            "SOCKET_CLEANUP_NOT_OWNED")
    require(not _process_labels(), "LIVE_PROCESS_BEFORE_UNLINK")
    parent_fd = os.open(handle.socket_dir, os.O_RDONLY |
                        getattr(os, "O_DIRECTORY", 0) |
                        getattr(os, "O_NOFOLLOW", 0))
    try:
        dir_info = os.fstat(parent_fd)
        require(stat.S_ISDIR(dir_info.st_mode)
                and dir_info.st_uid == EXPECTED_UID
                and stat.S_IMODE(dir_info.st_mode) == 0o700,
                "SOCKET_PARENT_CHANGED")
        try:
            info = os.stat(handle.server_name, dir_fd=parent_fd,
                           follow_symlinks=False)
        except FileNotFoundError:
            return False
        require(stat.S_ISSOCK(info.st_mode) and
                info.st_uid == EXPECTED_UID and
                info.st_nlink == 1 and
                info.st_dev == handle.socket_dev and
                info.st_ino == handle.socket_ino,
                "SOCKET_IDENTITY_CHANGED")
        require(not _process_labels(), "LIVE_PROCESS_BEFORE_UNLINK")
        os.unlink(handle.server_name, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)
    require(not handle.socket_file.exists(), "SOCKET_STILL_PRESENT")
    return True


def close_owned_pool(handle: OwnedHandle):
    """Close one exact pool, kill its owned server and safely clear stale socket.

    A failure of SDK close is not hidden: recovery is attempted, but the
    result refuses even if the owned socket is removed. No broad kill/remove.
    """
    require(type(handle) is OwnedHandle, "INVALID_OWNED_HANDLE")
    validate_fixture()
    require(handle.pool is getattr(handle.executor, "_pool", None) and
            handle.server is getattr(handle.pool, "_server", None) and
            handle.server_name == getattr(handle.server, "socket_name", None),
            "OWNED_POOL_CHANGED")
    current = _socket_info(handle.socket_file, "SOCKET_CHANGED_BEFORE_CLOSE")
    require(current.st_dev == handle.socket_dev and
            current.st_ino == handle.socket_ino,
            "SOCKET_CHANGED_BEFORE_CLOSE")

    sdk_error = None
    try:
        handle.executor.close()
    except Exception as exc:
        sdk_error = type(exc).__name__
    # Do not kill if the server identity changed after SDK close.
    validate_fixture()
    require(handle.server_name == getattr(handle.server, "socket_name", None)
            and handle.pool._server is handle.server,
            "SERVER_CHANGED_AFTER_CLOSE")
    # A failed server kill is never treated as successful recovery.
    handle.server.kill()
    remaining = _wait_no_processes()
    removed = _unlink_exact_stale_socket(handle, process_count=remaining)
    require(not _process_labels() and not handle.socket_file.exists(),
            "INCOMPLETE_RECOVERY")
    require(sdk_error is None, "SDK_CLOSE_FAILED_RECOVERY_ONLY")
    require(handle.pool._closed is True, "SDK_POOL_NOT_MARKED_CLOSED")
    return {
        "sdk_close_succeeded": True,
        "explicit_owned_server_killed": True,
        "stale_socket_unlinked": removed,
        "remaining_processes": 0,
        "remaining_sockets": 0,
        "sdk_only_cleanup_qualified": False,
        "owned_recovery_qualified": True,
    }
