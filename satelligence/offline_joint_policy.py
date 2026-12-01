"""Preview fixed policy targets beside two dated, public saved-field reports.

Only the adjacent pinned public ledger is read. No private settings/profile,
native collector, application model, network, subprocess or database is used.
The output is a comparison review, never a replacement document or API request.
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import time


EVIDENCE_PATH = Path(__file__).with_name("joint-policy-evidence-20261120.json")
EVIDENCE_SHA256 = "d1938e0ac039d19b52b47e757f848ee4ac1e1fcdf10c2bdc894b9f3922bac8ff"
EVIDENCE_BYTE_LIMIT = 64 * 1024
DEFAULT_TIMEOUT_SECONDS = 5.0
MAX_TIMEOUT_SECONDS = 30.0
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
UTC_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}\+00:00\Z")

# Saved-schema field labels only. These are not inline AgentSettings or request
# field mappings, and are never assembled into a replacement profile.
LLM_TARGETS = (
    ("local_model_matches", "model", "openai/mtech-local"),
    ("local_base_url_matches", "base_url", "http://host.docker.internal:1234/v1"),
    ("chat_api_explicit", "api_mode", "chat"),
    ("direct_api_auth", "auth_type", "api_key"),
    ("subscription_disabled", "is_subscription", False),
    ("input_limit_matches", "max_input_tokens", 24576),
    ("output_limit_matches", "max_output_tokens", 4096),
    ("message_limit_matches", "max_message_chars", 8000),
    ("normal_retries_disabled", "num_retries", 0),
    ("request_timeout_matches", "timeout", 180),
    ("streaming_disabled", "stream", False),
    ("prompt_cache_disabled", "caching_prompt", False),
    ("native_tool_calls_enabled", "native_tool_calling", True),
    ("provider_connection_absent", "provider_connection_id", None),
    ("subscription_vendor_absent", "subscription_vendor", None),
    ("extra_headers_empty", "extra_headers", {}),
    ("extra_body_empty", "litellm_extra_body", {}),
)
AGENT_TARGETS = (
    ("openhands_agent", "agent_kind", "openhands"),
    ("expected_agent_class", "agent", "CodeActAgent"),
    ("terminal_spec_only", "tools", [{"name": "terminal", "params": {}}]),
    ("one_tool_at_a_time", "tool_concurrency_limit", 1),
    ("classifier_disabled", "enable_classify_and_switch_llm_tool", False),
    ("meta_profile_reference_absent", "meta_profile_ref", None),
    ("mcp_server_selection_empty", "mcp_server_refs", []),
    ("secret_selection_empty", "secret_refs", []),
    ("integration_selection_empty", "integration_refs", []),
    ("persona_override_absent", "persona", None),
    ("system_suffix_absent", "system_message_suffix", None),
    ("condenser_has_no_llm_under_reference_mapping", "condenser",
     {"condenser_kind": "no_op", "enabled": False}),
    ("critic_disabled", "verification.critic_enabled", False),
    ("iterative_refinement_disabled", "verification.enable_iterative_refinement", False),
    ("public_skill_selection_empty", "public_skills", []),
)
TARGETS = {"llm": LLM_TARGETS, "agent": AGENT_TARGETS}

SOURCE_EXPECTATIONS = {
    "llm": {
        "slice": "SAT-B01f", "saved_schema_version": 1,
        "installed_public_files_matched": 19,
        "source_contract_id": "canvas-1.40.0-llm-profile-v1",
        "source_contract_sha256": "54604bf09e119e50d85410d1dc6c21598b3db5502b2bb38e30fd24eeb6879c5d",
        "observer_source_sha256": "19e38544063c0bae5bebd231a6174ad1c8a6d130c1b6e288a10db1e48a6eefea",
        "receipt_sha256": "1f08a4568c4b3bf2a86d8ff0d63d67eba2983fd190166fe626c77e71cca6b509",
        "publication_commit": "5adfecbc708e53a04553a56960ab619e1a4d6f66",
    },
    "agent": {
        "slice": "SAT-B01g", "saved_schema_version": 4,
        "installed_public_files_matched": 25,
        "source_contract_id": "canvas-1.40.0-agent-profile-v1",
        "source_contract_sha256": "0e3eb8eadf30b5aacc64c733f1345fba10cae5d6d94a8bdbb7c009ce200e001a",
        "observer_source_sha256": "4d0941a3615adabc95d643921223736785b0bcb96123f4692e77790efb6c0807",
        "receipt_sha256": "72e4eff629ff71412c3aac3c47a9de4a894fe61f67bf69a96c96ed9ebda3d58c",
        "publication_commit": "cfbcfa91107fccb17a2a258bfc29695cba4f701a",
    },
}
NARROW_EXPECTATIONS = {
    "llm": {"connection_file_read": False, "effective_endpoint_qualified": False,
            "lookup_performed": False, "reference_field_present": False,
            "reference_present": False},
    "agent": {"canonical_reference_matches_settings": True,
              "effective_endpoint_qualified": False, "llm_profile_body_read": False,
              "all_skill_loading_disabled_verified": False,
              "no_discovered_skill_exclusions": True, "public_catalog_disabled": False,
              "reference_mapping_loads_project_skills": True, "skill_catalog_read": False},
}
DEPENDENCIES = (
    "EXPLICIT_INLINE_SCHEMA_TRANSLATION_NOT_QUALIFIED",
    "ISOLATED_HOME_STATE_WORKSPACE_NOT_CONSTRUCTED",
    "AMBIENT_PLUGINS_HOOKS_FILE_AGENTS_NOT_QUALIFIED",
    "STORED_MEMORY_AND_SERVER_DEFAULTS_NOT_QUALIFIED",
    "ACTIVE_BINARY_AND_EFFECTIVE_CONSTRUCTION_NOT_QUALIFIED",
    "CUMULATIVE_REQUEST_BUDGET_AND_ACTION_APPROVALS_NOT_QUALIFIED",
    "OWNED_RUNTIME_ABORT_CLEANUP_AND_RECOVERY_NOT_QUALIFIED",
)


class PreviewError(Exception):
    """Only fixed public error codes are surfaced."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _timeout(value):
    if type(value) not in (int, float):
        raise ValueError("Invalid time budget.")
    try:
        seconds = float(value)
    except (OverflowError, ValueError):
        raise ValueError("Invalid time budget.") from None
    if not math.isfinite(seconds) or not 0 < seconds <= MAX_TIMEOUT_SECONDS:
        raise ValueError("Invalid time budget.")
    return seconds


def _check(deadline):
    if time.monotonic() >= deadline:
        raise PreviewError("PREVIEW_TIME_LIMIT")


def _regular(info):
    return (stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not (getattr(info, "st_file_attributes", 0)
                     & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)))


def _identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns,
            getattr(info, "st_file_attributes", 0))


def _same_open_identity(path_info, handle_info):
    if sys.platform != "win32":
        return _identity(path_info) == _identity(handle_info)
    # Python 3.12 on Windows can expose birth time as lstat.ctime and change
    # time as fstat.ctime. Compare shared identity across the two APIs, while
    # retaining full ctime comparisons within each API before/after the read.
    shared = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns")
    if any(getattr(path_info, key) != getattr(handle_info, key) for key in shared):
        return False
    path_birth = getattr(path_info, "st_birthtime_ns", None)
    handle_birth = getattr(handle_info, "st_birthtime_ns", None)
    return path_birth is None or handle_birth is None or path_birth == handle_birth


def _read_evidence(deadline):
    """Read one bounded regular public file; never follow a leaf link."""
    _check(deadline)
    before = EVIDENCE_PATH.lstat()
    if not _regular(before) or not 0 < before.st_size <= EVIDENCE_BYTE_LIMIT:
        raise PreviewError("PUBLIC_EVIDENCE_FILE_UNQUALIFIED")
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0)
             | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    descriptor = os.open(EVIDENCE_PATH, flags)
    with os.fdopen(descriptor, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if not _regular(opened) or not _same_open_identity(before, opened):
            raise PreviewError("PUBLIC_EVIDENCE_CHANGED")
        raw = stream.read(EVIDENCE_BYTE_LIMIT + 1)
        after = os.fstat(stream.fileno())
    _check(deadline)
    if (len(raw) != before.st_size or _identity(after) != _identity(opened)
            or _identity(EVIDENCE_PATH.lstat()) != _identity(before)):
        raise PreviewError("PUBLIC_EVIDENCE_CHANGED")
    if hashlib.sha256(raw).hexdigest() != EVIDENCE_SHA256:
        raise PreviewError("PUBLIC_EVIDENCE_PIN_MISMATCH")
    return raw


def _strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise PreviewError("PUBLIC_EVIDENCE_JSON_INVALID")
            result[key] = value
        return result

    def constant(_value):
        raise PreviewError("PUBLIC_EVIDENCE_JSON_INVALID")

    def finite_float(value):
        number = float(value)
        if not math.isfinite(number):
            raise PreviewError("PUBLIC_EVIDENCE_JSON_INVALID")
        return number

    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                          parse_constant=constant, parse_float=finite_float)
    except PreviewError:
        raise
    except (UnicodeError, ValueError, RecursionError):
        raise PreviewError("PUBLIC_EVIDENCE_JSON_INVALID") from None


def _counts(comparisons):
    return {"matched_fields": sum(v is True for v in comparisons.values()),
            "mismatched_fields": sum(v is False for v in comparisons.values()),
            "unverified_fields": sum(v is None for v in comparisons.values())}


def _require(condition):
    if not condition:
        raise PreviewError("PUBLIC_EVIDENCE_SCHEMA_UNSUPPORTED")


def _validate_ledger(value):
    """Validate the public ledger without interpreting values as live policy."""
    _require(type(value) is dict and set(value) == {
        "schema_version", "evidence_id", "scope", "sources"})
    _require(type(value["schema_version"]) is int and value["schema_version"] == 1)
    _require(value["evidence_id"] == "sat-b01h-historical-profile-evidence-v1")
    _require(value["scope"] == "selected_boolean_projections_from_pinned_safe_receipts")
    _require(type(value["sources"]) is dict and set(value["sources"]) == set(TARGETS))
    for name, targets in TARGETS.items():
        source = value["sources"][name]
        expected = SOURCE_EXPECTATIONS[name]
        _require(type(source) is dict and set(source) == set(expected) | {
            "observed_start", "observed_end", "checkpoint_url", "capture_evidence",
            "historical_settings_binding_verified", "historical_effective_profile_verified",
            "comparisons", "counts", "narrow_observations"})
        for key, target in expected.items():
            _require(type(source[key]) is type(target) and source[key] == target)
        for key in ("receipt_sha256", "source_contract_sha256", "observer_source_sha256"):
            _require(SHA256.fullmatch(source[key]) is not None)
        _require(COMMIT.fullmatch(source["publication_commit"]) is not None)
        for key in ("observed_start", "observed_end"):
            _require(type(source[key]) is str and UTC_TIME.fullmatch(source[key]) is not None)
        try:
            start = datetime.fromisoformat(source["observed_start"])
            end = datetime.fromisoformat(source["observed_end"])
        except ValueError:
            raise PreviewError("PUBLIC_EVIDENCE_SCHEMA_UNSUPPORTED") from None
        _require(0 < (end - start).total_seconds() <= 300)
        checkpoint = "LLM-PROFILE" if name == "llm" else "AGENT-PROFILE"
        _require(source["checkpoint_url"] == (
            "https://github.com/MulattoTech/MTech-LocalAI/blob/"
            + expected["publication_commit"]
            + "/satelligence/ENGINEERING-CHECKPOINT-2026-11-20-" + checkpoint + ".md"))
        _require(source["capture_evidence"] ==
                 "two_matching_stopped_observations_not_atomic_or_runtime_attested")
        _require(source["historical_settings_binding_verified"] is True)
        _require(source["historical_effective_profile_verified"] is False)
        checks = source["comparisons"]
        _require(type(checks) is dict and set(checks) == {v[0] for v in targets})
        _require(all(type(v) is bool or v is None for v in checks.values()))
        counts = source["counts"]
        _require(type(counts) is dict and set(counts) == set(_counts(checks)))
        _require(all(type(v) is int and v >= 0 for v in counts.values()))
        _require(counts == _counts(checks))
        narrow = source["narrow_observations"]
        _require(type(narrow) is dict and set(narrow) == set(NARROW_EXPECTATIONS[name]))
        _require(all(type(v) is bool for v in narrow.values()))
        _require(narrow == NARROW_EXPECTATIONS[name])
    return value


def _report():
    return {
        "schema_version": 1, "mode": "offline_joint_policy_preview",
        "preview_id": "sat-b01h-joint-policy-v1", "status": "unknown",
        "admission": "BLOCKED", "executable": False,
        "application_scope": "future_new_isolated_conversation_only",
        "comparison_scope": "historical_saved_fields_not_a_simulated_document",
        "target_scope": "saved_schema_comparison_values_not_a_launch_schema",
        "evidence": "pinned_public_projection_of_two_dated_safe_receipts",
        "ledger_integrity_verified": False, "preview_completed": False,
        "runtime_freshness_verified": False, "joint_snapshot_binding_verified": False,
        "candidate_document_validated": False, "existing_refs_modified": False,
        "raw_profile_values_reconstructed": False,
        "private_files_read": False, "historical_receipt_files_read": False,
        "settings_applied": False, "request_submitted": False,
        "construction_plan": "agent-canvas/isolated-pilot-plan.json",
        "construction_plan_installed_semantics_qualified": False,
        "sources": {}, "rows": [], "historical_counts": {},
        "target_coverage": {"llm": 17, "agent": 15, "total": 32},
        "dependencies": [{"status": "unresolved", "code": code} for code in DEPENDENCIES],
        "errors": [],
    }


def _compose(ledger):
    _validate_ledger(ledger)
    report = _report()
    all_checks = {}
    for name, targets in TARGETS.items():
        source = ledger["sources"][name]
        report["sources"][name] = copy.deepcopy(source)
        report["sources"][name].pop("comparisons")
        report["sources"][name]["counts"] = _counts(source["comparisons"])
        for comparison, field, target in targets:
            before = source["comparisons"][comparison]
            action = ("retain_policy_intent" if before is True else "propose_explicit_target"
                      if before is False else "explicit_target_before_unknown")
            report["rows"].append({
                "source": name, "comparison": comparison,
                "historical_comparison_matched": before,
                "proposed_saved_field": field, "proposed_value": copy.deepcopy(target),
                "review_action": action,
            })
            all_checks[name + ":" + comparison] = before
    report["historical_counts"] = _counts(all_checks)
    return report


def preview(*, timeout_seconds=DEFAULT_TIMEOUT_SECONDS):
    """Return a deterministic review over pinned public evidence only.

    The cooperative budget bounds processing, not a stalled filesystem syscall.
    Matching ledger bytes identify a historical artifact, not current state.
    """
    deadline = time.monotonic() + _timeout(timeout_seconds)
    try:
        raw = _read_evidence(deadline)
        result = _compose(_strict_json(raw))
        _check(deadline)
        result.update(status="review_only", ledger_integrity_verified=True,
                      preview_completed=True)
        return result
    except PreviewError as error:
        code = error.code
    except OSError:
        code = "PUBLIC_EVIDENCE_UNAVAILABLE"
    except Exception:
        code = "PUBLIC_EVIDENCE_UNQUALIFIED"
    result = _report()
    result["errors"] = [code]
    return result


class _Parser(argparse.ArgumentParser):
    def error(self, _message):
        # Unsupported arguments can contain private paths or arbitrary values.
        raise PreviewError("PREVIEW_OPTIONS_INVALID")


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--json", action="store_true", help="Emit the safe JSON review (default).")
    parser.add_argument("--timeout-seconds", type=float, default=DEFAULT_TIMEOUT_SECONDS,
                        help="Cooperative public-file processing budget, greater than 0 and at most 30.")
    try:
        args = parser.parse_args(argv)
        result = preview(timeout_seconds=args.timeout_seconds)
    except (PreviewError, ValueError):
        result = _report()
        result["errors"] = ["PREVIEW_OPTIONS_INVALID"]
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
        return 2
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    return 0 if result["preview_completed"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
