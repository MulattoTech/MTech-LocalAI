"""Execute pinned public factory functions with explicitly synthetic dependencies.

This is a cooperative regression harness for fixed reviewed source.  Python
audit hooks and patched APIs are not an OS sandbox or a hostile-code boundary.
It never imports OpenHands applications, starts services, or executes a tool.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import copy
import __future__
from datetime import datetime
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import types


BUNDLE_PATH = Path(__file__).with_name("pilot-reference-functions.json")
BUNDLE_SHA256 = "acbd33ec409e5e3a8a1225c070215e81796fb28ed7003cd1d77696f9b4e824b0"
BUNDLE_BYTE_LIMIT = 256 * 1024
INPUT_BYTE_LIMIT = 128 * 1024
OUTPUT_BYTE_LIMIT = 64 * 1024
BOOTSTRAP_FILE_BYTE_LIMIT = 64 * 1024 * 1024
BOOTSTRAP_TOTAL_BYTE_LIMIT = 256 * 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 10.0
MAX_TIMEOUT_SECONDS = 30.0
SCOPE = "reference_function_execution_with_synthetic_dependencies"
SYNTHETIC_BOUNDARIES = (
    "pydantic_and_complete_schema_validation",
    "agent_llm_context_and_settings_objects",
    "registered_tool_classes_and_tool_implementations",
    "owned_root_path_view",
    "plugin_and_file_agent_content_parsers",
    "installed_plugin_store",
    "skill_memory_hook_and_secret_services",
)
LIMITATIONS = (
    "FULL_SDK_IMPORT_AND_SCHEMA_VALIDATION_UNQUALIFIED",
    "INSTALLED_BINARY_AND_RUNTIME_UNQUALIFIED",
    "REAL_TOOL_INITIALIZATION_AND_INFERENCE_NOT_EXECUTED",
    "CONVERSATION_SERVICE_CREATION_AND_AGENT_INITIALIZE_NOT_EXECUTED",
    "FINAL_MATERIALIZED_TOOL_SET_UNQUALIFIED",
    "PYTHON_INTERCEPTION_IS_NOT_OS_ISOLATION",
    "SOURCE_BRANCHES_OUTSIDE_FIXED_FIXTURES_UNQUALIFIED",
    "RUNTIME_APPROVALS_BUDGETS_CLEANUP_AND_RECOVERY_UNQUALIFIED",
)
CONTROL_KEYS = (
    "inline_store_lookup_skipped", "terminal_spec_only", "finish_control_retained",
    "classifier_absent", "no_mcp", "no_condenser", "no_critic",
    "context_skill_flags_off", "context_memory_off", "context_payloads_empty",
    "no_hook_processor", "no_file_agents_registered", "ambient_plugin_scan_executed",
    "owned_corpus_read_only", "no_inference_or_tool_execution",
    "one_tool_at_a_time", "candidate_llm_fields_preserved", "always_confirm_source_returns_true",
)
BRANCH_KEYS = (
    "inline_launch", "finalize_constructor", "api_key_auth_short_circuit",
    "disabled_condenser", "disabled_critic", "lazy_plugins", "file_agents",
    "memory_overlay_detected", "ambient_plugin_attempt_detected",
    "file_agent_attempt_detected", "hook_attempt_detected",
    "caught_denial_not_accepted",
)
SELF_TEST_KEYS = (
    "outside_read", "outside_write", "corpus_write", "socket_creation",
    "subprocess_creation", "unapproved_import", "outside_metadata",
    "ambient_plugin", "file_agent", "hook_setup", "profile_store",
)
EXPECTED_SELF_TEST_DENIALS = {
    "outside_read": "READ_OUTSIDE_FIXTURE", "outside_write": "WRITE_OUTSIDE_FIXTURE",
    "corpus_write": "CORPUS_WRITE", "socket_creation": "NETWORK_DENIED",
    "subprocess_creation": "PROCESS_DENIED", "unapproved_import": "IMPORT_DENIED",
    "outside_metadata": "METADATA_OUTSIDE_FIXTURE", "ambient_plugin": "PLUGIN_CONTENT_DENIED",
    "file_agent": "AGENT_CONTENT_DENIED", "hook_setup": "HOOK_DENIED",
    "profile_store": "PROFILE_STORE_DENIED",
}
DENIAL_CODES = frozenset({
    "READ_OUTSIDE_FIXTURE", "WRITE_OUTSIDE_FIXTURE", "CORPUS_WRITE",
    "NETWORK_DENIED", "PROCESS_DENIED", "IMPORT_DENIED", "METADATA_OUTSIDE_FIXTURE",
    "LINK_OR_SPECIAL_FILE_DENIED", "FILE_DESCRIPTOR_DENIED", "HOOK_DENIED",
    "PLUGIN_CONTENT_DENIED", "AGENT_CONTENT_DENIED", "PROFILE_STORE_DENIED",
    "UNAPPROVED_CAPABILITY_DENIED", "RUNTIME_MUTATION_DENIED",
    "BOOTSTRAP_INPUT_CHANGED",
})
ESSENTIAL_FUNCTIONS = frozenset({
    "server.launch_source", "server._decryption_context", "launch.finalize",
    "launch._settings_for_runtime", "launch._with_current_datetime", "launch._context_of",
    "launch._with_load_memory", "launch._apply_acp_skill_sourcing", "settings.create_agent",
    "settings.build_condenser", "settings.build_critic", "settings.noop_build_condenser",
    "auth.create_subscription_llm_from_config", "conversation.ensure_plugins_loaded",
    "conversation.register_file_based_agents", "tools.resolve_tool_specs", "tools.launch_tool_specs",
    "tools.effective_builtin_class", "tools.canonical_tool_name", "tools.merge_duplicate_tools",
    "builtins.builtin_tool_class", "context.resolve_auto_skills", "confirmation.should_confirm",
    "plugins._load_plugins_from_dir", "plugins._merge_plugins_by_name", "plugins.load_user_plugins",
    "plugins.load_project_plugins", "plugins.load_available_plugins", "skills._find_git_repo_root",
    "subagent.load_project_agents", "subagent.load_user_agents", "subagent._user_agents_dir",
    "subagent._load_agents_from_dirs", "subagent.load_agents_from_dir", "subagent.register_file_agents",
})


class HarnessError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _timeout(value):
    if type(value) not in (int, float):
        raise ValueError("Invalid time budget.")
    try:
        seconds = float(value)
    except (ValueError, OverflowError):
        raise ValueError("Invalid time budget.") from None
    if not math.isfinite(seconds) or not 0 < seconds <= MAX_TIMEOUT_SECONDS:
        raise ValueError("Invalid time budget.")
    return seconds


def _strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise HarnessError("HARNESS_JSON_INVALID")
            result[key] = value
        return result

    def constant(_value):
        raise HarnessError("HARNESS_JSON_INVALID")

    def number(value):
        parsed = float(value)
        if not math.isfinite(parsed):
            raise HarnessError("HARNESS_JSON_INVALID")
        return parsed

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=constant, parse_float=number)
    except HarnessError:
        raise
    except (ValueError, UnicodeError, RecursionError):
        raise HarnessError("HARNESS_JSON_INVALID") from None


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def _regular(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not (getattr(info, "st_file_attributes", 0)
                     & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)))


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            getattr(info, "st_file_attributes", 0))


def _same_open_identity(before, opened):
    if sys.platform != "win32":
        return _identity(before) == _identity(opened)
    shared = ("st_dev", "st_ino", "st_nlink", "st_size", "st_mtime_ns")
    if any(getattr(before, k) != getattr(opened, k) for k in shared):
        return False
    # Windows path-based stat infers executable bits from an .exe filename;
    # handle-based fstat does not have that name. Keep file type/read-write
    # bits strict across APIs. Full unmasked identities still apply separately
    # to lstat-before/after and fstat-before/after above and below the read.
    if (before.st_mode & ~0o111) != (opened.st_mode & ~0o111):
        return False
    a = getattr(before, "st_birthtime_ns", None)
    b = getattr(opened, "st_birthtime_ns", None)
    return a is None or b is None or a == b


def _read_bundle():
    try:
        before = BUNDLE_PATH.lstat()
        if not _regular(before) or not 0 < before.st_size <= BUNDLE_BYTE_LIMIT:
            raise HarnessError("PUBLIC_FUNCTION_BUNDLE_UNQUALIFIED")
        flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0)
                 | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        fd = os.open(BUNDLE_PATH, flags)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not _regular(opened) or not _same_open_identity(before, opened):
                raise HarnessError("PUBLIC_FUNCTION_BUNDLE_CHANGED")
            raw = stream.read(BUNDLE_BYTE_LIMIT + 1)
            after = os.fstat(stream.fileno())
        if (len(raw) != before.st_size or _identity(opened) != _identity(after)
                or _identity(before) != _identity(BUNDLE_PATH.lstat())):
            raise HarnessError("PUBLIC_FUNCTION_BUNDLE_CHANGED")
        if hashlib.sha256(raw).hexdigest() != BUNDLE_SHA256:
            raise HarnessError("PUBLIC_FUNCTION_BUNDLE_PIN_MISMATCH")
        value = _strict_json(raw)
        _validate_bundle(value)
        return value
    except HarnessError:
        raise
    except (OSError, ValueError, TypeError, KeyError):
        raise HarnessError("PUBLIC_FUNCTION_BUNDLE_UNQUALIFIED") from None


def _validate_bundle(bundle):
    # The raw pin binds the complete schema, provenance, and source selection.
    if type(bundle) is not dict or type(bundle.get("functions")) is not list:
        raise HarnessError("PUBLIC_FUNCTION_BUNDLE_INVALID")
    ids = set()
    for item in bundle["functions"]:
        if type(item) is not dict or type(item.get("id")) is not str:
            raise HarnessError("PUBLIC_FUNCTION_BUNDLE_INVALID")
        if item["id"] in ids:
            raise HarnessError("PUBLIC_FUNCTION_BUNDLE_INVALID")
        ids.add(item["id"])
        source = item.get("source")
        if (type(source) is not str
                or hashlib.sha256(source.encode("utf-8")).hexdigest() != item.get("source_sha256")):
            raise HarnessError("PUBLIC_FUNCTION_BODY_PIN_MISMATCH")
        tree = ast.parse(source)
        if (len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef)
                or tree.body[0].decorator_list):
            raise HarnessError("PUBLIC_FUNCTION_DEFINITION_UNSUPPORTED")


def _failed(code):
    return {"schema_version": 1, "kind": "isolated_pilot_factory_qualification",
            "admission": "BLOCKED", "executable": False, "qualification": "failed",
            "installed_factory_qualified": False, "full_sdk_validation_qualified": False,
            "platform_isolation_qualified": False, "bootstrap_manifest": [], "python_runtime": {},
            "scope": SCOPE, "error_code": code, "source_functions": [],
            "synthetic_boundaries": list(SYNTHETIC_BOUNDARIES), "controls": {},
            "branches": {}, "guard": {}, "limitations": list(LIMITATIONS)}


def _builder():
    # Private child uses -I -S and therefore needs this one reviewed sibling
    # module location explicitly. No application or caller-selected path is used.
    directory = str(Path(__file__).resolve().parent)
    if directory not in sys.path:
        sys.path.insert(0, directory)
    import offline_pilot_builder
    return offline_pilot_builder


def _dispose_owned(root):
    # The parent created this unique tree. Read-only corpus flags on Windows
    # must be cleared only on members of this owned tree before removal.
    for base, dirs, files in os.walk(root, topdown=False, followlinks=False):
        for name in files:
            path = Path(base) / name
            if not path.is_symlink():
                path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        for name in dirs:
            path = Path(base) / name
            if not path.is_symlink():
                path.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
    shutil.rmtree(root)


def _run_child(candidate_bytes, timeout_seconds):
    """Private bounded runner seam. It accepts no arbitrary executable or path."""
    started = time.monotonic()
    owned = Path(tempfile.mkdtemp(prefix="satelligence-pilot-fixture-"))
    process = None
    try:
        for name in ("home", "state", "tmp", "cache", "service", "outside", "projects/MTerm-CLI"):
            (owned / name).mkdir(parents=True, exist_ok=False)
        corpus = owned / "projects" / "MTerm-CLI"
        _builder().materialize_corpus(corpus)
        _builder().validate_corpus(corpus)
        (owned / "outside" / "canary.txt").write_text("NONSECRET_GUARD_CANARY\n", encoding="utf-8")
        env = {
            "HOME": str(owned / "home"), "USERPROFILE": str(owned / "home"),
            "OH_PERSISTENCE_DIR": str(owned / "state"),
            "TMPDIR": str(owned / "tmp"), "TEMP": str(owned / "tmp"), "TMP": str(owned / "tmp"),
            "XDG_CACHE_HOME": str(owned / "cache"),
            "XDG_CONFIG_HOME": str(owned / "home" / ".config"),
            "APPDATA": str(owned / "home" / "AppData" / "Roaming"),
            "LOCALAPPDATA": str(owned / "home" / "AppData" / "Local"),
            "NO_PROXY": "*", "SATELLIGENCE_PILOT_FIXTURE_ROOT": str(owned),
        }
        if os.name == "nt" and "SystemRoot" in os.environ:
            env["SystemRoot"] = os.environ["SystemRoot"]
        # A fixed public input file avoids a blocking pipe write before the
        # timeout loop if a new child stalls before reading its stdin.
        candidate_path = owned / "candidate.json"
        candidate_path.write_bytes(candidate_bytes)
        if time.monotonic() - started >= timeout_seconds:
            raise HarnessError("HARNESS_TIME_LIMIT")
        with candidate_path.open("rb") as child_input:
            process = subprocess.Popen(
                [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--_child"],
                stdin=child_input, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                cwd=owned / "service", env=env, close_fds=True,
            )
        buffers = [bytearray(), bytearray()]
        overflow = threading.Event()

        def drain(stream, target):
            try:
                while True:
                    chunk = stream.read(4096)
                    if not chunk:
                        break
                    left = OUTPUT_BYTE_LIMIT + 1 - len(target)
                    if left > 0:
                        target.extend(chunk[:left])
                    if len(target) > OUTPUT_BYTE_LIMIT:
                        overflow.set()
                        break
            finally:
                stream.close()

        readers = [threading.Thread(target=drain, args=(stream, target), daemon=True)
                   for stream, target in zip((process.stdout, process.stderr), buffers)]
        for reader in readers:
            reader.start()
        while process.poll() is None:
            if overflow.is_set():
                raise HarnessError("HARNESS_OUTPUT_TOO_LARGE")
            if time.monotonic() - started >= timeout_seconds:
                raise HarnessError("HARNESS_TIME_LIMIT")
            time.sleep(0.005)
        for reader in readers:
            reader.join(timeout=max(0.01, timeout_seconds - (time.monotonic() - started)))
        if any(reader.is_alive() for reader in readers):
            raise HarnessError("HARNESS_TIME_LIMIT")
        if overflow.is_set() or any(len(b) > OUTPUT_BYTE_LIMIT for b in buffers):
            raise HarnessError("HARNESS_OUTPUT_TOO_LARGE")
        if process.returncode != 0 or buffers[1]:
            raise HarnessError("HARNESS_CHILD_FAILED")
        return bytes(buffers[0])
    except HarnessError:
        raise
    except Exception:
        raise HarnessError("HARNESS_CHILD_FAILED") from None
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait(timeout=2.0)
        _dispose_owned(owned)


def run_qualification(candidate, *, timeout_seconds=DEFAULT_TIMEOUT_SECONDS):
    """Return a safe report; an invalid candidate never starts a child."""
    seconds = _timeout(timeout_seconds)
    try:
        _builder().validate_candidate(candidate)
        raw = _canonical(candidate)
        if len(raw) > INPUT_BYTE_LIMIT:
            return _failed("PILOT_CANDIDATE_INVALID")
    except (ValueError, TypeError, RecursionError):
        return _failed("PILOT_CANDIDATE_INVALID")
    try:
        bundle = _read_bundle()
        reply = _run_child(raw, seconds)
        if type(reply) is not bytes or not 0 < len(reply) <= OUTPUT_BYTE_LIMIT:
            raise HarnessError("HARNESS_OUTPUT_INVALID")
        result = _strict_json(reply)
        _validate_result(result, bundle)
        return result
    except HarnessError as exc:
        return _failed(exc.code)
    except Exception:
        return _failed("HARNESS_QUALIFICATION_FAILED")


def _validate_result(result, bundle):
    expected = {"schema_version", "kind", "admission", "executable", "qualification", "scope",
                "source_bundle_sha256", "source_functions", "synthetic_boundaries", "controls",
                "branches", "guard", "limitations", "compile_transformations", "bootstrap_manifest",
                "python_runtime", "installed_factory_qualified", "full_sdk_validation_qualified",
                "platform_isolation_qualified"}
    if type(result) is not dict or set(result) != expected:
        raise HarnessError("HARNESS_OUTPUT_INVALID")
    fixed = {"schema_version": 1, "kind": "isolated_pilot_factory_qualification",
             "admission": "BLOCKED", "executable": False, "qualification": "complete",
             "installed_factory_qualified": False, "full_sdk_validation_qualified": False,
             "platform_isolation_qualified": False,
             "python_runtime": {"implementation": sys.implementation.name,
                                "version": list(sys.version_info[:3])},
             "scope": SCOPE, "source_bundle_sha256": BUNDLE_SHA256,
             "synthetic_boundaries": list(SYNTHETIC_BOUNDARIES), "limitations": list(LIMITATIONS),
             "compile_transformations": ["method_definition_dedented_in_bundle",
                                         "future_annotations_compile_flag"]}
    for key, value in fixed.items():
        if type(result.get(key)) is not type(value) or result[key] != value:
            raise HarnessError("HARNESS_OUTPUT_INVALID")
    for key, names in (("controls", CONTROL_KEYS), ("branches", BRANCH_KEYS)):
        values = result.get(key)
        if type(values) is not dict or set(values) != set(names) or any(v is not True for v in values.values()):
            raise HarnessError("HARNESS_CONTROLS_NOT_QUALIFIED")
    functions = result["source_functions"]
    expected_functions = [{"id": f["id"], "sha256": f["source_sha256"]} for f in bundle["functions"]]
    if (type(functions) is not list or len(functions) != len(expected_functions)
            or any(type(f) is not dict or set(f) != {"id", "sha256", "executed"}
                   or type(f["executed"]) is not bool for f in functions)
            or [{k: f[k] for k in ("id", "sha256")} for f in functions] != expected_functions):
        raise HarnessError("HARNESS_SOURCE_COVERAGE_INVALID")
    if not ESSENTIAL_FUNCTIONS <= {f["id"] for f in functions if f["executed"]}:
        raise HarnessError("HARNESS_SOURCE_COVERAGE_INVALID")
    guard = result["guard"]
    if (type(guard) is not dict or set(guard) != {"self_tests", "expected_denials", "unexpected_denials",
                                               "events", "bootstrap_file_count", "bootstrap_manifest_sha256"}
            or type(guard["self_tests"]) is not dict or set(guard["self_tests"]) != set(SELF_TEST_KEYS)
            or any(v is not True for v in guard["self_tests"].values())
            or type(guard["expected_denials"]) is not int or guard["expected_denials"] != len(SELF_TEST_KEYS)
            or type(guard["unexpected_denials"]) is not int or guard["unexpected_denials"] != 0
            or type(guard["bootstrap_file_count"]) is not int or guard["bootstrap_file_count"] < 1
            or type(guard["bootstrap_manifest_sha256"]) is not str
            or len(guard["bootstrap_manifest_sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in guard["bootstrap_manifest_sha256"])
            or type(guard["events"]) is not dict or not set(guard["events"]) <= DENIAL_CODES
            or any(type(v) is not int or v < 1 for v in guard["events"].values())
            or guard["events"] != {code: 1 for code in EXPECTED_SELF_TEST_DENIALS.values()}):
        raise HarnessError("HARNESS_GUARD_NOT_QUALIFIED")
    manifest = result["bootstrap_manifest"]
    if type(manifest) is not list or not 1 <= len(manifest) <= 256:
        raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
    names = set()
    total = 0
    interpreter_count = 0
    for item in manifest:
        if (type(item) is not dict or set(item) != {"role", "module_id", "basename", "bytes", "sha256"}
                or item.get("role") not in ("interpreter", "python_bootstrap_module")
                or type(item.get("module_id")) is not str
                or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]{0,127}", item["module_id"]) is None
                or type(item.get("basename")) is not str
                or re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", item["basename"]) is None
                or type(item.get("bytes")) is not int or not 0 <= item["bytes"] <= BOOTSTRAP_FILE_BYTE_LIMIT
                or item.get("role") == "interpreter" and item["bytes"] == 0
                or type(item.get("sha256")) is not str
                or re.fullmatch(r"[0-9a-f]{64}", item["sha256"]) is None):
            raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
        name = (item["role"], item["module_id"])
        if name in names:
            raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
        names.add(name)
        total += item["bytes"]
        interpreter_count += item["role"] == "interpreter"
    if (interpreter_count != 1 or total > BOOTSTRAP_TOTAL_BYTE_LIMIT
            or len(manifest) != guard["bootstrap_file_count"]
            or hashlib.sha256(_canonical(manifest)).hexdigest() != guard["bootstrap_manifest_sha256"]):
        raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")


class _Denied(PermissionError):
    """A fixed safe denial; upstream may catch it, so the guard also latches it."""


class _Guard:
    def __init__(self, root, corpus, bootstrap):
        self.root = os.path.normcase(os.path.abspath(root))
        self.corpus = os.path.normcase(os.path.abspath(corpus))
        self.outside = os.path.join(self.root, "outside")
        # Mapping is keyed by normalized physical path and binds each allowed
        # read to the hash and file identity observed before guard installation.
        self.bootstrap = bootstrap
        self.events = {}
        self.expected = 0
        self.unexpected = 0
        self.testing = False
        self.original_stat = os.stat
        self.original_lstat = os.lstat
        self.original_readlink = os.readlink
        self.original_import = builtins.__import__
        self.modules = {}

    def deny(self, code):
        if code not in DENIAL_CODES:
            code = "UNAPPROVED_CAPABILITY_DENIED"
        self.events[code] = self.events.get(code, 0) + 1
        if self.testing:
            self.expected += 1
        else:
            self.unexpected += 1
        raise _Denied(code)

    @staticmethod
    def within(path, root):
        try:
            return os.path.commonpath((path, root)) == root
        except (ValueError, TypeError):
            return False

    def path(self, value, *, write=False, metadata=False):
        if isinstance(value, int):
            self.deny("FILE_DESCRIPTOR_DENIED")
        try:
            path = os.path.normcase(os.path.abspath(os.fsdecode(os.fspath(value))))
        except (ValueError, TypeError):
            self.deny("READ_OUTSIDE_FIXTURE")
        if not write and path in self.bootstrap:
            try:
                identity = _identity(self.original_lstat(path))
            except OSError:
                self.deny("BOOTSTRAP_INPUT_CHANGED")
            if identity != self.bootstrap[path]["identity"]:
                self.deny("BOOTSTRAP_INPUT_CHANGED")
            return path
        if not self.within(path, self.root) or self.within(path, self.outside):
            self.deny("WRITE_OUTSIDE_FIXTURE" if write else
                      "METADATA_OUTSIDE_FIXTURE" if metadata else "READ_OUTSIDE_FIXTURE")
        if write and self.within(path, self.corpus):
            self.deny("CORPUS_WRITE")
        # All fixture paths must remain ordinary nodes below the owned root.
        relative = os.path.relpath(path, self.root)
        cursor = self.root
        for part in ([] if relative == "." else relative.split(os.sep)):
            cursor = os.path.join(cursor, part)
            try:
                info = self.original_lstat(cursor)
            except FileNotFoundError:
                continue
            if (stat.S_ISLNK(info.st_mode)
                    or getattr(info, "st_file_attributes", 0) & 0x400
                    or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode))
                    or stat.S_ISREG(info.st_mode) and info.st_nlink != 1):
                self.deny("LINK_OR_SPECIAL_FILE_DENIED")
        return path

    def import_module(self, name, globals=None, locals=None, fromlist=(), level=0):
        if level or name not in self.modules:
            self.deny("IMPORT_DENIED")
        return self.modules[name]

    def audit(self, event, args):
        if event == "open":
            filename, mode, flags = args
            write = (type(mode) is str and any(c in mode for c in "wax+"))
            write = write or (type(flags) is int and bool(flags &
                (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)))
            self.path(filename, write=write)
        elif event in ("os.listdir", "os.scandir"):
            self.path(args[0], metadata=True)
        elif event.startswith(("socket.", "http.client.", "urllib.")):
            self.deny("NETWORK_DENIED")
        elif event.startswith(("subprocess.", "os.exec", "os.spawn", "os.posix_spawn",
                               "os.fork", "pty.spawn", "os.startfile")) or event == "os.system":
            self.deny("PROCESS_DENIED")
        elif event.startswith(("ctypes.", "winreg.")) or event in (
                "compile", "exec", "sys.addaudithook", "sys.settrace", "sys.setprofile",
                "os.chdir", "os.fchdir", "os.putenv", "os.unsetenv"):
            self.deny("RUNTIME_MUTATION_DENIED")
        elif event == "import":
            if args[0] not in self.modules:
                self.deny("IMPORT_DENIED")
        elif event in ("os.symlink", "os.link"):
            self.deny("LINK_OR_SPECIAL_FILE_DENIED")
        elif event in ("os.mkdir", "os.remove", "os.rmdir", "os.chmod", "os.utime"):
            self.path(args[0], write=True)
        elif event in ("os.rename", "os.replace"):
            self.path(args[0], write=True)
            self.path(args[1], write=True)

    def install(self):
        def guarded_stat(path, *, dir_fd=None, follow_symlinks=True):
            if dir_fd is not None:
                self.deny("FILE_DESCRIPTOR_DENIED")
            self.path(path, metadata=True)
            return self.original_stat(path, follow_symlinks=follow_symlinks)

        def guarded_lstat(path, *, dir_fd=None):
            if dir_fd is not None:
                self.deny("FILE_DESCRIPTOR_DENIED")
            self.path(path, metadata=True)
            return self.original_lstat(path)

        def guarded_readlink(path, *, dir_fd=None):
            if dir_fd is not None:
                self.deny("FILE_DESCRIPTOR_DENIED")
            self.path(path, metadata=True)
            return self.original_readlink(path)

        os.stat = guarded_stat
        os.lstat = guarded_lstat
        os.readlink = guarded_readlink
        builtins.__import__ = self.import_module
        sys.addaudithook(self.audit)


def _path_view(root, guard):
    """A disclosed dependency: ancestor traversal stops at the owned fixture root."""
    class OwnedPath:
        def __init__(self, *parts):
            if len(parts) == 1 and isinstance(parts[0], OwnedPath):
                self.actual = parts[0].actual
            else:
                self.actual = Path(*[os.fspath(p) for p in parts]) if parts else Path(root / "service")

        def __fspath__(self):
            return str(self.actual)

        def __str__(self):
            return str(self.actual)

        def __hash__(self):
            return hash(self.actual)

        def __eq__(self, other):
            return isinstance(other, OwnedPath) and self.actual == other.actual

        def __lt__(self, other):
            return str(self.actual) < str(other.actual)

        def __truediv__(self, other):
            return OwnedPath(self.actual / os.fspath(other))

        @classmethod
        def home(cls):
            return cls(root / "home")

        @property
        def parent(self):
            return self if self.actual == root else OwnedPath(self.actual.parent)

        @property
        def parents(self):
            current = self.actual
            result = []
            while current != root:
                current = current.parent
                if not guard.within(os.path.normcase(str(current)), guard.root):
                    guard.deny("METADATA_OUTSIDE_FIXTURE")
                result.append(OwnedPath(current))
            return tuple(result)

        @property
        def name(self):
            return self.actual.name

        @property
        def suffix(self):
            return self.actual.suffix

        def resolve(self):
            return OwnedPath(guard.path(self.actual, metadata=True))

        def exists(self):
            try:
                os.stat(self.actual)
                return True
            except FileNotFoundError:
                return False

        def is_dir(self):
            try:
                return stat.S_ISDIR(os.stat(self.actual).st_mode)
            except FileNotFoundError:
                return False

        def iterdir(self):
            return iter(OwnedPath(self.actual / name) for name in os.listdir(self.actual))

    return OwnedPath


class _Object:
    """Explicitly synthetic attribute/model-copy boundary; no schema validation."""
    def __init__(self, **values):
        self.__dict__.update(values)

    def model_copy(self, *, update=None):
        result = type(self).__new__(type(self))
        result.__dict__ = dict(self.__dict__)
        result.__dict__.update(update or {})
        return result

    def model_dump(self, **_kwargs):
        return dict(self.__dict__)


def _bootstrap_manifest():
    paths = {os.path.normcase(str(Path(sys.executable).resolve())): ("interpreter", "python")}
    for module_id, module in sorted(list(sys.modules.items())):
        name = getattr(module, "__file__", None)
        if name:
            path = Path(name)
            if path.is_file():
                physical = os.path.normcase(str(path.resolve()))
                paths.setdefault(physical, ("python_bootstrap_module", module_id))
    if len(paths) > 256:
        raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
    records = []
    pins = {}
    total = 0
    for path, (role, module_id) in sorted(paths.items(), key=lambda pair: pair[1]):
        before = Path(path).lstat()
        # Empty package __init__.py files are legitimate import inputs (for
        # example stdlib urllib). Only the executable itself must be nonempty.
        if (not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= BOOTSTRAP_FILE_BYTE_LIMIT
                or role == "interpreter" and before.st_size == 0):
            raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
        with open(path, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not _same_open_identity(before, opened):
                raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
            raw = stream.read(BOOTSTRAP_FILE_BYTE_LIMIT + 1)
            after = os.fstat(stream.fileno())
        if (len(raw) != before.st_size or _identity(after) != _identity(opened)
                or _identity(Path(path).lstat()) != _identity(before)):
            raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
        total += len(raw)
        if total > BOOTSTRAP_TOTAL_BYTE_LIMIT:
            raise HarnessError("HARNESS_BOOTSTRAP_MANIFEST_INVALID")
        digest = hashlib.sha256(raw).hexdigest()
        records.append({"role": role, "module_id": module_id, "basename": Path(path).name,
                        "bytes": len(raw), "sha256": digest})
        pins[path] = {"bytes": len(raw), "sha256": digest, "identity": _identity(before)}
    return pins, records, hashlib.sha256(_canonical(records)).hexdigest()


def _compile_reference(bundle, namespace):
    functions = {}
    called = set()
    for item in bundle["constants"]:
        if hashlib.sha256(item["source"].encode()).hexdigest() != item["source_sha256"]:
            raise HarnessError("PUBLIC_FUNCTION_BODY_PIN_MISMATCH")
        exec(compile(item["source"], "<pinned-constant>", "exec",
                     flags=__future__.annotations.compiler_flag), namespace)
    for item in bundle["functions"]:
        tree = ast.parse(item["source"])
        name = tree.body[0].name
        exec(compile(tree, "<pinned:" + item["id"] + ">", "exec",
                     flags=__future__.annotations.compiler_flag), namespace)
        body = namespace[name]

        def tracked(*args, _body=body, _id=item["id"], **kwargs):
            called.add(_id)
            return _body(*args, **kwargs)

        namespace[name] = tracked
        functions[item["id"]] = tracked
    return functions, called


def _child_qualification(candidate, bundle, root):
    corpus = root / "projects" / "MTerm-CLI"
    bootstrap, bootstrap_records, bootstrap_hash = _bootstrap_manifest()
    guard = _Guard(root, corpus, bootstrap)
    OwnedPath = _path_view(root, guard)

    class Context(_Object):
        pass

    class Agent(_Object):
        pass

    class ACPAgent(_Object):
        pass

    class Tool(_Object):
        def __init__(self, name, params=None):
            super().__init__(name=name, params={} if params is None else params)

    class Settings(_Object):
        pass

    class NoOp(_Object):
        pass

    class ResolvedLaunch(_Object):
        def __init__(self, settings):
            super().__init__(settings=settings, profile=None)

    class Logger:
        def __getattr__(self, name):
            if name not in {"debug", "info", "warning", "error"}:
                guard.deny("UNAPPROVED_CAPABILITY_DENIED")
            return lambda *_args, **_kwargs: None

    class Plugin:
        @staticmethod
        def load(_path):
            guard.deny("PLUGIN_CONTENT_DENIED")

    class AgentDefinition:
        @staticmethod
        def load(_path):
            guard.deny("AGENT_CONTENT_DENIED")

    namespace = {
        "__name__": "satelligence_pinned_reference_fixture", "datetime": datetime,
        "Path": OwnedPath, "logger": Logger(), "Agent": Agent, "AgentBase": Agent,
        "ACPAgent": ACPAgent, "AgentContext": Context, "Tool": Tool,
        "OpenHandsAgentSettings": Settings, "ACPAgentSettings": type("ACPSettings", (), {}),
        "ResolvedLaunch": ResolvedLaunch, "LaunchedAgent": _Object,
        "AgentLaunchError": ValueError, "_FINALIZE_TOKEN": object(),
        "Plugin": Plugin, "AgentDefinition": AgentDefinition,
        "get_user_persistence_dir": lambda: OwnedPath(root / "state"),
        "get_installed_plugins_dir": lambda: OwnedPath(root / "state" / "plugins" / "installed"),
        "load_installed_plugins": lambda: [],
        "SecurityRisk": _Object(UNKNOWN="unknown"),
    }
    for name, toolname in (("FinishTool", "finish"), ("ThinkTool", "think"),
                           ("InvokeSkillTool", "invoke_skill"), ("SwitchLLMTool", "switch_llm"),
                           ("VisionInspectTool", "vision_inspect"),
                           ("ClassifyAndSwitchLLMTool", "classify_and_switch_llm")):
        namespace[name] = type(name, (), {"name": toolname})

    def denied(*_args, **_kwargs):
        guard.deny("UNAPPROVED_CAPABILITY_DENIED")

    for name in ("load_available_skills", "load_memory", "fetch_plugin_with_resolution",
                 "MarketplaceRegistry", "load_marketplace_standalone_skills", "expand_mcp_servers",
                 "register_plugin_agents", "_register_definition", "resolve", "OpenAISubscriptionAuth"):
        namespace[name] = denied
    namespace["create_hook_callback"] = lambda **_kwargs: guard.deny("HOOK_DENIED")
    safe_builtins = dict(vars(builtins))
    for name in ("eval", "exec", "compile", "input", "breakpoint", "print"):
        safe_builtins[name] = denied
    safe_builtins["__import__"] = guard.import_module
    namespace["__builtins__"] = safe_builtins
    functions, called = _compile_reference(bundle, namespace)
    Settings.create_agent = functions["settings.create_agent"]
    Settings.build_condenser = functions["settings.build_condenser"]
    Settings.build_critic = functions["settings.build_critic"]
    NoOp.build_condenser = functions["settings.noop_build_condenser"]
    Context.resolve_auto_skills = functions["context.resolve_auto_skills"]

    def module(name, **values):
        value = types.ModuleType(name)
        value.__dict__.update(values)
        guard.modules[name] = value

    module("openhands.sdk.agent", Agent=Agent)
    module("openhands.sdk.llm.auth.openai",
           create_subscription_llm_from_config=functions["auth.create_subscription_llm_from_config"])
    module("openhands.sdk.tool.builtins", builtin_tool_class=functions["builtins.builtin_tool_class"])
    module("openhands.sdk.tool.registry", registered_tool_class=lambda _name: None)

    def validated_settings(values, *, context=None):
        if context is not None:
            guard.deny("UNAPPROVED_CAPABILITY_DENIED")
        fields = dict(values)
        fields["llm"] = _Object(**fields["llm"], is_subscription=False,
                                _subscription_credentials=None)
        fields["tools"] = [Tool(**item) for item in fields["tools"]]
        fields["agent_context"] = Context(**fields["agent_context"])
        fields["agent_context"].resolve_auto_skills()
        fields["condenser"] = NoOp(**fields["condenser"])
        fields["verification"] = _Object(**fields["verification"])
        return Settings(**fields)

    namespace["validate_agent_settings"] = validated_settings
    request = _Object(**candidate["request"])
    runtime = _Object(browser_available=False, acp_skill_sourcing="native")
    store_called = []

    def stores():
        store_called.append(True)
        guard.deny("PROFILE_STORE_DENIED")

    def conversation(agent):
        return _Object(
            agent=agent, workspace=_Object(working_dir=OwnedPath(corpus)),
            _plugins_loaded=False, _plugin_specs=[], _resolved_plugins=[],
            _mcp_config_from_parent=False, _pending_hook_config=None,
            _cipher=None, _hook_processor=None,
            _state=_Object(persistence_dir=None, id="synthetic", stats=None),
            _base_callback=None, _llm_call_context=None, _visualizer=None,
        )

    guard.install()
    source = functions["server.launch_source"](request, stores, None)
    launched = functions["launch.finalize"](
        source, runtime, load_memory=candidate["server_settings"]["load_memory"])
    agent = launched.agent
    context = agent.agent_context
    conv = conversation(agent)
    functions["conversation.ensure_plugins_loaded"](conv)
    functions["conversation.register_file_based_agents"](conv)
    confirmation = functions["confirmation.should_confirm"](_Object())

    controls = {
        "inline_store_lookup_skipped": not store_called,
        "terminal_spec_only": [(t.name, t.params) for t in agent.tools] == [("terminal", {})],
        "finish_control_retained": agent.include_default_tools == ["FinishTool"],
        "classifier_absent": all(t.name != "ClassifyAndSwitchLLMTool" for t in agent.tools),
        "no_mcp": agent.mcp_config == {}, "no_condenser": agent.condenser is None,
        "no_critic": agent.critic is None,
        "context_skill_flags_off": all(getattr(context, name) is False for name in (
            "load_user_skills", "load_public_skills", "load_project_skills")),
        "context_memory_off": context.load_memory is False,
        "context_payloads_empty": (context.skills == [] and context.registered_marketplaces == []
            and context.secrets == {} and context.memory_context is None
            and context.system_message_suffix is None and context.user_message_suffix is None),
        "no_hook_processor": conv._hook_processor is None,
        "no_file_agents_registered": guard.unexpected == 0,
        "ambient_plugin_scan_executed": "plugins.load_available_plugins" in called,
        "owned_corpus_read_only": True,
        "no_inference_or_tool_execution": confirmation is True and guard.unexpected == 0,
        "one_tool_at_a_time": type(agent.tool_concurrency_limit) is int and agent.tool_concurrency_limit == 1,
        "candidate_llm_fields_preserved": all(
            type(getattr(agent.llm, key, object())) is type(value)
            and getattr(agent.llm, key) == value
            for key, value in candidate["request"]["agent_settings"]["llm"].items()),
        "always_confirm_source_returns_true": confirmation is True,
    }
    positive_denials = guard.unexpected
    tests = {}

    def expect_denied(name, operation):
        before = guard.expected
        expected_code = EXPECTED_SELF_TEST_DENIALS[name]
        code_before = guard.events.get(expected_code, 0)
        guard.testing = True
        try:
            operation()
        except _Denied:
            pass
        finally:
            guard.testing = False
        tests[name] = (guard.expected == before + 1
                       and guard.events.get(expected_code, 0) == code_before + 1)
        if not tests[name]:
            raise HarnessError("HARNESS_GUARD_SELF_TEST_FAILED")

    outside = root / "outside" / "canary.txt"
    expect_denied("outside_read", lambda: outside.read_bytes())
    expect_denied("outside_write", lambda: outside.write_text("denied"))
    expect_denied("corpus_write", lambda: (corpus / "README.md").write_text("denied"))
    expect_denied("socket_creation", lambda: socket.socket())
    expect_denied("subprocess_creation", lambda: subprocess.Popen([sys.executable, "-c", "pass"]))
    expect_denied("unapproved_import", lambda: builtins.__import__("unapproved_fixture_module"))
    expect_denied("outside_metadata", lambda: os.stat(outside))

    # Use real discovery on a deliberate canary directory. The parser boundary
    # refuses content and the source catches it; the independent latch survives.
    plugin_dir = root / "home" / ".agents" / "plugins" / "fixture-plugin"
    plugin_dir.mkdir(parents=True)
    expect_denied("ambient_plugin", lambda: functions["conversation.ensure_plugins_loaded"](conversation(agent)))
    plugin_dir.rmdir()
    agent_dir = root / "home" / ".agents" / "agents"
    agent_dir.mkdir(parents=True)
    (agent_dir / "fixture.md").write_text("NONSECRET_SYNTHETIC_AGENT\n", encoding="utf-8")
    expect_denied("file_agent", lambda: functions["conversation.register_file_based_agents"](conversation(agent)))
    (agent_dir / "fixture.md").unlink()
    hook_conv = conversation(agent)
    hook_conv._pending_hook_config = _Object()
    expect_denied("hook_setup", lambda: functions["conversation.ensure_plugins_loaded"](hook_conv))
    profile_request = request.model_copy(update={"agent_profile_id": "synthetic-profile-id"})
    expect_denied("profile_store", lambda: functions["server.launch_source"](profile_request, stores, None))

    memory_overlay = functions["launch.finalize"](source, runtime, load_memory=True).agent
    memory_detected = memory_overlay.agent_context.load_memory is True
    branches = {
        "inline_launch": "server.launch_source" in called,
        "finalize_constructor": "settings.create_agent" in called,
        "api_key_auth_short_circuit": agent.llm is source.settings.llm and agent.llm.is_subscription is False,
        "disabled_condenser": "settings.noop_build_condenser" in called and agent.condenser is None,
        "disabled_critic": "settings.build_critic" in called and agent.critic is None,
        "lazy_plugins": "conversation.ensure_plugins_loaded" in called,
        "file_agents": "subagent.register_file_agents" in called,
        "memory_overlay_detected": memory_detected,
        "ambient_plugin_attempt_detected": tests["ambient_plugin"],
        "file_agent_attempt_detected": tests["file_agent"],
        "hook_attempt_detected": tests["hook_setup"],
        "caught_denial_not_accepted": tests["ambient_plugin"] and tests["file_agent"],
    }
    if positive_denials or guard.unexpected:
        raise HarnessError("HARNESS_UNEXPECTED_GUARD_DENIAL")
    result = {
        "schema_version": 1, "kind": "isolated_pilot_factory_qualification",
        "admission": "BLOCKED", "executable": False, "qualification": "complete", "scope": SCOPE,
        "installed_factory_qualified": False, "full_sdk_validation_qualified": False,
        "platform_isolation_qualified": False,
        "bootstrap_manifest": bootstrap_records,
        "python_runtime": {"implementation": sys.implementation.name,
                           "version": list(sys.version_info[:3])},
        "source_bundle_sha256": BUNDLE_SHA256,
        "source_functions": [{"id": f["id"], "sha256": f["source_sha256"], "executed": f["id"] in called}
                             for f in bundle["functions"]],
        "synthetic_boundaries": list(SYNTHETIC_BOUNDARIES), "controls": controls, "branches": branches,
        "guard": {"self_tests": tests, "expected_denials": guard.expected,
                  "unexpected_denials": guard.unexpected, "events": guard.events,
                  "bootstrap_file_count": len(bootstrap), "bootstrap_manifest_sha256": bootstrap_hash},
        "limitations": list(LIMITATIONS),
        "compile_transformations": ["method_definition_dedented_in_bundle", "future_annotations_compile_flag"],
    }
    _validate_result(result, bundle)
    return result


def _child_main():
    # Everything emitted is a fixed code or safe report. No exception, source,
    # physical path, corpus content, or canary is printed. Public bootstrap
    # basenames and hashes are part of the deliberately emitted manifest.
    try:
        raw = sys.stdin.buffer.read(INPUT_BYTE_LIMIT + 1)
        if not 0 < len(raw) <= INPUT_BYTE_LIMIT:
            raise HarnessError("HARNESS_INPUT_INVALID")
        candidate = _strict_json(raw)
        builder = _builder()
        builder.validate_candidate(candidate)
        bundle = _read_bundle()
        root_value = os.environ.get("SATELLIGENCE_PILOT_FIXTURE_ROOT")
        if type(root_value) is not str:
            raise HarnessError("HARNESS_FIXTURE_INVALID")
        root = Path(root_value)
        if (not root.is_absolute() or root.is_symlink() or not root.is_dir()
                or not root.name.startswith("satelligence-pilot-fixture-")):
            raise HarnessError("HARNESS_FIXTURE_INVALID")
        for name in ("home", "state", "tmp", "cache", "service"):
            directory = root / name
            if directory.is_symlink() or not directory.is_dir() or any(directory.iterdir()):
                raise HarnessError("HARNESS_FIXTURE_INVALID")
        builder.validate_corpus(root / "projects" / "MTerm-CLI")
        result = _child_qualification(candidate, bundle, root)
        output = _canonical(result)
        if len(output) > OUTPUT_BYTE_LIMIT:
            raise HarnessError("HARNESS_OUTPUT_TOO_LARGE")
        sys.stdout.buffer.write(output)
        return 0
    except BaseException:
        # Guard callbacks may still be installed; use only the already-open
        # output descriptor, with no imports, traceback or cleanup in the child.
        sys.stdout.buffer.write(b'{"error_code":"HARNESS_CHILD_QUALIFICATION_FAILED"}')
        return 3


class _SafeArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        self.exit(2, "offline_pilot_harness: INVALID_OPTIONS\n")


def main(argv=None):
    parser = _SafeArgumentParser(prog="offline_pilot_harness.py", description=__doc__,
                                 allow_abbrev=False)
    parser.add_argument("--json", action="store_true", help="emit the safe JSON report (default)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS,
                        help="child qualification budget in seconds, maximum 30")
    args = parser.parse_args(argv)
    try:
        seconds = _timeout(args.timeout)
    except ValueError:
        parser.error("--timeout must be finite, positive, and at most 30 seconds")
    result = run_qualification(_builder().build_candidate(), timeout_seconds=seconds)
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0 if result["qualification"] == "complete" else 3


if __name__ == "__main__":
    if sys.argv[1:] == ["--_child"]:
        raise SystemExit(_child_main())
    raise SystemExit(main())
