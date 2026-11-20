"""Build a fixed public offline pilot fixture, never a runnable launch request.

This module uses only the standard library. It imports no application package,
reads no environment or private state when building, and has no submit/start
operation. Corpus helpers accept only an already created, empty owned directory
from the harness. They are not exposed as command-line path options.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys


REFERENCE_BUNDLE_SHA256 = "acbd33ec409e5e3a8a1225c070215e81796fb28ed7003cd1d77696f9b4e824b0"
CORPUS_PATH = Path(__file__).with_name("pilot-task-corpus.json")
CORPUS_SHA256 = "3a765e82021c46253d0a7259effd9f48488e8876866feb09038338ba88eef307"
SPEC_SHA256 = "910f9be1a324eed6d726280aacf56697e62eaa960a1aa03f017f0693066f141f"
CORPUS_BYTE_LIMIT = 128 * 1024
FIXTURE_CONVERSATION_ID = "00000000-0000-4000-8000-000000000001"
TASK_COMMIT = "15dd5de8387507774f6471e4b34d108a492393dc"
CORPUS_FILES = (
    ("AGENTS.md", 5783, "90c21b15d0aaebb27003b6196d642eb6f40d30505c33abf28f8a193ed535f226"),
    ("docs/OWNER_AUTHORIZATION.md", 4331, "dc9af35a0eb2cd4933721d9cc4b4a1aeeca2ba8bf71ec32381df95064c2e003a"),
    ("README.md", 17123, "85828daafc970b269e0d8194fdd582115b79a780a6f83dcef3a771dcf13a81bd"),
    ("docs/TESTING.md", 27167, "8213709309891922c45c595d8a1e98000fdbab35365f46ca2cffe31a0a04a40c"),
)


class PilotValidationError(ValueError):
    """Only fixed public codes are exposed; never include rejected values."""


def build_candidate():
    """Return an independent deterministic test object from public constants.

    The UUID is a fixed synthetic identity, not a future live conversation ID.
    The server authentication dependency is intentionally unresolved. No caller
    can pass settings, paths, profile selectors, environment, or private data.
    """
    roots = {
        "home": "/pilot/home", "persistence": "/pilot/state",
        "working_directory": "/projects/MTerm-CLI", "process_cwd": "/pilot/service",
        "temporary": "/pilot/tmp", "cache": "/pilot/cache",
        "conversations": "/pilot/state/conversations",
        "bash_events": "/pilot/state/bash-events",
        "worktrees": "/pilot/state/worktrees",
    }
    llm = {
        "model": "openai/mtech-local",
        "base_url": "http://host.docker.internal:1234/v1",
        "api_key": "local-llm",  # Existing public local-provider placeholder.
        "auth_type": "api_key", "provider_connection_id": None,
        "subscription_vendor": None, "api_version": None,
        "aws_access_key_id": None, "aws_secret_access_key": None,
        "aws_session_token": None, "aws_region_name": None,
        "aws_profile_name": None, "aws_role_name": None,
        "aws_session_name": None, "aws_bedrock_runtime_endpoint": None,
        "openrouter_site_url": "", "openrouter_app_name": "",
        "api_mode": "chat", "num_retries": 0,
        "retry_multiplier": 8.0, "retry_min_wait": 8, "retry_max_wait": 64,
        "timeout": 180, "stream_idle_timeout": 180.0,
        "max_input_tokens": 24576, "max_output_tokens": 4096,
        "max_message_chars": 8000, "temperature": 0,
        "top_p": None, "top_k": None, "seed": None,
        "model_canonical_name": None,
        "capability_overrides": {
            "supports_reasoning_effort": True, "supports_sampling_params": True,
        },
        "extra_headers": {}, "litellm_extra_body": {},
        "input_cost_per_token": None, "output_cost_per_token": None,
        "ollama_base_url": None, "stream": False, "drop_params": True,
        "disable_vision": True, "disable_stop_word": False,
        "caching_prompt": False, "log_completions": False,
        "log_completions_folder": "/pilot/state/completions",
        "custom_tokenizer": None, "native_tool_calling": True,
        "force_string_serializer": None, "inline_image_urls": False,
        "reasoning_effort": "low", "reasoning_summary": None,
        "enable_encrypted_reasoning": False, "prompt_cache_retention": None,
        "extended_thinking_budget": None, "usage_id": "sat-b01i-offline-fixture",
        "fallback_strategy": None, "retry_listener": None,
    }
    agent_settings = {
        "schema_version": 10, "agent_kind": "openhands", "agent": "CodeActAgent",
        "llm": llm, "tools": [{"name": "terminal", "params": {}}],
        "tool_concurrency_limit": 1,
        "enable_classify_and_switch_llm_tool": False,
        "active_meta_profile": None, "meta_profile": None, "meta_profile_llms": {},
        "mcp_config": {}, "persona": None,
        "agent_context": {
            "skills": [], "system_message_suffix": None, "user_message_suffix": None,
            "load_user_skills": False, "load_public_skills": False,
            "load_project_skills": False, "load_memory": False,
            "marketplace_path": None, "registered_marketplaces": [],
            "memory_context": None, "disabled_skills": [], "secrets": {},
            "current_datetime": None,
        },
        "condenser": {"condenser_kind": "no_op", "enabled": False},
        "verification": {
            "critic_enabled": False, "critic_mode": "finish_and_message",
            "enable_iterative_refinement": False, "critic_threshold": 0.6,
            "max_refinement_iterations": 1, "critic_server_url": None,
            "critic_model_name": None, "critic_api_key": None,
        },
    }
    request = {
        "workspace": {"kind": "LocalWorkspace", "working_dir": roots["working_directory"]},
        "worktree": False, "worktree_options": None,
        "conversation_id": FIXTURE_CONVERSATION_ID, "parent_conversation_id": None,
        "confirmation_policy": {"kind": "AlwaysConfirm"}, "security_analyzer": None,
        "initial_message": None, "max_iterations": 8, "stuck_detection": True,
        "secrets": {}, "secrets_encrypted": False, "tool_module_qualnames": {},
        "client_tools": [], "agent_launch_additions": None, "agent_definitions": [],
        "plugins": [], "hook_config": None, "tags": {}, "user_id": None,
        "observability_metadata": {}, "observability_tags": [],
        "observability_span_name": "conversation", "observability_parent_span_context": None,
        "autotitle": False, "title_llm_profile": None, "prompt": None,
        "agent_settings": agent_settings, "agent_profile_id": None, "agent": None,
        "max_budget_per_run": None, "conversation_runtime": "local", "container": None,
    }
    return {
        "schema_version": 1, "candidate_id": "sat-b01i-offline-pilot-fixture-v1",
        "purpose": "offline_reference_function_fixture", "admission": "BLOCKED",
        "executable": False, "activation_released": False,
        "installed_factory_qualified": False,
        "identity": {
            "kind": "fixed_synthetic_fixture_never_submit",
            "conversation_id": FIXTURE_CONVERSATION_ID,
            "runtime_id": None, "model_instance_id": None,
            "fresh_live_identity_required": True,
            "session_authentication": "UNRESOLVED_FRESH_PRIVATE_MATERIAL_REQUIRED",
        },
        "provenance": {
            "specification_sha256": SPEC_SHA256,
            "published_parent": "25b287b9265fd712ae9c0534098ae7720b31a7cb",
            "parent_tree": "56b1bc022479d9da019f0bd7c951e699e9212b46",
            "reference_source_commit": "504a88cab0fb48ee5226238ad7b8f1d865fa84a8",
            "reference_bundle_sha256": REFERENCE_BUNDLE_SHA256,
            "task_corpus_bundle_sha256": CORPUS_SHA256,
            "installed_source_binding_verified": False,
        },
        "request": request, "roots": roots,
        "environment": {
            "HOME": roots["home"], "OH_PERSISTENCE_DIR": roots["persistence"],
            "XDG_CACHE_HOME": roots["cache"], "TMPDIR": roots["temporary"],
            "TMP": roots["temporary"], "TEMP": roots["temporary"],
        },
        "server": {
            "conversation_runtime": "local", "conversation_runtime_selectable": False,
            "conversations_path": roots["conversations"],
            "workspace_path": roots["working_directory"],
            "conversation_worktree_root": roots["worktrees"],
            "bash_events_dir": roots["bash_events"],
            "webhooks": [], "registered_marketplaces": [],
            "enable_browser": False, "enable_vscode": False,
            "max_concurrent_runs": 1, "preload_tools": False,
            "telemetry": {"exporter": "none"},
        },
        "server_settings": {"load_memory": False},
        "resources": {
            "cpus": 2, "memory_bytes": 4294967296, "pids": 256,
            "nonroot": True, "read_only_task_input": True,
            "cap_drop": ["ALL"], "privileged": False, "docker_socket": False,
            "restart": "no", "platform_enforcement_qualified": False,
        },
        "budgets": {
            "attempts": 1, "conversations": 1, "inference_slots": 1,
            "maximum_cumulative_agent_iterations": 8,
            "maximum_total_inference_requests": 10,
            "maximum_external_read_approvals": 4,
            "maximum_total_tool_or_control_approvals": 6,
            "maximum_output_tokens_per_request": 4096,
            "maximum_active_seconds": 900, "cleanup_reserve_seconds": 300,
            "aggregate_generated_token_ceiling": None,
            "automatic_retry": False, "enforcement_qualified": False,
        },
        "corpus": {
            "source_repository": "MulattoTech/MTerm-CLI", "source_commit": TASK_COMMIT,
            "kind": "source_derived_four_file_readonly_fixture_not_a_full_checkout",
            "logical_root": roots["working_directory"], "total_file_bytes": 54404,
            "files": [{"path": p, "bytes": n, "sha256": h} for p, n, h in CORPUS_FILES],
            "prompt": "agent-canvas/prompts/PILOT_CORPUS_READONLY.md",
            "original_checkout_mounted": False,
            "model_task_submitted": False,
        },
    }


def _exact(actual, expected):
    # Walk the bounded expected tree, not arbitrary caller recursion. Exact
    # builtin types reject bool/int equivalence and active container subclasses.
    if type(actual) is not type(expected):
        raise PilotValidationError("PILOT_CANDIDATE_MISMATCH")
    if isinstance(expected, dict):
        if len(actual) != len(expected) or any(type(k) is not str for k in actual):
            raise PilotValidationError("PILOT_CANDIDATE_MISMATCH")
        for key, value in expected.items():
            if key not in actual:
                raise PilotValidationError("PILOT_CANDIDATE_MISMATCH")
            _exact(actual[key], value)
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise PilotValidationError("PILOT_CANDIDATE_MISMATCH")
        for a, b in zip(actual, expected):
            _exact(a, b)
    elif actual != expected:
        raise PilotValidationError("PILOT_CANDIDATE_MISMATCH")


def validate_candidate(candidate):
    """Refuse any drift from this fixed offline fixture, without coercion."""
    _exact(candidate, build_candidate())


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            getattr(info, "st_file_attributes", 0))


def _not_reparse(info):
    return not (getattr(info, "st_file_attributes", 0)
                & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def _regular(info):
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and _not_reparse(info)


def _same_open_identity(before, opened):
    if sys.platform != "win32":
        return _identity(before) == _identity(opened)
    # Python3.12 Windows lstat/fstat can expose different ctime meanings.
    shared = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns")
    if any(getattr(before, k) != getattr(opened, k) for k in shared):
        return False
    a, b = getattr(before, "st_birthtime_ns", None), getattr(opened, "st_birthtime_ns", None)
    return a is None or b is None or a == b


def _read_pinned(path, limit, digest):
    try:
        before = path.lstat()
        if not _regular(before) or not 0 < before.st_size <= limit:
            raise PilotValidationError("PILOT_CORPUS_FILE_UNQUALIFIED")
        flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
        flags |= getattr(os, "O_NONBLOCK", 0)
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            if not _regular(opened) or not _same_open_identity(before, opened):
                raise PilotValidationError("PILOT_CORPUS_FILE_CHANGED")
            raw = stream.read(limit + 1)
            after = os.fstat(stream.fileno())
        if (len(raw) != before.st_size or _identity(after) != _identity(opened)
                or _identity(path.lstat()) != _identity(before)):
            raise PilotValidationError("PILOT_CORPUS_FILE_CHANGED")
        if hashlib.sha256(raw).hexdigest() != digest:
            raise PilotValidationError("PILOT_CORPUS_PIN_MISMATCH")
        return raw
    except (OSError, ValueError) as exc:
        if isinstance(exc, PilotValidationError):
            raise
        raise PilotValidationError("PILOT_CORPUS_UNAVAILABLE") from None


def _owned_root(root):
    root = Path(root).absolute()
    try:
        for path in (root, *root.parents):
            info = path.lstat()
            if not stat.S_ISDIR(info.st_mode) or not _not_reparse(info):
                raise PilotValidationError("PILOT_CORPUS_ROOT_UNQUALIFIED")
            if (path / ".git").exists() or (path / ".git").is_symlink():
                raise PilotValidationError("PILOT_CORPUS_GIT_ANCESTOR")
        if os.name != "nt" and root.stat().st_uid != os.geteuid():
            raise PilotValidationError("PILOT_CORPUS_ROOT_UNQUALIFIED")
        return root
    except OSError:
        raise PilotValidationError("PILOT_CORPUS_ROOT_UNAVAILABLE") from None


def materialize_corpus(root):
    """Write the four pinned public files into an existing empty owned fixture.

    Caller owns creation and cleanup of the outer temporary directory. This
    function never creates that root, follows a leaf link, overwrites a file, or
    cleans up an arbitrary supplied path. Read-only bits supplement the child
    guard; they are not a qualified OS isolation boundary.
    """
    root = _owned_root(root)
    try:
        if any(root.iterdir()):
            raise PilotValidationError("PILOT_CORPUS_ROOT_NOT_EMPTY")
        bundle = json.loads(_read_pinned(CORPUS_PATH, CORPUS_BYTE_LIMIT, CORPUS_SHA256))
        rows = bundle["files"]
        if (bundle["source_commit"] != TASK_COMMIT
                or [(x["path"], x["bytes"], x["sha256"]) for x in rows] != list(CORPUS_FILES)):
            raise PilotValidationError("PILOT_CORPUS_MANIFEST_MISMATCH")
        payloads = []
        for row in rows:
            raw = row["content"].encode("utf-8", "strict")
            blob = b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
            if (len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]
                    or hashlib.sha1(blob).hexdigest() != row["git_blob_sha1"]):
                raise PilotValidationError("PILOT_CORPUS_MEMBER_MISMATCH")
            payloads.append((root / row["path"], raw))
        (root / "docs").mkdir()
        for path, raw in payloads:
            with path.open("xb") as stream:
                stream.write(raw)
            path.chmod(0o444)
        validate_corpus(root)
    except (OSError, UnicodeError, KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, PilotValidationError):
            raise
        raise PilotValidationError("PILOT_CORPUS_CONSTRUCTION_FAILED") from None


def validate_corpus(root):
    """Verify the exact four-file fixture without reading any original checkout."""
    root = _owned_root(root)
    try:
        if sorted(p.name for p in root.iterdir()) != ["AGENTS.md", "README.md", "docs"]:
            raise PilotValidationError("PILOT_CORPUS_LAYOUT_MISMATCH")
        docs = root / "docs"
        info = docs.lstat()
        if not stat.S_ISDIR(info.st_mode) or not _not_reparse(info):
            raise PilotValidationError("PILOT_CORPUS_ROOT_UNQUALIFIED")
        if sorted(p.name for p in docs.iterdir()) != ["OWNER_AUTHORIZATION.md", "TESTING.md"]:
            raise PilotValidationError("PILOT_CORPUS_LAYOUT_MISMATCH")
        for path, size, digest in CORPUS_FILES:
            member = root / path
            info = member.lstat()
            if info.st_mode & 0o222:
                raise PilotValidationError("PILOT_CORPUS_WRITABLE")
            if len(_read_pinned(member, size, digest)) != size:
                raise PilotValidationError("PILOT_CORPUS_MEMBER_MISMATCH")
    except OSError:
        raise PilotValidationError("PILOT_CORPUS_UNAVAILABLE") from None


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, _message):
        # Rejected options can contain private paths or values. Never echo them.
        self.exit(2, "Invalid arguments. Use --help.\n")


def main(argv=None):
    parser = _ArgumentParser(prog="offline_pilot_builder.py", description=__doc__,
                             allow_abbrev=False)
    parser.add_argument("--json", action="store_true", required=True,
                        help="Emit the fixed public offline fixture to stdout.")
    parser.parse_args(argv)
    candidate = build_candidate()
    validate_candidate(candidate)
    print(json.dumps(candidate, sort_keys=True, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
