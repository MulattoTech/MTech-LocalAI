"""Fixed, CPU-only installed SDK probe for the separately owned test container.

This program is not an application launcher. It imports the real installed
packages, validates the fixed public request, and constructs an unused local
conversation in disposable state. It never grants application admission. Python
interception is an observation/refusal layer, not a replacement for the host's
networkless, read-only, resource-limited container boundary.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import importlib.metadata
import io
import json
import math
import os
from pathlib import Path
import re
import signal
import socket
import stat
import sys
import threading
import time
import traceback


IMAGE_ID = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
CANDIDATE_SHA256 = "0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26"
CONTRACT_SHA256 = "8b93570bc72936d3a7f7373857a5a8aa102075be507c80d934b5191747ebd688"
SOURCE_PIN_COUNT = 67
IPV6_SOURCE_PATH = Path("/usr/local/lib/python3.13/site-packages/urllib3/util/connection.py")
IPV6_SOURCE_SHA256 = "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74"
LINK_SOURCE_PATH = Path("/usr/local/lib/python3.13/site-packages/filelock/_strict.py")
LINK_SOURCE_SHA256 = "41564e8e8253a0ac0ed146fdaebdbed94afa3f7d604bd6b0ce25410f8dc436df"
LINK_PROBE_ROOT = Path("/pilot/tmp")
LINK_PROBE_UID = 10001
CANDIDATE_PATH = Path("/opt/pilot/candidate.json")
CONTRACT_PATH = Path("/opt/pilot/public-source-pins.json")
SITE_PACKAGES = Path("/usr/local/lib/python3.13/site-packages")
IMAGE_FILE_ROOTS = (Path("/usr/local/lib/python3.13"),)
# Populated only after the actual kernel-boundary stage passes. This is an
# observation of this disposable mount namespace, not a caller-selected root.
_IMAGE_MOUNTS = None
CORPUS = Path("/projects/MTerm-CLI")
REPORT_LIMIT = 131072
LOG_LIMIT = 262144
TIMEOUT_SECONDS = 60.0
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
SAFE_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_.]{0,159}\Z")
MODULE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]{0,199}\Z")
ENVIRONMENT = {
    "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/pilot/home",
    "OH_PERSISTENCE_DIR": "/pilot/state", "OH_SETTINGS_PATH": "/pilot/state/settings.json",
    "XDG_CACHE_HOME": "/pilot/cache", "XDG_CONFIG_HOME": "/pilot/home/.config",
    "XDG_DATA_HOME": "/pilot/home/.local/share", "TMPDIR": "/pilot/tmp",
    "TMP": "/pilot/tmp", "TEMP": "/pilot/tmp", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
    "OPENHANDS_SUPPRESS_BANNER": "1", "LOG_AUTO_CONFIG": "false",
    "LOG_TO_FILE": "false", "LOG_LEVEL": "CRITICAL", "DEBUG_LLM": "false",
    "LITELLM_LOCAL_MODEL_COST_MAP": "true", "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1", "DO_NOT_TRACK": "1", "OTEL_SDK_DISABLED": "true",
    "TIKTOKEN_CACHE_DIR": "/pilot/cache/tiktoken", "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_PYTHON_REFRESH": "quiet",
    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
}
STAGE_NAMES = (
    "input_and_environment", "kernel_boundary", "source_pins",
    "distribution_inventory", "installed_imports", "request_validation",
    "launch_source", "agent_construction", "direct_local_conversation",
    "server_no_message_creation", "imported_module_inventory",
)
QUALIFICATION_NAMES = (
    "reviewed_source_pins_matched", "installed_imports_qualified",
    "request_model_validation_qualified", "installed_agent_construction_qualified",
    "direct_local_conversation_qualified", "server_no_message_creation_qualified",
    "full_agent_tool_initialization_qualified", "first_message_ambient_paths_qualified",
    "compiled_canvas_server_qualified", "normal_site_startup_qualified",
    "model_or_inference_qualified", "live_application_admission_qualified",
)


class ProbeError(RuntimeError):
    """Only fixed public codes are carried across the reporting boundary."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class GuardDenied(BaseException):
    """Do not let an application's broad except Exception hide a refusal."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _require(value, code):
    if not value:
        raise ProbeError(code)


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def _strict_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            _require(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def finite(text):
        value = float(text)
        _require(math.isfinite(value), "NONFINITE_JSON")
        return value
    try:
        return json.loads(raw, object_pairs_hook=unique, parse_float=finite,
                          parse_constant=lambda _: (_ for _ in ()).throw(ProbeError("NONFINITE_JSON")))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise ProbeError("INVALID_JSON") from None


def _identity(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def _image_file_boundary(path):
    """Use the longest observed mount; a read-only ancestor is insufficient."""
    # Resolve filesystem aliases once, then compare complete path components.
    # Rebuilding a Path for every mount on every imported file was measurably
    # expensive under profiling in the native qualification process.
    _resolved_image_file_boundary(os.path.realpath(os.fspath(path)))


def _resolved_image_file_boundary(resolved):
    """Internal canonical-path check shared without repeating realpath work."""
    separator = os.sep
    roots = (str(root).rstrip(separator) for root in IMAGE_FILE_ROOTS)
    _require(any(resolved == root or resolved.startswith(root + separator) for root in roots),
             "IMAGE_FILE_ROOT_UNQUALIFIED")
    _require(type(_IMAGE_MOUNTS) is dict and _IMAGE_MOUNTS, "IMAGE_MOUNTS_UNOBSERVED")
    # All matching canonical absolute mount paths are ancestors of resolved;
    # greatest string length therefore also selects the deepest actual mount.
    point = max((mount for mount in _IMAGE_MOUNTS if resolved == mount
                 or resolved.startswith(mount.rstrip(separator) + separator)), key=len, default=None)
    _require(point is not None, "IMAGE_MOUNT_UNQUALIFIED")
    _require(_IMAGE_MOUNTS[point].get("read_only") is True, "IMAGE_MOUNT_NOT_READONLY")


def _read_regular(path, cap, *, expected_sha256=None, expected_bytes=None, pin_index=None,
                  image_file=False):
    """Accept at most cap bytes; a one-byte sentinel detects oversized files."""
    path = Path(path)
    if image_file:
        _image_file_boundary(path)
    before = path.lstat()
    boundary_ok = (stat.S_ISREG(before.st_mode) and not stat.S_ISLNK(before.st_mode)
                   and (before.st_nlink >= 1 if image_file else before.st_nlink == 1)
                   and 0 <= before.st_size <= cap)
    if not boundary_ok:
        error = ProbeError("FILE_BOUNDARY_INVALID")
        # Only the fixed public source-contract caller supplies this index.
        # Report the metadata that actually failed, never a rejected path/body.
        if type(pin_index) is int and 0 <= pin_index < SOURCE_PIN_COUNT:
            error.pin_observation = {
                "contract_index": pin_index, "st_mode": before.st_mode,
                "st_nlink": before.st_nlink, "st_size": before.st_size,
                "is_symlink": stat.S_ISLNK(before.st_mode),
            }
        raise error
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(descriptor)
        _require(_identity(before) == _identity(opened), "FILE_CHANGED")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            raw = stream.read(cap + 1)
        _require(len(raw) <= cap and len(raw) == before.st_size, "FILE_SIZE_INVALID")
        _require(_identity(opened) == _identity(os.fstat(descriptor))
                 == _identity(path.lstat()), "FILE_CHANGED")
    finally:
        os.close(descriptor)
    if expected_bytes is not None:
        _require(type(expected_bytes) is int and len(raw) == expected_bytes, "FILE_SIZE_MISMATCH")
    if expected_sha256 is not None:
        _require(hashlib.sha256(raw).hexdigest() == expected_sha256, "FILE_PIN_MISMATCH")
    return raw


def _hash_regular(path, cap=67108864):
    """Hash public installed code in bounded chunks rather than retaining it."""
    path = os.fspath(path)
    resolved = os.path.realpath(path)
    # Package/stdlib trees may contain installer-created hardlinks. They are
    # accepted only in the observed immutable image namespace. Public bind
    # inputs (including this probe) retain the default single-link rule.
    separator = os.sep
    image_file = any(resolved == str(root).rstrip(separator)
                     or resolved.startswith(str(root).rstrip(separator) + separator)
                     for root in IMAGE_FILE_ROOTS)
    if image_file:
        _resolved_image_file_boundary(resolved)
    before = os.lstat(path)
    _require(stat.S_ISREG(before.st_mode)
             and (before.st_nlink >= 1 if image_file else before.st_nlink == 1)
             and 0 <= before.st_size <= cap, "INVENTORY_FILE_INVALID")
    digest = hashlib.sha256()
    total = 0
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        opened = os.fstat(descriptor)
        _require(_identity(before) == _identity(opened), "INVENTORY_FILE_CHANGED")
        with os.fdopen(descriptor, "rb", closefd=False) as stream:
            while True:
                data = stream.read(min(65536, cap + 1 - total))
                if not data:
                    break
                total += len(data)
                _require(total <= cap, "INVENTORY_FILE_TOO_LARGE")
                digest.update(data)
        _require(total == before.st_size and _identity(opened) == _identity(os.fstat(descriptor))
                 == _identity(os.lstat(path)), "INVENTORY_FILE_CHANGED")
    finally:
        os.close(descriptor)
    return {"bytes": total, "sha256": digest.hexdigest()}


def _validate_contract(contract):
    _require(type(contract) is dict and contract.get("schema_version") == 1
             and contract.get("id") == "canvas-1.40.0-installed-runtime-v1"
             and contract.get("image_id") == IMAGE_ID, "SOURCE_CONTRACT_INVALID")
    files = contract.get("files")
    _require(type(files) is list and len(files) == SOURCE_PIN_COUNT, "SOURCE_CONTRACT_INVALID")
    names = set()
    for item in files:
        _require(type(item) is dict and type(item.get("path")) is str
                 and type(item.get("bytes")) is int and 0 <= item["bytes"] <= 2097152
                 and type(item.get("sha256")) is str and HEX64.fullmatch(item["sha256"]),
                 "SOURCE_CONTRACT_INVALID")
        path = Path(item["path"])
        _require(path.is_absolute() and path.is_relative_to(SITE_PACKAGES)
                 and str(path) == item["path"] and ".." not in path.parts
                 and item["path"] not in names, "SOURCE_CONTRACT_PATH_INVALID")
        names.add(item["path"])
    _require(sum(item["bytes"] for item in files) == 1417442, "SOURCE_CONTRACT_INVALID")


def _prepare_inputs():
    _require(sys.platform == "linux" and sys.version_info[:2] == (3, 13), "INTERPRETER_UNQUALIFIED")
    _require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode,
             "BOOTSTRAP_FLAGS_UNQUALIFIED")
    _require(dict(os.environ) == ENVIRONMENT, "ENVIRONMENT_UNQUALIFIED")
    _require(not any(name == "openhands" or name.startswith("openhands.")
                     or name == "urllib3" or name.startswith("urllib3.") for name in sys.modules),
             "APPLICATION_PREIMPORTED")
    candidate = _strict_json(_read_regular(CANDIDATE_PATH, 16384, expected_sha256=CANDIDATE_SHA256))
    contract = _strict_json(_read_regular(CONTRACT_PATH, 65536, expected_sha256=CONTRACT_SHA256))
    _validate_contract(contract)
    _require(candidate.get("admission") == "BLOCKED" and candidate.get("activation_released") is False,
             "CANDIDATE_INVALID")
    _require(os.getuid() == 10001 and os.getgid() == 10001, "IDENTITY_UNQUALIFIED")
    # Only the mount roots preexist. Each child is created by this sole UID.
    _require(not list(Path("/pilot").iterdir()), "OWNED_ROOT_NOT_EMPTY")
    for path in ("home", "state", "cache", "tmp", "service"):
        Path("/pilot", path).mkdir(mode=0o700)
    for path in ("/pilot/cache/pyc", "/pilot/cache/tiktoken", "/pilot/home/.config",
                 "/pilot/home/.local", "/pilot/home/.local/share"):
        Path(path).mkdir(mode=0o700)
    os.chdir("/pilot/service")
    # -B only disables writes. A fresh cache prefix also avoids existing pyc
    # substituting for the source files this probe compares before import.
    sys.pycache_prefix = "/pilot/cache/pyc"
    expected = {entry["path"] for entry in candidate["corpus"]["files"]}
    observed = {str(p.relative_to(CORPUS)) for p in CORPUS.rglob("*") if p.is_file()}
    _require(expected == observed and not any(p.is_symlink() for p in CORPUS.rglob("*")),
             "CORPUS_BOUNDARY_INVALID")
    for entry in candidate["corpus"]["files"]:
        _read_regular(CORPUS / entry["path"], 32768, expected_bytes=entry["bytes"],
                      expected_sha256=entry["sha256"])
    return candidate, contract


def _mounts():
    raw = _read_proc("/proc/self/mountinfo", 131072)
    mounts = {}
    for line in raw.decode("ascii", "strict").splitlines():
        left, right = line.split(" - ", 1)
        fields, super_fields = left.split(), right.split()
        point = fields[4]
        mounts[point] = {"read_only": "ro" in fields[5].split(","), "type": super_fields[0]}
    return mounts


def _read_proc(path, cap):
    # procfs/cgroup pseudo-files often advertise size zero; never use file-size
    # metadata to infer an empty body. These paths are fixed public kernel data.
    with open(path, "rb") as stream:
        raw = stream.read(cap + 1)
    _require(len(raw) <= cap, "KERNEL_EVIDENCE_TOO_LARGE")
    return raw


def _kernel_boundary():
    global _IMAGE_MOUNTS
    values = {}
    for line in _read_proc("/proc/self/status", 32768).decode("ascii").splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key] = value.strip()
    _require(values.get("NoNewPrivs") == "1" and values.get("Seccomp") == "2"
             and int(values.get("CapEff", "-1"), 16) == 0
             and int(values.get("CapPrm", "-1"), 16) == 0, "KERNEL_PRIVILEGES_UNQUALIFIED")
    memory = _read_proc("/sys/fs/cgroup/memory.max", 128).decode("ascii").strip()
    pids = _read_proc("/sys/fs/cgroup/pids.max", 128).decode("ascii").strip()
    cpu = _read_proc("/sys/fs/cgroup/cpu.max", 128).decode("ascii").split()
    _require(memory == "4294967296" and pids == "256" and len(cpu) == 2
             and cpu[0].isdigit() and cpu[1].isdigit() and int(cpu[1]) > 0
             and int(cpu[0]) == 2 * int(cpu[1]), "CGROUP_LIMITS_UNQUALIFIED")
    mounts = _mounts()
    for path in ("/", "/opt/pilot", str(CORPUS)):
        _require(mounts.get(path, {}).get("read_only") is True, "READONLY_MOUNT_UNQUALIFIED")
    for path in ("/pilot", "/tmp", "/projects", "/home/openhands/.openhands"):
        _require(mounts.get(path, {}).get("type") == "tmpfs", "TMPFS_BOUNDARY_UNQUALIFIED")
    _require(sorted(os.listdir("/sys/class/net")) == ["lo"], "NETWORK_NAMESPACE_UNQUALIFIED")
    refused = []
    for path in (CORPUS / ".sat-b01j-write-probe", Path("/.sat-b01j-write-probe")):
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except OSError:
            refused.append(True)
        else:
            os.close(descriptor)
            path.unlink()
            raise ProbeError("READONLY_WRITE_UNEXPECTEDLY_SUCCEEDED")
    _IMAGE_MOUNTS = mounts
    return {"uid": 10001, "gid": 10001, "effective_and_permitted_capabilities_zero": True,
            "no_new_privileges": True, "seccomp_filter_present": True,
            "memory_bytes": 4294967296, "cpu_quota_cores": 2, "pids_max": 256,
            "read_only_root_and_input_mounts": True, "disposable_tmpfs_roots": True,
            "network_interfaces_loopback_only": True, "readonly_write_refusals": len(refused),
            "docker_host_configuration_attested_by_probe": False,
            "network_connection_attempted": False}


def _source_pins(contract):
    records, link_counts = [], []
    for index, entry in enumerate(contract["files"]):
        before = Path(entry["path"]).lstat()
        _read_regular(entry["path"], 2097152, expected_sha256=entry["sha256"],
                      expected_bytes=entry["bytes"], pin_index=index, image_file=True)
        after = Path(entry["path"]).lstat()
        _require(_identity(before) == _identity(after), "SOURCE_PIN_METADATA_CHANGED")
        link_counts.append(after.st_nlink)
        records.append({"path": entry["path"], "bytes": entry["bytes"], "sha256": entry["sha256"]})
    return {"contract_sha256": CONTRACT_SHA256, "matched_files": len(records),
            "matched_bytes": sum(e["bytes"] for e in records),
            "observed_manifest_sha256": hashlib.sha256(_canonical(records)).hexdigest(),
            "fresh_pycache_prefix": True, "compiled_server_binary_qualified": False,
            "image_file_policy": "REGULAR_STABLE_IDENTITY_ON_LONGEST_OBSERVED_READONLY_MOUNT",
            "image_hardlink_roots": [str(root) for root in IMAGE_FILE_ROOTS],
            "input_and_corpus_single_link_required": True,
            "source_files_with_multiple_links": sum(count > 1 for count in link_counts),
            "maximum_source_link_count": max(link_counts)}


def _tree_inventory(root):
    records, total = [], 0
    _require(root.is_dir() and not root.is_symlink(), "DISTRIBUTION_TREE_INVALID")
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        files.sort()
        _require(not any(Path(directory, name).is_symlink() for name in dirs), "DISTRIBUTION_TREE_LINK")
        for name in files:
            path = Path(directory, name)
            value = _hash_regular(path)
            total += value["bytes"]
            records.append({"path": path.relative_to(root).as_posix(), **value})
            _require(len(records) <= 10000 and total <= 268435456, "DISTRIBUTION_TREE_LIMIT")
    return {"hashed_files": len(records), "hashed_bytes": total,
            "manifest_sha256": hashlib.sha256(_canonical(records)).hexdigest(),
            "scope": "observed_regular_files_in_fixed_package_tree_including_existing_cache"}


def _distribution_inventory(contract):
    expected = {entry["name"]: entry["version"] for entry in contract["required_distributions"]}
    wanted = set(expected) | {"openhands-tools"}
    found = {}
    for distribution in importlib.metadata.distributions(path=[str(SITE_PACKAGES)]):
        name = distribution.metadata.get("Name", "").lower().replace("_", "-")
        if name not in wanted:
            continue
        _require(name not in found, "DISTRIBUTION_AMBIGUOUS")
        version = distribution.version
        _require(type(version) is str and re.fullmatch(r"[A-Za-z0-9.+_-]{1,64}", version),
                 "DISTRIBUTION_VERSION_INVALID")
        if name in expected:
            _require(version == expected[name], "DISTRIBUTION_VERSION_MISMATCH")
        metadata_path = Path(distribution._path)
        _require(metadata_path.parent == SITE_PACKAGES and not metadata_path.is_symlink(),
                 "DISTRIBUTION_METADATA_PATH_INVALID")
        record = _read_regular(metadata_path / "RECORD", 8388608, image_file=True)
        found[name] = {"name": name, "version": version, "record_sha256": hashlib.sha256(record).hexdigest(),
                       "record_bytes": len(record), "version_expected_by_contract": name in expected}
    _require(set(found) == wanted, "DISTRIBUTION_MISSING")
    for name, suffix in (("openhands-sdk", "sdk"), ("openhands-agent-server", "agent_server"),
                         ("openhands-tools", "tools")):
        found[name]["actual_file_tree"] = _tree_inventory(SITE_PACKAGES / "openhands" / suffix)
    return [found[name] for name in sorted(found)]


class BoundedCapture(io.TextIOBase):
    """No raw SDK log content is returned or written to a host artifact."""
    def __init__(self, cap=LOG_LIMIT):
        self.cap = cap
        self.count = 0
        self.accepted = 0
        self.digest = hashlib.sha256()
        self.overflow = False
        self.lock = threading.Lock()

    @property
    def encoding(self):
        return "utf-8"

    def writable(self):
        return True

    def write(self, value):
        if not isinstance(value, str):
            raise TypeError("text required")
        raw = value.encode("utf-8", "replace")
        with self.lock:
            self.count += len(raw)
            part = raw[:max(0, self.cap - self.accepted)]
            self.digest.update(part)
            self.accepted += len(part)
            if self.count > self.cap:
                self.overflow = True
                raise GuardDenied("SDK_LOG_LIMIT")
        return len(value)

    def result(self):
        return {"observed_bytes": self.count, "hashed_prefix_bytes": self.accepted,
                "sha256": self.digest.hexdigest(), "overflow": self.overflow,
                "raw_content_emitted": False, "scope": "python_stdout_and_stderr_streams"}


class EffectGuard:
    """Latched, cooperative Python refusals around actual installed execution."""
    READ_PREFIXES = ("/pilot", "/tmp", "/opt/pilot", "/projects/MTerm-CLI",
                     "/usr/local/lib/python3.13", "/usr/lib", "/usr/local/bin",
                     "/usr/share/zoneinfo", "/etc/ssl", "/proc/self", "/sys/fs/cgroup")
    READ_FILES = frozenset(("/usr/local/lib/python313.zip", "/etc/passwd", "/etc/group",
                            "/etc/localtime", "/etc/os-release", "/etc/ld.so.cache",
                            "/etc/nsswitch.conf", "/etc/hosts", "/etc/resolv.conf",
                            "/etc/mime.types", "/dev/null", "/dev/urandom", "/dev/random",
                            "/proc/meminfo", "/proc/cpuinfo", "/proc/stat",
                            "/proc/sys/kernel/random/boot_id"))

    def __init__(self):
        self.counts = {}
        self.process_attempts = []
        self.active = False
        self.stage = None
        self._normalizing = threading.local()
        self._ipv6_frame = None
        self._ipv6_socket = None
        self._ipv6_window = False
        self._ipv6_bind_active = False
        self._original_socket_close = socket.socket.close
        self._ipv6 = {
            "source_sha256": IPV6_SOURCE_SHA256, "source_verified": False,
            "helper_calls": 0, "socket_creation_attempts": 0, "bind_attempts": 0,
            "closed_or_never_opened": True, "capability_result": None,
            "completed": False, "window_closed": True,
        }
        self._link_frame = None
        self._link_window = False
        self._link_parent = None
        self._link_root_identity = None
        self._link = {
            "source_sha256": LINK_SOURCE_SHA256, "source_verified": False,
            "helper_calls": 0, "temporary_directory_attempts": 0, "link_attempts": 0,
            "capability_result": None, "temporary_directory_removed": True,
            "completed": False, "window_closed": True,
        }

    def deny(self, code):
        self.counts[code] = self.counts.get(code, 0) + 1
        raise GuardDenied(code)

    def open_import_window(self):
        if not self.active or self.stage != "installed_imports" or self._ipv6["source_verified"]:
            self.deny("IPV6_BOOTSTRAP_SCOPE_DENIED")
        # The allowance is unavailable until the exact installed helper bytes
        # have matched. A fresh cache prefix binds the ensuing source import.
        _read_regular(IPV6_SOURCE_PATH, 8192, expected_bytes=4444,
                      expected_sha256=IPV6_SOURCE_SHA256, image_file=True)
        _read_regular(LINK_SOURCE_PATH, 65536, expected_bytes=38981,
                      expected_sha256=LINK_SOURCE_SHA256, image_file=True)
        self._ipv6["source_verified"] = True
        self._ipv6["window_closed"] = False
        self._ipv6_window = True
        self._link["source_verified"] = True
        self._link["window_closed"] = False
        self._link_window = True

    @staticmethod
    def _directory_identity(value):
        # Entry creation/removal legitimately changes directory size/timestamps.
        return value.st_dev, value.st_ino, value.st_mode, value.st_uid

    def _private_link_directory(self, path):
        try:
            value = Path(path).lstat()
        except OSError:
            self.deny("LINK_BOOTSTRAP_DIRECTORY_UNQUALIFIED")
        if not (stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and stat.S_IMODE(value.st_mode) == 0o700 and value.st_uid == LINK_PROBE_UID):
            self.deny("LINK_BOOTSTRAP_DIRECTORY_UNQUALIFIED")
        return value

    def _link_absent(self, path):
        try:
            Path(path).lstat()
        except FileNotFoundError:
            return True
        except OSError:
            self.deny("LINK_BOOTSTRAP_METADATA_UNQUALIFIED")
        return False

    def enter_filelock_link_helper(self, frame):
        if not (self.active and self.stage == "installed_imports" and self._link_window
                and self._link["source_verified"] and self._link["helper_calls"] == 0
                and frame.f_globals.get("__name__") == "filelock._strict"
                and frame.f_code.co_name == "_probe_link_follow_symlinks"
                and frame.f_code.co_firstlineno == 61
                and frame.f_code.co_filename == str(LINK_SOURCE_PATH)):
            self.deny("LINK_BOOTSTRAP_CALLER_DENIED")
        root = self._private_link_directory(LINK_PROBE_ROOT)
        if LINK_PROBE_ROOT.resolve() != LINK_PROBE_ROOT:
            self.deny("LINK_BOOTSTRAP_ROOT_UNQUALIFIED")
        self._link_root_identity = self._directory_identity(root)
        self._link["helper_calls"] = 1
        self._link_frame = frame

    def _inside_link_helper(self):
        if not (self.active and self.stage == "installed_imports" and self._link_window
                and self._link_frame is not None):
            return False
        frame = sys._getframe(1)
        for _ in range(16):
            if frame is self._link_frame:
                return True
            if frame is None:
                break
            frame = frame.f_back
        return False

    def track_link_temporary_directory(self, args):
        if not (len(args) == 1 and self._inside_link_helper()
                and self._link["temporary_directory_attempts"] == 0
                and isinstance(args[0], (str, bytes, os.PathLike))):
            self.deny("LINK_BOOTSTRAP_DIRECTORY_DENIED")
        path = Path(os.fsdecode(args[0]))
        if not (path.is_absolute() and path.parent == LINK_PROBE_ROOT and path.resolve() == path
                and self._link_absent(path)
                and self._directory_identity(self._private_link_directory(LINK_PROBE_ROOT))
                    == self._link_root_identity):
            self.deny("LINK_BOOTSTRAP_DIRECTORY_DENIED")
        self._link_parent = path
        self._link["temporary_directory_attempts"] = 1
        self._link["temporary_directory_removed"] = False

    def track_filelock_link(self, args):
        if not (len(args) == 4 and self._inside_link_helper()
                and self._link["link_attempts"] == 0 and self._link_parent is not None
                and all(fd is None or (type(fd) is int and fd == -1) for fd in args[2:])
                and all(isinstance(value, (str, bytes, os.PathLike)) for value in args[:2])):
            self.deny("FILESYSTEM_LINK_OR_RENAME_DENIED")
        source, destination = (Path(os.fsdecode(value)) for value in args[:2])
        if not (source == self._link_parent / "probe-source"
                and destination == self._link_parent / "probe-link"):
            self.deny("LINK_BOOTSTRAP_ENDPOINT_DENIED")
        root = self._private_link_directory(LINK_PROBE_ROOT)
        parent = self._private_link_directory(self._link_parent)
        if (self._directory_identity(root) != self._link_root_identity
                or self._link_parent.resolve() != self._link_parent):
            self.deny("LINK_BOOTSTRAP_DIRECTORY_UNQUALIFIED")
        try:
            value = source.lstat()
            names = set(os.listdir(self._link_parent))
        except OSError:
            self.deny("LINK_BOOTSTRAP_METADATA_UNQUALIFIED")
        if not (stat.S_ISREG(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and value.st_size == 0 and value.st_nlink == 1 and value.st_uid == LINK_PROBE_UID
                and value.st_dev == parent.st_dev and names == {"probe-source"}
                and self._link_absent(destination)):
            self.deny("LINK_BOOTSTRAP_SOURCE_UNQUALIFIED")
        # Keep os.link itself unchanged: filelock inspects its membership in
        # os.supports_dir_fd during import. The exact verified helper supplies
        # follow_symlinks=False; the audit event binds its dynamic endpoints.
        self._link["link_attempts"] = 1

    def leave_filelock_link_helper(self, frame, result):
        if frame is not self._link_frame or type(result) is not bool:
            self.deny("LINK_BOOTSTRAP_RESULT_INVALID")
        removed = self._link_parent is None or self._link_absent(self._link_parent)
        self._link["temporary_directory_removed"] = removed
        if not (removed and self._directory_identity(self._private_link_directory(LINK_PROBE_ROOT))
                == self._link_root_identity) or (result is True and not (
                    self._link["temporary_directory_attempts"] == 1 and self._link["link_attempts"] == 1)):
            self.deny("LINK_BOOTSTRAP_RESULT_INVALID")
        self._link["capability_result"] = result
        self._link["completed"] = True
        self._link_frame = None

    def enter_ipv6_helper(self, frame):
        if not (self.active and self.stage == "installed_imports" and self._ipv6_window
                and self._ipv6["source_verified"] and self._ipv6["helper_calls"] == 0
                and frame.f_globals.get("__name__") == "urllib3.util.connection"
                and frame.f_code.co_name == "_has_ipv6" and frame.f_code.co_firstlineno == 114
                and frame.f_code.co_filename == str(IPV6_SOURCE_PATH)
                and frame.f_locals.get("host") == "::1"):
            self.deny("IPV6_BOOTSTRAP_CALLER_DENIED")
        self._ipv6["helper_calls"] = 1
        self._ipv6_frame = frame

    def _inside_ipv6_helper(self):
        if not (self.active and self.stage == "installed_imports" and self._ipv6_window
                and self._ipv6_frame is not None):
            return False
        frame = sys._getframe(1)
        for _ in range(16):
            if frame is self._ipv6_frame:
                return True
            if frame is None:
                break
            frame = frame.f_back
        return False

    def _track_ipv6_creation(self, args):
        if not (len(args) == 4 and self._inside_ipv6_helper()
                and args[1] == socket.AF_INET6 and args[2] == socket.SOCK_STREAM and args[3] == 0
                and self._ipv6["socket_creation_attempts"] == 0):
            self.deny("NETWORK_SOCKET_DENIED")
        self._ipv6["socket_creation_attempts"] = 1
        self._ipv6_socket = args[0]
        # Audit occurs before the kernel allocates the descriptor. The final
        # helper observation establishes closed/never-opened, not this event.
        self._ipv6["closed_or_never_opened"] = False

    def bootstrap_bind(self, sock, address, original_bind):
        if not (self._inside_ipv6_helper() and sock is self._ipv6_socket
                and type(address) is tuple and address == ("::1", 0)
                and type(address[0]) is str and type(address[1]) is int
                and self._ipv6["bind_attempts"] == 0):
            self.deny("NETWORK_OPERATION_DENIED")
        self._ipv6["bind_attempts"] = 1
        self._ipv6_bind_active = True
        try:
            # This is the genuine reviewed kernel capability check. A normal
            # kernel failure remains visible to urllib3's own exception logic.
            return original_bind(sock, address)
        finally:
            self._ipv6_bind_active = False

    def bootstrap_close(self, sock, original_close):
        result = original_close(sock)
        if sock is self._ipv6_socket:
            self._ipv6["closed_or_never_opened"] = sock.fileno() == -1
        return result

    def leave_ipv6_helper(self, frame, result):
        if frame is not self._ipv6_frame or type(result) is not bool:
            self.deny("IPV6_BOOTSTRAP_RESULT_INVALID")
        closed = self._ipv6_socket is None or self._ipv6_socket.fileno() == -1
        self._ipv6["closed_or_never_opened"] = closed
        if not closed or (result is True and not (
                self._ipv6["socket_creation_attempts"] == 1 and self._ipv6["bind_attempts"] == 1)):
            self.deny("IPV6_BOOTSTRAP_RESULT_INVALID")
        self._ipv6["capability_result"] = result
        self._ipv6["completed"] = True
        self._ipv6_frame = None

    def close_import_window(self, *, require_complete):
        self._ipv6_window = False
        self._ipv6["window_closed"] = True
        self._ipv6_frame = None
        self._link_window = False
        self._link["window_closed"] = True
        self._link_frame = None
        if self._ipv6_socket is not None and self._ipv6_socket.fileno() != -1:
            # Only this exact owned capability socket can be closed here. A
            # missing upstream close invalidates qualification even if repaired.
            self._original_socket_close(self._ipv6_socket)
            self._ipv6["closed_or_never_opened"] = self._ipv6_socket.fileno() == -1
            self.deny("IPV6_BOOTSTRAP_SOCKET_LEFT_OPEN")
        self._ipv6["closed_or_never_opened"] = True
        self._link["temporary_directory_removed"] = (
            self._link_parent is None or self._link_absent(self._link_parent))
        if not self._link["temporary_directory_removed"]:
            self.deny("LINK_BOOTSTRAP_CLEANUP_UNCONFIRMED")
        if require_complete and not (self._ipv6["helper_calls"] == 1 and self._ipv6["completed"]):
            self.deny("IPV6_BOOTSTRAP_INCOMPLETE")
        if require_complete and not (self._link["helper_calls"] == 1 and self._link["completed"]):
            self.deny("LINK_BOOTSTRAP_INCOMPLETE")

    def _path(self, value, write=False):
        if isinstance(value, int):
            # File descriptors are opened through this same audit layer. The
            # inherited process streams contain no task/private file handles.
            return
        if not isinstance(value, (str, bytes, os.PathLike)):
            self.deny("FILESYSTEM_PATH_UNQUALIFIED")
        if getattr(self._normalizing, "value", False):
            return
        self._normalizing.value = True
        try:
            path = os.path.realpath(os.fsdecode(value))
        finally:
            self._normalizing.value = False
        if write:
            allowed = any(path == p or path.startswith(p + "/") for p in ("/pilot", "/tmp"))
        else:
            allowed = path in self.READ_FILES or any(path == p or path.startswith(p + "/")
                                                     for p in self.READ_PREFIXES)
        if not allowed:
            self.deny("FILESYSTEM_WRITE_DENIED" if write else "FILESYSTEM_READ_DENIED")

    def audit(self, event, args):
        if not self.active:
            return
        if event == "open":
            path, mode, flags = args
            write = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
                isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT |
                                                       os.O_TRUNC | os.O_APPEND)))
            self._path(path, write=write)
        elif event in ("os.listdir", "os.scandir"):
            self._path(args[0] if args and args[0] is not None else os.getcwd())
        elif event in ("os.mkdir", "os.remove", "os.rmdir", "os.chmod", "os.chown",
                       "os.truncate", "os.utime"):
            self._path(args[0], write=True)
        elif event == "os.rename":
            # LocalFileStore uses atomic os.replace. Both endpoints must remain
            # in one owned writable tree; dir-fd relative paths are not accepted.
            if len(args) != 4 or any(fd not in (-1, None) for fd in args[2:]):
                self.deny("FILESYSTEM_RENAME_DIRFD_DENIED")
            self._path(args[0], write=True)
            self._path(args[1], write=True)
            endpoints = [os.path.realpath(os.fsdecode(value)) for value in args[:2]]
            same_root = any(all(path.startswith(root + "/") for path in endpoints)
                            for root in ("/pilot", "/tmp"))
            if not same_root:
                self.deny("FILESYSTEM_RENAME_BOUNDARY_DENIED")
        elif event == "tempfile.mkdtemp" and self._link_frame is not None:
            self.track_link_temporary_directory(args)
        elif event == "os.link":
            self.track_filelock_link(args)
        elif event == "os.symlink":
            self.deny("FILESYSTEM_LINK_OR_RENAME_DENIED")
        elif event == "import" and args and isinstance(args[0], str) and (
                args[0] == "openhands.automation" or args[0].startswith("openhands.automation.")):
            self.deny("AUTOMATION_IMPORT_DENIED")
        elif event == "subprocess.Popen":
            argv = args[1] if len(args) > 1 else None
            base = os.path.basename(os.fsdecode(args[0])) if isinstance(args[0], (str, bytes)) else "other"
            safe_base = base if base in {"git", "python", "python3", "python3.13", "sh", "bash",
                                         "uname", "ldconfig", "node"} else "other"
            classification = "other_process"
            if safe_base == "git" and isinstance(argv, (list, tuple)):
                if list(argv[1:]) in (["version"], ["--version"]):
                    classification = "git_version"
                elif "init" in argv[1:]:
                    classification = "git_init"
            if len(self.process_attempts) < 16:
                self.process_attempts.append({"executable_basename": safe_base, "classification": classification})
            self.deny("SUBPROCESS_DENIED")
        elif event in ("os.system", "os.exec", "os.fork", "os.forkpty", "os.posix_spawn",
                       "pty.spawn"):
            self.deny("PROCESS_CREATION_DENIED")
        elif event == "socket.__new__":
            self._track_ipv6_creation(args)
        elif event == "socket.bind":
            if not (len(args) == 2 and self._inside_ipv6_helper() and self._ipv6_bind_active
                    and args[0] is self._ipv6_socket and type(args[1]) is tuple
                    and args[1] == ("::1", 0)):
                self.deny("NETWORK_OPERATION_DENIED")
        elif event.startswith("socket.") and event not in ("socket.__new__",):
            self.deny("NETWORK_OPERATION_DENIED")

    def profile(self, frame, event, arg):
        if not self.active:
            return
        # Only the one tracked helper needs a return observation. C events and
        # unrelated Python returns cannot invoke a guarded application method.
        if event == "return":
            if frame is self._ipv6_frame:
                self.leave_ipv6_helper(frame, arg)
            elif frame is self._link_frame:
                self.leave_filelock_link_helper(frame, arg)
            return
        if event != "call":
            return
        module = frame.f_globals.get("__name__", "")
        name = frame.f_code.co_name
        if module == "urllib3.util.connection" and name == "_has_ipv6":
            self.enter_ipv6_helper(frame)
            return
        if module == "filelock._strict" and name == "_probe_link_follow_symlinks":
            self.enter_filelock_link_helper(frame)
            return
        if not isinstance(module, str) or not module.startswith("openhands."):
            return
        if module.startswith("openhands.sdk.llm") and name in {
                "completion", "acompletion", "responses", "aresponses", "generate", "agenerate",
                "_transport_call", "_atransport_call"}:
            self.deny("MODEL_CALL_DENIED")
        if module.startswith("openhands.sdk.conversation") and name in {
                "run", "arun", "send_message", "ask_agent", "_ensure_agent_ready"}:
            self.deny("CONVERSATION_EXECUTION_DENIED")
        if module.startswith("openhands.sdk.agent") and name in {"_initialize", "step", "astep"}:
            self.deny("AGENT_EXECUTION_DENIED")
        if (module.startswith("openhands.tools") or module.startswith("openhands.sdk.tool")) and name in {
                "execute", "__call__", "run", "arun"}:
            self.deny("SDK_TOOL_EXECUTION_DENIED")
        if "hook" in module and name.startswith(("run_", "execute")):
            self.deny("HOOK_EXECUTION_DENIED")

    def install(self):
        self.active = True
        sys.addaudithook(self.audit)
        sys.setprofile(self.profile)
        threading.setprofile(self.profile)
        # listen/sendto do not have complete Python audit coverage. These
        # tripwires raise; they never emulate successful network operations.
        def network_denied(*args, **kwargs):
            self.deny("NETWORK_OPERATION_DENIED")
        original_bind, original_close = socket.socket.bind, socket.socket.close
        def bounded_bind(sock, address):
            return self.bootstrap_bind(sock, address, original_bind)
        def observed_close(sock):
            return self.bootstrap_close(sock, original_close)
        socket.socket.bind = bounded_bind
        socket.socket.close = observed_close
        for name in ("connect", "connect_ex", "listen", "send", "sendall", "sendto", "sendmsg"):
            if hasattr(socket.socket, name):
                setattr(socket.socket, name, network_denied)
        for name in ("getaddrinfo", "gethostbyname", "gethostbyname_ex", "gethostbyaddr"):
            setattr(socket, name, network_denied)

    def result(self):
        return {"unexpected_denials": sum(self.counts.values()), "counts": dict(sorted(self.counts.items())),
                "process_attempts": list(self.process_attempts), "application_methods_stubbed_to_success": False,
                "sdk_effectful_call_tripwires": self.active, "python_interception_is_os_sandbox": False,
                "all_filesystem_metadata_calls_intercepted": False,
                "bootstrap_ipv6": dict(self._ipv6), "bootstrap_filelock_link": dict(self._link)}

    def additional_module_origins(self):
        """No extension entry point is admitted by the original probe."""
        return {}

    def before_application_imports(self):
        """Trusted extensions may prepare fixed owned inputs; default is inert."""
        return None


def _safe_failure(exc):
    name = type(exc).__name__
    if not SAFE_IDENTIFIER.fullmatch(name):
        name = "OtherError"
    frames = []
    tb = exc.__traceback__
    while tb is not None:
        frame = tb.tb_frame
        module = frame.f_globals.get("__name__", "")
        function = frame.f_code.co_name
        basename = os.path.basename(frame.f_code.co_filename)
        if not isinstance(module, str) or not SAFE_IDENTIFIER.fullmatch(module):
            module = "unknown"
        if not re.fullmatch(r"[A-Za-z_<>][A-Za-z0-9_<>.]{0,99}", function):
            function = "unknown"
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", basename):
            basename = "unknown"
        frames.append({"module": module, "file": basename, "function": function, "line": tb.tb_lineno})
        tb = tb.tb_next
    result = {"error_type": name, "frames": frames[-12:]}
    observation = getattr(exc, "pin_observation", None) if isinstance(exc, ProbeError) else None
    if (exc.code == "FILE_BOUNDARY_INVALID" if isinstance(exc, ProbeError) else False) and (
            type(observation) is dict and set(observation) == {
                "contract_index", "st_mode", "st_nlink", "st_size", "is_symlink"}
            and type(observation["contract_index"]) is int and 0 <= observation["contract_index"] < SOURCE_PIN_COUNT
            and type(observation["st_mode"]) is int and 0 <= observation["st_mode"] <= 0xFFFFFFFF
            and type(observation["st_nlink"]) is int and 0 <= observation["st_nlink"] <= 0xFFFFFFFF
            and type(observation["st_size"]) is int and 0 <= observation["st_size"] <= 0x7FFFFFFFFFFFFFFF
            and type(observation["is_symlink"]) is bool):
        result["pin_observation"] = dict(observation)
    return result


def _imports(guard):
    # Actual installed modules, no application __init__/entrypoint substitution.
    guard.open_import_window()
    try:
        request = importlib.import_module("openhands.sdk.conversation.request")
        launch = importlib.import_module("openhands.agent_server.launch")
        finalize = importlib.import_module("openhands.sdk.launch.finalize")
        local = importlib.import_module("openhands.sdk.conversation.impl.local_conversation")
    except BaseException:
        guard.close_import_window(require_complete=False)
        raise
    guard.close_import_window(require_complete=True)
    return request, launch, finalize, local


def _validate_request(candidate, modules):
    request = modules[0].StartConversationRequest.model_validate(candidate["request"])
    _require(request.initial_message is None and request.agent is None and request.agent_profile_id is None
             and request.autotitle is False and request.worktree is False
             and request.max_iterations == 8 and request.security_analyzer is None
             and request.plugins == [] and request.hook_config is None and request.client_tools == []
             and request.agent_launch_additions is None and request.tool_module_qualnames == {}
             and request.workspace.working_dir == str(CORPUS)
             and type(request.confirmation_policy).__name__ == "AlwaysConfirm", "REQUEST_READBACK_MISMATCH")
    # The actual request before-validator intentionally removes these explicit
    # null source alternatives before Pydantic records model_fields_set.
    normalized_keys = set(candidate["request"])
    for key in ("agent", "agent_settings"):
        if candidate["request"].get(key) is None:
            normalized_keys.discard(key)
    _require(set(request.model_fields_set) == normalized_keys, "REQUEST_FIELDS_DROPPED")
    return request


def _launch_source(request, modules, guard):
    def denied_stores():
        guard.deny("SAVED_LAUNCH_STORE_DENIED")
    source = modules[1].launch_source(request, denied_stores, None)
    _require(type(source.settings).__name__ == "OpenHandsAgentSettings"
             and source.profile is None, "INLINE_LAUNCH_SOURCE_MISMATCH")
    return source


def _construct_agent(source, modules):
    runtime = modules[2].LaunchRuntime(browser_available=False, acp_skill_sourcing="native")
    launched = modules[2].finalize(source, runtime, load_memory=False)
    agent = launched.agent
    context = agent.agent_context
    names = [tool.name for tool in agent.tools]
    controls = {
        "real_agent_class": type(agent).__name__ == "Agent",
        "single_terminal_spec": len(names) == 1 and names[0] in ("terminal", "TerminalTool"),
        "finish_only_default_control": agent.include_default_tools == ["FinishTool"],
        "condenser_disabled": agent.condenser is None, "critic_disabled": agent.critic is None,
        "tool_concurrency_one": agent.tool_concurrency_limit == 1,
        "mcp_empty": agent.mcp_config == {},
        "all_skill_sources_and_memory_disabled": all(getattr(context, key) is False for key in
            ("load_user_skills", "load_public_skills", "load_project_skills", "load_memory")),
        "explicit_skills_empty": context.skills == [], "context_secrets_empty": context.secrets == {},
        "local_model_route_matches": agent.llm.model == "openai/mtech-local"
            and str(agent.llm.base_url) == "http://host.docker.internal:1234/v1",
        "no_model_retries": agent.llm.num_retries == 0,
        "nonstreaming": agent.llm.stream is False,
        "token_limits_match": agent.llm.max_input_tokens == 24576 and agent.llm.max_output_tokens == 4096,
        "not_subscription": agent.llm.is_subscription is False,
        "agent_not_initialized": agent._initialized is False,
    }
    _require(all(controls.values()), "AGENT_READBACK_MISMATCH")
    controls["prompt_security_guidance_present"] = agent.system_prompt_kwargs.get("llm_security_analyzer") is True
    controls["prompt_guidance_is_request_analyzer"] = False
    controls["final_materialized_tool_map_qualified"] = False
    return launched, controls


def _local_conversation(request, launched, modules):
    conversation = None
    try:
        conversation = modules[3].LocalConversation(
            agent=launched.agent, workspace=request.workspace, plugins=[],
            persistence_dir="/pilot/state/direct-conversations", conversation_id=request.conversation_id,
            callbacks=[], token_callbacks=[], stream_callbacks=[], hook_config=None,
            max_iteration_per_run=8, stuck_detection=True, visualizer=None, secrets={},
            delete_on_close=False, cipher=None, tags={}, user_id=None, client_tools=[],
            observability_metadata={}, observability_tags=[], max_budget_per_run=None,
            observability_span_name="conversation", observability_parent_span_context=None,
            profile_store_dir="/pilot/state/profiles",
        )
        conversation.set_confirmation_policy(request.confirmation_policy)
        conversation.set_security_analyzer(None)
        state = conversation._state
        controls = {
            "real_local_conversation": type(conversation).__name__ == "LocalConversation",
            "always_confirm": type(state.confirmation_policy).__name__ == "AlwaysConfirm",
            "security_analyzer_none": state.security_analyzer is None,
            "events_empty": len(state.events) == 0,
            "agent_not_ready": conversation._agent_ready is False,
            "plugins_not_loaded": conversation._plugins_loaded is False,
            "hook_processor_not_created": conversation._hook_processor is None,
            "tools_not_initialized": conversation.agent._initialized is False,
        }
        _require(all(controls.values()), "CONVERSATION_READBACK_MISMATCH")
        conversation.close()
        _require(conversation._cleanup_complete is True, "CONVERSATION_CLOSE_UNCONFIRMED")
        controls["closed_without_message_or_run"] = True
        controls["fresh_owned_persistence_created"] = Path("/pilot/state/direct-conversations").is_dir()
        return controls
    finally:
        if conversation is not None and not getattr(conversation, "_cleanup_complete", False):
            conversation.close()


def _module_inventory(additional_origins=None):
    additional_origins = {} if additional_origins is None else additional_origins
    _require(type(additional_origins) is dict and len(additional_origins) <= 2
             and all(path in {"/opt/pilot/server_workspace_probe.py", "/opt/pilot/application_session_probe.py"}
                     and type(digest) is str and HEX64.fullmatch(digest)
                     for path, digest in additional_origins.items()),
             "ADDITIONAL_MODULE_ORIGIN_INVALID")
    records, exposed, cache, total = [], [], {}, 0
    separator = os.sep
    site_root = str(SITE_PACKAGES).rstrip(separator)
    stdlib_root = os.path.normpath("/usr/local/lib/python3.13").rstrip(separator)
    # Keep genuine filesystem resolution and every per-module record. Public
    # origin labels need only component-aware slicing of that canonical path;
    # repeated pathlib constructors were the observed native deadline frame.
    for name, module in sorted(list(sys.modules.items())):
        origin = getattr(module, "__file__", None)
        if not isinstance(origin, str) or origin.startswith("<"):
            continue
        if not os.path.isabs(origin):
            continue
        _require(MODULE_NAME.fullmatch(name), "MODULE_IDENTIFIER_INVALID")
        path = os.path.realpath(origin)
        if path not in cache:
            data = _hash_regular(path)
            total += data["bytes"]
            _require(total <= 536870912 and len(cache) < 8000, "MODULE_INVENTORY_LIMIT")
            cache[path] = data
        value = cache[path]
        if path == site_root or path.startswith(site_root + separator):
            public_origin = "site-packages/" + (path[len(site_root) + 1:].replace(separator, "/") or ".")
        elif path == stdlib_root or path.startswith(stdlib_root + separator):
            public_origin = "stdlib/" + (path[len(stdlib_root) + 1:].replace(separator, "/") or ".")
        elif path == os.path.normpath("/opt/pilot/installed_runtime_probe.py"):
            public_origin = "probe/installed_runtime_probe.py"
        elif path in additional_origins:
            _require(value["sha256"] == additional_origins[path],
                     "ADDITIONAL_MODULE_ORIGIN_CHANGED")
            public_origin = "probe/" + os.path.basename(path)
        else:
            raise ProbeError("IMPORTED_MODULE_ORIGIN_UNQUALIFIED")
        record = {"module": name, "origin": public_origin, **value}
        records.append(record)
        if name.startswith(("openhands.sdk", "openhands.agent_server", "openhands.tools")):
            exposed.append(record)
    _require(len(exposed) <= 700, "MODULE_MANIFEST_LIMIT")
    return {"file_backed_module_count": len(records), "unique_hashed_files": len(cache),
            "hashed_bytes": total, "manifest_sha256": hashlib.sha256(_canonical(records)).hexdigest(),
            "sdk_server_tools_modules": exposed, "other_module_records_emitted": False,
            "native_library_and_frozen_module_closure_qualified": False,
            "normal_site_and_pth_startup_executed": False}


def run_probe(*, guard=None):
    """Run only the fixed in-container route; partial staged evidence is valid."""
    global _IMAGE_MOUNTS
    _IMAGE_MOUNTS = None
    started = time.monotonic()
    report = {
        "schema_version": 1, "scope": "real_installed_python_packages_fixed_public_fixture",
        "admission": "BLOCKED", "activation_released": False, "completed": False,
        "candidate_sha256": CANDIDATE_SHA256, "contract_sha256": CONTRACT_SHA256,
        "image_id_expected": IMAGE_ID, "image_identity_verified_by_host_not_process": True,
        "interpreter": {"implementation": sys.implementation.name,
                        "version": ".".join(map(str, sys.version_info[:3]))},
        "stages": [{"name": name, "status": "NOT_RUN", "code": "PREVIOUS_STAGE_REQUIRED"}
                   for name in STAGE_NAMES],
        "qualifications": {name: False for name in QUALIFICATION_NAMES},
        "provenance": {}, "controls": {}, "os_boundary": None,
        "limits": {"cooperative_seconds": TIMEOUT_SECONDS, "report_bytes": REPORT_LIMIT,
                   "python_log_bytes": LOG_LIMIT, "host_deadline_and_container_cleanup_required": True},
        "effects": {"model_request_submitted": False, "sdk_tool_execution_requested": False,
                    "server_listener_requested": False, "saved_application_state_requested": False,
                    "fresh_owned_local_persistence_requested": False},
        "shutdown": {"explicit_local_close_required_if_constructed": True,
                     "interpreter_atexit_callbacks_executed": False,
                     "normal_interpreter_and_sdk_shutdown_qualified": False,
                     "host_exact_container_cleanup_required": True},
        "error_code": None,
    }
    stages = {stage["name"]: stage for stage in report["stages"]}
    guard = EffectGuard() if guard is None else guard
    _require(isinstance(guard, EffectGuard), "PROBE_GUARD_INVALID")
    capture = BoundedCapture()

    def stage(name, function):
        item = stages[name]
        guard.stage = name
        before = sum(guard.counts.values())
        try:
            _require(time.monotonic() - started < TIMEOUT_SECONDS, "PROBE_DEADLINE")
            value = function()
            _require(sum(guard.counts.values()) == before and not capture.overflow, "LATCHED_EFFECT_REFUSAL")
            item.update(status="PASS", code="COMPLETED")
            return True, value
        except BaseException as exc:
            code = exc.code if isinstance(exc, (ProbeError, GuardDenied)) else "STAGE_FAILED"
            item.update(status="REFUSED" if isinstance(exc, GuardDenied) else "FAILED", code=code,
                        **_safe_failure(exc))
            if report["error_code"] is None:
                report["error_code"] = code
            return False, None
        finally:
            guard.stage = None

    def alarm(signum, frame):
        raise ProbeError("PROBE_DEADLINE")

    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, TIMEOUT_SECONDS)
    try:
        with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
            ok, inputs = stage("input_and_environment", _prepare_inputs)
            candidate, contract = inputs if ok else (None, None)
            if ok:
                ok, report["os_boundary"] = stage("kernel_boundary", _kernel_boundary)
            if ok:
                ok, pins = stage("source_pins", lambda: _source_pins(contract))
                if ok:
                    report["provenance"]["source_pins"] = pins
                    report["qualifications"]["reviewed_source_pins_matched"] = True
            if ok:
                ok, distributions = stage("distribution_inventory", lambda: _distribution_inventory(contract))
                if ok:
                    report["provenance"]["distributions"] = distributions
            if ok:
                sys.path.append(str(SITE_PACKAGES))
                guard.install()
                def configured_imports():
                    guard.before_application_imports()
                    return _imports(guard)
                ok, modules = stage("installed_imports", configured_imports)
                report["qualifications"]["installed_imports_qualified"] = ok
                if ok:
                    ok, request = stage("request_validation", lambda: _validate_request(candidate, modules))
                    report["qualifications"]["request_model_validation_qualified"] = ok
                if ok:
                    ok, source = stage("launch_source", lambda: _launch_source(request, modules, guard))
                if ok:
                    ok, agent_result = stage("agent_construction", lambda: _construct_agent(source, modules))
                    report["qualifications"]["installed_agent_construction_qualified"] = ok
                    if ok:
                        launched, report["controls"]["agent"] = agent_result
                if ok:
                    report["effects"]["fresh_owned_local_persistence_requested"] = True
                    ok, controls = stage("direct_local_conversation",
                                         lambda: _local_conversation(request, launched, modules))
                    report["qualifications"]["direct_local_conversation_qualified"] = ok
                    if ok:
                        report["controls"]["local_conversation"] = controls
                stages["server_no_message_creation"].update(
                    status="NOT_RUN", code="PINNED_SERVER_START_REQUIRES_FORBIDDEN_GIT")
                # No fresh imports are introduced merely to gather this inventory.
                inventory_ok, inventory = stage("imported_module_inventory",
                                                lambda: _module_inventory(guard.additional_module_origins()))
                if inventory_ok:
                    report["provenance"]["imported_modules"] = inventory
                else:
                    for key in ("installed_imports_qualified", "request_model_validation_qualified",
                                "installed_agent_construction_qualified", "direct_local_conversation_qualified"):
                        report["qualifications"][key] = False
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        # Keep the guard active until the CLI emits its safe report. The CLI
        # then deliberately bypasses SDK/global atexit callbacks; normal process
        # shutdown is not qualified by this single-use construction probe.
        report["guard"] = guard.result()
        report["captured_output"] = capture.result()
        report["elapsed_ms"] = round((time.monotonic() - started) * 1000, 3)
        report["completed"] = True
    _require(len(_canonical(report)) <= REPORT_LIMIT, "REPORT_TOO_LARGE")
    return report


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "installed_runtime_probe: invalid options\n")


def main(argv=None):
    parser = SafeArgumentParser(prog="installed_runtime_probe", allow_abbrev=False)
    parser.add_argument("--json", action="store_true")
    parser.parse_args(argv)
    try:
        report = run_probe()
        output = _canonical(report)
        _require(len(output) <= REPORT_LIMIT, "REPORT_TOO_LARGE")
        sys.stdout.write(output.decode("ascii") + "\n")
        return 0
    except BaseException as exc:
        code = exc.code if isinstance(exc, (ProbeError, GuardDenied)) else "PROBE_FATAL"
        report = {"schema_version": 1, "admission": "BLOCKED", "activation_released": False,
                  "completed": False, "error_code": code, **_safe_failure(exc)}
        sys.stdout.write(_canonical(report).decode("ascii") + "\n")
        return 3


if __name__ == "__main__":
    code = main()
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except BaseException:
        os._exit(3)
    # Explicit LocalConversation.close was observed in the captured stage. Do
    # not permit unobserved SDK callbacks to run after the final safe report.
    os._exit(code)
