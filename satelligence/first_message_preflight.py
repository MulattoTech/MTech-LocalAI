"""SAT-B01m: bounded, source-only first-message / tool-loading preflight.

This program does not import the pinned SDK, start Canvas, connect to Docker,
initialize tools, submit a message, or send an LLM request. It verifies exactly
eight previously copied public image-source files against a fixed hash manifest.
Only the fixed nonsecret structural findings may be printed.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import stat

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CONTRACT = HERE / "first-message-source-contract-20261120.json"
CONTRACT_SHA256 = "f61efc62c4643c4e778b7f950afbecfd30219301e0855a882362cd4f8cfda584"
SOURCE_DIR = ROOT / ".state" / "b01m-source-inspection"
SHA64 = re.compile(r"[0-9a-f]{64}\Z")
MAX_SOURCE_BYTES = 200_000
FILE_NAMES = (
    "agent.py", "base.py", "local_conversation.py", "registry.py",
    "defaults.py", "__init__.py", "event_service.py", "conversation_service.py",
)
ROLE_METHODS = {
    "sdk_agent_base": ("AgentBase", "_initialize"),
    "sdk_local_conversation": (
        "LocalConversation", "_ensure_plugins_loaded",
        "_register_file_based_agents", "_ensure_agent_ready",
        "_should_initialize_agent_on_send_message", "send_message", "_run",
    ),
    "sdk_tool_registry": (None, "resolve_tool"),
    "server_event_service": ("EventService", "send_message"),
    "server_conversation_service": ("ConversationService", "_create_conversation"),
}
STAGES = (
    "snapshot_identity",
    "exact_image_source_hashes",
    "regular_message_eager_initialization",
    "ambient_discovery_and_hook_paths",
    "effective_tool_map_dependency_path",
    "initial_message_run_dependency",
    "no_runtime_activities",
)


class PreflightError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def require(condition, code):
    if not condition:
        raise PreflightError(code)


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def read_exact(path: Path, *, cap: int):
    before = os.lstat(path)
    require(stat.S_ISREG(before.st_mode) and not stat.S_ISLNK(before.st_mode)
            and before.st_nlink == 1 and 0 <= before.st_size <= cap,
            "SOURCE_NOT_SINGLE_REGULAR_FILE")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        opened = os.fstat(fd)
        require((opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns)
                == (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns),
                "SOURCE_IDENTITY_CHANGED")
        with os.fdopen(os.dup(fd), "rb", closefd=True) as stream:
            raw = stream.read(cap + 1)
        after = os.lstat(path)
        require((after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
                == (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                and len(raw) == before.st_size, "SOURCE_CHANGED_DURING_READ")
        return raw
    finally:
        os.close(fd)


def method(tree, cls, name):
    if cls is None:
        candidates = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                      and node.name == name]
    else:
        classes = [node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == cls]
        require(len(classes) == 1, "SOURCE_CLASS_MISSING")
        candidates = [node for node in classes[0].body
                      if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name]
    require(len(candidates) == 1, "SOURCE_METHOD_MISSING")
    return candidates[0]


def calls(node):
    result = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute):
                result.append((f.attr, n.lineno))
            elif isinstance(f, ast.Name):
                result.append((f.id, n.lineno))
    return result


def call_line(node, name):
    matches = [lineno for callee, lineno in calls(node) if callee == name]
    require(matches, "REQUIRED_CALL_MISSING")
    return min(matches)


def analyze(trees):
    findings = {}
    conv = trees["sdk_local_conversation"]
    context = method(conv, "LocalConversation", "_ensure_plugins_loaded")
    ambient = ("load_available_plugins", "load_available_skills", "load_memory",
               "create_hook_callback", "run_session_start")
    findings["ambient_paths"] = {key: call_line(context, key) for key in ambient}
    file_agents = method(conv, "LocalConversation", "_register_file_based_agents")
    findings["file_agent_registration"] = call_line(file_agents, "register_file_agents")

    ready = method(conv, "LocalConversation", "_ensure_agent_ready")
    required = ("_ensure_plugins_loaded", "_register_file_based_agents",
                "_initialize", "_runtime_mcp_tools_for_agent", "add_runtime_tools",
                "init_state", "get_all_llms")
    findings["initialization"] = {key: call_line(ready, key) for key in required}
    require(findings["initialization"]["_ensure_plugins_loaded"]
            < findings["initialization"]["_register_file_based_agents"]
            < findings["initialization"]["_initialize"], "INITIALIZATION_ORDER_CHANGED")

    regular = method(conv, "LocalConversation", "_should_initialize_agent_on_send_message")
    regular_returns = [x.value for x in ast.walk(regular) if isinstance(x, ast.Return)]
    require(len(regular_returns) == 1 and isinstance(regular_returns[0], ast.UnaryOp)
            and isinstance(regular_returns[0].op, ast.Not)
            and isinstance(regular_returns[0].operand, ast.Call)
            and isinstance(regular_returns[0].operand.func, ast.Name)
            and regular_returns[0].operand.func.id == "isinstance",
            "REGULAR_AGENT_EAGER_RULE_CHANGED")

    send = method(conv, "LocalConversation", "send_message")
    eager_line = call_line(send, "_ensure_agent_ready")
    event_line = call_line(send, "_on_event")
    require(eager_line < event_line
            and call_line(send, "_should_initialize_agent_on_send_message") < eager_line,
            "SEND_MESSAGE_SIDE_EFFECT_ORDER_CHANGED")
    findings["send_message"] = {"eager_initialize_line": eager_line, "persist_event_line": event_line}

    agent = method(trees["sdk_agent_base"], "AgentBase", "_initialize")
    required_tools = ("ThreadPoolExecutor", "submit", "vision_is_active",
                      "has_vision_profile_available", "create")
    findings["tool_initialization"] = {key: call_line(agent, key) for key in required_tools}
    require(call_line(agent, "submit") < call_line(agent, "create")
            and isinstance(agent, ast.FunctionDef), "TOOL_RESOLUTION_ORDER_CHANGED")
    names = {x.id for x in ast.walk(agent) if isinstance(x, ast.Name)}
    require({"BUILT_IN_TOOL_CLASSES", "InvokeSkillTool", "VisionInspectTool", "resolve_tool"} <= names,
            "BUILTIN_TOOL_CAPABILITIES_CHANGED")

    registry = method(trees["sdk_tool_registry"], None, "resolve_tool")
    findings["registry_resolution"] = {key: call_line(registry, key)
        for key in ("builtin_tool_class", "_resolver_from_subclass")}
    server_send = method(trees["server_event_service"], "EventService", "send_message")
    findings["event_service"] = {key: call_line(server_send, key)
        for key in ("run_in_executor", "run")}
    require(findings["event_service"]["run_in_executor"]
            < findings["event_service"]["run"], "RUN_DISPATCH_ORDER_CHANGED")
    # Presence of a run=False path does not prevent initialization. The actual
    # server delegates to LocalConversation.send_message before testing run.
    create = method(trees["server_conversation_service"], "ConversationService", "_create_conversation")
    call_line(create, "_launch_prepared_conversation")
    launch = method(trees["server_conversation_service"], "ConversationService", "_launch_prepared_conversation")
    findings["initial_server_message"] = {key: call_line(launch, key)
        for key in ("send_message", "run")}
    require(findings["initial_server_message"]["send_message"]
            < findings["initial_server_message"]["run"], "INITIAL_RUN_DISPATCH_ORDER_CHANGED")
    run = method(conv, "LocalConversation", "_run")
    findings["run"] = {key: call_line(run, key) for key in ("_ensure_agent_ready", "step")}
    require(findings["run"]["_ensure_agent_ready"] < findings["run"]["step"],
            "AGENT_STEP_SEQUENCE_CHANGED")
    return findings


def load_contract():
    raw = read_exact(CONTRACT, cap=16_384)
    require(hashlib.sha256(raw).hexdigest() == CONTRACT_SHA256,
            "SOURCE_CONTRACT_HASH_CHANGED")
    try:
        manifest = json.loads(raw)
    except (UnicodeDecodeError, ValueError) as exc:
        raise PreflightError("INVALID_SOURCE_CONTRACT") from exc
    require(isinstance(manifest, dict) and manifest.get("schema_version") == 1
            and manifest.get("scope") == "static_exact_source_boundary_only"
            and manifest.get("runtime_admission") == "BLOCKED"
            and manifest.get("execution_authorized") is False
            and manifest.get("model_requests_authorized") is False
            and manifest.get("ready_for_unattended_coding") is False
            and manifest.get("derived_from_parent") ==
            "9cddd29b7904958ceaa4393925698e6af589d12e"
            and manifest.get("image_id") ==
            "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1",
            "SOURCE_CONTRACT_IDENTITY_INVALID")
    files = manifest.get("files")
    require(type(files) is list and len(files) == len(FILE_NAMES)
            and sorted(item.get("snapshot_leaf") for item in files if type(item) is dict)
            == sorted(FILE_NAMES)
            and len({item["role"] for item in files}) == len(FILE_NAMES),
            "SOURCE_CONTRACT_FILES_INVALID")
    return files


def run_preflight(*, source_dir=SOURCE_DIR):
    files = load_contract()
    require(isinstance(source_dir, Path) and source_dir.absolute().is_dir()
            and not source_dir.is_symlink(), "SOURCE_DIRECTORY_INVALID")
    require(set(path.name for path in source_dir.iterdir()) == set(FILE_NAMES),
            "SOURCE_SET_CHANGED")
    trees, sources = {}, []
    for item in files:
        leaf = item["snapshot_leaf"]
        require(type(item.get("role")) is str and type(item.get("path")) is str
                and item["path"].startswith("/usr/local/lib/python3.13/site-packages/openhands/")
                and item["path"].endswith("/"+leaf)
                and type(item.get("bytes")) is int
                and 0 < item["bytes"] <= MAX_SOURCE_BYTES
                and type(item.get("sha256")) is str
                and SHA64.fullmatch(item["sha256"]), "SOURCE_ENTRY_INVALID")
        raw = read_exact(source_dir / leaf, cap=MAX_SOURCE_BYTES)
        digest = hashlib.sha256(raw).hexdigest()
        require(len(raw) == item["bytes"] and digest == item["sha256"],
                "SOURCE_SNAPSHOT_HASH_CHANGED")
        try:
            tree = ast.parse(raw, filename=leaf)
        except (SyntaxError, UnicodeDecodeError) as exc:
            raise PreflightError("SOURCE_AST_INVALID") from exc
        trees[item["role"]] = tree
        sources.append({"role": item["role"], "bytes": len(raw), "sha256": digest})
    findings = analyze(trees)
    return {
        "schema_version": 1, "milestone": "SAT-B01m", "scope": "source_only_preflight",
        "source_files_verified": len(sources), "source_hashes": sources,
        "observed_structural_call_paths": findings,
        "stages": {stage: True for stage in STAGES},
        "installed_runtime_executed": False, "sdk_tool_executed": False,
        "model_requests": 0, "application_listener_started": False,
        "runtime_admission": "BLOCKED",
        "actual_tool_map_qualified": False,
        "first_message_runtime_qualified": False,
        "inference_budget_qualified": False,
        "gate_3_qualified": False, "ready_for_unattended_coding": False,
        "next": "Owned no-inference first-message/tool-initialization trial with OS, source and effect guards; do not authorize a run or tool execution from this source preflight.",
    }


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise PreflightError("INVALID_ARGUMENTS")


def main(argv=None):
    try:
        parser = SafeArgumentParser(prog="first_message_preflight", allow_abbrev=False)
        parser.add_argument("--json", action="store_true", required=True)
        parser.parse_args(argv)
        report = run_preflight()
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
        return 0
    except (PreflightError, OSError, TypeError, KeyError, ValueError) as exc:
        code = exc.code if isinstance(exc, PreflightError) else "PREFLIGHT_FAILED"
        print(json.dumps({"schema_version": 1, "milestone": "SAT-B01m",
                          "runtime_admission": "BLOCKED", "completed": False,
                          "error_code": code, "ready_for_unattended_coding": False},
                         sort_keys=True))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
