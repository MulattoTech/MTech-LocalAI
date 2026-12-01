"""Read-only projection of selected saved background controls.

The optional stopped-container observation uses the B01d bounded transport. It
never starts an application, imports application code, decrypts stored secrets,
or writes a snapshot. Every result retains startup admission BLOCKED.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
import uuid

import offline_admission as admission
import offline_admission_state as state


HERE = Path(__file__).resolve().parent
BACKGROUND_CONTRACT = HERE / "offline-background-contract.json"
BACKGROUND_CONTRACT_ID = "canvas-1.40.0-background-v1"
BACKGROUND_CONTRACT_SHA256 = "48f44a658bd248fc8873d5d2ea3a824f2690cb2d4900745a351a6659fc347633"
OVERRIDE_ROW_LIMIT = 1024
OVERRIDE_BYTES_LIMIT = 65536
OVERRIDE_TOTAL_LIMIT = 1024 * 1024
ENVIRONMENT_NAMES = frozenset({
    "HOME",
    "AUTOMATION_GIT_SYNC_ENABLED", "AUTOMATION_GIT_SYNC_REPO_URL",
    "AUTOMATION_STREAMS_ENABLED", "AUTOMATION_SLACK_APPS",
    "AUTOMATION_AGENT_SERVER_URL", "AUTOMATION_WORKSPACE_BASE",
    "AUTOMATION_WORKSPACE_RETENTION_SECONDS",
    "AUTOMATION_INTEGRATION_EVENT_RETENTION_DAYS",
    "AUTOMATION_SANDBOX_CLEANUP_DELAY_SECONDS",
})
OVERRIDE_NAMES = frozenset({
    "git_sync_enabled", "git_sync_repo_url", "git_sync_branch", "git_sync_path",
    "git_sync_token", "git_sync_encryption_key", "git_sync_author_name",
    "git_sync_author_email", "git_sync_local_workdir", "git_sync_git_timeout_seconds",
    "git_sync_secret", "git_sync_auth_failure_backoff_threshold",
    "git_sync_failure_backoff_cap_seconds", "git_sync_interval_seconds",
})


def _component(status="unknown", code="NOT_INSPECTED", *, counts=None, observations=None):
    return {"status": status, "codes": [code], "counts": counts or {},
            "observations": observations or {}}


def _report(mode):
    return {
        "schema_version": 1, "mode": mode, "admission": "BLOCKED",
        "capture_evidence": "caller_supplied_not_runtime_attested",
        "scope": "selected_controls_conditional_on_reference_startup_mapping",
        "file_integrity_verified": False, "source_contract_supported": False,
        "stopped_observation_complete": False, "live_state_matches_snapshot": False,
        "installed_background_sources_matched": False,
        "configured_environment_observed": False, "command_count": 0, "errors": [],
        "components": {
            "automatic_git_sync": _component(),
            "streams": _component(),
            "retention": _component("unknown", "WORKSPACE_CATALOG_UNINSPECTED"),
            "startup_effects": _component("blocked", "STARTUP_STILL_HAS_STATEFUL_EFFECTS", observations={
                "git_sync_loop_starts_under_reference_mapping": True,
                "scheduler_dispatcher_watchdog_start_under_reference_mapping": True,
                "sqlite_migrations_run_under_reference_mapping": True,
                "local_git_sync_row_may_be_created": True,
                "secret_resolution_not_executed": True,
            }),
            "runtime": _component("unknown", "ACTIVE_RUNTIME_AND_ALL_OTHER_CONSUMERS_UNQUALIFIED"),
        },
    }


def _invalidate(report, code):
    report["errors"] = [code]
    report["file_integrity_verified"] = False
    report["stopped_observation_complete"] = False
    report["live_state_matches_snapshot"] = False
    report["installed_background_sources_matched"] = False
    report["configured_environment_observed"] = False
    for name in ("automatic_git_sync", "streams", "retention"):
        report["components"][name] = _component("unknown", "BACKGROUND_PROJECTION_UNAVAILABLE")


def _read_contract(budget):
    raw, _ = state._read_regular(BACKGROUND_CONTRACT, 65536, budget)
    value = state.strict_json(raw, budget)
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    if hashlib.sha256(canonical).hexdigest() != BACKGROUND_CONTRACT_SHA256:
        raise state.ProjectionError("BACKGROUND_SOURCE_CONTRACT_UNSUPPORTED")
    if (type(value) is not dict or value.get("schema_version") != 1
            or value.get("id") != BACKGROUND_CONTRACT_ID
            or value.get("image_id") != admission.PINNED_IMAGE_ID
            or type(value.get("files")) is not list or not 1 <= len(value["files"]) <= 12):
        raise state.ProjectionError("BACKGROUND_SOURCE_CONTRACT_UNSUPPORTED")
    seen = set()
    for item in value["files"]:
        if (type(item) is not dict or set(item) != {"path", "sha256", "bytes", "reference_url"}
                or type(item["path"]) is not str or len(item["path"]) > 240
                or not item["path"].startswith("/usr/local/lib/python3.13/site-packages/openhands/automation/")
                or ".." in PurePosixPath(item["path"]).parts or item["path"] in seen
                or type(item["bytes"]) is not int or not 0 < item["bytes"] <= admission.SOURCE_LIMIT
                or type(item["sha256"]) is not str or state.SHA256.fullmatch(item["sha256"]) is None
                or type(item["reference_url"]) is not str):
            raise state.ProjectionError("BACKGROUND_SOURCE_CONTRACT_UNSUPPORTED")
        seen.add(item["path"])
    return value


def _read_inputs(root, budget):
    capture, contents, identities, members = state._read_snapshot(root, budget)
    if not capture["capture_complete"] or not capture["container_stable"]:
        raise state.ProjectionError("CAPTURE_COHERENCE_UNCONFIRMED")
    if not state._supported(capture["source_contract"]):
        raise state.ProjectionError("SOURCE_CONTRACT_UNSUPPORTED")
    if "automation" not in capture["projection_scope"]:
        raise state.ProjectionError("AUTOMATION_SCOPE_UNAVAILABLE")
    if any(capture["files"][name]["state"] == "unknown" for name in state.MEMBER_LIMITS):
        raise state.ProjectionError("CAPTURE_MEMBERS_UNQUALIFIED")
    if "automations.db" not in contents:
        raise state.ProjectionError("AUTOMATION_DATABASE_MISSING")
    if contents.get("automations.db-journal"):
        raise state.ProjectionError("ROLLBACK_JOURNAL_UNSUPPORTED")
    return capture, contents, identities, members


def _environment_bool(environment, name, default):
    value = environment.get(name)
    if value is None:
        return default
    if value.lower() in {"1", "true", "on", "yes", "y", "t"}:
        return True
    if value.lower() in {"0", "false", "off", "no", "n", "f"}:
        return False
    raise state.ProjectionError("BACKGROUND_ENVIRONMENT_UNSUPPORTED")


def _environment_integer(environment, name, default):
    value = environment.get(name)
    if value is None:
        return default
    # Conservative subset of the reference parser: ambiguous coercions stay unknown.
    if re.fullmatch(r"[0-9]{1,10}", value) is None or int(value) > 2147483647:
        raise state.ProjectionError("BACKGROUND_ENVIRONMENT_UNSUPPORTED")
    return int(value)


def _environment_projection(environment, budget):
    if environment is None:
        return None
    if (type(environment) is not dict
            or any(type(k) is not str or type(v) is not str for k, v in environment.items())):
        raise state.ProjectionError("BACKGROUND_ENVIRONMENT_UNSUPPORTED")
    # Pydantic's case-insensitive names can otherwise disagree with shell exports.
    if any(key.upper() in ENVIRONMENT_NAMES and key != key.upper() for key in environment):
        raise state.ProjectionError("BACKGROUND_ENVIRONMENT_AMBIGUOUS")
    # Config.Env need not include the HOME supplied to a launched process.
    # Do not infer that runtime value. Only the derived path comparison depends
    # on it; independently observed controls can still be projected.
    workspace = environment.get("AUTOMATION_WORKSPACE_BASE", "")
    if workspace:
        workspace_matches = workspace == "/home/openhands/.openhands/workspaces"
    elif "HOME" in environment:
        workspace_matches = (environment["HOME"] + "/.openhands/workspaces"
                             == "/home/openhands/.openhands/workspaces")
    else:
        workspace_matches = None
    sync_enabled = _environment_bool(environment, "AUTOMATION_GIT_SYNC_ENABLED", True)
    stream_enabled = _environment_bool(environment, "AUTOMATION_STREAMS_ENABLED", True)
    apps_raw = environment.get("AUTOMATION_SLACK_APPS")
    apps = [] if apps_raw is None else state.strict_json(apps_raw.encode("utf-8"), budget)
    if type(apps) is not list or len(apps) > 64:
        raise state.ProjectionError("STREAM_CONFIGURATION_UNSUPPORTED")
    for app in apps:
        if (type(app) is not dict
                or set(app) != {"org_id", "app_token", "bot_token", "team_id", "bot_user_id"}
                or any(type(value) is not str for value in app.values())):
            raise state.ProjectionError("STREAM_CONFIGURATION_UNSUPPORTED")
        try:
            uuid.UUID(app["org_id"])
        except (ValueError, AttributeError):
            raise state.ProjectionError("STREAM_CONFIGURATION_UNSUPPORTED") from None
    # Pinned entrypoint assigns a nonempty local URL even when this env var is
    # absent/empty. This is a conditional startup mapping, not a running readback.
    return {
        "local_mode": True,
        "git_sync_enabled": sync_enabled,
        "git_sync_repo_configured": bool(environment.get("AUTOMATION_GIT_SYNC_REPO_URL", "")),
        "stream_enabled": stream_enabled, "stream_app_count": len(apps),
        "workspace_retention_seconds": _environment_integer(environment, "AUTOMATION_WORKSPACE_RETENTION_SECONDS", 604800),
        "integration_event_retention_days": _environment_integer(environment, "AUTOMATION_INTEGRATION_EVENT_RETENTION_DAYS", 14),
        "sandbox_cleanup_delay_seconds": _environment_integer(environment, "AUTOMATION_SANDBOX_CLEANUP_DELAY_SECONDS", 0),
        "workspace_path_matches_reference_default": workspace_matches,
    }


def _and_controls(*values):
    if any(value is False for value in values):
        return False
    if any(value is None for value in values):
        return None
    return True


def _git_sync_projection(connection, selected_counts, environment, budget):
    sizes = state._rows(connection,
        "SELECT typeof(overrides), length(CAST(overrides AS BLOB)) "
        "FROM automation_git_sync_org_config", budget, limit=OVERRIDE_ROW_LIMIT)
    if (any(kind != "text" or type(length) is not int or not 0 <= length <= OVERRIDE_BYTES_LIMIT
            for kind, length in sizes)
            or sum(length for _, length in sizes) > OVERRIDE_TOTAL_LIMIT):
        raise state.ProjectionError("GIT_SYNC_OVERRIDE_LIMIT_OR_TYPE")
    rows = state._rows(connection, "SELECT overrides FROM automation_git_sync_org_config",
                       budget, limit=OVERRIDE_ROW_LIMIT)
    if len(rows) != len(sizes):
        raise state.ProjectionError("GIT_SYNC_ROWS_CHANGED")
    counts = {
        "configuration_rows": len(rows), "automatic_eligible_rows": 0,
        "automatic_ineligible_rows": 0, "automatic_unknown_rows": 0,
        "manual_controls_eligible_rows": 0, "manual_controls_unknown_rows": 0,
        "interval_zero_rows": 0, "interval_positive_rows": 0,
        "secret_override_rows": 0, "lease_timestamp_rows": selected_counts["git_sync_lease_rows"],
    }
    for (text,), (_, expected_bytes) in zip(rows, sizes):
        budget.check()
        raw = text.encode("utf-8")
        if len(raw) != expected_bytes:
            raise state.ProjectionError("GIT_SYNC_OVERRIDE_LIMIT_OR_TYPE")
        overrides = state.strict_json(raw, budget) if raw else {}
        if type(overrides) is not dict or not set(overrides).issubset(OVERRIDE_NAMES):
            raise state.ProjectionError("GIT_SYNC_OVERRIDE_UNSUPPORTED")
        interval = overrides.get("git_sync_interval_seconds", 0)
        if type(interval) is not int or not 0 <= interval <= 2147483647:
            # The reference maps invalid intervals to zero. Do not turn corrupt
            # state into a favorable observation through that permissive fallback.
            raise state.ProjectionError("GIT_SYNC_INTERVAL_UNSUPPORTED")
        enabled = environment["git_sync_enabled"] if environment is not None else None
        repo = environment["git_sync_repo_configured"] if environment is not None else None
        if "git_sync_enabled" in overrides:
            if type(overrides["git_sync_enabled"]) is not bool:
                raise state.ProjectionError("GIT_SYNC_CONTROL_UNSUPPORTED")
            enabled = overrides["git_sync_enabled"]
        if "git_sync_repo_url" in overrides:
            if type(overrides["git_sync_repo_url"]) is not str:
                raise state.ProjectionError("GIT_SYNC_CONTROL_UNSUPPORTED")
            repo = bool(overrides["git_sync_repo_url"])
        for name in ("git_sync_token", "git_sync_encryption_key"):
            if name in overrides and type(overrides[name]) is not str:
                raise state.ProjectionError("GIT_SYNC_SECRET_FIELD_UNSUPPORTED")
        counts["secret_override_rows"] += int(any(overrides.get(name) for name in (
            "git_sync_token", "git_sync_encryption_key")))
        manual = _and_controls(enabled, repo)
        automatic = _and_controls(enabled, repo, interval > 0)
        counts["automatic_eligible_rows"] += int(automatic is True)
        counts["automatic_ineligible_rows"] += int(automatic is False)
        counts["automatic_unknown_rows"] += int(automatic is None)
        counts["manual_controls_eligible_rows"] += int(manual is True)
        counts["manual_controls_unknown_rows"] += int(manual is None)
        counts["interval_zero_rows"] += int(interval == 0)
        counts["interval_positive_rows"] += int(interval > 0)
    if counts["automatic_eligible_rows"] or counts["lease_timestamp_rows"]:
        status, code = "blocked", "AUTOMATIC_SYNC_CONTROLS_OR_LEASE_PRESENT"
    elif counts["automatic_unknown_rows"]:
        status, code = "unknown", "AUTOMATIC_SYNC_CONTROLS_UNRESOLVED"
    else:
        status, code = "verified", "SELECTED_AUTOMATIC_SYNC_CONTROLS_INELIGIBLE"
    return _component(status, code, counts=counts, observations={
        "override_contents_inspected": True, "secrets_decrypted": False,
        "due_times_and_secret_resolution_qualified": False,
        "loop_absence_established": False,
        "new_local_row_defaults_to_manual_only_under_reference_mapping": True,
    })


def _project(contents, environment, budget):
    projected_environment = _environment_projection(environment, budget)
    with state._database(contents, budget) as connection:
        state._selected_schema(connection, budget)
        selected_counts = state._automation_counts(connection, budget)
        git_sync = _git_sync_projection(connection, selected_counts, projected_environment, budget)
    streams = _component("unknown", "CONFIGURED_ENVIRONMENT_UNOBSERVED")
    retention = _component("unknown", "WORKSPACE_CATALOG_UNINSPECTED", counts={
        "integration_event_rows": selected_counts["integration_event_rows"],
        "run_rows": selected_counts["run_rows"],
        "scheduled_cleanup_rows": selected_counts["scheduled_cleanup_rows"],
    }, observations={"workspace_catalog_inspected": False, "complete_retention_qualified": False})
    if projected_environment is not None:
        request_stream = (projected_environment["stream_enabled"]
                          and projected_environment["stream_app_count"] > 0)
        streams = _component("blocked" if request_stream else "verified",
            "STREAM_SUPERVISOR_REQUESTED_BY_CONTROLS" if request_stream else "STREAM_SUPERVISOR_NOT_REQUESTED_BY_CONTROLS",
            counts={"configured_app_count": projected_environment["stream_app_count"]}, observations={
                "supervisor_task_requested_under_reference_mapping": request_stream,
                "all_integration_activity_absent": False,
                "external_connections_attempted": False,
            })
        retention["observations"].update({name: projected_environment[name] for name in (
            "workspace_retention_seconds", "integration_event_retention_days",
            "sandbox_cleanup_delay_seconds", "workspace_path_matches_reference_default")})
        retention["observations"]["settings_projected_under_reference_mapping"] = True
    return {"automatic_git_sync": git_sync, "streams": streams, "retention": retention}


def inspect_background_snapshot(snapshot_dir, *, timeout_seconds=5.0):
    """Pure snapshot diagnostic: configured environment remains unobserved."""
    budget = state.Budget(state._timeout(timeout_seconds))
    report = _report("offline_background_projection")
    try:
        root = Path(snapshot_dir)
        _read_contract(budget)
        capture, contents, identities, members = _read_inputs(root, budget)
        report["source_contract_supported"] = True
        components = _project(contents, None, budget)
        state._unchanged(root, identities, members, budget)
        report["components"].update(components)
        report["file_integrity_verified"] = True
    except state.ProjectionError as error:
        _invalidate(report, error.code)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError, sqlite3.Error):
        _invalidate(report, "BACKGROUND_PROJECTION_FAILED")
    return report


def _verify_background_sources(collector, contract):
    # These are additional pinned public sources, not private-state paths. An
    # exact regular USTAR member, expected size and fingerprint are mandatory.
    # No general archive extraction or recursive directory copy is used.
    for item in contract["files"]:
        raw = collector.docker(("container", "cp", admission.PINNED_CONTAINER_ID + ":" + item["path"], "-"),
                               item["bytes"] + 10240)
        body = admission.read_exact_tar(raw, PurePosixPath(item["path"]).name,
                                        max_file_bytes=item["bytes"])
        if len(body) != item["bytes"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
            raise admission.AdmissionError("INSTALLED_BACKGROUND_SOURCE_MISMATCH")


def _observed_environment(collector, guard):
    raw = collector.docker(("container", "inspect", "--format", admission.TARGET_CONFIG_FORMAT,
                            admission.PINNED_CONTAINER_ID), 65536)
    if hashlib.sha256(raw).hexdigest() != guard["environment_sha256"]:
        raise admission.AdmissionError("BACKGROUND_ENVIRONMENT_CHANGED")
    config = admission._json(raw)
    environment = {}
    for item in config["Env"]:
        key, value = item.split("=", 1)
        if key in environment:
            raise admission.AdmissionError("BACKGROUND_ENVIRONMENT_CHANGED")
        environment[key] = value
    return environment


def observe_stopped_background(snapshot_dir, *, timeout_seconds=120.0, runner=admission.run_bounded):
    """Verify the supplied snapshot against two fresh stopped-container reads.

    Four matching Docker guards, two public-source passes, two private-file
    passes and two target-configuration reads are required. This is not an
    atomic snapshot, a filesystem lock, or attestation of the launched runtime.
    """
    seconds = admission._positive_number(timeout_seconds, maximum=300.0)
    budget = state.Budget(seconds)
    collector = admission.Collector(runner, seconds)
    report = _report("stopped_background_observation")
    try:
        root = Path(snapshot_dir)
        background_contract = _read_contract(budget)
        original_contract = admission._read_contract()
        capture, contents, identities, members = _read_inputs(root, budget)
        report["source_contract_supported"] = True
        before = collector.guard()
        sources_before = collector.verify_sources(original_contract)
        _verify_background_sources(collector, background_contract)
        environment = _observed_environment(collector, before)
        if collector.guard() != before:
            raise admission.AdmissionError("BACKGROUND_IDENTITY_CHANGED")
        first, first_stat = collector.capture_round()
        if first != contents:
            raise admission.AdmissionError("SNAPSHOT_NO_LONGER_MATCHES_STOPPED_STATE")
        if collector.guard() != before:
            raise admission.AdmissionError("BACKGROUND_IDENTITY_CHANGED")
        second, second_stat = collector.capture_round()
        if second != contents or second_stat != first_stat:
            raise admission.AdmissionError("SNAPSHOT_NO_LONGER_MATCHES_STOPPED_STATE")
        del first, second
        _verify_background_sources(collector, background_contract)
        if collector.verify_sources(original_contract) != sources_before:
            raise admission.AdmissionError("BACKGROUND_SOURCE_CHANGED")
        if _observed_environment(collector, before) != environment or collector.guard() != before:
            raise admission.AdmissionError("BACKGROUND_IDENTITY_CHANGED")
        components = _project(contents, environment, budget)
        state._unchanged(root, identities, members, budget)
        budget.check()
        report["components"].update(components)
        report.update(file_integrity_verified=True, stopped_observation_complete=True,
                      live_state_matches_snapshot=True, installed_background_sources_matched=True,
                      configured_environment_observed=True,
                      capture_evidence="two_matching_stopped_observations_not_atomic_or_runtime_attested",
                      inventory_count=len(before["ids"]), shared_state_containers=len(before["shared"]),
                      installed_public_files_matched=len(original_contract["files"]) + len(background_contract["files"]))
    except (state.ProjectionError, admission.AdmissionError) as error:
        _invalidate(report, error.code)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError, sqlite3.Error):
        _invalidate(report, "BACKGROUND_OBSERVATION_FAILED")
    report["command_count"] = collector.command_count
    return report


def main(argv=None):
    parser = admission.SafeArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--observe-stopped-container", action="store_true",
                        help="Re-observe the pinned stopped target; never start or exec it.")
    parser.add_argument("--timeout-seconds", type=float)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    seconds = args.timeout_seconds if args.timeout_seconds is not None else (120.0 if args.observe_stopped_container else 5.0)
    try:
        if args.observe_stopped_container:
            admission._positive_number(seconds, maximum=300.0)
        else:
            state._timeout(seconds)
    except (ValueError, admission.AdmissionError):
        parser.error("Invalid budget")
    report = (observe_stopped_background(args.snapshot, timeout_seconds=seconds)
              if args.observe_stopped_container
              else inspect_background_snapshot(args.snapshot, timeout_seconds=seconds))
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print("Background controls: startup admission remains BLOCKED.")
        for name, component in report["components"].items():
            print(name + ": " + component["status"] + " (" + ", ".join(component["codes"]) + ")")
        if report["errors"]:
            print("Report codes: " + ", ".join(report["errors"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
