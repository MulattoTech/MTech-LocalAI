"""Qualify the real application's owned ASGI lifespan and selected auth routes.

Creates one disposable CPU-only container. No network listener, SDK tool run,
model request or live-deployment activation is released by this command.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re

import installed_runtime as base
import server_workspace as workspace


HERE = Path(__file__).resolve().parent
CONTRACT_SHA256 = "b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad"
SCOPE = "installed_application_session_asgi_owned_fixture"
HOST_SCOPE = "installed_application_session_cpu_only"
RESULT = "APPLICATION_SESSION_ASGI_QUALIFIED"
ENTRY_NAME = "application_session_probe.py"
ENTRY_PATH = "/opt/pilot/" + ENTRY_NAME
EXTRA_CONTRACT_NAME = "application-source-pins.json"
STAGES = (
    "preimport_source_and_config", "owned_workspace", "application_import",
    "event_loop_creation", "lifespan_startup", "auth_and_no_message_requests",
    "lifespan_shutdown", "event_loop_cleanup", "imported_module_inventory",
)

LIMITS = {'http_request_seconds': 3,
 'lifespan_phase_seconds': 15,
 'maximum_requests': 24,
 'overall_cooperative_seconds': 60,
 'python_log_bytes': 262144,
 'report_bytes': 131072,
 'request_body_bytes': 16384,
 'response_body_bytes': 65536,
 'response_body_messages': 128,
 'response_header_bytes': 16384,
 'separate_host_deadline_and_cleanup_required': True}

CASE_STATUSES = (('ready_before_startup', 503),
 ('ready_after_startup', 200),
 ('count_missing_header', 401),
 ('count_wrong_header', 401),
 ('count_valid_header', 200),
 ('mint_missing_header', 401),
 ('mint_wrong_header', 401),
 ('mint_valid_header', 204),
 ('count_cookie_only', 401),
 ('create_missing_header', 401),
 ('create_wrong_header', 401),
 ('create_valid_header', 201),
 ('count_after_creation', 200),
 ('workspace_missing_auth', 401),
 ('workspace_wrong_cookie', 401),
 ('workspace_valid_header', 200),
 ('workspace_valid_cookie', 200),
 ('workspace_wrong_header_valid_cookie', 200),
 ('delete_missing_header', 401),
 ('delete_valid_header', 204),
 ('workspace_retained_cookie', 200),
 ('count_retained_header', 200))

CONTROL_KEYS = {'cleanup': {'backend_reaper_absent',
             'backend_runtime_map_empty',
             'backend_session_map_empty',
             'central_renewal_task_cancelled',
             'credential_map_cleared',
             'event_service_closed',
             'local_conversation_closed',
             'local_secret_resolver_removed',
             'normal_sdk_or_interpreter_shutdown_qualified',
             'owned_environment_restored',
             'record_map_cleared',
             'run_executor_released',
             'service_map_cleared',
             'telemetry_stopped',
             'tmux_directory_removed',
             'tool_catalog_unsealed'},
 'configuration': {'actual_cached_config_is_module_config',
                   'browser_disabled',
                   'config_file_contains_no_session_key',
                   'config_file_unchanged',
                   'deferred_init_disabled',
                   'explicit_cipher_none',
                   'fresh_session_key_bound',
                   'idle_eviction_disabled',
                   'lease_disabled',
                   'local_runtime_only',
                   'max_runs_one',
                   'paths_fixed',
                   'preload_disabled',
                   'previous_keys_empty',
                   'retention_disabled',
                   'session_keys_nonempty',
                   'static_files_disabled',
                   'telemetry_exporter_none',
                   'vscode_disabled',
                   'webhooks_empty'},
 'cookie': {'browser_tls_or_proxy_qualified',
            'deletion_attributes_match',
            'deletion_max_age_zero',
            'deletion_value_empty',
            'httponly',
            'max_age_seconds',
            'partitioned',
            'path_matches_expected',
            'retained_cookie_still_accepted',
            'retained_header_still_accepted',
            'samesite_none',
            'secure',
            'server_key_revocation_qualified',
            'value_matches_fresh_key'},
 'event_loop_cleanup': {'all_sdk_threads_or_normal_shutdown_qualified',
                        'async_generators_shutdown_observed',
                        'default_executor_thread_count',
                        'default_executor_threads_observed_joined',
                        'other_asyncio_tasks_absent'},
 'factory': {'agent_not_ready',
             'always_confirm',
             'autotitle_disabled',
             'bash_service_absent',
             'browser_disabled',
             'candidate_llm_retained',
             'central_renewal_task_created',
             'condenser_and_critic_disabled',
             'conversation_id_matches',
             'conversation_lease_lifecycle_qualified',
             'created_new_conversation',
             'empty_owned_secrets_store_present',
             'event_log_empty',
             'explicit_skills_and_context_secrets_empty',
             'final_materialized_tool_map_qualified',
             'finish_only_default_control',
             'goal_task_absent',
             'hook_processor_not_created',
             'idle_eviction_disabled',
             'initial_state_subscription_activity_expected',
             'lease_disabled_by_explicit_configuration',
             'max_iterations_eight',
             'mcp_empty',
             'one_owned_conversation',
             'one_terminal_spec',
             'plugins_not_loaded',
             'provider_not_invoked',
             'real_conversation_service',
             'real_event_service',
             'real_local_conversation',
             'returned_id_matches',
             'run_task_absent',
             'security_analyzer_none',
             'settings_and_secrets_absent',
             'settings_backed_mcp_provider_present',
             'single_concurrent_run',
             'skill_loading_flags_and_memory_disabled',
             'stuck_detection_enabled',
             'tool_concurrency_one',
             'tools_not_initialized',
             'webhooks_empty',
             'workspace_matches_owned_copy'},
 'lifecycle': {'actual_api_lifespan_observed',
               'actual_module_app',
               'dependency_overrides_empty',
               'normal_interpreter_shutdown_qualified',
               'optionals_not_started',
               'real_configured_service',
               'real_local_registry',
               'shutdown_complete',
               'startup_complete'},
 'persistence': {'base_state_json_present',
                 'contents_emitted',
                 'fresh_owned_conversation_only',
                 'meta_json_present'},
 'public_file': {'sha256', 'bytes', 'source_manifest_match'},
 'request_cases': {'id',
                   'passed',
                   'session_dependency_calls',
                   'status',
                   'workspace_dependency_calls'}}

POSITIVE_QUALIFICATIONS = (
    "preimport_source_and_config_qualified", "owned_workspace_verified",
    "actual_module_application_qualified", "asgi_lifespan_startup_qualified",
    "session_header_authentication_qualified", "workspace_cookie_authentication_qualified",
    "no_message_api_creation_qualified", "application_lifespan_cleanup_qualified",
    "event_loop_cleanup_qualified", "in_process_http_routes_qualified",
)
FORBIDDEN_QUALIFICATIONS = (
    "browser_cookie_or_tls_qualified", "public_listener_qualified",
    "conversation_lease_lifecycle_qualified", "full_agent_tool_initialization_qualified",
    "first_message_ambient_paths_qualified", "cumulative_inference_accounting_qualified",
    "normal_interpreter_and_sdk_shutdown_qualified", "model_or_inference_qualified",
    "compiled_canvas_server_qualified", "live_application_admission_qualified",
)
FALSE_CONTROL_FIELDS = {
    "final_materialized_tool_map_qualified", "conversation_lease_lifecycle_qualified",
    "normal_sdk_or_interpreter_shutdown_qualified", "normal_interpreter_shutdown_qualified",
    "contents_emitted", "all_sdk_threads_or_normal_shutdown_qualified",
    "server_key_revocation_qualified", "browser_tls_or_proxy_qualified",
}


def stage_inputs(directory):
    manifest = workspace.stage_inputs(directory)
    contract = base._regular(HERE / "application-session-contract.json", 262144)
    base._require(hashlib.sha256(contract).hexdigest() == CONTRACT_SHA256,
                  "APPLICATION_CONTRACT_PIN_MISMATCH")
    for name, raw in {
        ENTRY_NAME: base._regular(HERE / ENTRY_NAME, 131072),
        EXTRA_CONTRACT_NAME: contract,
    }.items():
        with (directory / name).open("xb") as stream:
            stream.write(raw)
        manifest.append({"name": name, "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()})
    return manifest


def build_plan(input_dir, run_id, image_environment):
    plan = workspace.build_plan(input_dir, run_id, image_environment)
    old_name = plan["name"]
    plan["name"] = "satelligence-b01l-" + run_id
    plan["qualifier"] = "b01l"
    base._require(plan["command"].count(workspace.ENTRY_PATH) == 1
                  and plan["create_args"].count(workspace.ENTRY_PATH) == 1,
                  "APPLICATION_ENTRYPOINT_PLAN_INVALID")
    plan["command"] = [ENTRY_PATH if part == workspace.ENTRY_PATH else part
                       for part in plan["command"]]
    plan["create_args"] = [
        ENTRY_PATH if part == workspace.ENTRY_PATH else
        plan["name"] if part == old_name else
        base.LABEL + "=b01l" if part == base.LABEL + "=b01k" else part
        for part in plan["create_args"]
    ]
    return plan


def _code(value):
    return type(value) is str and re.fullmatch(r"[A-Z][A-Z0-9_]{0,99}", value)


def _digest(value):
    return type(value) is str and base.HEX64.fullmatch(value)


def _count(value, maximum):
    return type(value) is int and 0 <= value <= maximum


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _exact(value, expected):
    """JSON record equality without Python's True==1 / False==0 coercion."""
    if type(value) is not type(expected):
        return False
    if type(expected) is dict:
        return set(value) == set(expected) and all(_exact(value[key], item) for key, item in expected.items())
    if type(expected) is list:
        return len(value) == len(expected) and all(_exact(a, b) for a, b in zip(value, expected))
    return value == expected


def _failure(value):
    if "error_type" in value:
        base._require(type(value["error_type"]) is str
                      and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,99}", value["error_type"]),
                      "APPLICATION_ERROR_INVALID")
    frames = value.get("frames", [])
    base._require(type(frames) is list and len(frames) <= 12,
                  "APPLICATION_ERROR_INVALID")
    for frame in frames:
        base._require(type(frame) is dict
                      and set(frame) == {"module", "file", "function", "line"}
                      and _count(frame["line"], 10000000), "APPLICATION_ERROR_INVALID")
        for key in ("module", "file", "function"):
            base._require(type(frame[key]) is str
                          and re.fullmatch(r"[A-Za-z0-9_.<>-]{1,160}", frame[key]),
                          "APPLICATION_ERROR_INVALID")


def _validate_provenance(application, baseline, stages):
    require = base._require
    provenance = application["provenance"]
    require(type(provenance) is dict and set(provenance) <= {
        "server_source_pins", "application_source_pins", "workspace", "request",
        "imported_modules"}, "APPLICATION_PROVENANCE_INVALID")
    for key, stage in (("server_source_pins", STAGES[0]),
                       ("application_source_pins", STAGES[0]),
                       ("workspace", "owned_workspace"),
                       ("imported_modules", "imported_module_inventory")):
        require((key in provenance) == (stages[stage] == "PASS"),
                "APPLICATION_PROVENANCE_INCONSISTENT")
    contracts = {}
    for filename, digest, limit in (
        ("installed-runtime-contract.json", base.CONTRACT_SHA256, 131072),
        ("server-workspace-contract.json", workspace.CONTRACT_SHA256, 131072),
        ("application-session-contract.json", CONTRACT_SHA256, 262144),
    ):
        raw = base._regular(HERE / filename, limit)
        require(hashlib.sha256(raw).hexdigest() == digest,
                "APPLICATION_CONTRACT_PIN_MISMATCH")
        contracts[filename] = base._json(raw)
    for key, filename, digest, expected_count, expected_bytes in (
        ("server_source_pins", "server-workspace-contract.json",
         workspace.CONTRACT_SHA256, 13, 4378339),
        ("application_source_pins", "application-session-contract.json",
         CONTRACT_SHA256, 73, 3686003),
    ):
        if key not in provenance:
            continue
        contract = contracts[filename]
        records = [{field: item[field] for field in ("path", "bytes", "sha256")}
                   for item in contract["files"]]
        expected = {"contract_sha256": digest, "matched_files": expected_count,
                    "matched_bytes": expected_bytes,
                    "manifest_sha256": hashlib.sha256(_canonical(records)).hexdigest()}
        if key == "server_source_pins":
            expected.update(files=records, full_native_library_closure_qualified=False)
        else:
            expected.update(installed_versions=contract["required_distribution_versions"],
                            complete_import_closure_qualified=False)
        require(_exact(provenance[key], expected), "APPLICATION_SOURCE_PINS_INVALID")
    candidate_raw = base._regular(
        HERE.parent / "agent-canvas" / "offline-pilot-candidate-20261120.json", 16384)
    require(hashlib.sha256(candidate_raw).hexdigest() == base.CANDIDATE_SHA256,
            "CANDIDATE_PIN_MISMATCH")
    candidate = base._json(candidate_raw)
    if "workspace" in provenance:
        files = {item["path"]: {key: item[key] for key in ("path", "bytes", "sha256")}
                 for item in candidate["corpus"]["files"]}
        for name, raw in {
            ".git/HEAD": b"ref: refs/heads/pilot\n",
            ".git/config": b"[core]\n\trepositoryformatversion = 0\n\tbare = false\n",
        }.items():
            files[name] = {"path": name, "bytes": len(raw),
                           "sha256": hashlib.sha256(raw).hexdigest()}
        records = [files[name] for name in sorted(files)]
        expected = {"files": records,
                    "directories": [".git", ".git/objects", ".git/refs", ".git/refs/heads", "docs"],
                    "manifest_sha256": hashlib.sha256(_canonical(records)).hexdigest(),
                    "public_corpus_files": 4, "git_metadata_files": 2,
                    "source_checkout_or_private_state_copied": False,
                    "git_commits_or_remotes_created": False}
        require(_exact(provenance["workspace"], expected), "APPLICATION_WORKSPACE_INVALID")
    if "request" in provenance:
        request = candidate["request"]
        request["workspace"]["working_dir"] = "/pilot/workspace"
        require(_exact(provenance["request"], {
            "base_candidate_sha256": base.CANDIDATE_SHA256,
            "derived_request_sha256": hashlib.sha256(_canonical(request)).hexdigest(),
            "changed_fields": ["workspace.working_dir"], "conversation_id_preserved": True}),
            "APPLICATION_REQUEST_INVALID")
    if stages["auth_and_no_message_requests"] == "PASS":
        require("request" in provenance, "APPLICATION_REQUEST_MISSING")
    if "imported_modules" in provenance:
        inventory = provenance["imported_modules"]
        keys = {"file_backed_module_count", "unique_hashed_files", "hashed_bytes", "manifest_sha256",
                "new_sdk_server_tools_modules", "other_module_records_emitted",
                "native_library_and_frozen_module_closure_qualified", "normal_site_and_pth_startup_executed",
                "baseline_module_records_retained"}
        require(type(inventory) is dict and set(inventory) == keys
                and _count(inventory["file_backed_module_count"], 20000)
                and _count(inventory["unique_hashed_files"], 8000)
                and _count(inventory["hashed_bytes"], 536870912)
                and _digest(inventory["manifest_sha256"])
                and inventory["other_module_records_emitted"] is False
                and inventory["native_library_and_frozen_module_closure_qualified"] is False
                and inventory["normal_site_and_pth_startup_executed"] is False
                and inventory["baseline_module_records_retained"] is True
                and type(inventory["new_sdk_server_tools_modules"]) is list
                and len(inventory["new_sdk_server_tools_modules"]) <= 700,
                "APPLICATION_MODULES_INVALID")
        existing = {item["module"] for item in baseline["provenance"]["imported_modules"]
                    ["sdk_server_tools_modules"]}
        pins = {item["path"]: item for contract in contracts.values() for item in contract["files"]}
        new_names = set()
        for item in inventory["new_sdk_server_tools_modules"]:
            require(type(item) is dict and set(item) == {"module", "origin", "bytes", "sha256"}
                    and type(item["module"]) is str
                    and re.fullmatch(r"openhands\.(?:sdk|agent_server|tools)(?:\.[A-Za-z0-9_.-]+)?", item["module"])
                    and item["module"] not in existing | new_names and type(item["origin"]) is str
                    and item["origin"].startswith("site-packages/openhands/")
                    and ".." not in item["origin"].split("/") and "\\" not in item["origin"]
                    and len(item["origin"]) <= 512 and _count(item["bytes"], 67108864)
                    and _digest(item["sha256"]), "APPLICATION_MODULES_INVALID")
            pin = pins.get("/usr/local/lib/python3.13/" + item["origin"])
            if pin is not None:
                require(item["bytes"] == pin["bytes"] and item["sha256"] == pin["sha256"],
                        "APPLICATION_MODULE_PIN_MISMATCH")
            new_names.add(item["module"])
        require({"openhands.agent_server.api", "openhands.agent_server.auth_router",
                 "openhands.agent_server.dependencies", "openhands.agent_server.conversation_service",
                 "openhands.agent_server.event_service"} <= existing | new_names,
                "APPLICATION_CORE_MODULES_MISSING")
    return candidate


def _case_dependency_counts(case_id):
    if case_id.startswith("ready_"):
        return (0, 0)
    return (0, 1) if case_id.startswith("workspace_") else (1, 0)


def _validate_controls(application, stages, candidate):
    require = base._require
    controls = application["controls"]
    require(type(controls) is dict and set(controls) <= set(CONTROL_KEYS),
            "APPLICATION_CONTROLS_INVALID")
    for key, value in controls.items():
        if key == "request_cases":
            require(type(value) is list and len(value) <= len(CASE_STATUSES),
                    "APPLICATION_REQUEST_CASES_INVALID")
            for item, (case_id, expected_status) in zip(value, CASE_STATUSES):
                require(type(item) is dict and set(item) == set(CONTROL_KEYS[key])
                        and item["id"] == case_id and type(item["status"]) is int
                        and 200 <= item["status"] <= 599 and type(item["passed"]) is bool
                        and _count(item["session_dependency_calls"], 24)
                        and _count(item["workspace_dependency_calls"], 24),
                        "APPLICATION_REQUEST_CASES_INVALID")
                if item["passed"]:
                    require(item["status"] == expected_status
                            and (item["session_dependency_calls"], item["workspace_dependency_calls"])
                            == _case_dependency_counts(case_id),
                            "APPLICATION_REQUEST_CASE_INCONSISTENT")
            if stages["auth_and_no_message_requests"] == "PASS":
                require(len(value) == len(CASE_STATUSES) and all(item["passed"] for item in value),
                        "APPLICATION_REQUEST_CASES_INCOMPLETE")
            continue
        require(type(value) is dict and set(value) == set(CONTROL_KEYS[key]),
                "APPLICATION_CONTROLS_INVALID")
        if key == "public_file":
            member = next(item for item in candidate["corpus"]["files"] if item["path"] == "AGENTS.md")
            require(_exact(value, {"bytes": member["bytes"], "sha256": member["sha256"],
                                  "source_manifest_match": True}), "APPLICATION_PUBLIC_FILE_INVALID")
            continue
        numeric = {"default_executor_thread_count"} if key == "event_loop_cleanup" else (
            {"max_age_seconds"} if key == "cookie" else set())
        require(all(type(v) is bool for name, v in value.items() if name not in numeric)
                and all(value[name] is False for name in set(value) & FALSE_CONTROL_FIELDS),
                "APPLICATION_CONTROL_TYPES_INVALID")
        if key == "event_loop_cleanup":
            require(_count(value["default_executor_thread_count"], 64),
                    "APPLICATION_LOOP_CLEANUP_INVALID")
        if key == "cookie":
            require(type(value["max_age_seconds"]) is int and value["max_age_seconds"] == 315360000,
                    "APPLICATION_COOKIE_LIFETIME_INVALID")
        completed_stage = {
            "configuration": "application_import", "lifecycle": "lifespan_shutdown",
            "factory": "auth_and_no_message_requests", "persistence": "auth_and_no_message_requests",
            "cookie": "auth_and_no_message_requests", "cleanup": "lifespan_shutdown",
            "event_loop_cleanup": "event_loop_cleanup",
        }[key]
        if stages[completed_stage] == "PASS":
            require(all(v is True for name, v in value.items()
                        if name not in numeric | FALSE_CONTROL_FIELDS),
                    "APPLICATION_POLICY_READBACK_INVALID")
    for stage, required in (
        ("application_import", {"configuration", "lifecycle"}),
        ("lifespan_startup", {"lifecycle"}),
        ("auth_and_no_message_requests", {"request_cases", "cookie", "factory", "persistence", "public_file"}),
        ("lifespan_shutdown", {"lifecycle", "cleanup"}),
        ("event_loop_cleanup", {"event_loop_cleanup"}),
    ):
        if stages[stage] == "PASS":
            require(required <= set(controls), "APPLICATION_CONTROLS_MISSING")
    lifecycle = controls.get("lifecycle", {})
    if stages["application_import"] == "PASS":
        require(lifecycle.get("actual_module_app") is True
                and lifecycle.get("dependency_overrides_empty") is True,
                "APPLICATION_IMPORT_READBACK_INVALID")
    if stages["lifespan_startup"] == "PASS":
        require(lifecycle.get("startup_complete") is True
                and lifecycle.get("actual_api_lifespan_observed") is True
                and lifecycle.get("real_configured_service") is True
                and lifecycle.get("real_local_registry") is True,
                "APPLICATION_STARTUP_READBACK_INVALID")


def _validate_guard(application, stages):
    require = base._require
    guard = application["guard"]
    require(type(guard) is dict and set(guard) == {
        "unexpected_denials", "counts", "denied_process_attempts", "git_validation",
        "asyncio_self_pipe", "application_methods_stubbed_to_success", "python_interception_is_os_sandbox",
        "all_subprocess_internals_intercepted", "tmux_cleanup", "display_discovery",
        "browser_logging_environment", "dependency_calls",
        "request_count", "raw_http_values_emitted"}
        and type(guard["counts"]) is dict and len(guard["counts"]) <= 100
        and all(_code(k) and type(v) is int and 0 < v <= 100000 for k, v in guard["counts"].items())
        and type(guard["unexpected_denials"]) is int
        and guard["unexpected_denials"] == sum(guard["counts"].values())
        and all(guard[key] is False for key in (
            "application_methods_stubbed_to_success", "python_interception_is_os_sandbox",
            "all_subprocess_internals_intercepted", "raw_http_values_emitted")),
        "APPLICATION_GUARD_INVALID")
    attempts = guard["denied_process_attempts"]
    require(type(attempts) is list and len(attempts) <= 16,
            "APPLICATION_PROCESS_DIAGNOSTIC_INVALID")
    for attempt in attempts:
        require(type(attempt) is dict and set(attempt) == {"executable_basename", "classification"}
                and attempt["executable_basename"] in {"git", "python", "python3", "python3.13", "sh", "bash",
                    "uname", "ldconfig", "node", "other"}
                and attempt["classification"] in {"git_version", "git_init", "other_process"},
                "APPLICATION_PROCESS_DIAGNOSTIC_INVALID")
    git = guard["git_validation"]
    git_flags = {"source_verified", "binary_verified", "environment_rechecked",
                 "expected_output_observed", "completed", "window_closed"}
    require(type(git) is dict and set(git) == git_flags | {"validation_calls", "process_attempts", "returncode"}
            and all(type(git[k]) is bool for k in git_flags)
            and _count(git["validation_calls"], 1) and _count(git["process_attempts"], 1)
            and git["process_attempts"] <= git["validation_calls"]
            and (git["returncode"] is None or type(git["returncode"]) is int and git["returncode"] == 0),
            "APPLICATION_GIT_OBSERVATION_INVALID")
    if git["completed"]:
        require(all(git[k] for k in git_flags) and git["validation_calls"] == git["process_attempts"] == 1
                and git["returncode"] == 0, "APPLICATION_GIT_OBSERVATION_INVALID")
    pipe = guard["asyncio_self_pipe"]
    pipe_flags = {"source_verified", "socket_pair_observed", "closed_or_never_opened", "window_closed", "completed"}
    pipe_limits = {"loop_creations": 1, "raw_socketpair_attempts": 1, "socket_creation_attempts": 2,
                   "wakeup_send_attempts": 256, "wakeup_bytes_sent": 256,
                   "wakeup_read_attempts": 512, "wakeup_bytes_received": 256}
    require(type(pipe) is dict and set(pipe) == pipe_flags | set(pipe_limits)
            and all(type(pipe[k]) is bool for k in pipe_flags)
            and all(_count(pipe[k], limit) for k, limit in pipe_limits.items())
            and pipe["wakeup_bytes_received"] <= pipe["wakeup_bytes_sent"] <= pipe["wakeup_send_attempts"],
            "APPLICATION_SELF_PIPE_INVALID")
    if pipe["completed"]:
        require(all(pipe[k] for k in pipe_flags) and pipe["loop_creations"] == pipe["raw_socketpair_attempts"] == 1
                and pipe["socket_creation_attempts"] == 2, "APPLICATION_SELF_PIPE_INVALID")
    tmux = guard["tmux_cleanup"]
    tmux_flags = {"source_verified", "binary_verified", "posix_spawn_source_verified",
                  "version_result_valid", "list_result_expected_absence",
                  "session_list_empty", "fresh_socket_directory", "socket_absent_after",
                  "temporary_directory_removed", "completed", "window_closed", "new_sessions_requested",
                  "raw_results_emitted"}
    require(type(tmux) is dict and set(tmux) == tmux_flags | {
        "cleanup_calls", "version_queries", "list_queries", "posix_spawn_attempts",
        "posix_spawn_children_observed", "subprocess_deadline_policy"}
        and all(type(tmux[key]) is bool for key in tmux_flags)
        and all(_count(tmux[key], 1) for key in ("cleanup_calls", "version_queries", "list_queries"))
        and _count(tmux["posix_spawn_attempts"], 2)
        and _count(tmux["posix_spawn_children_observed"], 2)
        and tmux["posix_spawn_children_observed"] <= tmux["posix_spawn_attempts"]
            <= tmux["version_queries"] + tmux["list_queries"]
        and tmux["new_sessions_requested"] is False and tmux["raw_results_emitted"] is False
        and tmux["subprocess_deadline_policy"] == "shared_probe_and_host_deadlines",
        "APPLICATION_TMUX_OBSERVATION_INVALID")
    if tmux["completed"]:
        require(all(tmux[key] for key in tmux_flags - {
                    "new_sessions_requested", "raw_results_emitted", "temporary_directory_removed"})
                and tmux["cleanup_calls"] == tmux["version_queries"] == tmux["list_queries"] == 1,
                "APPLICATION_TMUX_OBSERVATION_INVALID")
        require(tmux["posix_spawn_attempts"] == tmux["posix_spawn_children_observed"] == 2,
                "APPLICATION_TMUX_OBSERVATION_INVALID")
    display = guard["display_discovery"]
    display_flags = {"source_verified", "binary_verified", "loader_cache_verified",
                     "display_environment_absent", "display_device_and_socket_roots_absent",
                     "devnull_handles_closed", "no_monitor_result_observed", "completed", "window_closed"}
    display_false = {"raw_library_output_emitted", "native_ffi_calls_intercepted",
                     "gpu_or_browser_execution_qualified"}
    display_query_counts = {"library_lookup_calls", "ldconfig_queries", "ldconfig_results_observed",
                            "posix_spawn_attempts", "posix_spawn_children_observed",
                            "devnull_open_attempts", "stdout_read_attempts"}
    require(type(display) is dict and set(display) == display_flags | display_false | display_query_counts | {
                "display_probe_calls", "drm_absent_open_attempts", "stdout_bytes_observed",
                "stdout_limit_bytes_per_query"}
            and all(type(display[key]) is bool for key in display_flags)
            and all(display[key] is False for key in display_false)
            and all(_count(display[key], 5) for key in display_query_counts)
            and _count(display["display_probe_calls"], 1)
            and _count(display["drm_absent_open_attempts"], 16)
            and _count(display["stdout_bytes_observed"], 327685)
            and type(display["stdout_limit_bytes_per_query"]) is int
            and display["stdout_limit_bytes_per_query"] == 65536
            and display["ldconfig_results_observed"] <= display["ldconfig_queries"]
                <= display["library_lookup_calls"]
            and display["posix_spawn_children_observed"] <= display["posix_spawn_attempts"]
                <= display["ldconfig_queries"]
            and display["stdout_read_attempts"] <= display["ldconfig_queries"]
            and display["devnull_open_attempts"] <= display["library_lookup_calls"],
            "APPLICATION_DISPLAY_OBSERVATION_INVALID")
    if display["completed"]:
        require(all(display[key] for key in display_flags)
                and display["display_probe_calls"] == 1
                and display["drm_absent_open_attempts"] == 16
                and display["library_lookup_calls"] >= 1
                and all(display[key] == display["library_lookup_calls"] for key in display_query_counts)
                and display["stdout_bytes_observed"] <= display["ldconfig_queries"] * 65536,
                "APPLICATION_DISPLAY_OBSERVATION_INVALID")
    logging_environment = guard["browser_logging_environment"]
    logging_flags = {"source_verified", "final_values_verified", "owned_values_removed",
                     "completed", "window_closed"}
    logging_limits = {"module_import_calls": 1, "configure_calls": 1, "expected_writes_observed": 4}
    require(type(logging_environment) is dict
            and set(logging_environment) == logging_flags | set(logging_limits)
            and all(type(logging_environment[key]) is bool for key in logging_flags)
            and all(_count(logging_environment[key], limit) for key, limit in logging_limits.items())
            and logging_environment["configure_calls"] <= logging_environment["module_import_calls"]
            and (logging_environment["expected_writes_observed"] == 0
                 or logging_environment["module_import_calls"] == 1),
            "APPLICATION_BROWSER_LOGGING_OBSERVATION_INVALID")
    if logging_environment["completed"]:
        require(all(logging_environment[key] for key in logging_flags)
                and all(logging_environment[key] == limit for key, limit in logging_limits.items()),
                "APPLICATION_BROWSER_LOGGING_OBSERVATION_INVALID")
    calls = guard["dependency_calls"]
    require(type(calls) is dict and set(calls) == {"session", "workspace", "mint", "delete"}
            and all(_count(value, 24) for value in calls.values())
            and _count(guard["request_count"], 24), "APPLICATION_DEPENDENCY_COUNTS_INVALID")
    cases = application["controls"].get("request_cases", [])
    require(guard["request_count"] >= len(cases)
            and calls["session"] >= sum(item["session_dependency_calls"] for item in cases)
            and calls["workspace"] >= sum(item["workspace_dependency_calls"] for item in cases),
            "APPLICATION_DEPENDENCY_COUNTS_INCONSISTENT")
    if stages["auth_and_no_message_requests"] == "PASS":
        require(guard["request_count"] == 22
                and calls == {"session": 14, "workspace": 6, "mint": 1, "delete": 1},
                "APPLICATION_DEPENDENCY_COUNTS_INCONSISTENT")


def _validate_capture(application, baseline):
    require = base._require
    capture = application["captured_output"]
    require(type(capture) is dict and set(capture) == {"observed_bytes", "hashed_prefix_bytes", "sha256",
            "overflow", "raw_content_emitted", "scope"}
            and capture["raw_content_emitted"] is False
            and capture["scope"] == "python_stdout_and_stderr_streams"
            and type(capture["overflow"]) is bool and _count(capture["observed_bytes"], 2147483647)
            and _count(capture["hashed_prefix_bytes"], 262144) and _digest(capture["sha256"]),
            "APPLICATION_CAPTURE_INVALID")
    previous = baseline["captured_output"]
    require(previous["hashed_prefix_bytes"] == min(previous["observed_bytes"], 262144)
            and previous["overflow"] is (previous["observed_bytes"] > 262144),
            "APPLICATION_BASELINE_CAPTURE_INCONSISTENT")
    remaining = max(0, 262144 - previous["observed_bytes"])
    require(capture["hashed_prefix_bytes"] == min(capture["observed_bytes"], remaining)
            and capture["overflow"] is (capture["observed_bytes"] > remaining),
            "APPLICATION_COMBINED_CAPTURE_INCONSISTENT")
    for observed in (previous, capture):
        if observed["hashed_prefix_bytes"] == 0:
            require(observed["sha256"] == hashlib.sha256(b"").hexdigest(),
                    "APPLICATION_CAPTURE_DIGEST_INVALID")


def validate_probe_report(report, manifest):
    require = base._require
    require(type(report) is dict and type(report.get("completed")) is bool,
            "APPLICATION_REPORT_INVALID")
    if not report["completed"]:
        return base.validate_probe_report(report)
    require(set(report) == {"schema_version", "scope", "admission", "activation_released",
                            "completed", "baseline", "application", "elapsed_ms", "error_code"}
            and type(report["schema_version"]) is int and report["schema_version"] == 1
            and report["scope"] == SCOPE and report["admission"] == "BLOCKED"
            and report["activation_released"] is False, "APPLICATION_REPORT_FIELDS_INVALID")
    baseline = base.validate_probe_report(report["baseline"])
    require(baseline.get("completed") is True, "APPLICATION_BASELINE_INCOMPLETE")
    require(type(manifest) is list and len(manifest) == 7
            and all(type(item) is dict and set(item) == {"name", "bytes", "sha256"}
                    and type(item["name"]) is str and _count(item["bytes"], 262144)
                    and _digest(item["sha256"]) for item in manifest),
            "APPLICATION_MANIFEST_INVALID")
    staged = {item["name"]: item for item in manifest}
    require(set(staged) == {"candidate.json", "public-source-pins.json",
                           "installed_runtime_probe.py", "server_workspace_probe.py",
                           "server-source-pins.json", ENTRY_NAME, EXTRA_CONTRACT_NAME},
            "APPLICATION_MANIFEST_INVALID")
    require(staged["candidate.json"]["sha256"] == base.CANDIDATE_SHA256
            and staged["public-source-pins.json"]["sha256"] == base.CONTRACT_SHA256
            and staged["server-source-pins.json"]["sha256"] == workspace.CONTRACT_SHA256
            and staged[EXTRA_CONTRACT_NAME]["sha256"] == CONTRACT_SHA256,
            "APPLICATION_INPUT_BINDING_MISMATCH")
    application = report["application"]
    require(type(application) is dict and set(application) == {
        "contract_sha256", "entry_source", "stages", "qualifications", "controls", "provenance",
        "guard", "captured_output", "limits", "elapsed_ms", "error_code"}, "APPLICATION_FIELDS_INVALID")
    require(application["contract_sha256"] == CONTRACT_SHA256,
            "APPLICATION_CONTRACT_BINDING_MISMATCH")
    require(_exact(application["entry_source"], {
        "origin": "probe/application_session_probe.py", "bytes": staged[ENTRY_NAME]["bytes"],
        "sha256": staged[ENTRY_NAME]["sha256"], "identity_verified_by_host_not_process": True}),
        "APPLICATION_ENTRY_BINDING_MISMATCH")
    require(report["error_code"] == application["error_code"]
            and (application["error_code"] is None or _code(application["error_code"])),
            "APPLICATION_ERROR_INVALID")
    require(type(report["elapsed_ms"]) in (int, float) and math.isfinite(report["elapsed_ms"])
            and 0 <= baseline["elapsed_ms"] <= report["elapsed_ms"] <= 180000
            and type(application["elapsed_ms"]) in (int, float)
            and application["elapsed_ms"] == report["elapsed_ms"], "APPLICATION_TIME_INVALID")
    limits = application["limits"]
    require(type(limits) is dict and limits == LIMITS
            and limits["separate_host_deadline_and_cleanup_required"] is True
            and all(type(limits[key]) in (int, float) and math.isfinite(limits[key])
                    for key in ("overall_cooperative_seconds", "http_request_seconds", "lifespan_phase_seconds"))
            and all(type(limits[key]) is int for key in set(LIMITS) - {
                "overall_cooperative_seconds", "http_request_seconds", "lifespan_phase_seconds",
                "separate_host_deadline_and_cleanup_required"}), "APPLICATION_LIMITS_INVALID")
    require(type(application["stages"]) is list and len(application["stages"]) == len(STAGES)
            and [item.get("name") if type(item) is dict else None for item in application["stages"]]
            == list(STAGES), "APPLICATION_STAGES_INVALID")
    stages = {}
    for item in application["stages"]:
        require({"name", "status", "code"} <= set(item)
                <= {"name", "status", "code", "error_type", "frames"}
                and item["status"] in ("PASS", "FAILED", "REFUSED", "NOT_RUN") and _code(item["code"])
                and (item["status"] != "PASS" or item["code"] == "COMPLETED"),
                "APPLICATION_STAGES_INVALID")
        _failure(item)
        stages[item["name"]] = item["status"]
    qualified = application["qualifications"]
    require(type(qualified) is dict and set(qualified)
            == set(POSITIVE_QUALIFICATIONS) | set(FORBIDDEN_QUALIFICATIONS)
            and all(type(value) is bool for value in qualified.values())
            and all(qualified[key] is False for key in FORBIDDEN_QUALIFICATIONS),
            "APPLICATION_QUALIFICATIONS_INVALID")
    for key, stage in zip(POSITIVE_QUALIFICATIONS[:3], STAGES[:3]):
        require(qualified[key] is (stages[stage] == "PASS"),
                "APPLICATION_PREREQUISITES_INCONSISTENT")
    if stages["owned_workspace"] == "PASS" or stages["application_import"] == "PASS":
        require(baseline["error_code"] is None
                and baseline["qualifications"]["direct_local_conversation_qualified"] is True
                and stages[STAGES[0]] == "PASS", "APPLICATION_BASELINE_UNQUALIFIED")
    if stages["application_import"] == "PASS":
        require(stages["owned_workspace"] == "PASS", "APPLICATION_PREREQUISITES_INCONSISTENT")
    candidate = _validate_provenance(application, baseline, stages)
    _validate_controls(application, stages, candidate)
    _validate_guard(application, stages)
    _validate_capture(application, baseline)
    final_flags = POSITIVE_QUALIFICATIONS[3:]
    if any(qualified[key] for key in final_flags):
        guard = application["guard"]
        require(all(qualified[key] for key in POSITIVE_QUALIFICATIONS)
                and application["error_code"] is None and baseline["error_code"] is None
                and baseline["qualifications"]["direct_local_conversation_qualified"] is True
                and all(stages[name] == "PASS" for name in STAGES)
                and set(application["controls"]) == set(CONTROL_KEYS)
                and guard["unexpected_denials"] == 0 and guard["denied_process_attempts"] == []
                and all(guard[key]["completed"] is True for key in
                        ("git_validation", "asyncio_self_pipe", "tmux_cleanup", "display_discovery",
                         "browser_logging_environment"))
                and application["captured_output"]["overflow"] is False
                and baseline["captured_output"]["overflow"] is False
                and report["elapsed_ms"] <= 60000, "APPLICATION_SUCCESS_INCONSISTENT")
    if application["error_code"] is None:
        require(all(qualified[key] for key in final_flags), "APPLICATION_SUCCESS_MISSING")
    require(len(_canonical(report)) <= 131072, "APPLICATION_REPORT_TOO_LARGE")
    return report


def probe_succeeded(report):
    return (report.get("completed") is True and report.get("error_code") is None
            and report.get("application", {}).get("qualifications", {}).get(
                "in_process_http_routes_qualified") is True)


RECIPE = base.QualificationRecipe(
    scope=HOST_SCOPE, stage_inputs=stage_inputs, build_plan=build_plan,
    validate_probe_report=validate_probe_report,
    probe_succeeded=probe_succeeded, qualified_result=RESULT,
)


def run_qualification(*, timeout_seconds=120.0, runner=base.bounded_command):
    return base.run_qualification(timeout_seconds=timeout_seconds, runner=runner,
                                  _recipe=RECIPE)


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise base.QualificationError("INVALID_ARGUMENTS")


def main(argv=None):
    try:
        parser = SafeArgumentParser(prog="application_session", allow_abbrev=False)
        parser.add_argument("--json", action="store_true", required=True)
        parser.parse_args(argv)
        report = run_qualification()
    except Exception as exc:
        report = {"schema_version": 1, "admission": "BLOCKED",
                  "activation_released": False, "completed": False,
                  "error_code": exc.code if isinstance(exc, base.QualificationError)
                  else "QUALIFICATION_FAILED"}
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report.get("completed") and report.get("cleanup_confirmed") else 3


if __name__ == "__main__":
    raise SystemExit(main())
