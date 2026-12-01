"""Qualify a real empty ConversationService in one owned CPU-only container.

The public corpus remains read-only. The probe prepares a separate disposable
workspace and exercises only the installed service factory and explicit close.
No HTTP application, listener, model request, tool execution or admission is
released. The B01j launcher remains independently invokable with its own scope.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re

import installed_runtime as base


HERE = Path(__file__).resolve().parent
CONTRACT_SHA256 = "0e4ed3cddb8e418ea19ab5b3079df14c71b474c4cb9faf74b326590cb3aa2bd8"
SCOPE = "installed_no_message_server_factory_owned_workspace"
HOST_SCOPE = "installed_server_factory_cpu_only"
RESULT = "SERVER_FACTORY_NO_MESSAGE_QUALIFIED"
ENTRY_NAME = "server_workspace_probe.py"
ENTRY_PATH = "/opt/pilot/" + ENTRY_NAME
EXTRA_CONTRACT_NAME = "server-source-pins.json"


def stage_inputs(directory):
    manifest = base._stage_inputs(directory)
    contract = base._regular(HERE / "server-workspace-contract.json", 131072)
    base._require(hashlib.sha256(contract).hexdigest() == CONTRACT_SHA256,
                  "SERVER_CONTRACT_PIN_MISMATCH")
    files = {
        ENTRY_NAME: base._regular(HERE / ENTRY_NAME, 131072),
        EXTRA_CONTRACT_NAME: contract,
    }
    for name, raw in files.items():
        with (directory / name).open("xb") as stream:
            stream.write(raw)
        manifest.append({"name": name, "bytes": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()})
    return manifest


def build_plan(input_dir, run_id, image_environment):
    plan = base.build_plan(input_dir, run_id, image_environment)
    old_name = plan["name"]
    plan["name"] = "satelligence-b01k-" + run_id
    plan["qualifier"] = "b01k"
    old_entry = "/opt/pilot/installed_runtime_probe.py"
    base._require(plan["command"].count(old_entry) == 1
                  and plan["create_args"].count(old_entry) == 1,
                  "SERVER_ENTRYPOINT_PLAN_INVALID")
    plan["command"] = [ENTRY_PATH if part == old_entry else part
                       for part in plan["command"]]
    plan["create_args"] = [
        ENTRY_PATH if part == old_entry else
        plan["name"] if part == old_name else
        base.LABEL + "=b01k" if part == base.LABEL + "=b01j" else part
        for part in plan["create_args"]
    ]
    # Set the fresh cache location before the entry module imports socket or
    # other non-frozen standard-library sources. -B prevents cache writes.
    # The original B01j command is unchanged by this fixed recipe extension.
    for arguments in (plan["command"], plan["create_args"]):
        position = arguments.index(ENTRY_PATH)
        arguments[position:position] = ["-X", "pycache_prefix=/pilot/cache/pyc"]
    return plan


def validate_probe_report(report, manifest):
    """Accept only bounded, source-bound evidence; a partial result stays partial."""
    require = base._require
    def code(value):
        return type(value) is str and re.fullmatch(r"[A-Z][A-Z0-9_]{0,99}", value)
    def digest(value):
        return type(value) is str and base.HEX64.fullmatch(value)
    def count(value, maximum):
        return type(value) is int and 0 <= value <= maximum
    def canonical(value):
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False).encode("ascii")
    def failure(value):
        if "error_type" in value:
            require(type(value["error_type"]) is str
                    and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,99}", value["error_type"]),
                    "SERVER_ERROR_INVALID")
        frames = value.get("frames", [])
        require(type(frames) is list and len(frames) <= 12, "SERVER_ERROR_INVALID")
        for frame in frames:
            require(type(frame) is dict and set(frame) == {"module", "file", "function", "line"}
                    and count(frame["line"], 10000000), "SERVER_ERROR_INVALID")
            for key in ("module", "file", "function"):
                require(type(frame[key]) is str
                        and re.fullmatch(r"[A-Za-z0-9_.<>-]{1,160}", frame[key]),
                        "SERVER_ERROR_INVALID")
    require(type(report) is dict and type(report.get("completed")) is bool,
            "SERVER_REPORT_INVALID")
    if not report["completed"]:
        # Fatal envelopes carry the same bounded public codes as the baseline.
        return base.validate_probe_report(report)
    require(set(report) == {"schema_version", "scope", "admission", "activation_released",
                            "completed", "baseline", "server", "elapsed_ms", "error_code"}
            and type(report["schema_version"]) is int and report["schema_version"] == 1
            and report["scope"] == SCOPE and report["admission"] == "BLOCKED"
            and report["activation_released"] is False, "SERVER_REPORT_FIELDS_INVALID")
    baseline = base.validate_probe_report(report["baseline"])
    require(baseline.get("completed") is True, "SERVER_BASELINE_INCOMPLETE")
    require(type(manifest) is list and len(manifest) == 5
            and all(type(item) is dict and set(item) == {"name", "bytes", "sha256"}
                    and type(item["name"]) is str and count(item["bytes"], 262144)
                    and digest(item["sha256"]) for item in manifest), "SERVER_MANIFEST_INVALID")
    staged = {item["name"]: item for item in manifest}
    require(set(staged) == {"candidate.json", "public-source-pins.json", "installed_runtime_probe.py",
                           ENTRY_NAME, EXTRA_CONTRACT_NAME}, "SERVER_MANIFEST_INVALID")
    require(staged["candidate.json"]["sha256"] == base.CANDIDATE_SHA256
            and staged["public-source-pins.json"]["sha256"] == base.CONTRACT_SHA256
            and staged[EXTRA_CONTRACT_NAME]["sha256"] == CONTRACT_SHA256,
            "SERVER_INPUT_BINDING_MISMATCH")
    server = report["server"]
    require(type(server) is dict and set(server) == {
        "contract_sha256", "entry_source", "stages", "qualifications", "controls", "provenance",
        "guard", "captured_output", "limits", "elapsed_ms", "error_code"}, "SERVER_FIELDS_INVALID")
    require(server["contract_sha256"] == CONTRACT_SHA256, "SERVER_CONTRACT_BINDING_MISMATCH")
    entry = server["entry_source"]
    require(type(entry) is dict and entry == {
        "origin": "probe/server_workspace_probe.py", "bytes": staged[ENTRY_NAME]["bytes"],
        "sha256": staged[ENTRY_NAME]["sha256"], "identity_verified_by_host_not_process": True},
        "SERVER_ENTRY_BINDING_MISMATCH")
    require(report["error_code"] == server["error_code"]
            and (server["error_code"] is None or code(server["error_code"])), "SERVER_ERROR_INVALID")
    require(type(report["elapsed_ms"]) in (int, float) and math.isfinite(report["elapsed_ms"])
            and 0 <= baseline["elapsed_ms"] <= report["elapsed_ms"] <= 180000
            and type(server["elapsed_ms"]) in (int, float)
            and server["elapsed_ms"] == report["elapsed_ms"], "SERVER_TIME_INVALID")
    require(server["limits"] == {"overall_cooperative_seconds": 60.0, "report_bytes": 131072,
            "python_log_bytes": 262144, "separate_host_deadline_and_cleanup_required": True},
            "SERVER_LIMITS_INVALID")
    names = ("extra_source_pins", "owned_workspace", "server_imports", "derived_request",
             "event_loop_creation", "server_factory", "server_cleanup", "event_loop_cleanup",
             "imported_module_inventory")
    require(type(server["stages"]) is list and len(server["stages"]) == len(names)
            and [item.get("name") if type(item) is dict else None for item in server["stages"]]
            == list(names), "SERVER_STAGES_INVALID")
    stages = {}
    for item in server["stages"]:
        require({"name", "status", "code"} <= set(item) <= {"name", "status", "code", "error_type", "frames"}
                and item["status"] in ("PASS", "FAILED", "REFUSED", "NOT_RUN") and code(item["code"])
                and (item["status"] != "PASS" or item["code"] == "COMPLETED"), "SERVER_STAGES_INVALID")
        failure(item)
        stages[item["name"]] = item["status"]
    mapping = {"extra_source_pins_matched": "extra_source_pins", "owned_workspace_verified": "owned_workspace",
               "derived_request_validated": "derived_request",
               "no_message_service_factory_qualified": "server_factory",
               "service_cleanup_qualified": "server_cleanup",
               "event_loop_cleanup_qualified": "event_loop_cleanup"}
    forbidden = {"full_fastapi_application_qualified", "http_authentication_qualified",
                 "conversation_lease_lifecycle_qualified", "full_agent_tool_initialization_qualified",
                 "first_message_ambient_paths_qualified", "normal_interpreter_and_sdk_shutdown_qualified",
                 "model_or_inference_qualified", "compiled_canvas_server_qualified",
                 "live_application_admission_qualified"}
    qualified = server["qualifications"]
    require(type(qualified) is dict and set(qualified) == set(mapping) | forbidden
            and all(type(v) is bool for v in qualified.values())
            and all(qualified[key] is False for key in forbidden), "SERVER_QUALIFICATIONS_INVALID")
    for key, stage in mapping.items():
        if qualified[key]:
            require(baseline["qualifications"]["direct_local_conversation_qualified"] is True
                    and baseline["error_code"] is None
                    and all(stages[name] == "PASS" for name in names[:names.index(stage) + 1]),
                    "SERVER_QUALIFICATIONS_INCONSISTENT")

    contract_raw = base._regular(HERE / "server-workspace-contract.json", 131072)
    require(hashlib.sha256(contract_raw).hexdigest() == CONTRACT_SHA256, "SERVER_CONTRACT_PIN_MISMATCH")
    contract = base._json(contract_raw)
    candidate_raw = base._regular(HERE.parent / "agent-canvas" / "offline-pilot-candidate-20261120.json", 16384)
    require(hashlib.sha256(candidate_raw).hexdigest() == base.CANDIDATE_SHA256, "CANDIDATE_PIN_MISMATCH")
    candidate = base._json(candidate_raw)
    provenance = server["provenance"]
    require(type(provenance) is dict and set(provenance) <= {
        "extra_source_pins", "workspace", "request", "imported_modules"}, "SERVER_PROVENANCE_INVALID")
    for key, stage in (("extra_source_pins", "extra_source_pins"), ("workspace", "owned_workspace"),
                       ("request", "derived_request"), ("imported_modules", "imported_module_inventory")):
        require((key in provenance) == (stages[stage] == "PASS"), "SERVER_PROVENANCE_INCONSISTENT")
    if "extra_source_pins" in provenance:
        records = [{key: item[key] for key in ("path", "bytes", "sha256")} for item in contract["files"]]
        expected = {"contract_sha256": CONTRACT_SHA256, "matched_files": 13, "matched_bytes": 4378339,
                    "manifest_sha256": hashlib.sha256(canonical(records)).hexdigest(),
                    "files": records, "full_native_library_closure_qualified": False}
        require(provenance["extra_source_pins"] == expected, "SERVER_SOURCE_PINS_INVALID")
    if "workspace" in provenance:
        files = {item["path"]: {key: item[key] for key in ("path", "bytes", "sha256")}
                 for item in candidate["corpus"]["files"]}
        for name, raw in {".git/HEAD": b"ref: refs/heads/pilot\n",
                          ".git/config": b"[core]\n\trepositoryformatversion = 0\n\tbare = false\n"}.items():
            files[name] = {"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        records = [files[name] for name in sorted(files)]
        expected = {"files": records, "directories": [".git", ".git/objects", ".git/refs", ".git/refs/heads", "docs"],
                    "manifest_sha256": hashlib.sha256(canonical(records)).hexdigest(), "public_corpus_files": 4,
                    "git_metadata_files": 2, "source_checkout_or_private_state_copied": False,
                    "git_commits_or_remotes_created": False}
        require(provenance["workspace"] == expected, "SERVER_WORKSPACE_INVALID")
    if "request" in provenance:
        request = candidate["request"]
        request["workspace"]["working_dir"] = "/pilot/workspace"
        require(provenance["request"] == {"base_candidate_sha256": base.CANDIDATE_SHA256,
                "derived_request_sha256": hashlib.sha256(canonical(request)).hexdigest(),
                "changed_fields": ["workspace.working_dir"], "conversation_id_preserved": True},
                "SERVER_REQUEST_INVALID")
    if "imported_modules" in provenance:
        inventory = provenance["imported_modules"]
        keys = {"file_backed_module_count", "unique_hashed_files", "hashed_bytes", "manifest_sha256",
                "new_sdk_server_tools_modules", "other_module_records_emitted",
                "native_library_and_frozen_module_closure_qualified", "normal_site_and_pth_startup_executed",
                "baseline_module_records_retained"}
        require(type(inventory) is dict and set(inventory) == keys
                and count(inventory["file_backed_module_count"], 20000)
                and count(inventory["unique_hashed_files"], 8000)
                and count(inventory["hashed_bytes"], 536870912) and digest(inventory["manifest_sha256"])
                and inventory["other_module_records_emitted"] is False
                and inventory["native_library_and_frozen_module_closure_qualified"] is False
                and inventory["normal_site_and_pth_startup_executed"] is False
                and inventory["baseline_module_records_retained"] is True
                and type(inventory["new_sdk_server_tools_modules"]) is list
                and len(inventory["new_sdk_server_tools_modules"]) <= 700, "SERVER_MODULES_INVALID")
        existing = {item["module"] for item in baseline["provenance"]["imported_modules"]["sdk_server_tools_modules"]}
        new_names = set()
        for item in inventory["new_sdk_server_tools_modules"]:
            require(type(item) is dict and set(item) == {"module", "origin", "bytes", "sha256"}
                    and type(item["module"]) is str
                    and re.fullmatch(r"openhands\.(?:sdk|agent_server|tools)(?:\.[A-Za-z0-9_.-]+)?", item["module"])
                    and item["module"] not in existing | new_names and type(item["origin"]) is str
                    and item["origin"].startswith("site-packages/openhands/")
                    and ".." not in item["origin"].split("/") and "\\" not in item["origin"]
                    and len(item["origin"]) <= 512 and count(item["bytes"], 67108864) and digest(item["sha256"]),
                    "SERVER_MODULES_INVALID")
            new_names.add(item["module"])
        require({"openhands.agent_server.conversation_service", "openhands.agent_server.event_service"}
                <= existing | new_names, "SERVER_CORE_MODULES_MISSING")

    control_keys = {
        "factory": {"real_conversation_service", "real_event_service", "real_local_conversation",
                    "created_new_conversation", "one_owned_conversation", "conversation_id_matches",
                    "workspace_matches_owned_copy", "always_confirm", "security_analyzer_none", "event_log_empty",
                    "agent_not_ready", "plugins_not_loaded", "hook_processor_not_created", "tools_not_initialized",
                    "run_task_absent", "goal_task_absent", "bash_service_absent", "webhooks_empty", "browser_disabled",
                    "single_concurrent_run", "lease_disabled_by_explicit_configuration", "idle_eviction_disabled",
                    "max_iterations_eight", "stuck_detection_enabled",
                    "central_renewal_task_created", "autotitle_disabled", "no_credentials_or_mcp_provider",
                    "skill_loading_flags_and_memory_disabled", "explicit_skills_and_context_secrets_empty",
                    "condenser_and_critic_disabled", "one_terminal_spec", "finish_only_default_control", "mcp_empty",
                    "tool_concurrency_one", "candidate_llm_retained", "initial_state_subscription_activity_expected",
                    "final_materialized_tool_map_qualified", "conversation_lease_lifecycle_qualified", "returned_id_matches"},
        "persistence": {"meta_json_present", "base_state_json_present", "fresh_owned_conversation_only", "contents_emitted"},
        "fresh_state": {"settings_file_absent_before", "settings_store_empty", "default_memory_disabled",
                        "process_telemetry_disabled", "settings_file_absent_after"},
        "cleanup": {"service_map_cleared", "record_map_cleared", "credential_map_cleared",
                    "central_renewal_task_cancelled", "idle_eviction_task_absent", "run_executor_released",
                    "service_fully_entered", "event_service_closed", "local_conversation_closed",
                    "normal_sdk_or_interpreter_shutdown_qualified"},
        "event_loop_cleanup": {"other_asyncio_tasks_absent", "async_generators_shutdown_observed",
                    "default_executor_threads_observed_joined", "default_executor_thread_count",
                    "all_sdk_threads_or_normal_shutdown_qualified"},
    }
    controls = server["controls"]
    require(type(controls) is dict and set(controls) <= set(control_keys), "SERVER_CONTROLS_INVALID")
    for key, value in controls.items():
        if key == "event_loop_cleanup":
            require(type(value) is dict and set(value) == control_keys[key]
                    and count(value["default_executor_thread_count"], 64)
                    and value["other_asyncio_tasks_absent"] is True
                    and value["async_generators_shutdown_observed"] is True
                    and value["default_executor_threads_observed_joined"] is True
                    and value["all_sdk_threads_or_normal_shutdown_qualified"] is False,
                    "SERVER_LOOP_CLEANUP_INVALID")
            continue
        require(type(value) is dict and set(value) == control_keys[key]
                and all(type(v) is bool for v in value.values()), "SERVER_CONTROLS_INVALID")
        if key == "fresh_state":
            if stages["server_factory"] == "PASS":
                require(all(value.values()), "SERVER_FRESH_STATE_INVALID")
            continue
        false_fields = {"final_materialized_tool_map_qualified", "conversation_lease_lifecycle_qualified",
                        "normal_sdk_or_interpreter_shutdown_qualified", "contents_emitted"}
        partial_fields = {"service_fully_entered", "event_service_closed", "local_conversation_closed"}
        require(all(v is (name not in false_fields) for name, v in value.items()
                    if not (key == "cleanup" and stages["server_factory"] != "PASS" and name in partial_fields)),
                "SERVER_POLICY_READBACK_INVALID")
    if stages["server_factory"] == "PASS":
        require({"factory", "persistence", "fresh_state"} <= set(controls), "SERVER_FACTORY_CONTROLS_MISSING")
    if stages["server_cleanup"] == "PASS":
        require("cleanup" in controls, "SERVER_CLEANUP_CONTROLS_MISSING")
    if stages["event_loop_cleanup"] == "PASS":
        require("event_loop_cleanup" in controls, "SERVER_LOOP_CLEANUP_INVALID")

    guard = server["guard"]
    require(type(guard) is dict and set(guard) == {"unexpected_denials", "counts", "denied_process_attempts",
            "git_validation", "asyncio_self_pipe", "application_methods_stubbed_to_success",
            "python_interception_is_os_sandbox", "all_subprocess_internals_intercepted"}
            and type(guard["counts"]) is dict and len(guard["counts"]) <= 100
            and all(code(k) and type(v) is int and 0 < v <= 100000 for k, v in guard["counts"].items())
            and type(guard["unexpected_denials"]) is int
            and guard["unexpected_denials"] == sum(guard["counts"].values())
            and guard["application_methods_stubbed_to_success"] is False
            and guard["python_interception_is_os_sandbox"] is False
            and guard["all_subprocess_internals_intercepted"] is False,
            "SERVER_GUARD_INVALID")
    attempts = guard["denied_process_attempts"]
    require(type(attempts) is list and len(attempts) <= 16, "SERVER_PROCESS_DIAGNOSTIC_INVALID")
    for attempt in attempts:
        require(type(attempt) is dict and set(attempt) == {"executable_basename", "classification"}
                and attempt["executable_basename"] in {"git", "python", "python3", "python3.13", "sh", "bash",
                    "uname", "ldconfig", "node", "other"}
                and attempt["classification"] in {"git_version", "git_init", "other_process"},
                "SERVER_PROCESS_DIAGNOSTIC_INVALID")
    git = guard["git_validation"]
    git_flags = {"source_verified", "binary_verified", "environment_rechecked",
                 "expected_output_observed", "completed", "window_closed"}
    require(type(git) is dict and set(git) == git_flags | {"validation_calls", "process_attempts", "returncode"}
            and all(type(git[k]) is bool for k in git_flags)
            and count(git["validation_calls"], 1) and count(git["process_attempts"], 1)
            and git["process_attempts"] <= git["validation_calls"]
            and (git["returncode"] is None or type(git["returncode"]) is int and git["returncode"] == 0),
            "SERVER_GIT_OBSERVATION_INVALID")
    if git["completed"]:
        require(all(git[k] for k in git_flags) and git["validation_calls"] == git["process_attempts"] == 1
                and git["returncode"] == 0, "SERVER_GIT_OBSERVATION_INVALID")
    pipe = guard["asyncio_self_pipe"]
    pipe_flags = {"source_verified", "socket_pair_observed", "closed_or_never_opened", "window_closed", "completed"}
    pipe_limits = {"loop_creations": 1, "raw_socketpair_attempts": 1, "socket_creation_attempts": 2,
                   "wakeup_send_attempts": 256, "wakeup_bytes_sent": 256,
                   "wakeup_read_attempts": 512, "wakeup_bytes_received": 256}
    require(type(pipe) is dict and set(pipe) == pipe_flags | set(pipe_limits)
            and all(type(pipe[k]) is bool for k in pipe_flags)
            and all(count(pipe[k], limit) for k, limit in pipe_limits.items())
            and pipe["wakeup_bytes_received"] <= pipe["wakeup_bytes_sent"] <= pipe["wakeup_send_attempts"],
            "SERVER_SELF_PIPE_INVALID")
    if pipe["completed"]:
        require(all(pipe[k] for k in pipe_flags) and pipe["loop_creations"] == pipe["raw_socketpair_attempts"] == 1
                and pipe["socket_creation_attempts"] == 2, "SERVER_SELF_PIPE_INVALID")
    capture = server["captured_output"]
    require(type(capture) is dict and set(capture) == {"observed_bytes", "hashed_prefix_bytes", "sha256",
            "overflow", "raw_content_emitted", "scope"}
            and capture["raw_content_emitted"] is False and capture["scope"] == "python_stdout_and_stderr_streams"
            and type(capture["overflow"]) is bool and count(capture["observed_bytes"], 2147483647)
            and count(capture["hashed_prefix_bytes"], 262144) and digest(capture["sha256"]),
            "SERVER_CAPTURE_INVALID")
    baseline_capture = baseline["captured_output"]
    require(baseline_capture["hashed_prefix_bytes"] == min(baseline_capture["observed_bytes"], 262144)
            and baseline_capture["overflow"] is (baseline_capture["observed_bytes"] > 262144),
            "SERVER_BASELINE_CAPTURE_INCONSISTENT")
    remaining_log_bytes = max(0, 262144 - baseline_capture["observed_bytes"])
    require(capture["hashed_prefix_bytes"] == min(capture["observed_bytes"], remaining_log_bytes)
            and capture["overflow"] is (capture["observed_bytes"] > remaining_log_bytes),
            "SERVER_COMBINED_CAPTURE_INCONSISTENT")
    for observed in (baseline_capture, capture):
        if observed["hashed_prefix_bytes"] == 0:
            require(observed["sha256"] == hashlib.sha256(b"").hexdigest(), "SERVER_CAPTURE_DIGEST_INVALID")
    final_flags = ("no_message_service_factory_qualified", "service_cleanup_qualified", "event_loop_cleanup_qualified")
    if any(qualified[key] for key in final_flags):
        require(all(qualified[key] for key in final_flags) and server["error_code"] is None
                and all(stages[name] == "PASS" for name in names)
                and guard["unexpected_denials"] == 0 and attempts == []
                and git["completed"] is True and pipe["completed"] is True
                and capture["overflow"] is False and report["elapsed_ms"] <= 60000,
                "SERVER_SUCCESS_INCONSISTENT")
    if server["error_code"] is None:
        require(all(qualified[key] for key in final_flags), "SERVER_SUCCESS_MISSING")
    return report


def probe_succeeded(report):
    return (report.get("completed") is True and report.get("error_code") is None
            and report.get("server", {}).get("qualifications", {}).get(
                "no_message_service_factory_qualified") is True)


RECIPE = base.QualificationRecipe(
    scope=HOST_SCOPE, stage_inputs=stage_inputs, build_plan=build_plan,
    validate_probe_report=validate_probe_report, probe_succeeded=probe_succeeded,
    qualified_result=RESULT,
)


def run_qualification(*, timeout_seconds=120.0, runner=base.bounded_command):
    return base.run_qualification(timeout_seconds=timeout_seconds,
                                  runner=runner, _recipe=RECIPE)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise base.QualificationError("INVALID_ARGUMENTS")


def main(argv=None):
    try:
        parser = _Parser(prog="server_workspace", allow_abbrev=False)
        parser.add_argument("--json", action="store_true", required=True)
        parser.parse_args(argv)
        report = run_qualification()
    except Exception as exc:
        report = {"schema_version": 1, "admission": "BLOCKED",
                  "activation_released": False, "completed": False,
                  "error_code": exc.code if isinstance(exc, base.QualificationError)
                  else "QUALIFICATION_FAILED"}
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("completed") and report.get("cleanup_confirmed") else 3


if __name__ == "__main__":
    raise SystemExit(main())
