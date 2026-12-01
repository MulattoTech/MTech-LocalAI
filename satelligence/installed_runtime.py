"""Qualify the fixed installed Python route in one owned, networkless container.

This is an explicit CPU-only test launcher, not the Canvas or model launcher.
It uses no existing volume and cleans up only its captured, labelled container.
All application admission flags remain blocked. Never infer model readiness from
successful construction or kernel-boundary observations.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import uuid

from offline_pilot_builder import materialize_corpus, validate_candidate, validate_corpus

HERE = Path(__file__).resolve().parent
IMAGE_ID = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
ENDPOINT = "npipe:////./pipe/dockerDesktopLinuxEngine"
CONTEXT = "desktop-linux"
LABEL = "com.mtech.satelligence.qualifier"
RUN_LABEL = "com.mtech.satelligence.run"
CANDIDATE_SHA256 = "0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26"
CONTRACT_SHA256 = "8b93570bc72936d3a7f7373857a5a8aa102075be507c80d934b5191747ebd688"
SOURCE_MANIFEST_SHA256 = "214b6e5fb66c82fa8783699c552b31297d15fc5848d9aa83bff1613d9d1d8459"
IMAGE_ENV_NAMES = frozenset((
    "ACP_NODE_DIR", "AGENT_CANVAS_BASE_PATH", "AGENT_CANVAS_BUILD_GIT_REF",
    "AGENT_CANVAS_BUILD_GIT_SHA", "CHROME_BIN", "CHROMIUM_FLAGS", "CODE_SERVER_ROOT",
    "EDITOR", "GIT_EDITOR", "LANG", "LC_ALL", "LD_LIBRARY_PATH", "LOG_JSON",
    "OH_ACP_SKILL_SOURCING", "OH_ENABLE_VSCODE", "OPENHANDS_BUILD_GIT_REF",
    "OPENHANDS_BUILD_GIT_SHA", "PATH", "PUPPETEER_EXECUTABLE_PATH", "VISUAL",
    "VITE_POSTHOG_API_KEY",
))
PROCESS_ENV = {
    "PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/pilot/home",
    "OH_PERSISTENCE_DIR": "/pilot/state", "XDG_CACHE_HOME": "/pilot/cache",
    "OH_SETTINGS_PATH": "/pilot/state/settings.json", "LOG_LEVEL": "CRITICAL",
    "XDG_CONFIG_HOME": "/pilot/home/.config", "XDG_DATA_HOME": "/pilot/home/.local/share",
    "TMPDIR": "/pilot/tmp", "TMP": "/pilot/tmp", "TEMP": "/pilot/tmp",
    "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "OPENHANDS_SUPPRESS_BANNER": "1",
    "LOG_AUTO_CONFIG": "false", "LOG_TO_FILE": "false", "DEBUG_LLM": "false",
    "LITELLM_LOCAL_MODEL_COST_MAP": "true", "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1", "DO_NOT_TRACK": "1", "OTEL_SDK_DISABLED": "true",
    "TIKTOKEN_CACHE_DIR": "/pilot/cache/tiktoken", "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_PYTHON_REFRESH": "quiet",
    "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
}
TMPFS = {
    # Docker's long tmpfs mount form supplies size/mode, not UID ownership.
    # The sole unprivileged probe creates its private 0700 children here.
    "/pilot": (134217728, 0o1777), "/tmp": (16777216, 0o1777),
    "/projects": (1048576, 0o1777),
    "/home/openhands/.openhands": (1048576, 0o700),
}
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


class QualificationError(RuntimeError):
    """Errors carry only fixed public codes; never rejected data or CLI output."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class QualificationRecipe:
    """Internal fixed-fixture extension of the same owned-container lifecycle.

    Recipes are constructed by repository launchers, never by CLI input. The
    default launcher continues to use its original input and report contract.
    A recipe validates all of its own report/input bindings before its predicate
    may promote that specific qualification result.
    """
    scope: str
    stage_inputs: object
    build_plan: object
    validate_probe_report: object
    probe_succeeded: object
    qualified_result: str


def _require(ok, code):
    if not ok:
        raise QualificationError(code)


def _json(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            _require(key not in out, "DUPLICATE_JSON_KEY")
            out[key] = value
        return out
    try:
        return json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise QualificationError("INVALID_JSON") from None


def bounded_command(argv, *, timeout_seconds, max_stdout_bytes, max_stderr_bytes=8192):
    """Bound the CLI process; daemon container cleanup is separately mandatory."""
    _require(type(timeout_seconds) in (int, float) and math.isfinite(timeout_seconds)
             and 0 < timeout_seconds <= 180, "INVALID_TIMEOUT")
    _require(type(max_stdout_bytes) is int and 0 < max_stdout_bytes <= 4 * 1024 * 1024
             and type(max_stderr_bytes) is int and 0 < max_stderr_bytes <= 65536,
             "INVALID_OUTPUT_LIMIT")
    _require(isinstance(argv, (list, tuple)) and 0 < len(argv) <= 256 and
             all(type(a) is str and a and "\0" not in a and len(a) < 32768 for a in argv),
             "INVALID_COMMAND")
    allowed = {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC",
               "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "HOME"}
    env = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    deadline = time.monotonic() + timeout_seconds
    try:
        process = subprocess.Popen(list(argv), stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   shell=False, bufsize=0, env=env,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, ValueError):
        raise QualificationError("COMMAND_START_FAILED") from None
    buffers = [bytearray(), bytearray()]
    overflow = threading.Event()
    failed = threading.Event()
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
            failed.set()
    threads = [threading.Thread(target=collect, args=(stream, buffers[i], cap), daemon=True)
               for i, (stream, cap) in enumerate(((process.stdout, max_stdout_bytes),
                                                 (process.stderr, max_stderr_bytes)))]
    for thread in threads:
        thread.start()
    error = None
    try:
        while True:
            if overflow.is_set():
                error = "COMMAND_OUTPUT_LIMIT"
                break
            if failed.is_set():
                error = "COMMAND_READ_FAILED"
                break
            if process.poll() is not None and all(not t.is_alive() for t in threads):
                break
            if time.monotonic() >= deadline:
                error = "COMMAND_TIMEOUT"
                break
            time.sleep(0.01)
    finally:
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            error = "COMMAND_TERMINATION_UNCONFIRMED"
        for stream in (process.stdout, process.stderr):
            stream.close()
        for thread in threads:
            thread.join(timeout=0.1)
    _require(error is None, error or "COMMAND_FAILED")
    _require(not overflow.is_set() and not failed.is_set(), "COMMAND_READ_FAILED")
    _require(process.returncode == 0, "COMMAND_EXIT_FAILED")
    _require(not buffers[1], "COMMAND_STDERR")
    return bytes(buffers[0])


def _regular(path, limit):
    st = path.lstat()
    _require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and st.st_size <= limit
             and not (getattr(st, "st_file_attributes", 0) & 0x400), "INPUT_NOT_REGULAR")
    identity = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        _require(stat.S_ISREG(opened.st_mode) and opened.st_nlink == 1
                 and identity(opened) == identity(st), "INPUT_CHANGED")
        raw = stream.read(limit + 1)
        after_handle = os.fstat(stream.fileno())
    after = path.lstat()
    _require(identity(st) == identity(after_handle) == identity(after)
             and len(raw) == st.st_size and len(raw) <= limit, "INPUT_CHANGED")
    return raw


def build_plan(input_dir, run_id, image_environment):
    """Build fixed create arguments. Caller supplies only owned input and UUID."""
    path = str(Path(input_dir).resolve())
    _require(not any(c in path for c in (",", "\0", "\n", "\r")), "INPUT_PATH_INVALID")
    _require(type(run_id) is str and re.fullmatch(r"[0-9a-f]{32}", run_id), "RUN_ID_INVALID")
    _require(type(image_environment) is list and all(type(x) is str and "=" in x for x in image_environment),
             "IMAGE_ENV_INVALID")
    names = [x.split("=", 1)[0] for x in image_environment]
    _require(len(names) == len(set(names)) and set(names) == IMAGE_ENV_NAMES, "IMAGE_ENV_DRIFT")
    environment = {key: "" for key in names}
    environment.update(PROCESS_ENV)
    name = "satelligence-b01j-" + run_id
    command = ["-i", *[k + "=" + v for k, v in sorted(PROCESS_ENV.items())],
               "/usr/local/bin/python3.13", "-I", "-S", "-B",
               "/opt/pilot/installed_runtime_probe.py", "--json"]
    args = ["container", "create", "--pull=never", "--name", name,
            "--label", LABEL + "=b01j", "--label", RUN_LABEL + "=" + run_id,
            "--cidfile", str(Path(path).parent / "container.cid"),
            "--entrypoint", "/usr/bin/env", "--user", "10001:10001",
            "--hostname", "satelligence-qualification", "--network", "none",
            "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
            "--cpus", "2", "--memory", "4g", "--memory-swap", "4g", "--pids-limit", "256",
            "--shm-size", "8m", "--restart", "no", "--no-healthcheck",
            "--workdir", "/pilot", "--log-driver", "json-file",
            "--log-opt", "max-size=1m", "--log-opt", "max-file=1"]
    binds = {"/opt/pilot": path, "/projects/MTerm-CLI": str(Path(path) / "corpus")}
    for destination, source in binds.items():
        args.extend(["--mount", f"type=bind,source={source},target={destination},readonly,bind-propagation=rprivate"])
    for destination, (size, mode) in TMPFS.items():
        args.extend(["--mount", f"type=tmpfs,target={destination},tmpfs-size={size},tmpfs-mode={mode:o}"])
    for key, value in sorted(environment.items()):
        args.extend(["--env", key + "=" + value])
    args.extend([IMAGE_ID, *command])
    return {"name": name, "run_id": run_id, "input_dir": path, "environment": environment,
            "entrypoint": ["/usr/bin/env"], "command": command, "create_args": args,
            "binds": binds, "cidfile": str(Path(path).parent / "container.cid")}


def _path_equal(a, b):
    def canonical(value):
        if type(value) is not str:
            return None
        value = value.replace("\\", "/").rstrip("/")
        if ".." in value.split("/") or "." in value.split("/"):
            return None
        for prefix in ("/run/desktop/mnt/host/", "/host_mnt/"):
            if value.startswith(prefix):
                suffix = value[len(prefix):]
                if re.match(r"^[a-zA-Z]/", suffix):
                    value = suffix[0] + ":/" + suffix[2:]
        if re.match(r"^[a-zA-Z]:/", value):
            return ("windows", value.casefold())
        return ("posix", value)
    left, right = canonical(a), canonical(b)
    return left is not None and left == right


def _owned(metadata, plan, container_id=None):
    _require(type(metadata) is dict and HEX64.fullmatch(metadata.get("Id", "") or ""), "CONTAINER_ID_INVALID")
    _require(container_id is None or metadata["Id"] == container_id, "CONTAINER_ID_CHANGED")
    labels = metadata.get("Config", {}).get("Labels") or {}
    qualifier = plan.get("qualifier", "b01j")
    _require(qualifier in ("b01j", "b01k", "b01l"), "CONTAINER_QUALIFIER_INVALID")
    _require(metadata.get("Name") == "/" + plan["name"] and labels.get(LABEL) == qualifier
             and labels.get(RUN_LABEL) == plan["run_id"], "CONTAINER_OWNERSHIP_UNPROVEN")


def validate_created(metadata, plan):
    _owned(metadata, plan)
    c, h, s = metadata.get("Config", {}), metadata.get("HostConfig", {}), metadata.get("State", {})
    _require(metadata.get("Image") == IMAGE_ID and c.get("Image") == IMAGE_ID, "IMAGE_MISMATCH")
    _require(s.get("Status") == "created" and not s.get("Running") and not s.get("Pid"), "PRESTART_STATE_INVALID")
    _require(c.get("User") == "10001:10001" and c.get("Entrypoint") == plan["entrypoint"]
             and c.get("Cmd") == plan["command"] and c.get("WorkingDir") == "/pilot", "EXECUTION_ROUTE_MISMATCH")
    _require(c.get("Healthcheck", {}).get("Test") == ["NONE"], "HEALTHCHECK_ENABLED")
    env = c.get("Env")
    _require(type(env) is list and all(type(x) is str and "=" in x for x in env), "CONTAINER_ENV_INVALID")
    keys = [x.split("=", 1)[0] for x in env]
    _require(len(keys) == len(set(keys)) and dict(x.split("=", 1) for x in env) == plan["environment"], "CONTAINER_ENV_DRIFT")
    _require(h.get("NetworkMode") == "none" and not h.get("PortBindings") and h.get("PublishAllPorts") is False
             and not h.get("Links") and not h.get("ExtraHosts")
             and set((metadata.get("NetworkSettings", {}).get("Networks") or {})) <= {"none"}, "NETWORK_BOUNDARY_INVALID")
    _require(h.get("ReadonlyRootfs") is True and h.get("Privileged") is False and not h.get("CapAdd")
             and set(h.get("CapDrop") or []) == {"ALL"} and not h.get("Devices")
             and not h.get("DeviceRequests") and not h.get("DeviceCgroupRules")
             and h.get("SecurityOpt") == ["no-new-privileges:true"], "PRIVILEGE_BOUNDARY_INVALID")
    _require(h.get("PidMode", "") == "" and h.get("IpcMode") in ("private", "")
             and h.get("UTSMode", "") == "" and h.get("UsernsMode", "") == ""
             and h.get("CgroupnsMode") == "private" and not h.get("VolumesFrom"), "NAMESPACE_BOUNDARY_INVALID")
    _require(h.get("Memory") == 4294967296 and h.get("MemorySwap") == 4294967296
             and h.get("NanoCpus") == 2000000000 and h.get("PidsLimit") == 256
             and h.get("ShmSize") == 8388608 and h.get("RestartPolicy", {}).get("Name") == "no",
             "RESOURCE_BOUNDARY_INVALID")
    _require(h.get("LogConfig") == {"Type": "json-file", "Config": {"max-size": "1m", "max-file": "1"}}, "LOG_BOUNDARY_INVALID")
    _require(not h.get("Binds") and not h.get("Tmpfs"), "UNEXPECTED_MOUNT_FORM")
    mounts = metadata.get("Mounts")
    _require(type(mounts) is list and len(mounts) == len(plan["binds"]) + len(TMPFS), "MOUNT_SET_INVALID")
    observed = {m.get("Destination"): m for m in mounts}
    _require(len(observed) == len(mounts) and set(observed) == set(plan["binds"]) | set(TMPFS), "MOUNT_SET_INVALID")
    declared = h.get("Mounts")
    _require(type(declared) is list and len(declared) == len(mounts), "MOUNT_DECLARATION_INVALID")
    declarations = {m.get("Target"): m for m in declared}
    _require(set(declarations) == set(observed), "MOUNT_DECLARATION_INVALID")
    for destination, source in plan["binds"].items():
        m, d = observed[destination], declarations[destination]
        _require(m.get("Type") == "bind" and m.get("RW") is False and m.get("Propagation") == "rprivate"
                 and d.get("Type") == "bind" and d.get("ReadOnly") is True
                 and _path_equal(d.get("Source"), source)
                 and _path_equal(m.get("Source"), source), "BIND_BOUNDARY_INVALID")
    for destination, (size, mode) in TMPFS.items():
        m, d = observed[destination], declarations[destination]
        _require(m.get("Type") == "tmpfs" and d.get("Type") == "tmpfs"
                 and d.get("TmpfsOptions", {}).get("SizeBytes") == size
                 and d.get("TmpfsOptions", {}).get("Mode") == mode, "TMPFS_BOUNDARY_INVALID")
    return {"image_id": IMAGE_ID, "user": c["User"], "network": "none", "read_only_root": True,
            "capabilities_dropped": "ALL", "no_new_privileges": True, "memory_bytes": h["Memory"],
            "memory_plus_swap_bytes": h["MemorySwap"], "nano_cpus": h["NanoCpus"], "pids_limit": h["PidsLimit"],
            "binds": [{"destination": p, "read_only": True, "owned_public_input": True} for p in sorted(plan["binds"])],
            "tmpfs": [{"destination": p, "bytes": v[0], "mode": v[1]} for p, v in sorted(TMPFS.items())],
            "process_environment": PROCESS_ENV, "image_environment_values_cleared": sorted(IMAGE_ENV_NAMES),
            "entrypoint": plan["entrypoint"], "command": plan["command"], "healthcheck_disabled": True,
            "ports_published": False, "existing_volumes_used": False}


def validate_probe_report(report):
    _require(type(report) is dict and type(report.get("schema_version")) is int
             and report["schema_version"] == 1 and report.get("admission") == "BLOCKED"
             and type(report.get("completed")) is bool, "PROBE_REPORT_INVALID")
    _require(report.get("activation_released") is False, "PROBE_RELEASE_INVALID")
    def code(value):
        return type(value) is str and re.fullmatch(r"[A-Z][A-Z0-9_]{0,99}", value)
    def failure(value):
        if "error_type" in value:
            _require(type(value["error_type"]) is str
                     and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,99}", value["error_type"]), "PROBE_ERROR_INVALID")
        frames = value.get("frames", [])
        _require(type(frames) is list and len(frames) <= 12, "PROBE_ERROR_INVALID")
        for frame in frames:
            _require(type(frame) is dict and set(frame) == {"module", "file", "function", "line"}
                     and type(frame["line"]) is int and 0 <= frame["line"] < 10000000,
                     "PROBE_ERROR_INVALID")
            for key in ("module", "file", "function"):
                _require(type(frame[key]) is str and re.fullmatch(r"[A-Za-z0-9_.<>-]{1,160}", frame[key]),
                         "PROBE_ERROR_INVALID")
    if not report["completed"]:
        _require(set(report) <= {"schema_version", "admission", "activation_released", "completed",
                                "error_code", "error_type", "frames"} and code(report.get("error_code")),
                 "PROBE_FATAL_INVALID")
        failure(report)
        return report
    required = {"schema_version", "scope", "admission", "activation_released", "completed",
                "candidate_sha256", "contract_sha256", "image_id_expected", "image_identity_verified_by_host_not_process",
                "interpreter", "stages", "qualifications", "provenance", "controls", "os_boundary",
                "limits", "effects", "error_code", "guard", "captured_output", "elapsed_ms"}
    required.add("shutdown")
    _require(set(report) == required, "PROBE_FIELDS_INVALID")
    _require(report["shutdown"] == {"explicit_local_close_required_if_constructed": True,
             "interpreter_atexit_callbacks_executed": False,
             "normal_interpreter_and_sdk_shutdown_qualified": False,
             "host_exact_container_cleanup_required": True}, "PROBE_SHUTDOWN_INVALID")
    _require(report["scope"] == "real_installed_python_packages_fixed_public_fixture"
             and report["candidate_sha256"] == CANDIDATE_SHA256
             and report["contract_sha256"] == CONTRACT_SHA256
             and report["image_id_expected"] == IMAGE_ID
             and report["image_identity_verified_by_host_not_process"] is True, "PROBE_BINDING_INVALID")
    _require(report["error_code"] is None or code(report["error_code"]), "PROBE_ERROR_INVALID")
    names = ("input_and_environment", "kernel_boundary", "source_pins", "distribution_inventory",
             "installed_imports", "request_validation", "launch_source", "agent_construction",
             "direct_local_conversation", "server_no_message_creation", "imported_module_inventory")
    stages = report["stages"]
    _require(type(stages) is list and len(stages) == len(names)
             and [x.get("name") if type(x) is dict else None for x in stages] == list(names), "PROBE_STAGES_INVALID")
    by_name = {}
    for stage in stages:
        _require({"name", "status", "code"} <= set(stage) <= {"name", "status", "code", "error_type", "frames", "pin_observation"}
                 and stage["status"] in ("PASS", "FAILED", "REFUSED", "NOT_RUN") and code(stage["code"]),
                 "PROBE_STAGES_INVALID")
        _require(stage["status"] != "PASS" or stage["code"] == "COMPLETED", "PROBE_STAGES_INVALID")
        failure(stage)
        if "pin_observation" in stage:
            pin = stage["pin_observation"]
            _require(stage["name"] == "source_pins" and stage["code"] == "FILE_BOUNDARY_INVALID"
                     and type(pin) is dict and set(pin) == {"contract_index", "st_mode", "st_nlink", "st_size", "is_symlink"}
                     and type(pin["contract_index"]) is int and 0 <= pin["contract_index"] < 67
                     and type(pin["st_mode"]) is int and 0 <= pin["st_mode"] <= 0xffffffff
                     and type(pin["st_nlink"]) is int and 0 <= pin["st_nlink"] <= 0xffffffff
                     and type(pin["st_size"]) is int and 0 <= pin["st_size"] <= 2**63 - 1
                     and type(pin["is_symlink"]) is bool, "PROBE_PIN_DIAGNOSTIC_INVALID")
        by_name[stage["name"]] = stage["status"]
    qualified = report["qualifications"]
    mapping = {"reviewed_source_pins_matched": "source_pins", "installed_imports_qualified": "installed_imports",
               "request_model_validation_qualified": "request_validation",
               "installed_agent_construction_qualified": "agent_construction",
               "direct_local_conversation_qualified": "direct_local_conversation"}
    forbidden = {"server_no_message_creation_qualified", "full_agent_tool_initialization_qualified",
                 "first_message_ambient_paths_qualified", "compiled_canvas_server_qualified",
                 "normal_site_startup_qualified", "model_or_inference_qualified", "live_application_admission_qualified"}
    _require(type(qualified) is dict and set(qualified) == set(mapping) | forbidden
             and all(type(v) is bool for v in qualified.values())
             and all(qualified[k] is False for k in forbidden), "PROBE_QUALIFICATIONS_INVALID")
    for key, stage in mapping.items():
        if qualified[key]:
            index = names.index(stage)
            _require(all(by_name[n] == "PASS" for n in names[:index + 1]), "PROBE_QUALIFICATIONS_INCONSISTENT")
            if key != "reviewed_source_pins_matched":
                _require(by_name["imported_module_inventory"] == "PASS", "PROBE_PROVENANCE_UNQUALIFIED")
    interpreter = report["interpreter"]
    _require(type(interpreter) is dict and set(interpreter) == {"implementation", "version"}
             and interpreter["implementation"] == "cpython" and type(interpreter["version"]) is str
             and re.fullmatch(r"3\.13\.[0-9]{1,3}", interpreter["version"]), "PROBE_INTERPRETER_INVALID")
    provenance = report["provenance"]
    _require(type(provenance) is dict and set(provenance) <= {"source_pins", "distributions", "imported_modules"}, "PROBE_PROVENANCE_INVALID")
    if by_name["source_pins"] == "PASS":
        pins = provenance.get("source_pins")
        pin_core = {"contract_sha256": CONTRACT_SHA256,
                 "matched_files": 67, "matched_bytes": 1417442,
                 "observed_manifest_sha256": SOURCE_MANIFEST_SHA256,
                 "fresh_pycache_prefix": True, "compiled_server_binary_qualified": False,
                 "image_file_policy": "REGULAR_STABLE_IDENTITY_ON_LONGEST_OBSERVED_READONLY_MOUNT",
                 "image_hardlink_roots": ["/usr/local/lib/python3.13"], "input_and_corpus_single_link_required": True}
        _require(type(pins) is dict and set(pins) == set(pin_core) | {"source_files_with_multiple_links", "maximum_source_link_count"}
                 and all(pins[k] == v for k, v in pin_core.items())
                 and type(pins["source_files_with_multiple_links"]) is int and 0 <= pins["source_files_with_multiple_links"] <= 67
                 and type(pins["maximum_source_link_count"]) is int and 1 <= pins["maximum_source_link_count"] <= 0xffffffff
                 and (pins["source_files_with_multiple_links"] > 0) == (pins["maximum_source_link_count"] > 1), "PROBE_SOURCE_PINS_INVALID")
    else:
        _require("source_pins" not in provenance, "PROBE_SOURCE_PINS_INVALID")
    def digest(value):
        return type(value) is str and HEX64.fullmatch(value)
    def count(value, maximum):
        return type(value) is int and 0 <= value <= maximum
    if by_name["distribution_inventory"] == "PASS":
        distributions = provenance.get("distributions")
        expected_versions = {"openhands-sdk": "1.62.0", "openhands-agent-server": "1.62.0", "openhands-automation": "1.32.1", "urllib3": "2.8.0", "filelock": "3.32.7"}
        _require(type(distributions) is list and len(distributions) == 6
                 and all(type(x) is dict for x in distributions)
                 and {x.get("name") for x in distributions} == set(expected_versions) | {"openhands-tools"}, "PROBE_DISTRIBUTIONS_INVALID")
        for item in distributions:
            tree_required = item["name"] in {"openhands-sdk", "openhands-agent-server", "openhands-tools"}
            keys = {"name", "version", "record_sha256", "record_bytes", "version_expected_by_contract"}
            _require(set(item) == keys | ({"actual_file_tree"} if tree_required else set())
                     and type(item["version"]) is str and re.fullmatch(r"[A-Za-z0-9.+_-]{1,64}", item["version"])
                     and digest(item["record_sha256"]) and count(item["record_bytes"], 8388608)
                     and item["version_expected_by_contract"] is (item["name"] in expected_versions), "PROBE_DISTRIBUTIONS_INVALID")
            if item["name"] in expected_versions:
                _require(item["version"] == expected_versions[item["name"]], "PROBE_DISTRIBUTIONS_INVALID")
            if tree_required:
                tree = item["actual_file_tree"]
                _require(type(tree) is dict and set(tree) == {"hashed_files", "hashed_bytes", "manifest_sha256", "scope"}
                         and count(tree["hashed_files"], 10000) and tree["hashed_files"] > 0
                         and count(tree["hashed_bytes"], 268435456) and digest(tree["manifest_sha256"])
                         and tree["scope"] == "observed_regular_files_in_fixed_package_tree_including_existing_cache", "PROBE_DISTRIBUTIONS_INVALID")
    else:
        _require("distributions" not in provenance, "PROBE_DISTRIBUTIONS_INVALID")
    if by_name["imported_module_inventory"] == "PASS":
        inventory = provenance.get("imported_modules")
        keys = {"file_backed_module_count", "unique_hashed_files", "hashed_bytes", "manifest_sha256",
                "sdk_server_tools_modules", "other_module_records_emitted", "native_library_and_frozen_module_closure_qualified",
                "normal_site_and_pth_startup_executed"}
        _require(type(inventory) is dict and set(inventory) == keys
                 and count(inventory["file_backed_module_count"], 20000)
                 and count(inventory["unique_hashed_files"], 8000)
                 and count(inventory["hashed_bytes"], 536870912) and digest(inventory["manifest_sha256"])
                 and inventory["other_module_records_emitted"] is False
                 and inventory["native_library_and_frozen_module_closure_qualified"] is False
                 and inventory["normal_site_and_pth_startup_executed"] is False
                 and type(inventory["sdk_server_tools_modules"]) is list and len(inventory["sdk_server_tools_modules"]) <= 700,
                 "PROBE_MODULES_INVALID")
        modules = set()
        for item in inventory["sdk_server_tools_modules"]:
            _require(type(item) is dict and set(item) == {"module", "origin", "bytes", "sha256"}
                     and type(item["module"]) is str and re.fullmatch(r"openhands\.(?:sdk|agent_server|tools)(?:\.[A-Za-z0-9_.-]+)?", item["module"])
                     and item["module"] not in modules and type(item["origin"]) is str
                     and item["origin"].startswith("site-packages/openhands/")
                     and ".." not in item["origin"].split("/") and "\\" not in item["origin"]
                     and len(item["origin"]) <= 512 and count(item["bytes"], 67108864) and digest(item["sha256"]), "PROBE_MODULES_INVALID")
            modules.add(item["module"])
        if qualified["installed_imports_qualified"]:
            _require(inventory["file_backed_module_count"] > 0 and inventory["unique_hashed_files"] > 0
                     and {"openhands.sdk.conversation.request", "openhands.agent_server.launch",
                          "openhands.sdk.launch.finalize", "openhands.sdk.conversation.impl.local_conversation"} <= modules,
                     "PROBE_CORE_MODULES_MISSING")
    else:
        _require("imported_modules" not in provenance, "PROBE_MODULES_INVALID")
    controls = report["controls"]
    _require(type(controls) is dict and set(controls) <= {"agent", "local_conversation"}, "PROBE_CONTROLS_INVALID")
    control_names = {
        "agent": {"real_agent_class", "single_terminal_spec", "finish_only_default_control", "condenser_disabled",
                  "critic_disabled", "tool_concurrency_one", "mcp_empty", "all_skill_sources_and_memory_disabled",
                  "explicit_skills_empty", "context_secrets_empty", "local_model_route_matches", "no_model_retries",
                  "nonstreaming", "token_limits_match", "not_subscription", "agent_not_initialized",
                  "prompt_security_guidance_present", "prompt_guidance_is_request_analyzer", "final_materialized_tool_map_qualified"},
        "local_conversation": {"real_local_conversation", "always_confirm", "security_analyzer_none", "events_empty",
                               "agent_not_ready", "plugins_not_loaded", "hook_processor_not_created", "tools_not_initialized",
                               "closed_without_message_or_run", "fresh_owned_persistence_created"},
    }
    for name, value in controls.items():
        _require(type(value) is dict and set(value) == control_names[name]
                 and all(type(x) is bool for x in value.values()), "PROBE_CONTROLS_INVALID")
        false_controls = {"prompt_guidance_is_request_analyzer", "final_materialized_tool_map_qualified"} if name == "agent" else set()
        observed_controls = {"prompt_security_guidance_present"} if name == "agent" else set()
        _require(all(value[k] is False for k in false_controls)
                 and all(v is True for k, v in value.items() if k not in false_controls | observed_controls),
                 "PROBE_POLICY_READBACK_MISMATCH")
    for name, stage in (("agent", "agent_construction"), ("local_conversation", "direct_local_conversation")):
        _require((name in controls) == (by_name[stage] == "PASS"), "PROBE_CONTROLS_INVALID")
    os_expected = {"uid": 10001, "gid": 10001, "effective_and_permitted_capabilities_zero": True,
                   "no_new_privileges": True, "seccomp_filter_present": True, "memory_bytes": 4294967296,
                   "cpu_quota_cores": 2, "pids_max": 256, "read_only_root_and_input_mounts": True,
                   "disposable_tmpfs_roots": True, "network_interfaces_loopback_only": True,
                   "readonly_write_refusals": 2, "docker_host_configuration_attested_by_probe": False,
                   "network_connection_attempted": False}
    _require(report["os_boundary"] == (os_expected if by_name["kernel_boundary"] == "PASS" else None), "PROBE_OS_BOUNDARY_INVALID")
    _require(report["limits"] == {"cooperative_seconds": 60.0, "report_bytes": 131072,
             "python_log_bytes": 262144, "host_deadline_and_container_cleanup_required": True}, "PROBE_LIMITS_INVALID")
    guard = report["guard"]
    _require(type(guard) is dict and type(guard.get("counts")) is dict
             and all(code(k) and type(v) is int and 0 < v <= 100000 for k, v in guard["counts"].items())
             and type(guard.get("unexpected_denials")) is int
             and guard["unexpected_denials"] == sum(guard["counts"].values())
             and guard.get("application_methods_stubbed_to_success") is False
             and guard.get("python_interception_is_os_sandbox") is False, "PROBE_GUARD_INVALID")
    if guard["unexpected_denials"]:
        _require(not qualified["direct_local_conversation_qualified"], "PROBE_DENIAL_IGNORED")
    _require(set(guard) == {"unexpected_denials", "counts", "process_attempts",
             "application_methods_stubbed_to_success", "sdk_effectful_call_tripwires",
             "python_interception_is_os_sandbox", "all_filesystem_metadata_calls_intercepted",
             "bootstrap_ipv6", "bootstrap_filelock_link"}
             and type(guard["sdk_effectful_call_tripwires"]) is bool
             and guard["all_filesystem_metadata_calls_intercepted"] is False
             and type(guard["process_attempts"]) is list and len(guard["process_attempts"]) <= 16,
             "PROBE_GUARD_INVALID")
    bootstrap = guard["bootstrap_ipv6"]
    boolean_fields = {"source_verified", "closed_or_never_opened", "completed", "window_closed"}
    count_fields = {"helper_calls", "socket_creation_attempts", "bind_attempts"}
    _require(type(bootstrap) is dict
             and set(bootstrap) == boolean_fields | count_fields | {"source_sha256", "capability_result"}
             and bootstrap["source_sha256"] == "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74"
             and all(type(bootstrap[k]) is bool for k in boolean_fields)
             and all(count(bootstrap[k], 1) for k in count_fields)
             and (bootstrap["capability_result"] is None or type(bootstrap["capability_result"]) is bool)
             and bootstrap["bind_attempts"] <= bootstrap["socket_creation_attempts"] <= bootstrap["helper_calls"],
             "PROBE_BOOTSTRAP_INVALID")
    if not bootstrap["source_verified"]:
        _require(all(bootstrap[k] == 0 for k in count_fields) and bootstrap["completed"] is False
                 and bootstrap["capability_result"] is None, "PROBE_BOOTSTRAP_INVALID")
    if bootstrap["completed"]:
        _require(bootstrap["source_verified"] and bootstrap["helper_calls"] == 1
                 and bootstrap["closed_or_never_opened"] and bootstrap["window_closed"]
                 and type(bootstrap["capability_result"]) is bool, "PROBE_BOOTSTRAP_INVALID")
    if bootstrap["capability_result"] is True:
        _require(bootstrap["bind_attempts"] == 1, "PROBE_BOOTSTRAP_INVALID")
    if by_name["installed_imports"] == "PASS":
        _require(bootstrap["completed"] and bootstrap["window_closed"]
                 and guard["sdk_effectful_call_tripwires"] is True, "PROBE_BOOTSTRAP_UNQUALIFIED")
    link = guard["bootstrap_filelock_link"]
    boolean_fields = {"source_verified", "temporary_directory_removed", "completed", "window_closed"}
    count_fields = {"helper_calls", "temporary_directory_attempts", "link_attempts"}
    _require(type(link) is dict
             and set(link) == boolean_fields | count_fields | {"source_sha256", "capability_result"}
             and link["source_sha256"] == "41564e8e8253a0ac0ed146fdaebdbed94afa3f7d604bd6b0ce25410f8dc436df"
             and all(type(link[k]) is bool for k in boolean_fields)
             and all(count(link[k], 1) for k in count_fields)
             and (link["capability_result"] is None or type(link["capability_result"]) is bool)
             and link["link_attempts"] <= link["temporary_directory_attempts"] <= link["helper_calls"],
             "PROBE_LINK_BOOTSTRAP_INVALID")
    if not link["source_verified"]:
        _require(all(link[k] == 0 for k in count_fields) and link["completed"] is False
                 and link["capability_result"] is None, "PROBE_LINK_BOOTSTRAP_INVALID")
    if link["completed"]:
        _require(link["source_verified"] and link["helper_calls"] == 1
                 and link["temporary_directory_removed"] and link["window_closed"]
                 and type(link["capability_result"]) is bool, "PROBE_LINK_BOOTSTRAP_INVALID")
    if link["capability_result"] is True:
        _require(link["link_attempts"] == 1, "PROBE_LINK_BOOTSTRAP_INVALID")
    if by_name["installed_imports"] == "PASS":
        _require(link["completed"] and link["window_closed"], "PROBE_LINK_BOOTSTRAP_UNQUALIFIED")
    for attempt in guard["process_attempts"]:
        _require(type(attempt) is dict and set(attempt) == {"executable_basename", "classification"}
                 and attempt["executable_basename"] in {"git", "python", "python3", "python3.13", "sh", "bash", "uname", "ldconfig", "node", "other"}
                 and attempt["classification"] in {"git_version", "git_init", "other_process"}, "PROBE_PROCESS_DIAGNOSTIC_INVALID")
    effects = report["effects"]
    effect_keys = {"model_request_submitted", "sdk_tool_execution_requested", "server_listener_requested",
                   "saved_application_state_requested", "fresh_owned_local_persistence_requested"}
    _require(type(effects) is dict and set(effects) == effect_keys
             and all(type(v) is bool for v in effects.values())
             and not any(effects[k] for k in effect_keys - {"fresh_owned_local_persistence_requested"}),
             "PROBE_FORBIDDEN_EFFECT")
    capture = report["captured_output"]
    _require(type(capture) is dict and set(capture) == {"observed_bytes", "hashed_prefix_bytes", "sha256", "overflow", "raw_content_emitted", "scope"}
             and capture.get("raw_content_emitted") is False and capture["scope"] == "python_stdout_and_stderr_streams"
             and type(capture.get("overflow")) is bool
             and type(capture.get("observed_bytes")) is int and capture["observed_bytes"] >= 0
             and type(capture.get("hashed_prefix_bytes")) is int and 0 <= capture["hashed_prefix_bytes"] <= 262144
             and type(capture.get("sha256")) is str and HEX64.fullmatch(capture["sha256"]), "PROBE_CAPTURE_INVALID")
    if capture["overflow"]:
        _require(not qualified["direct_local_conversation_qualified"], "PROBE_LOG_OVERFLOW_IGNORED")
    _require(type(report["elapsed_ms"]) in (int, float) and math.isfinite(report["elapsed_ms"])
             and 0 <= report["elapsed_ms"] <= 180000, "PROBE_TIME_INVALID")
    # Never add arbitrary unknown root fields or raw diagnostics to public output.
    return report


def _stage_inputs(directory):
    directory.mkdir()
    candidate = _regular(HERE.parent / "agent-canvas" / "offline-pilot-candidate-20261120.json", 16384)
    _require(hashlib.sha256(candidate).hexdigest() == CANDIDATE_SHA256, "CANDIDATE_PIN_MISMATCH")
    validate_candidate(_json(candidate))
    files = {"candidate.json": candidate,
             "installed_runtime_probe.py": _regular(HERE / "installed_runtime_probe.py", 131072),
             "public-source-pins.json": _regular(HERE / "installed-runtime-contract.json", 262144)}
    manifest = []
    for name, raw in files.items():
        (directory / name).write_bytes(raw)
        manifest.append({"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    corpus = directory / "corpus"
    corpus.mkdir()
    materialize_corpus(corpus)
    validate_corpus(corpus)
    return manifest


def _daemon_identity(data):
    _require(type(data) is dict and set(data) == {"id", "os", "version"}
             and data["os"] == "linux" and type(data["id"]) is str
             and re.fullmatch(r"[A-Za-z0-9:-]{1,128}", data["id"])
             and type(data["version"]) is str
             and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,3}){1,3}(?:[-+][A-Za-z0-9._-]{1,32})?", data["version"]),
             "DOCKER_DAEMON_INVALID")
    return {key: data[key] for key in ("id", "os", "version")}


@contextmanager
def _owned_input_directory(report):
    root = Path(tempfile.mkdtemp(prefix="sat-b01j-"))
    try:
        yield str(root)
    finally:
        if report.get("container_creation_attempted") and not report.get("cleanup_confirmed"):
            # Keep the exact owned inputs available for captured-ID recovery.
            report["owned_input_retained"] = True
            report["input_cleanup_confirmed"] = False
        else:
            def repair_readonly(function, path, exc_info):
                os.chmod(path, 0o700)
                function(path)
            try:
                shutil.rmtree(root, onerror=repair_readonly)
                _require(not root.exists(), "INPUT_CLEANUP_UNCONFIRMED")
                report["owned_input_retained"] = False
                report["input_cleanup_confirmed"] = True
            except Exception:
                report["owned_input_retained"] = True
                report["input_cleanup_confirmed"] = False
                report["completed"] = False
                report["error_code"] = "INPUT_CLEANUP_UNCONFIRMED"


def run_qualification(*, timeout_seconds=120.0, runner=bounded_command, _recipe=None):
    _require(type(timeout_seconds) in (int, float) and math.isfinite(timeout_seconds)
             and 30 <= timeout_seconds <= 180, "INVALID_TIMEOUT")
    _require(_recipe is None or isinstance(_recipe, QualificationRecipe), "RECIPE_INVALID")
    started = time.monotonic()
    deadline = started + timeout_seconds
    report = {"schema_version": 1, "scope": "installed_python_route_cpu_only",
              "admission": "BLOCKED", "activation_released": False, "completed": False,
              "model_requests": None, "sdk_tool_execution": None, "application_listener_started": None,
              "container_created": False, "container_started": False, "cleanup_confirmed": False,
              "probe": None, "error_code": None, "phase": "input_preparation"}
    if _recipe is not None:
        report["scope"] = _recipe.scope
    def execute(argv, cap=262144, *, cleanup=False):
        remaining = (cleanup_deadline if cleanup else deadline) - time.monotonic()
        _require(remaining > 0, "CLEANUP_TIMEOUT" if cleanup else "QUALIFICATION_TIMEOUT")
        return runner(argv, timeout_seconds=min(remaining, 120.0), max_stdout_bytes=cap, max_stderr_bytes=8192)
    with _owned_input_directory(report) as temp:
        root = Path(temp)
        inputs = root / "inputs"
        manifest = (_stage_inputs if _recipe is None else _recipe.stage_inputs)(inputs)
        config = root / "docker-client"
        config.mkdir()
        (config / "config.json").write_bytes(b"{}\n")
        docker = ["docker", "--config", str(config), "--host", ENDPOINT]
        run_id = uuid.uuid4().hex
        plan = None
        container_id = None
        create_attempted = False
        cleanup_deadline = deadline + 30
        def inspect_id(identifier, *, cleanup=False):
            raw = execute([*docker, "container", "inspect", identifier], cleanup=cleanup)
            data = _json(raw)
            _require(type(data) is list and len(data) == 1, "CONTAINER_INSPECT_INVALID")
            return data[0]
        def owned_lookup(*, cleanup=False):
            raw = execute([*docker, "container", "ls", "--all", "--no-trunc", "--filter", "name=^/" + plan["name"] + "$", "--format", "{{.ID}}"], cap=1024, cleanup=cleanup)
            ids = raw.decode("ascii").split()
            _require(len(ids) <= 1 and all(HEX64.fullmatch(x) for x in ids), "OWNED_LOOKUP_INVALID")
            if ids:
                _owned(inspect_id(ids[0], cleanup=cleanup), plan, ids[0])
                return ids[0]
            return None
        try:
            report["phase"] = "endpoint"
            endpoint = _json(execute(["docker", "context", "inspect", CONTEXT, "--format", "{{json .Endpoints.docker.Host}}"], 4096))
            _require(endpoint == ENDPOINT, "DOCKER_ENDPOINT_MISMATCH")
            report["phase"] = "daemon"
            daemon = _daemon_identity(_json(execute([*docker, "info", "--format", '{"id":{{json .ID}},"os":{{json .OSType}},"version":{{json .ServerVersion}}}'], 8192)))
            report["daemon"] = daemon
            report["phase"] = "image"
            image = _json(execute([*docker, "image", "inspect", IMAGE_ID], 131072))
            _require(type(image) is list and len(image) == 1 and image[0].get("Id") == IMAGE_ID
                     and image[0].get("Os") == "linux" and image[0].get("Architecture") == "amd64", "LOCAL_IMAGE_MISMATCH")
            image = image[0]
            _require(set(image.get("Config", {}).get("Volumes") or {}) == {"/projects", "/home/openhands/.openhands"}, "IMAGE_VOLUMES_DRIFT")
            plan = (build_plan if _recipe is None else _recipe.build_plan)(
                inputs, run_id, image["Config"].get("Env"))
            _require(owned_lookup() is None, "OWNED_NAME_ALREADY_EXISTS")
            report["phase"] = "create"
            create_attempted = True
            report["container_creation_attempted"] = True
            raw = execute([*docker, *plan["create_args"]], 1024)
            returned = raw.decode("ascii").strip()
            _require(HEX64.fullmatch(returned), "CREATE_RESPONSE_INVALID")
            container_id = returned
            report["container_created"] = True
            cid_raw = _regular(Path(plan["cidfile"]), 128).decode("ascii").strip()
            _require(cid_raw == container_id, "CREATE_ID_RECEIPT_MISMATCH")
            report["phase"] = "prestart_boundary"
            metadata = inspect_id(container_id)
            _owned(metadata, plan, container_id)
            report["boundary"] = validate_created(metadata, plan)
            report["container_id"] = container_id
            report["run_id"] = run_id
            report["input_files"] = manifest
            report["phase"] = "start"
            raw = execute([*docker, "container", "start", container_id], 1024)
            _require(raw.decode("ascii").strip() == container_id, "START_RESPONSE_INVALID")
            report["container_started"] = True
            report["phase"] = "wait"
            raw = execute([*docker, "container", "wait", container_id], 1024)
            _require(re.fullmatch(rb"[0-9]{1,3}\s*", raw), "WAIT_RESPONSE_INVALID")
            exit_code = int(raw)
            final = inspect_id(container_id)
            _owned(final, plan, container_id)
            state = final.get("State", {})
            _require(state.get("Running") is False and state.get("Status") == "exited"
                     and state.get("ExitCode") == exit_code and not state.get("OOMKilled"), "CONTAINER_EXIT_INVALID")
            report["container_exit_code"] = exit_code
            report["phase"] = "probe_report"
            raw = execute([*docker, "container", "logs", container_id], 262144)
            report["probe_stdout_sha256"] = hashlib.sha256(raw).hexdigest()
            report["probe_stdout_bytes"] = len(raw)
            report["probe"] = (validate_probe_report(_json(raw)) if _recipe is None else
                               _recipe.validate_probe_report(_json(raw), manifest))
            if report["probe"].get("completed"):
                if _recipe is None:
                    _require(report["probe"]["contract_sha256"] == next(x["sha256"] for x in manifest
                             if x["name"] == "public-source-pins.json"), "PROBE_CONTRACT_BINDING_MISMATCH")
                    qualified = report["probe"]["qualifications"]["direct_local_conversation_qualified"]
                    result_name = "DIRECT_CONVERSATION_QUALIFIED"
                    effects_confirmed = report["probe"]["guard"]["unexpected_denials"] == 0
                else:
                    qualified = _recipe.probe_succeeded(report["probe"])
                    _require(type(qualified) is bool, "RECIPE_RESULT_INVALID")
                    result_name = _recipe.qualified_result
                    effects_confirmed = qualified
                report["qualification_result"] = result_name if qualified else "CONSTRUCTION_BLOCKED"
                if qualified and effects_confirmed:
                    report["model_requests"] = 0
                    report["sdk_tool_execution"] = False
                    report["application_listener_started"] = False
            _require(exit_code == 0, "PROBE_EXIT_FAILED")
            validate_corpus(inputs / "corpus")
            for item in manifest:
                _require(hashlib.sha256(_regular(inputs / item["name"], 262144)).hexdigest() == item["sha256"], "INPUT_CHANGED_AFTER_RUNTIME")
            final_daemon = _daemon_identity(_json(execute([*docker, "info", "--format", '{"id":{{json .ID}},"os":{{json .OSType}},"version":{{json .ServerVersion}}}'], 8192)))
            _require(final_daemon == daemon, "DOCKER_DAEMON_CHANGED")
            report["completed"] = True
            report["phase"] = "complete"
        except QualificationError as exc:
            report["error_code"] = exc.code
        except Exception:
            report["error_code"] = "QUALIFICATION_FAILED"
        finally:
            # The cleanup reserve begins when qualification finishes or fails.
            # Killing a CLI is never treated as proof that its container stopped.
            cleanup_deadline = time.monotonic() + 30
            if create_attempted and plan:
                try:
                    if container_id is None:
                        container_id = owned_lookup(cleanup=True)
                    if container_id is not None:
                        current = inspect_id(container_id, cleanup=True)
                        _owned(current, plan, container_id)
                        report["container_id"] = container_id
                        report["run_id"] = run_id
                        report["container_created"] = True
                        if current.get("State", {}).get("Running"):
                            execute([*docker, "container", "kill", container_id], 1024, cleanup=True)
                            current = inspect_id(container_id, cleanup=True)
                            _owned(current, plan, container_id)
                        _require(current.get("State", {}).get("Running") is False
                                 and current.get("State", {}).get("Status") in ("created", "exited", "dead"), "STOP_UNCONFIRMED")
                        execute([*docker, "container", "rm", container_id], 1024, cleanup=True)
                    _require(owned_lookup(cleanup=True) is None, "REMOVAL_UNCONFIRMED")
                    report["cleanup_confirmed"] = True
                except Exception:
                    report["cleanup_confirmed"] = False
                    report["completed"] = False
                    report["error_code"] = "CONTAINER_CLEANUP_UNCONFIRMED"
            else:
                report["cleanup_confirmed"] = True
            if report["probe"] is None:
                report["completed"] = False
    if _recipe is not None and not (
            report.get("completed") is True and report.get("error_code") is None
            and report.get("cleanup_confirmed") is True
            and report.get("input_cleanup_confirmed") is True):
        # Keep the inner probe's observations, but never expose final host
        # qualification when a later lifecycle or preservation check failed.
        report["qualification_result"] = "CONSTRUCTION_BLOCKED"
    report["seconds"] = round(time.monotonic() - started, 3)
    return report


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise QualificationError("INVALID_ARGUMENTS")


def main(argv=None):
    try:
        parser = _Parser(prog="installed_runtime", allow_abbrev=False)
        parser.add_argument("--json", action="store_true", required=True)
        parser.parse_args(argv)
        report = run_qualification()
    except Exception as exc:
        report = {"schema_version": 1, "admission": "BLOCKED", "activation_released": False,
                  "completed": False, "error_code": exc.code if isinstance(exc, QualificationError) else "QUALIFICATION_FAILED"}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("completed") and report.get("cleanup_confirmed") else 3


if __name__ == "__main__":
    raise SystemExit(main())
