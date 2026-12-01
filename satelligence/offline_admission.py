"""Bounded host-side primitives for stopped-container admission evidence.

This diagnostic never starts services, executes inside a container, or submits
inference. A complete live release is outside its authority.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile
import threading
import time

import offline_admission_state as state


class AdmissionError(RuntimeError):
    """A stable public reason code; private input and stderr are never included."""

    def __init__(self, code: str):
        if not isinstance(code, str) or re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", code) is None:
            code = "ADMISSION_ERROR"
        self.code = code
        super().__init__(code)


def _positive_number(value, *, maximum: float) -> float:
    if type(value) not in (int, float) or not 0 < value <= maximum or not math.isfinite(value):
        raise AdmissionError("INVALID_LIMIT")
    return float(value)


def _byte_limit(value, maximum: int = 64 * 1024 * 1024) -> int:
    if type(value) is not int or not 0 < value <= maximum:
        raise AdmissionError("INVALID_LIMIT")
    return value


def run_bounded(argv, *, timeout_seconds, max_stdout_bytes, max_stderr_bytes=8192) -> bytes:
    """Run trusted argv without a shell, bounding both streams and owned PID time.

    The deadline covers process creation/collection as observed by the caller.
    Process creation itself and OS cancellation may have scheduling overhead.
    No raw stdout/stderr or argv is placed in exception text.
    """
    timeout = _positive_number(timeout_seconds, maximum=60.0)
    stdout_cap = _byte_limit(max_stdout_bytes)
    stderr_cap = _byte_limit(max_stderr_bytes, maximum=1024 * 1024)
    if (not isinstance(argv, (list, tuple)) or not argv or len(argv) > 64
            or any(not isinstance(a, str) or not a or "\x00" in a or len(a) > 65536 for a in argv)):
        raise AdmissionError("INVALID_COMMAND")
    deadline = time.monotonic() + timeout
    try:
        process = subprocess.Popen(
            list(argv), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, shell=False, bufsize=0,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, ValueError):
        raise AdmissionError("PROCESS_START_FAILED") from None
    output = bytearray()
    errors = bytearray()
    overflow = threading.Event()
    read_failed = threading.Event()

    def collect(stream, target, cap):
        try:
            while True:
                block = stream.read(min(65536, max(1, cap + 1 - len(target))))
                if not block:
                    return
                if len(target) + len(block) > cap:
                    overflow.set()
                    return
                target.extend(block)
        except (OSError, ValueError):
            read_failed.set()

    threads = [
        threading.Thread(target=collect, args=(process.stdout, output, stdout_cap), daemon=True),
        threading.Thread(target=collect, args=(process.stderr, errors, stderr_cap), daemon=True),
    ]
    for thread in threads:
        thread.start()
    failure = None
    try:
        while True:
            if overflow.is_set():
                failure = "PROCESS_OUTPUT_LIMIT"
                break
            if read_failed.is_set():
                failure = "PROCESS_READ_FAILED"
                break
            if process.poll() is not None and all(not t.is_alive() for t in threads):
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                failure = "PROCESS_TIMEOUT"
                break
            # Short bounded polling permits stream caps to interrupt a flood.
            time.sleep(min(0.01, remaining))
    finally:
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass
        try:
            process.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            failure = "PROCESS_TERMINATION_UNCONFIRMED"
        for stream in (process.stdout, process.stderr):
            try:
                stream.close()
            except OSError:
                pass
        for thread in threads:
            thread.join(timeout=0.1)
    if failure:
        raise AdmissionError(failure)
    if overflow.is_set():
        raise AdmissionError("PROCESS_OUTPUT_LIMIT")
    if read_failed.is_set():
        raise AdmissionError("PROCESS_READ_FAILED")
    if process.returncode != 0:
        raise AdmissionError("PROCESS_EXIT_FAILED")
    return bytes(output)


def read_exact_tar(raw, expected_name, *, max_file_bytes) -> bytes:
    """Decode one plain USTAR regular-file member without filesystem extraction."""
    cap = _byte_limit(max_file_bytes)
    if (not isinstance(expected_name, str)
            or re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", expected_name) is None
            or expected_name in (".", "..")):
        raise AdmissionError("INVALID_ARCHIVE_NAME")
    if not isinstance(raw, bytes) or len(raw) > cap + 10240 or len(raw) < 1536 or len(raw) % 512:
        raise AdmissionError("ARCHIVE_SIZE_INVALID")
    header = raw[:512]
    # Reject extension records before tarfile can consume their hidden payload.
    if header[156:157] not in (b"0", b"\x00"):
        raise AdmissionError("ARCHIVE_MEMBER_TYPE")
    if header[257:263] != b"ustar\x00" or header[263:265] != b"00":
        raise AdmissionError("ARCHIVE_FORMAT_UNSUPPORTED")
    if any(header[345:500]) or any(header[157:257]):
        raise AdmissionError("ARCHIVE_PATH_INVALID")
    try:
        name = header[:100].split(b"\x00", 1)[0].decode("ascii", "strict")
    except UnicodeError:
        raise AdmissionError("ARCHIVE_PATH_INVALID") from None
    if name != expected_name:
        raise AdmissionError("ARCHIVE_PATH_INVALID")
    try:
        member = tarfile.TarInfo.frombuf(header, encoding="utf-8", errors="strict")
    except (tarfile.TarError, ValueError, UnicodeError):
        raise AdmissionError("ARCHIVE_HEADER_INVALID") from None
    if (not member.isfile() or member.name != expected_name or member.linkname
            or member.pax_headers or getattr(member, "sparse", None)
            or member.size < 0 or member.size > cap):
        raise AdmissionError("ARCHIVE_MEMBER_INVALID")
    end = 512 + member.size
    padded_end = 512 + ((member.size + 511) // 512) * 512
    if len(raw) < padded_end + 1024:
        raise AdmissionError("ARCHIVE_TRUNCATED")
    if any(raw[end:padded_end]) or any(raw[padded_end:]):
        raise AdmissionError("ARCHIVE_EXTRA_DATA")
    return raw[512:end]


# This first collector deliberately supports one reviewed local deployment.
# Changing the target requires a reviewed code/contract change, not CLI input.
PINNED_CONTAINER_ID = "ec79b8baf06a9a93fee3a4323b4097b5a64bbcfb96755b10814e9f6908eeed23"
PINNED_IMAGE_ID = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
CONTEXT = "desktop-linux"
ENDPOINT = "npipe:////./pipe/dockerDesktopLinuxEngine"
STATE_VOLUME = "mtech-qwen-agent-state"
STATE_ROOT = "/home/openhands/.openhands"
DOCKER = ("docker", "--context", CONTEXT)
HERE = Path(__file__).resolve().parent
HEAD_HELPER = HERE / "Get-DockerArchiveMetadata.ps1"
SOURCE_CONTRACT = HERE / "offline-source-contract.json"
# The repository checks out PowerShell as CRLF. Normalize only CRLF to LF for
# this reviewed source pin; no other whitespace, encoding or byte is changed.
HEAD_HELPER_SHA256 = "517f554802712d66ab57ccd516b0eacd70e7952b27788afbe7bcabbf394a8e98"
CONTAINER_LIMIT = 256
METADATA_LIMIT = 4 * 1024 * 1024
SOURCE_LIMIT = 1024 * 1024
STATE_PATHS = {
    name: STATE_ROOT + ("/" if name == "settings.json" else "/automation/") + name
    for name in state.MEMBER_LIMITS
}
INSPECT_FORMAT = (
    '{"Id":{{json .Id}},"Image":{{json .Image}},'
    '"State":{"Running":{{json .State.Running}},"Paused":{{json .State.Paused}},'
    '"Restarting":{{json .State.Restarting}},"Dead":{{json .State.Dead}},'
    '"Status":{{json .State.Status}},"Pid":{{json .State.Pid}},'
    '"StartedAt":{{json .State.StartedAt}},"FinishedAt":{{json .State.FinishedAt}}},'
    '"Mounts":{{json .Mounts}}}'
)
TARGET_CONFIG_FORMAT = (
    '{"Entrypoint":{{json .Config.Entrypoint}},"Cmd":{{json .Config.Cmd}},'
    '"User":{{json .Config.User}},"Env":{{json .Config.Env}}}'
)
VOLUME_FORMAT = (
    '{"Name":{{json .Name}},"Driver":{{json .Driver}},'
    '"Scope":{{json .Scope}},"Options":{{json .Options}}}'
)
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


def _json(data: bytes):
    try:
        return state.strict_json(data, state.Budget(2.0))
    except state.ProjectionError:
        raise AdmissionError("METADATA_JSON_INVALID") from None


def decode_head(raw: bytes, expected_name: str, *, max_file_bytes: int):
    """Validate HEAD's private stat envelope, including Go os.FileMode bits.

    None means a well-formed 404 only. The caller must establish unchanged
    daemon/container identity before treating it as absence in a capture.
    """
    if not isinstance(raw, bytes) or len(raw) > 32768:
        raise AdmissionError("HEAD_RESPONSE_INVALID")
    envelope = _json(raw)
    if (type(envelope) is not dict or set(envelope) != {"status", "stat_base64"}
            or type(envelope["status"]) is not int):
        raise AdmissionError("HEAD_RESPONSE_INVALID")
    if envelope["status"] == 404 and envelope["stat_base64"] is None:
        return None
    if envelope["status"] != 200 or type(envelope["stat_base64"]) is not str:
        raise AdmissionError("HEAD_STATUS_UNQUALIFIED")
    encoded = envelope["stat_base64"]
    if len(encoded) > 16384:
        raise AdmissionError("HEAD_STAT_INVALID")
    try:
        decoded = base64.b64decode(encoded, validate=True)
        if base64.b64encode(decoded).decode("ascii") != encoded:
            raise ValueError
    except (ValueError, UnicodeError):
        raise AdmissionError("HEAD_STAT_INVALID") from None
    value = _json(decoded)
    if (type(value) is not dict
            or set(value) != {"name", "size", "mode", "mtime", "linkTarget"}
            or value["name"] != expected_name
            or type(value["size"]) is not int or not 0 <= value["size"] <= max_file_bytes
            or type(value["mode"]) is not int or not 0 <= value["mode"] <= 0o777
            or value["linkTarget"] != ""
            or type(value["mtime"]) is not str
            or re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})", value["mtime"]) is None):
        raise AdmissionError("HEAD_STAT_UNQUALIFIED")
    # No names or link targets supplied by Docker are included in a public report.
    return {"size": value["size"], "mode": value["mode"], "mtime": value["mtime"]}


def _local_regular(path: Path, limit: int) -> bytes:
    try:
        data, _ = state._read_regular(path, limit, state.Budget(2.0))
        return data
    except state.ProjectionError:
        raise AdmissionError("LOCAL_CONTRACT_UNAVAILABLE") from None


def _read_contract() -> dict:
    helper = _local_regular(HEAD_HELPER, 65536)
    if HEAD_HELPER_SHA256 is None or hashlib.sha256(helper.replace(b"\r\n", b"\n")).hexdigest() != HEAD_HELPER_SHA256:
        raise AdmissionError("HEAD_HELPER_UNQUALIFIED")
    contract = _json(_local_regular(SOURCE_CONTRACT, 65536))
    required = {"schema_version", "id", "image_id", "files", "projection_scope", "coverage"}
    if (type(contract) is not dict or set(contract) != required
            or type(contract["schema_version"]) is not int or contract["schema_version"] != 1
            or contract["id"] != state.SUPPORTED_CONTRACT_ID
            or contract["image_id"] != PINNED_IMAGE_ID
            or contract["projection_scope"] != ["settings", "automation"]
            or contract["coverage"] != {
                "settings": "conditional_schema_projection",
                "automation": "conditional_selected_table_projection",
                "active_agent_binary": "UNQUALIFIED",
            }
            or type(contract["files"]) is not list or not 2 <= len(contract["files"]) <= 24):
        raise AdmissionError("SOURCE_CONTRACT_INVALID")
    paths = set()
    for item in contract["files"]:
        if (type(item) is not dict or set(item) != {"path", "sha256", "bytes"}
                or type(item["path"]) is not str or len(item["path"]) > 240
                or not item["path"].startswith(("/opt/agent-canvas/", "/usr/local/"))
                or ".." in PurePosixPath(item["path"]).parts
                or item["path"] in paths
                or type(item["bytes"]) is not int or not 0 < item["bytes"] <= SOURCE_LIMIT
                or type(item["sha256"]) is not str or HEX64.fullmatch(item["sha256"]) is None):
            raise AdmissionError("SOURCE_CONTRACT_INVALID")
        paths.add(item["path"])
    fingerprint = hashlib.sha256(json.dumps(contract, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")).hexdigest()
    if fingerprint != state.SUPPORTED_CONTRACT_SHA256:
        raise AdmissionError("SOURCE_CONTRACT_UNSUPPORTED")
    return contract


def _safe_directory_parent(path: Path) -> None:
    # Do not follow a symlink/junction in the destination or its existing parents.
    try:
        absolute = Path(os.path.abspath(path))
        for parent in absolute.parents:
            info = parent.lstat()
            if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)):
                raise AdmissionError("UNSAFE_OUTPUT_DIRECTORY")
        if os.path.lexists(absolute):
            raise AdmissionError("OUTPUT_ALREADY_EXISTS")
    except OSError:
        raise AdmissionError("OUTPUT_PARENT_UNAVAILABLE") from None


def _overlaps(first: str, second: str) -> bool:
    left, right = first.rstrip("/"), second.rstrip("/")
    return left == right or left.startswith(right + "/") or right.startswith(left + "/")


class Collector:
    """Fixed local read-only command ledger with a shared process budget."""

    def __init__(self, runner, seconds):
        self.runner = runner
        self.deadline = time.monotonic() + seconds
        self.command_count = 0

    def run(self, argv, cap=METADATA_LIMIT):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise AdmissionError("CAPTURE_TIME_BUDGET_EXHAUSTED")
        self.command_count += 1
        if self.command_count > 256:
            raise AdmissionError("CAPTURE_COMMAND_LIMIT")
        return self.runner(list(argv), timeout_seconds=min(10.0, remaining),
                           max_stdout_bytes=cap, max_stderr_bytes=8192)

    def docker(self, args, cap=METADATA_LIMIT):
        return self.run((*DOCKER, *args), cap)

    def head(self, path, limit):
        raw = self.run(("pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
                        str(HEAD_HELPER), "-ContainerId", PINNED_CONTAINER_ID,
                        "-Path", path, "-TimeoutSeconds", "8"), 32768)
        return decode_head(raw, PurePosixPath(path).name, max_file_bytes=limit)

    def exact_file(self, path, limit):
        before = self.head(path, limit)
        if before is None:
            return None, None
        raw = self.docker(("container", "cp", PINNED_CONTAINER_ID + ":" + path, "-"), limit + 10240)
        body = read_exact_tar(raw, PurePosixPath(path).name, max_file_bytes=limit)
        after = self.head(path, limit)
        if after != before or len(body) != before["size"]:
            raise AdmissionError("SOURCE_CHANGED_DURING_READ")
        return body, before

    def guard(self):
        endpoint = _json(self.docker(("context", "inspect", CONTEXT, "--format", "{{json .Endpoints.docker.Host}}"), 4096))
        if endpoint != ENDPOINT:
            raise AdmissionError("DOCKER_ENDPOINT_UNQUALIFIED")
        daemon = _json(self.docker(("info", "--format", "{{json .ID}}"), 4096))
        if type(daemon) is not str or re.fullmatch(r"[A-Za-z0-9:-]{16,128}", daemon) is None:
            raise AdmissionError("DOCKER_IDENTITY_UNQUALIFIED")
        server = _json(self.docker(("version", "--format", "{{json .Server}}"), 65536))
        if (type(server) is not dict or server.get("ApiVersion") != "1.56"
                or server.get("Version") != "29.9.3" or server.get("Os") != "linux"):
            raise AdmissionError("DOCKER_VERSION_UNQUALIFIED")
        raw_ids = self.docker(("container", "ls", "--all", "--quiet", "--no-trunc"), 32768)
        try:
            ids = raw_ids.decode("ascii", "strict").splitlines()
        except UnicodeError:
            raise AdmissionError("CONTAINER_INVENTORY_INVALID") from None
        if (not 1 <= len(ids) <= CONTAINER_LIMIT or len(set(ids)) != len(ids)
                or PINNED_CONTAINER_ID not in ids or any(HEX64.fullmatch(item) is None for item in ids)):
            raise AdmissionError("CONTAINER_INVENTORY_INVALID")
        ids = sorted(ids)
        containers = {}
        for start in range(0, len(ids), 16):
            group = ids[start:start + 16]
            lines = self.docker(("container", "inspect", "--format", INSPECT_FORMAT, *group)).splitlines()
            if len(lines) != len(group):
                raise AdmissionError("CONTAINER_INVENTORY_INCOMPLETE")
            for line in lines:
                item = _json(line)
                if type(item) is not dict or item.get("Id") not in group or item["Id"] in containers:
                    raise AdmissionError("CONTAINER_INVENTORY_INVALID")
                if (type(item.get("State")) is not dict or type(item.get("Mounts")) is not list
                        or len(item["Mounts"]) > 128):
                    raise AdmissionError("CONTAINER_METADATA_INVALID")
                status = item["State"]
                if (any(type(status.get(k)) is not bool for k in ("Running", "Paused", "Restarting", "Dead"))
                        or type(status.get("Pid")) is not int or status["Pid"] < 0
                        or any(type(status.get(k)) is not str or len(status[k]) > 100
                               for k in ("Status", "StartedAt", "FinishedAt"))):
                    raise AdmissionError("CONTAINER_METADATA_INVALID")
                for mount in item["Mounts"]:
                    if (type(mount) is not dict or mount.get("Type") not in ("bind", "volume", "tmpfs", "npipe", "cluster")
                            or type(mount.get("Destination")) is not str or len(mount["Destination"]) > 4096
                            or type(mount.get("Source")) is not str or len(mount["Source"]) > 4096
                            or type(mount.get("RW")) is not bool
                            or mount["Type"] == "volume" and type(mount.get("Name")) is not str):
                        raise AdmissionError("CONTAINER_METADATA_INVALID")
                containers[item["Id"]] = item
        target = containers[PINNED_CONTAINER_ID]
        config_raw = self.docker(("container", "inspect", "--format", TARGET_CONFIG_FORMAT, PINNED_CONTAINER_ID), 65536)
        config = _json(config_raw)
        if (type(config) is not dict or target.get("Image") != PINNED_IMAGE_ID
                or config.get("Entrypoint") != ["tini", "--", "/opt/agent-canvas/entrypoint.sh"]
                or config.get("Cmd") is not None or config.get("User") != "openhands"):
            raise AdmissionError("TARGET_IDENTITY_UNQUALIFIED")
        named = [m for m in target["Mounts"] if m["Type"] == "volume" and m.get("Name") == STATE_VOLUME]
        if (len(named) != 1 or named[0]["Destination"] != STATE_ROOT
                or named[0].get("Driver") != "local" or named[0]["RW"] is not True
                or not named[0]["Source"].startswith("/var/lib/docker/volumes/")):
            raise AdmissionError("STATE_MOUNT_UNQUALIFIED")
        mount = named[0]
        if any(m is not mount and _overlaps(m["Destination"], STATE_ROOT) for m in target["Mounts"]):
            raise AdmissionError("STATE_MOUNT_SHADOWED")
        shared = {}
        for cid, item in containers.items():
            if any(m.get("Name") == STATE_VOLUME or _overlaps(m["Source"], mount["Source"])
                   for m in item["Mounts"] if m["Type"] != "tmpfs"):
                current = item["State"]
                if (any(current[k] for k in ("Running", "Paused", "Restarting", "Dead"))
                        or current["Pid"] != 0 or current["Status"] not in ("exited", "created")):
                    raise AdmissionError("SHARED_STATE_WRITER_NOT_QUIESCENT")
                shared[cid] = {"State": current, "Mounts": item["Mounts"], "Image": item.get("Image")}
        if PINNED_CONTAINER_ID not in shared:
            raise AdmissionError("STATE_MOUNT_UNQUALIFIED")
        volume = _json(self.docker(("volume", "inspect", "--format", VOLUME_FORMAT, STATE_VOLUME), 65536))
        if volume != {"Name": STATE_VOLUME, "Driver": "local", "Scope": "local", "Options": None}:
            raise AdmissionError("STATE_VOLUME_UNQUALIFIED")
        env_list = config.get("Env")
        if type(env_list) is not list or len(env_list) > 256:
            raise AdmissionError("TARGET_ENVIRONMENT_INVALID")
        environment = {}
        for entry in env_list:
            if type(entry) is not str or "=" not in entry:
                raise AdmissionError("TARGET_ENVIRONMENT_INVALID")
            key, value = entry.split("=", 1)
            if key in environment:
                raise AdmissionError("TARGET_ENVIRONMENT_INVALID")
            environment[key] = value
        expected = {"HOME": "/home/openhands", "OH_PERSISTENCE_DIR": STATE_ROOT,
                    "AUTOMATION_DB_URL": "sqlite+aiosqlite:///" + STATE_ROOT + "/automation/automations.db",
                    "CONFIG_AUTOMATION_DB": "automation/automations.db"}
        if (any(environment.get(k) not in (None, "", value) for k, value in expected.items())
                or any(environment.get(k) for k in ("OH_SETTINGS_PATH", "PYTHONPATH"))):
            raise AdmissionError("STATE_PATH_OVERRIDE_UNQUALIFIED")
        # Only the digest participates in stability comparisons; raw env never leaves this method.
        return {"daemon": daemon, "endpoint": endpoint, "server": {"Version": server["Version"], "ApiVersion": server["ApiVersion"]},
                "ids": ids, "shared": shared, "target": target, "volume": volume,
                "environment_sha256": hashlib.sha256(config_raw).hexdigest()}

    def verify_sources(self, contract):
        observations = {}
        for item in contract["files"]:
            body, metadata = self.exact_file(item["path"], SOURCE_LIMIT)
            if (body is None or len(body) != item["bytes"]
                    or hashlib.sha256(body).hexdigest() != item["sha256"]):
                raise AdmissionError("INSTALLED_SOURCE_MISMATCH")
            observations[item["path"]] = metadata
        return observations

    def capture_round(self):
        contents, observations = {}, {}
        for name, path in STATE_PATHS.items():
            body, metadata = self.exact_file(path, state.MEMBER_LIMITS[name])
            observations[name] = metadata
            if body is not None:
                contents[name] = body
        return contents, observations


def _write_snapshot(output: Path, contents, capture):
    _safe_directory_parent(output)
    try:
        output.mkdir(mode=0o700)
        for name, data in {**contents, "capture.json": (json.dumps(capture, sort_keys=True, indent=2) + "\n").encode("utf-8")}.items():
            descriptor = os.open(output / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
    except OSError:
        raise AdmissionError("PRIVATE_SNAPSHOT_WRITE_FAILED") from None


def collect_snapshot(output_dir, *, timeout_seconds=120.0, runner=run_bounded) -> dict:
    """Collect bounded exact files from the pinned stopped local container.

    Two matching captures and repeated Docker observations are not a filesystem
    lock or proof about unknown host writers. They support a partial diagnostic;
    conversation/retention/accounting/binary/cleanup gates still block admission.
    """
    seconds = _positive_number(timeout_seconds, maximum=300.0)
    report = {"schema_version": 1, "mode": "stopped_container_capture", "admission": "BLOCKED",
              "capture_complete": False, "source_contract_matched": False, "snapshot_written": False,
              "coherence": "UNQUALIFIED", "command_count": 0, "errors": [], "projection": None}
    collector = Collector(runner, seconds)
    try:
        output = Path(output_dir)
        _safe_directory_parent(output)
        contract = _read_contract()
        before = collector.guard()
        sources_before = collector.verify_sources(contract)
        if collector.guard() != before:
            raise AdmissionError("CAPTURE_IDENTITY_CHANGED")
        first, first_stat = collector.capture_round()
        if collector.guard() != before:
            raise AdmissionError("CAPTURE_IDENTITY_CHANGED")
        second, second_stat = collector.capture_round()
        if first_stat != second_stat or first.keys() != second.keys() or any(first[k] != second[k] for k in first):
            raise AdmissionError("CAPTURE_CONTENT_CHANGED")
        del second
        if collector.verify_sources(contract) != sources_before or collector.guard() != before:
            raise AdmissionError("CAPTURE_IDENTITY_CHANGED")
        files = {name: ({"state": "present", "size": len(first[name]), "sha256": hashlib.sha256(first[name]).hexdigest()}
                        if name in first else {"state": "absent"}) for name in state.MEMBER_LIMITS}
        capture = {"schema_version": 1, "capture_complete": True, "container_stable": True,
                   "source_contract": {"id": contract["id"], "matched": True,
                                       "fingerprint_sha256": state.SUPPORTED_CONTRACT_SHA256},
                   "files": files, "projection_scope": contract["projection_scope"]}
        _write_snapshot(output, first, capture)
        report.update(capture_complete=True, source_contract_matched=True, snapshot_written=True,
                      coherence="two_matching_captures_and_quiescent_docker_observations")
        report["inventory_count"] = len(before["ids"])
        report["shared_state_containers"] = len(before["shared"])
        report["files"] = {name: {"state": entry["state"]} for name, entry in files.items()}
        report["projection"] = state.inspect_snapshot(output)
    except AdmissionError as error:
        report["errors"] = [error.code]
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        report["errors"] = ["CAPTURE_UNAVAILABLE"]
    report["command_count"] = collector.command_count
    return report


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        self.exit(2, "Invalid options. Use --help for the supported offline interface.\n")


def main(argv=None):
    parser = SafeArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="New private directory under an existing private parent; never reuse a snapshot.")
    parser.add_argument("--timeout-seconds", type=float, default=120.0, help="Shared subprocess budget, at most 300 seconds (default 120).")
    parser.add_argument("--json", action="store_true", help="Emit only the safe report, never raw captured files.")
    args = parser.parse_args(argv)
    try:
        _positive_number(args.timeout_seconds, maximum=300.0)
    except AdmissionError:
        parser.error("invalid budget")
    report = collect_snapshot(args.output, timeout_seconds=args.timeout_seconds)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print("Offline capture: startup admission remains BLOCKED.")
        print("Capture complete: " + str(report["capture_complete"]))
        if report["errors"]:
            print("Report codes: " + ", ".join(report["errors"]))
        if report["projection"]:
            for name, result in report["projection"]["components"].items():
                print(f"{name}: {result['status']} ({', '.join(result['codes'])})")
    # A diagnostic report is not a readiness exit code. Exit zero means report produced.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
