"""Observe one saved LLM profile at the captured stopped state's reference root.

The selected name comes from an integrity-checked existing snapshot. The reader
never searches a catalog, imports application code, decrypts credentials, writes
private profile bytes, applies settings, starts a container, or calls a model.
Saved-field evidence does not attest an effective runtime profile or admission.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

import offline_admission as admission
import offline_admission_state as state


HERE = Path(__file__).resolve().parent
PROFILE_CONTRACT = HERE / "offline-llm-profile-contract.json"
PROFILE_CONTRACT_ID = "canvas-1.40.0-llm-profile-v1"
PROFILE_CONTRACT_SHA256 = "54604bf09e119e50d85410d1dc6c21598b3db5502b2bb38e30fd24eeb6879c5d"
PROFILE_HEAD_HELPER = HERE / "Get-DockerProfileMetadata.ps1"
PROFILE_HEAD_HELPER_SHA256 = "d206241a3145c9162a150b92b9cc88623d0b60908315b79975924c4a3774798c"
PROFILE_BYTE_LIMIT = 64 * 1024
DIRECTORY_SIZE_LIMIT = 1024 * 1024
PROFILE_ROOT = admission.STATE_ROOT + "/profiles"
CANONICAL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
MTIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})\Z")
GO_DIRECTORY_MODE = 1 << 31
FIXED_TARGETS = (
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
)


def _component(status="unknown", code="NOT_INSPECTED", *, counts=None, observations=None):
    return {"status": status, "codes": [code], "counts": counts or {},
            "observations": observations or {}}


def _report():
    return {
        "schema_version": 1, "mode": "stopped_llm_profile_observation",
        "admission": "BLOCKED", "executable": False,
        "scope": "selected_saved_llm_fields_at_captured_reference_root",
        "capture_evidence": "not_observed",
        "snapshot_integrity_verified": False, "source_contract_supported": False,
        "stopped_observation_complete": False, "settings_binding_verified": False,
        "installed_profile_sources_matched": False,
        "configured_environment_observed": False, "selected_reference_validated": False,
        "profile_directory_present": None, "profile_file_present": None,
        "profile_contents_persisted": False, "effective_profile_verified": False,
        "fresh_database_members_read": False, "command_count": 0, "errors": [],
        "components": {
            "saved_llm_profile": _component(), "profile_root": _component(),
            "provider_connection": _component("unknown", "PROVIDER_DEPENDENCY_NOT_INSPECTED"),
            "credentials": _component("unknown", "CREDENTIALS_NOT_DECRYPTED_OR_VALIDATED"),
            "agent_profile": _component("unknown", "AGENT_PROFILE_CATALOG_UNINSPECTED"),
            "effective_policy": _component("unknown", "EFFECTIVE_CONVERSATION_NOT_OBSERVED"),
            "startup_effects": _component("blocked", "STARTUP_STILL_HAS_STATEFUL_EFFECTS"),
            "runtime": _component("unknown", "ACTIVE_BINARY_AND_RUNTIME_CONSUMERS_UNQUALIFIED"),
        },
    }


def _invalidate(report, code):
    fresh = _report()
    report.clear()
    report.update(fresh)
    report["errors"] = [code]


def _canonical_name(value):
    """One exact suffix removal; no case, whitespace, path or Unicode folding."""
    if type(value) is not str or not 1 <= len(value) <= 69:
        raise state.ProjectionError("LLM_PROFILE_SELECTION_UNQUALIFIED")
    name = value[:-5] if value.endswith(".json") else value
    if CANONICAL_NAME.fullmatch(name) is None:
        raise state.ProjectionError("LLM_PROFILE_SELECTION_UNQUALIFIED")
    return name


def _read_contract(budget):
    helper, _ = state._read_regular(PROFILE_HEAD_HELPER, 65536, budget)
    if hashlib.sha256(helper.replace(b"\r\n", b"\n")).hexdigest() != PROFILE_HEAD_HELPER_SHA256:
        raise state.ProjectionError("PROFILE_HEAD_HELPER_UNQUALIFIED")
    raw, _ = state._read_regular(PROFILE_CONTRACT, 65536, budget)
    value = state.strict_json(raw, budget)
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    if hashlib.sha256(canonical).hexdigest() != PROFILE_CONTRACT_SHA256:
        raise state.ProjectionError("PROFILE_SOURCE_CONTRACT_UNSUPPORTED")
    if (type(value) is not dict or type(value.get("schema_version")) is not int
            or value["schema_version"] != 1 or value.get("id") != PROFILE_CONTRACT_ID
            or value.get("image_id") != admission.PINNED_IMAGE_ID
            or value.get("base_contract_id") != state.SUPPORTED_CONTRACT_ID
            or value.get("base_contract_sha256") != state.SUPPORTED_CONTRACT_SHA256
            or type(value.get("files")) is not list or not 1 <= len(value["files"]) <= 12):
        raise state.ProjectionError("PROFILE_SOURCE_CONTRACT_UNSUPPORTED")
    seen = set()
    for item in value["files"]:
        if (type(item) is not dict or set(item) != {"path", "sha256", "bytes", "reference_url"}
                or type(item["path"]) is not str or len(item["path"]) > 240
                or not item["path"].startswith("/usr/local/lib/python3.13/site-packages/openhands/")
                or ".." in PurePosixPath(item["path"]).parts or item["path"] in seen
                or type(item["bytes"]) is not int or not 0 < item["bytes"] <= admission.SOURCE_LIMIT
                or type(item["sha256"]) is not str or state.SHA256.fullmatch(item["sha256"]) is None
                or type(item["reference_url"]) is not str):
            raise state.ProjectionError("PROFILE_SOURCE_CONTRACT_UNSUPPORTED")
        seen.add(item["path"])
    return value


def _read_inputs(root, budget):
    capture, contents, identities, members = state._read_snapshot(root, budget)
    if not capture["capture_complete"] or not capture["container_stable"]:
        raise state.ProjectionError("CAPTURE_COHERENCE_UNCONFIRMED")
    if not state._supported(capture["source_contract"]):
        raise state.ProjectionError("SOURCE_CONTRACT_UNSUPPORTED")
    if "settings" not in capture["projection_scope"] or "settings.json" not in contents:
        raise state.ProjectionError("SETTINGS_SCOPE_UNAVAILABLE")
    if any(entry["state"] == "unknown" for entry in capture["files"].values()):
        raise state.ProjectionError("CAPTURE_MEMBERS_UNQUALIFIED")
    value = state.strict_json(contents["settings.json"], budget)
    if any(state._matches(state._at(value, *path), expected) is not True for path, expected in (
        (("schema_version",), 7), (("agent_settings", "schema_version"), 10),
        (("conversation_settings", "schema_version"), 1),
    )):
        raise state.ProjectionError("SETTINGS_SCHEMA_UNSUPPORTED")
    name = _canonical_name(state._at(value, "active_profile"))
    return contents["settings.json"], name, identities, members


def _project_profile(data, budget):
    """Pure selected comparisons; missing fields stay unknown, without defaults."""
    if not isinstance(data, bytes) or not 0 < len(data) <= PROFILE_BYTE_LIMIT:
        raise state.ProjectionError("LLM_PROFILE_SIZE_UNQUALIFIED")
    value = state.strict_json(data, budget)
    if (type(value) is not dict or type(value.get("schema_version")) is not int
            or value["schema_version"] != 1 or type(value.get("model")) is not str
            or not value["model"] or len(value["model"]) > 4096):
        raise state.ProjectionError("LLM_PROFILE_SCHEMA_UNSUPPORTED")
    checks = {label: state._matches(state._at(value, field), target)
              for label, field, target in FIXED_TARGETS}
    checks.update({
        "provider_connection_absent": state._null(state._at(value, "provider_connection_id")),
        "subscription_vendor_absent": state._null(state._at(value, "subscription_vendor")),
        "extra_headers_empty": state._empty(state._at(value, "extra_headers"), dict, nullable=True),
        "extra_body_empty": state._empty(state._at(value, "litellm_extra_body"), dict),
    })
    # The normal serializer excludes fallback_strategy. Its absence cannot prove
    # absence of runtime fallback; an explicit non-null value is adverse evidence.
    if "fallback_strategy" in value and value["fallback_strategy"] is not None:
        checks["explicit_fallback_absent"] = False
    counts = {
        "matched_fields": sum(v is True for v in checks.values()),
        "mismatched_fields": sum(v is False for v in checks.values()),
        "unverified_fields": sum(v is None for v in checks.values()),
    }
    if counts["mismatched_fields"]:
        status, code = "blocked", "SAVED_LLM_FIELDS_DIFFER_FROM_PILOT"
    elif counts["unverified_fields"]:
        status, code = "unknown", "SAVED_LLM_FIELDS_UNVERIFIED"
    else:
        status, code = "verified", "SELECTED_SAVED_LLM_FIELDS_MATCH"
    result = _component(status, code, counts=counts, observations=checks)
    reference = value.get("provider_connection_id")
    if "provider_connection_id" not in value:
        # Absence is a saved-file observation. The direct field comparison above
        # stays unknown; this does not substitute a value into the saved object.
        provider = _component("verified", "PROVIDER_REFERENCE_ABSENT_FROM_SAVED_FILE",
                              observations={"reference_present": False})
    elif reference is None:
        provider = _component("verified", "NO_PROVIDER_REFERENCE_UNDER_REFERENCE_MAPPING",
                              observations={"reference_present": False})
    elif type(reference) is str and reference:
        provider = _component("unknown", "LINKED_PROVIDER_CONNECTION_UNINSPECTED",
                              observations={"reference_present": True})
    else:
        provider = _component("unknown", "PROVIDER_REFERENCE_NONCANONICAL",
                              observations={"reference_present": None})
    provider["observations"].update(reference_field_present="provider_connection_id" in value,
                                     connection_file_read=False, lookup_performed=False,
                                     effective_endpoint_qualified=False)
    credentials = _component("unknown", "CREDENTIALS_NOT_DECRYPTED_OR_VALIDATED",
                             observations={"secrets_decrypted": False,
                                           "secret_validity_qualified": False,
                                           "whole_profile_loadability_qualified": False})
    result["dependencies"] = {"provider_connection": provider, "credentials": credentials}
    budget.check()
    return result


def _decode_directory_head(raw, expected_name):
    if not isinstance(raw, bytes) or len(raw) > 32768:
        raise admission.AdmissionError("PROFILE_DIRECTORY_HEAD_INVALID")
    envelope = admission._json(raw)
    if (type(envelope) is not dict or set(envelope) != {"status", "stat_base64"}
            or type(envelope["status"]) is not int):
        raise admission.AdmissionError("PROFILE_DIRECTORY_HEAD_INVALID")
    if envelope["status"] == 404 and envelope["stat_base64"] is None:
        return None
    if envelope["status"] != 200 or type(envelope["stat_base64"]) is not str:
        raise admission.AdmissionError("PROFILE_DIRECTORY_HEAD_INVALID")
    encoded = envelope["stat_base64"]
    if len(encoded) > 16384:
        raise admission.AdmissionError("PROFILE_DIRECTORY_STAT_INVALID")
    try:
        decoded = base64.b64decode(encoded, validate=True)
        if base64.b64encode(decoded).decode("ascii") != encoded:
            raise ValueError
    except (ValueError, UnicodeError):
        raise admission.AdmissionError("PROFILE_DIRECTORY_STAT_INVALID") from None
    value = admission._json(decoded)
    if (type(value) is not dict or set(value) != {"name", "size", "mode", "mtime", "linkTarget"}
            or value["name"] != expected_name or type(value["size"]) is not int
            or not 0 <= value["size"] <= DIRECTORY_SIZE_LIMIT
            or type(value["mode"]) is not int or not 0 <= value["mode"] < (1 << 32)
            or value["mode"] & ~0o777 != GO_DIRECTORY_MODE
            or value["linkTarget"] != "" or type(value["mtime"]) is not str
            or MTIME.fullmatch(value["mtime"]) is None):
        raise admission.AdmissionError("PROFILE_DIRECTORY_STAT_UNQUALIFIED")
    return {"size": value["size"], "mode": value["mode"], "mtime": value["mtime"]}


def _profile_head(collector, kind, name=None):
    argv = ["pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
            str(PROFILE_HEAD_HELPER), "-Kind", kind]
    if kind == "profile":
        if type(name) is not str or CANONICAL_NAME.fullmatch(name) is None:
            raise admission.AdmissionError("LLM_PROFILE_SELECTION_UNQUALIFIED")
        argv.extend(("-CanonicalName", name))
    elif kind not in ("state_root", "profiles") or name is not None:
        raise admission.AdmissionError("PROFILE_HEAD_OPTIONS_INVALID")
    argv.extend(("-TimeoutSeconds", "8"))
    raw = collector.run(argv, 32768)
    if kind == "profile":
        return admission.decode_head(raw, name + ".json", max_file_bytes=PROFILE_BYTE_LIMIT)
    return _decode_directory_head(raw, ".openhands" if kind == "state_root" else "profiles")


def _profile_round(collector, name, expected_settings):
    parents_before = (_profile_head(collector, "state_root"), _profile_head(collector, "profiles"))
    if parents_before[0] is None:
        raise admission.AdmissionError("PROFILE_REFERENCE_ROOT_UNAVAILABLE")
    settings, settings_stat = collector.exact_file(admission.STATE_PATHS["settings.json"],
                                                  state.MEMBER_LIMITS["settings.json"])
    if settings != expected_settings:
        raise admission.AdmissionError("PROFILE_SETTINGS_BINDING_CHANGED")
    body, metadata = None, None
    if parents_before[1] is not None:
        metadata = _profile_head(collector, "profile", name)
        if metadata is not None:
            path = PROFILE_ROOT + "/" + name + ".json"
            raw = collector.docker(("container", "cp", admission.PINNED_CONTAINER_ID + ":" + path, "-"),
                                   PROFILE_BYTE_LIMIT + 10240)
            body = admission.read_exact_tar(raw, name + ".json", max_file_bytes=PROFILE_BYTE_LIMIT)
            if len(body) != metadata["size"]:
                raise admission.AdmissionError("PROFILE_CHANGED_DURING_READ")
        if _profile_head(collector, "profile", name) != metadata:
            raise admission.AdmissionError("PROFILE_CHANGED_DURING_READ")
    parents_after = (_profile_head(collector, "state_root"), _profile_head(collector, "profiles"))
    if parents_after != parents_before:
        raise admission.AdmissionError("PROFILE_PARENT_DIRECTORY_CHANGED")
    if collector.head(admission.STATE_PATHS["settings.json"], state.MEMBER_LIMITS["settings.json"]) != settings_stat:
        raise admission.AdmissionError("PROFILE_SETTINGS_BINDING_CHANGED")
    return body, {"parents": parents_before, "profile": metadata, "settings": settings_stat}


def _verify_profile_sources(collector, contract):
    for item in contract["files"]:
        raw = collector.docker(("container", "cp", admission.PINNED_CONTAINER_ID + ":" + item["path"], "-"),
                               item["bytes"] + 10240)
        body = admission.read_exact_tar(raw, PurePosixPath(item["path"]).name,
                                       max_file_bytes=item["bytes"])
        if len(body) != item["bytes"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
            raise admission.AdmissionError("INSTALLED_PROFILE_SOURCE_MISMATCH")


def _observed_environment(collector, guard):
    raw = collector.docker(("container", "inspect", "--format", admission.TARGET_CONFIG_FORMAT,
                            admission.PINNED_CONTAINER_ID), 65536)
    if hashlib.sha256(raw).hexdigest() != guard["environment_sha256"]:
        raise admission.AdmissionError("PROFILE_ENVIRONMENT_CHANGED")
    config = admission._json(raw)
    environment = {}
    for item in config["Env"]:
        key, value = item.split("=", 1)
        if key in environment:
            raise admission.AdmissionError("PROFILE_ENVIRONMENT_CHANGED")
        environment[key] = value
    return environment


def _root_projection(environment):
    selected = ("HOME", "OH_PERSISTENCE_DIR")
    if any(key.upper() in selected and key not in selected for key in environment):
        raise admission.AdmissionError("PROFILE_ENVIRONMENT_AMBIGUOUS")
    override, home = environment.get("OH_PERSISTENCE_DIR"), environment.get("HOME")
    if override:
        matches = override == admission.STATE_ROOT
    elif home:
        matches = home == "/home/openhands"
    else:
        matches = None
    return _component("verified" if matches is True else "unknown",
                      "CONFIGURED_PROFILE_BASE_MATCHES_REFERENCE" if matches is True else "PROFILE_RUNTIME_BASE_UNQUALIFIED",
                      observations={"configured_base_matches_reference_root": matches,
                                    "configured_home_present": "HOME" in environment,
                                    "configured_persistence_override_present": "OH_PERSISTENCE_DIR" in environment,
                                    "effective_runtime_base_attested": False,
                                    "other_roots_searched": False})


def observe_stopped_profile(snapshot_dir, *, timeout_seconds=120.0, runner=admission.run_bounded):
    """Two source/settings/profile rounds bound one conditional saved-file report.

Only the known settings file and selected profile are freshly copied privately.
Old snapshot members are integrity-checked but no database is opened or freshly
copied. Repeated stopped observations are not an atomic snapshot or a lock.
"""
    seconds = admission._positive_number(timeout_seconds, maximum=300.0)
    budget = state.Budget(seconds)
    collector = admission.Collector(runner, seconds)
    report = _report()
    try:
        root = Path(snapshot_dir)
        profile_contract = _read_contract(budget)
        original_contract = admission._read_contract()
        settings, name, identities, members = _read_inputs(root, budget)
        before = collector.guard()
        sources_before = collector.verify_sources(original_contract)
        _verify_profile_sources(collector, profile_contract)
        environment = _observed_environment(collector, before)
        root_component = _root_projection(environment)
        if collector.guard() != before:
            raise admission.AdmissionError("PROFILE_IDENTITY_CHANGED")
        first, first_stat = _profile_round(collector, name, settings)
        if collector.guard() != before:
            raise admission.AdmissionError("PROFILE_IDENTITY_CHANGED")
        second, second_stat = _profile_round(collector, name, settings)
        if second != first or second_stat != first_stat:
            raise admission.AdmissionError("PROFILE_CONTENT_CHANGED")
        del second
        _verify_profile_sources(collector, profile_contract)
        if collector.verify_sources(original_contract) != sources_before:
            raise admission.AdmissionError("PROFILE_SOURCE_CHANGED")
        if _observed_environment(collector, before) != environment or collector.guard() != before:
            raise admission.AdmissionError("PROFILE_IDENTITY_CHANGED")
        if first is None:
            profile_component = _component("blocked", "SELECTED_PROFILE_ABSENT_AT_REFERENCE_ROOT")
        else:
            profile_component = _project_profile(first, budget)
            report["components"].update(profile_component.pop("dependencies"))
        report["components"].update(saved_llm_profile=profile_component, profile_root=root_component)
        state._unchanged(root, identities, members, budget)
        budget.check()
        report.update(snapshot_integrity_verified=True, source_contract_supported=True,
                      stopped_observation_complete=True, settings_binding_verified=True,
                      installed_profile_sources_matched=True, configured_environment_observed=True,
                      selected_reference_validated=True,
                      profile_directory_present=first_stat["parents"][1] is not None,
                      profile_file_present=first is not None,
                      capture_evidence="two_matching_stopped_observations_not_atomic_or_runtime_attested",
                      inventory_count=len(before["ids"]), shared_state_containers=len(before["shared"]),
                      installed_public_files_matched=len(original_contract["files"]) + len(profile_contract["files"]))
    except (state.ProjectionError, admission.AdmissionError) as error:
        _invalidate(report, error.code)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        _invalidate(report, "LLM_PROFILE_OBSERVATION_FAILED")
    report["command_count"] = collector.command_count
    return report


def main(argv=None):
    parser = admission.SafeArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--observe-stopped-container", action="store_true",
                        help="Read one profile from the pinned stopped target; never start or exec it.")
    parser.add_argument("--timeout-seconds", type=float, default=120.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.observe_stopped_container:
        parser.error("Explicit observation flag required")
    try:
        admission._positive_number(args.timeout_seconds, maximum=300.0)
    except admission.AdmissionError:
        parser.error("Invalid budget")
    report = observe_stopped_profile(args.snapshot, timeout_seconds=args.timeout_seconds)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print("Saved LLM profile: startup admission remains BLOCKED.")
        for name, component in report["components"].items():
            print(name + ": " + component["status"] + " (" + ", ".join(component["codes"]) + ")")
        if report["errors"]:
            print("Report codes: " + ", ".join(report["errors"]))
    return 3 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
