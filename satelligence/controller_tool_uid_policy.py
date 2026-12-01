"""SAT-B01m2f-f-e — fixed controller/untrusted-role UID launch policy.

This is an owned *test fixture*, not a production Docker Compose template.
No actual OpenHands tool, shell action, LLM, network listener or model is run.
The controller alone receives its private synthetic lease volume. A different
UID gets a *different* tmpfs/volume and cannot mount the controller volume
under the tool role. Docker parameters are exact, source pinned and bounded.
"""
from __future__ import annotations

from dataclasses import dataclass
import ntpath
from pathlib import Path
import posixpath
import re

IMAGE = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
PARENT = "0379653b42802b9fc8371f0d9841e2d70ed185a4"
CONTROLLER_UID = 10001
UNTRUSTED_UID = 10002
SOURCE_NAMES = (
    "uid_role_worker.py",
    "controller_tool_uid_policy.py",
    "strict_native_lease_lock.py",
    "fail_closed_atomic_lease.py",
    "uid-isolation-source-contract-20261120.json",
)
STATE_TARGET = "/tmp"
INPUT_TARGET = "/opt/pilot"
PREFIX = "sat-b01m2f-f-e"

@dataclass(frozen=True)
class RolePlan:
    role: str
    uid: int
    container_name: str
    mount_volume: str
    args: tuple[str, ...]

def _require(ok: bool, code: str) -> None:
    if not ok:
        raise ValueError(code)

def owned_names(attempt: int) -> dict[str, str]:
    _require(type(attempt) is int and 1 <= attempt <= 5, "INVALID_ATTEMPT")
    suffix = f"{attempt:02d}-20261120"
    return {
        "controller_volume": f"{PREFIX}-controller-{suffix}",
        "tool_volume": f"{PREFIX}-tool-{suffix}",
        "controller": f"{PREFIX}-controller-process-{suffix}",
        "tool": f"{PREFIX}-tool-role-{suffix}",
        "outsider": f"{PREFIX}-outside-uid-{suffix}",
    }

def make_plan(
    root: Path, *, role: str, attempt: int, mode: str = "run"
) -> RolePlan:
    """Deterministic Docker command. Callers cannot supply arbitrary volumes,
    source paths, users, entrypoints, commands, mounts, or network settings.
    """
    _require(isinstance(root, Path) and root.is_absolute(), "ROOT_NOT_ABSOLUTE")
    _require(role in ("controller", "tool", "outsider"), "UNSUPPORTED_ROLE")
    _require(mode in ("run", "detach"), "UNSUPPORTED_MODE")
    _require((mode == "detach") == (role == "controller"),
             "ONLY_CONTROLLER_CAN_DETACH")
    names = owned_names(attempt)
    user = CONTROLLER_UID if role == "controller" else UNTRUSTED_UID
    volume = names["tool_volume"] if role == "tool" else names["controller_volume"]
    _require(role != "tool" or volume != names["controller_volume"],
             "TOOL_CAN_NOT_MOUNT_CONTROLLER_VOLUME")
    name = names[role]
    argv = [
        "docker", "run", "--init", "--name", name, "--pull", "never",
        "--network", "none", "--read-only", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--pids-limit", "96",
        "--memory", "3g", "--cpus", "2", "--user", f"{user}:{user}",
        "--mount",
        "type=volume,source=" + volume + ",target=/tmp"
        + (",readonly" if role == "outsider" else ""),
        # The installed OpenHands image declares /projects and
        # /home/openhands/.openhands as VOLUME targets. Without an explicit
        # override Docker silently creates writable anonymous HOST volumes,
        # even with --read-only. Replace both with per-container ephemeral
        # tmpfs; never inherit or persist a tool workspace/state volume.
        "--tmpfs", "/projects:rw,nosuid,nodev,size=1048576,mode=1777",
        "--tmpfs", "/home/openhands/.openhands:rw,nosuid,nodev,size=1048576,mode=1777",
        "--env", "HOME=/tmp", "--env", "TMPDIR=/tmp",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--env", "LITELLM_LOCAL_MODEL_COST_MAP=true",
        "--env", "HF_HUB_OFFLINE=1", "--env", "TRANSFORMERS_OFFLINE=1",
        "--env", "OPENHANDS_SUPPRESS_BANNER=1",
        "--env", "DO_NOT_TRACK=1", "--env", "OTEL_SDK_DISABLED=true",
        "--env", "LOG_LEVEL=CRITICAL",
    ]
    for filename in SOURCE_NAMES:
        p = root / "satelligence" / filename
        argv.extend((
            "--mount",
            f"type=bind,source={p},target={INPUT_TARGET}/{filename},readonly",
        ))
    if role == "controller":
        # Keep the *owned* controller container until its exact exit code
        # and final "lease-released" log are read. Cleanup removes this
        # collision-checked name in a finally block; there is no --rm race.
        argv.insert(2, "--detach")
    else:
        argv.insert(2, "--rm")
    argv.extend((
        "--entrypoint", "/usr/local/bin/python3.13", IMAGE, "-I", "-B",
        f"{INPUT_TARGET}/uid_role_worker.py", "--" + role,
    ))
    result = RolePlan(role, user, name, volume, tuple(argv))
    _require("--network" in argv and argv[argv.index("--network") + 1] == "none"
             and "--read-only" in argv
             and "no-new-privileges" in argv
             and "ALL" in argv
             and "--user" in argv
             and argv[argv.index("--user") + 1] == f"{user}:{user}",
             "SECURITY_OPTIONS_MISSING")
    return result

def controller_exec(name: str, action: str) -> tuple[str, ...]:
    _require(type(name) is str
             and re.fullmatch(
                 rf"{PREFIX}-controller-process-0[1-5]-20261120", name
             ) is not None,
             "CONTROLLER_NAME_INVALID")
    _require(action in ("health", "stop"), "CONTROLLER_ACTION_INVALID")
    return (
        "docker", "exec", "--user", "10001:10001", name,
        "/usr/local/bin/python3.13", "-I", "-B",
        "/opt/pilot/uid_role_worker.py", "--" + action,
    )


def _canonical_inspect_source(
    value: object, *, windows_checkout: bool = False
) -> tuple[str, str] | None:
    """Normalize the absolute host path spellings used by Docker inspect.

    For a Windows checkout, Docker Desktop may report a source as either a
    drive path or its Linux daemon mount path. POSIX sources retain literal
    backslashes, and daemon-style prefixes remain POSIX when the checkout is
    POSIX. Relative, dot-segment, and malformed spellings are rejected.
    """
    if type(value) is not str or not value or any(c in value for c in "\0\r\n"):
        return None
    text = value.replace("\\", "/") if windows_checkout else value
    if text.startswith("//"):
        return None

    if windows_checkout:
        desktop_prefixes = (
            ("/run/desktop/mnt/host/", r"/run/desktop/mnt/host/([A-Za-z])/(.+)"),
            ("/host_mnt/", r"/host_mnt/([A-Za-z])/(.+)"),
        )
        for prefix, pattern in desktop_prefixes:
            if text.startswith(prefix):
                match = re.fullmatch(pattern, text)
                if match is None:
                    return None
                text = f"{match.group(1).upper()}:/{match.group(2)}"
                break

    if re.match(r"^[A-Za-z]:/", text):
        if not windows_checkout:
            return None
        parts = text[3:].split("/")
        if not parts or any(part in ("", ".", "..") for part in parts):
            return None
        return ("windows", ntpath.normcase(ntpath.normpath(text)).replace("\\", "/"))

    if not text.startswith("/"):
        return None
    parts = text[1:].split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    return ("posix", posixpath.normpath(text))


def assert_role_mounts(
    role: str, volume: str, mounts: list[dict], *, source_root: Path | None = None
) -> None:
    """Verify only one owned volume at /tmp and five exact read-only
    source file binds. Check both sides of every bind against the expected
    root and destination in the actual Docker inspect view.
    """
    _require(role in ("controller", "tool", "outsider"), "ROLE_NOT_ALLOWED")
    if source_root is None:
        source_root = Path(__file__).resolve().parent.parent
    _require(isinstance(source_root, Path) and source_root.is_absolute(),
             "ROOT_NOT_ABSOLUTE")
    _require(type(mounts) is list and len(mounts) == len(SOURCE_NAMES)+1,
             "UNEXPECTED_MOUNT_COUNT")
    _require(all(type(mount) is dict for mount in mounts), "MOUNT_ROW_INVALID")
    states = [
        m for m in mounts if m.get("Type") == "volume"
        and m.get("Destination") == STATE_TARGET
    ]
    _require(len(states) == 1 and states[0].get("Name") == volume,
             "STATE_VOLUME_MISMATCH")
    _require(states[0].get("RW") is (role != "outsider"),
             "STATE_VOLUME_WRITE_ACCESS_CHANGED")
    # Zero anonymous image-declared volumes may be created. A hidden
    # writable application volume would invalidate role isolation.
    _require(all(m.get("Type")!="volume" or m is states[0]
                 for m in mounts),
             "ANONYMOUS_OR_UNEXPECTED_DOCKER_VOLUME")

    expected = {}
    windows_checkout = bool(source_root.drive)
    for filename in SOURCE_NAMES:
        path = source_root / "satelligence" / filename
        try:
            canonical = _canonical_inspect_source(
                str(path.resolve(strict=True)), windows_checkout=windows_checkout
            )
        except (OSError, RuntimeError, ValueError):
            canonical = None
        _require(canonical is not None, "EXPECTED_SOURCE_PATH_INVALID")
        expected[f"{INPUT_TARGET}/{filename}"] = canonical
    seen: set[str] = set()
    for mount in mounts:
        if mount is states[0]:
            continue
        target = mount.get("Destination")
        _require(mount.get("Type") == "bind"
                 and mount.get("RW") is False
                 and type(target) is str
                 and target in expected
                 and target not in seen,
                 "UNEXPECTED_FILE_MOUNT")
        source = mount.get("Source")
        _require(type(source) is str and source != "",
                 "SOURCE_MOUNT_PATH_MISSING")
        actual_source = _canonical_inspect_source(
            source, windows_checkout=windows_checkout
        )
        _require(actual_source is not None, "SOURCE_MOUNT_PATH_INVALID")
        _require(actual_source == expected[target],
                 "SOURCE_MOUNT_PATH_MISMATCH")
        seen.add(target)
    _require(seen == set(expected), "PUBLIC_INPUTS_INCOMPLETE")
