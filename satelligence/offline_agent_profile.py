"""Observe a bounded agent-profile catalog from the pinned stopped container.

The catalog stays in memory. No extraction, application import, profile-store
construction, settings write, credential lookup, container start or inference
is performed. Saved-file resolution never establishes effective runtime policy.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from uuid import UUID

import offline_admission as admission
import offline_admission_state as state
import offline_llm_profile as llm_profile


HERE = Path(__file__).resolve().parent
AGENT_CONTRACT = HERE / "offline-agent-profile-contract.json"
AGENT_CONTRACT_ID = "canvas-1.40.0-agent-profile-v1"
AGENT_CONTRACT_SHA256 = "0e3eb8eadf30b5aacc64c733f1345fba10cae5d6d94a8bdbb7c009ce200e001a"
AGENT_HEAD_HELPER = HERE / "Get-DockerAgentProfileMetadata.ps1"
AGENT_HEAD_HELPER_SHA256 = "4c5c50ec4d95d02a197202d94f49ae862fda79d9b9763f30af42d5d53a792319"
CATALOG_ROOT = admission.STATE_ROOT + "/agent-profiles"
CATALOG_FILE_LIMIT = 50
PROFILE_BYTE_LIMIT = 128 * 1024
CATALOG_JSON_BYTE_LIMIT = 2 * 1024 * 1024
CATALOG_TAR_BYTE_LIMIT = 3 * 1024 * 1024
LOCK_NAME = ".agent-profiles.lock"
UUID_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")
POLICY_KEYS = (
    "openhands_agent", "expected_agent_class", "terminal_spec_only",
    "one_tool_at_a_time", "classifier_disabled", "meta_profile_reference_absent",
    "mcp_server_selection_empty", "secret_selection_empty", "integration_selection_empty",
    "persona_override_absent", "system_suffix_absent",
    "condenser_has_no_llm_under_reference_mapping", "critic_disabled",
    "iterative_refinement_disabled", "public_skill_selection_empty",
)


def _component(status="unknown", code="NOT_INSPECTED", *, counts=None, observations=None):
    return {"status": status, "codes": [code], "counts": counts or {},
            "observations": observations or {}}


def _report():
    return {
        "schema_version": 1, "mode": "stopped_agent_profile_observation",
        "scope": "selected_saved_agent_fields_at_captured_reference_root",
        "admission": "BLOCKED", "executable": False,
        "capture_evidence": "not_observed",
        "snapshot_integrity_verified": False, "source_contract_supported": False,
        "stopped_observation_complete": False, "settings_binding_verified": False,
        "installed_agent_sources_matched": False, "configured_environment_observed": False,
        "selected_reference_validated": False, "agent_catalog_directory_present": None,
        "catalog_contents_persisted": False, "fresh_database_members_read": False,
        "effective_profile_verified": False, "command_count": 0, "errors": [],
        "components": {
            "agent_catalog": _component(), "saved_agent_profile": _component(),
            "llm_selection": _component(), "profile_root": _component(),
            "skills": _component("unknown", "SKILL_SOURCES_UNINSPECTED"),
            "credentials": _component("unknown", "CREDENTIAL_STORES_UNINSPECTED",
                observations={"credential_stores_requested": False, "secrets_decrypted": False,
                              "secret_validity_qualified": False, "whole_profile_loadability_qualified": False}),
            "effective_policy": _component("unknown", "EFFECTIVE_CONVERSATION_NOT_OBSERVED"),
            "startup_effects": _component("blocked", "STARTUP_STILL_HAS_STATEFUL_EFFECTS"),
            "runtime": _component("unknown", "ACTIVE_BINARY_AND_RUNTIME_CONSUMERS_UNQUALIFIED"),
        },
    }


def _invalidate(report, code):
    report.clear()
    report.update(_report())
    report["errors"] = [code]


def _canonical_uuid(value):
    if (type(value) is not str or UUID_PATTERN.fullmatch(value) is None
            or str(UUID(value)) != value):
        raise state.ProjectionError("AGENT_PROFILE_ID_UNQUALIFIED")
    return value


def _filename_stem(filename):
    if type(filename) is not str or not filename.endswith(".json"):
        raise state.ProjectionError("AGENT_CATALOG_FILENAME_UNQUALIFIED")
    stem = filename[:-5]
    if (llm_profile.CANONICAL_NAME.fullmatch(stem) is None or stem.endswith(".json")):
        # name_for_id returns a stem, but load removes one more .json suffix.
        # Reject names whose ID -> stem -> load path would change the file.
        raise state.ProjectionError("AGENT_CATALOG_FILENAME_UNQUALIFIED")
    return stem


def _read_contract(budget):
    helper, _ = state._read_regular(AGENT_HEAD_HELPER, 65536, budget)
    if hashlib.sha256(helper.replace(b"\r\n", b"\n")).hexdigest() != AGENT_HEAD_HELPER_SHA256:
        raise state.ProjectionError("AGENT_HEAD_HELPER_UNQUALIFIED")
    raw, _ = state._read_regular(AGENT_CONTRACT, 65536, budget)
    value = state.strict_json(raw, budget)
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    if hashlib.sha256(canonical).hexdigest() != AGENT_CONTRACT_SHA256:
        raise state.ProjectionError("AGENT_SOURCE_CONTRACT_UNSUPPORTED")
    if (type(value) is not dict or type(value.get("schema_version")) is not int
            or value["schema_version"] != 1 or value.get("id") != AGENT_CONTRACT_ID
            or value.get("image_id") != admission.PINNED_IMAGE_ID
            or value.get("base_contract_id") != state.SUPPORTED_CONTRACT_ID
            or value.get("base_contract_sha256") != state.SUPPORTED_CONTRACT_SHA256
            or value.get("llm_profile_contract_id") != llm_profile.PROFILE_CONTRACT_ID
            or value.get("llm_profile_contract_sha256") != llm_profile.PROFILE_CONTRACT_SHA256
            or type(value.get("files")) is not list or not 1 <= len(value["files"]) <= 12):
        raise state.ProjectionError("AGENT_SOURCE_CONTRACT_UNSUPPORTED")
    seen = set()
    for item in value["files"]:
        if (type(item) is not dict or set(item) != {"path", "sha256", "bytes", "reference_url"}
                or type(item["path"]) is not str or len(item["path"]) > 240
                or not item["path"].startswith("/usr/local/lib/python3.13/site-packages/openhands/")
                or ".." in PurePosixPath(item["path"]).parts or item["path"] in seen
                or type(item["bytes"]) is not int or not 0 < item["bytes"] <= admission.SOURCE_LIMIT
                or type(item["sha256"]) is not str or state.SHA256.fullmatch(item["sha256"]) is None
                or type(item["reference_url"]) is not str):
            raise state.ProjectionError("AGENT_SOURCE_CONTRACT_UNSUPPORTED")
        seen.add(item["path"])
    return value


def _read_inputs(root, budget):
    settings, llm_name, identities, members = llm_profile._read_inputs(root, budget)
    value = state.strict_json(settings, budget)
    selected_id = _canonical_uuid(state._at(value, "active_agent_profile_id"))
    return settings, selected_id, llm_name, identities, members


def _octal(field):
    # USTAR uses ASCII octal. Do not accept GNU/base-256 or signed numbers.
    if not field or re.fullmatch(rb"[ \x00]*[0-7]+[ \x00]*", field) is None:
        raise admission.AdmissionError("AGENT_ARCHIVE_HEADER_INVALID")
    return int(field.strip(b" \x00"), 8)


def _decode_catalog(raw, budget):
    """Decode a complete bounded USTAR directory in memory without extraction.

    Directory copying is recursive at the transport layer: unexpected private
    bytes can enter the bounded stream before a member is rejected here.
    """
    if (not isinstance(raw, bytes) or not 1536 <= len(raw) <= CATALOG_TAR_BYTE_LIMIT
            or len(raw) % 512):
        raise admission.AdmissionError("AGENT_ARCHIVE_SIZE_INVALID")
    budget.check()
    result = {"root": None, "lock": None, "members": {}}
    offset, total_bytes, entries = 0, 0, 0
    while offset < len(raw):
        budget.check()
        header = raw[offset:offset + 512]
        if not any(header):
            if len(raw) - offset < 1024 or any(raw[offset:]):
                raise admission.AdmissionError("AGENT_ARCHIVE_TERMINATOR_INVALID")
            if result["root"] is None:
                raise admission.AdmissionError("AGENT_ARCHIVE_ROOT_MISSING")
            return result
        entries += 1
        if entries > CATALOG_FILE_LIMIT + 2:
            raise admission.AdmissionError("AGENT_CATALOG_FILE_LIMIT")
        if header[156:157] not in (b"0", b"\x00", b"5"):
            raise admission.AdmissionError("AGENT_ARCHIVE_MEMBER_TYPE")
        if header[257:263] != b"ustar\x00" or header[263:265] != b"00":
            raise admission.AdmissionError("AGENT_ARCHIVE_FORMAT_UNSUPPORTED")
        if any(header[157:257]) or any(header[345:512]):
            raise admission.AdmissionError("AGENT_ARCHIVE_PATH_INVALID")
        try:
            name_bytes, separator, padding = header[:100].partition(b"\x00")
            if separator and any(padding):
                raise ValueError
            name = name_bytes.decode("ascii", "strict")
            mode, uid, gid, size, mtime = (
                _octal(header[start:end])
                for start, end in ((100, 108), (108, 116), (116, 124), (124, 136), (136, 148))
            )
            _octal(header[148:156])
            member = tarfile.TarInfo.frombuf(header, encoding="ascii", errors="strict")
        except (tarfile.TarError, ValueError, UnicodeError):
            raise admission.AdmissionError("AGENT_ARCHIVE_HEADER_INVALID") from None
        if (member.name != name.rstrip("/") or member.linkname or member.pax_headers
                or getattr(member, "sparse", None) or mode & ~0o777
                or member.size != size or member.mode != mode
                or member.uid != uid or member.gid != gid or member.mtime != mtime):
            raise admission.AdmissionError("AGENT_ARCHIVE_MEMBER_INVALID")
        metadata = {"mode": mode, "uid": uid, "gid": gid, "size": size, "mtime": mtime}
        end = offset + 512 + size
        padded_end = offset + 512 + ((size + 511) // 512) * 512
        if padded_end + 1024 > len(raw):
            raise admission.AdmissionError("AGENT_ARCHIVE_TRUNCATED")
        if any(raw[end:padded_end]):
            raise admission.AdmissionError("AGENT_ARCHIVE_PADDING_INVALID")
        if entries == 1:
            if name not in ("agent-profiles", "agent-profiles/") or not member.isdir() or size:
                raise admission.AdmissionError("AGENT_ARCHIVE_ROOT_INVALID")
            result["root"] = metadata
        else:
            if not member.isfile() or not name.startswith("agent-profiles/"):
                raise admission.AdmissionError("AGENT_ARCHIVE_MEMBER_TYPE")
            filename = name[len("agent-profiles/"):]
            if filename == LOCK_NAME:
                if size or result["lock"] is not None:
                    raise admission.AdmissionError("AGENT_CATALOG_LOCK_UNQUALIFIED")
                result["lock"] = metadata
            else:
                _filename_stem(filename)
                if filename in result["members"]:
                    raise admission.AdmissionError("AGENT_CATALOG_DUPLICATE_MEMBER")
                if len(result["members"]) >= CATALOG_FILE_LIMIT:
                    raise admission.AdmissionError("AGENT_CATALOG_FILE_LIMIT")
                if not 0 < size <= PROFILE_BYTE_LIMIT:
                    raise admission.AdmissionError("AGENT_PROFILE_SIZE_UNQUALIFIED")
                total_bytes += size
                if total_bytes > CATALOG_JSON_BYTE_LIMIT:
                    raise admission.AdmissionError("AGENT_CATALOG_JSON_LIMIT")
                result["members"][filename] = {"body": raw[offset + 512:end], "metadata": metadata}
        offset = padded_end
    raise admission.AdmissionError("AGENT_ARCHIVE_TERMINATOR_INVALID")


def _empty_selection(value):
    # Explicit null selects all supplied resources in the pinned resolver.
    if value is None:
        return False
    if type(value) is not list or any(type(item) is not str or not item for item in value):
        return None
    return not value


def _policy_component(value):
    checks = {key: None for key in POLICY_KEYS}
    checks["openhands_agent"] = value["agent_kind"] == "openhands"
    if checks["openhands_agent"]:
        verification = state._at(value, "verification")
        checks.update({
            "expected_agent_class": state._matches(state._at(value, "agent"), "CodeActAgent"),
            "terminal_spec_only": state._terminal_spec(state._at(value, "tools")),
            "one_tool_at_a_time": state._matches(state._at(value, "tool_concurrency_limit"), 1),
            "classifier_disabled": state._matches(state._at(value, "enable_classify_and_switch_llm_tool"), False),
            "meta_profile_reference_absent": state._null(state._at(value, "meta_profile_ref")),
            "mcp_server_selection_empty": _empty_selection(state._at(value, "mcp_server_refs")),
            "secret_selection_empty": _empty_selection(state._at(value, "secret_refs")),
            "integration_selection_empty": _empty_selection(state._at(value, "integration_refs")),
            "persona_override_absent": state._null(state._at(value, "persona")),
            "system_suffix_absent": state._null(state._at(value, "system_message_suffix")),
            "condenser_has_no_llm_under_reference_mapping": state._condenser_no_llm(state._at(value, "condenser")),
            "critic_disabled": state._matches(state._at(verification, "critic_enabled"), False),
            "iterative_refinement_disabled": state._matches(state._at(verification, "enable_iterative_refinement"), False),
            "public_skill_selection_empty": _empty_selection(state._at(value, "public_skills")),
        })
    counts = {"matched_fields": sum(v is True for v in checks.values()),
              "mismatched_fields": sum(v is False for v in checks.values()),
              "unverified_fields": sum(v is None for v in checks.values())}
    if counts["mismatched_fields"]:
        status, code = "blocked", "SAVED_AGENT_FIELDS_DIFFER_FROM_PILOT"
    elif counts["unverified_fields"]:
        status, code = "unknown", "SAVED_AGENT_FIELDS_UNVERIFIED"
    else:
        status, code = "verified", "SELECTED_SAVED_AGENT_FIELDS_MATCH"
    return _component(status, code, counts=counts, observations=checks)


def _project_catalog(catalog, selected_uuid, selected_llm_name, budget):
    """Validate the whole accepted identity catalog before resolving one UUID.

    Only selected fields are projected; opaque siblings are not rendered or
    treated as proof that the complete application model will accept a file.
    """
    _canonical_uuid(selected_uuid)
    if (type(selected_llm_name) is not str
            or llm_profile.CANONICAL_NAME.fullmatch(selected_llm_name) is None):
        raise state.ProjectionError("LLM_PROFILE_SELECTION_UNQUALIFIED")
    if (type(catalog) is not dict or set(catalog) != {"root", "lock", "members"}
            or type(catalog["members"]) is not dict or len(catalog["members"]) > CATALOG_FILE_LIMIT):
        raise state.ProjectionError("AGENT_CATALOG_UNQUALIFIED")
    selected, identifiers, total_bytes = None, set(), 0
    for filename, entry in catalog["members"].items():
        budget.check()
        stem = _filename_stem(filename)
        if type(entry) is not dict or set(entry) != {"body", "metadata"}:
            raise state.ProjectionError("AGENT_CATALOG_UNQUALIFIED")
        body = entry["body"]
        if not isinstance(body, bytes) or not 0 < len(body) <= PROFILE_BYTE_LIMIT:
            raise state.ProjectionError("AGENT_PROFILE_SIZE_UNQUALIFIED")
        total_bytes += len(body)
        if total_bytes > CATALOG_JSON_BYTE_LIMIT:
            raise state.ProjectionError("AGENT_CATALOG_JSON_LIMIT")
        value = state.strict_json(body, budget)
        if (type(value) is not dict or type(value.get("schema_version")) is not int
                or value["schema_version"] != 4 or value.get("agent_kind") not in ("openhands", "acp")
                or type(value.get("name")) is not str or value["name"] != stem
                or type(value.get("revision")) is not int or value["revision"] < 0):
            raise state.ProjectionError("AGENT_PROFILE_SCHEMA_UNSUPPORTED")
        identifier = _canonical_uuid(value.get("id"))
        if identifier in identifiers:
            raise state.ProjectionError("AGENT_CATALOG_DUPLICATE_ID")
        identifiers.add(identifier)
        if value["agent_kind"] == "openhands":
            llm_profile._canonical_name(value.get("llm_profile_ref"))
        elif "llm_profile_ref" in value:
            raise state.ProjectionError("AGENT_PROFILE_SCHEMA_UNSUPPORTED")
        if identifier == selected_uuid:
            selected = value
    found = selected is not None
    result = {
        "agent_catalog": _component("verified", "COMPLETE_SUPPORTED_AGENT_CATALOG_OBSERVED",
            counts={"profile_files": len(catalog["members"]), "selected_id_matches": int(found)},
            observations={"complete_catalog_validated": True, "selected_id_found": found,
                          "selected_id_unique": found, "lock_file_present": catalog["lock"] is not None,
                          "lock_ownership_verified": False}),
        "saved_agent_profile": _component("blocked", "SELECTED_AGENT_PROFILE_ABSENT_AT_REFERENCE_ROOT"),
        "llm_selection": _component("unknown", "SELECTED_AGENT_LLM_UNRESOLVED",
            observations={"canonical_reference_matches_settings": None,
                          "llm_profile_body_read": False, "effective_endpoint_qualified": False}),
        "skills": _component("unknown", "SKILL_SOURCES_UNINSPECTED",
            observations={"no_discovered_skill_exclusions": None, "public_catalog_disabled": None,
                          "reference_mapping_loads_project_skills": None,
                          "all_skill_loading_disabled_verified": False, "skill_catalog_read": False}),
    }
    if found:
        result["saved_agent_profile"] = _policy_component(selected)
        if selected["agent_kind"] == "openhands":
            same = llm_profile._canonical_name(selected["llm_profile_ref"]) == selected_llm_name
            result["llm_selection"].update(status="verified" if same else "blocked",
                codes=["SAVED_AGENT_LLM_REFERENCE_MATCHES_SETTINGS" if same
                       else "AGENT_LLM_REFERENCE_DIFFERS_FROM_SETTINGS"])
            result["llm_selection"]["observations"]["canonical_reference_matches_settings"] = same
            exclusions = state._at(selected, "disabled_skills")
            no_exclusions = (not exclusions) if (type(exclusions) is list
                and all(type(item) is str and item for item in exclusions)) else None
            result["skills"]["codes"] = ["PROJECT_AND_USER_SKILLS_UNQUALIFIED"]
            result["skills"]["observations"].update(
                no_discovered_skill_exclusions=no_exclusions,
                public_catalog_disabled=_empty_selection(state._at(selected, "public_skills")),
                reference_mapping_loads_project_skills=True)
        else:
            result["llm_selection"].update(status="blocked", codes=["SELECTED_AGENT_PROFILE_IS_ACP"])
    budget.check()
    return result


def _catalog_head(collector, kind):
    if kind not in ("state_root", "agent_profiles"):
        raise admission.AdmissionError("AGENT_HEAD_OPTIONS_INVALID")
    raw = collector.run(("pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
                         str(AGENT_HEAD_HELPER), "-Kind", kind, "-TimeoutSeconds", "8"), 32768)
    return llm_profile._decode_directory_head(raw, ".openhands" if kind == "state_root" else "agent-profiles")


def _catalog_round(collector, expected_settings, budget):
    parents_before = (_catalog_head(collector, "state_root"), _catalog_head(collector, "agent_profiles"))
    if parents_before[0] is None:
        raise admission.AdmissionError("AGENT_REFERENCE_ROOT_UNAVAILABLE")
    settings, settings_stat = collector.exact_file(admission.STATE_PATHS["settings.json"],
                                                  state.MEMBER_LIMITS["settings.json"])
    if settings != expected_settings:
        raise admission.AdmissionError("AGENT_SETTINGS_BINDING_CHANGED")
    catalog = None
    if parents_before[1] is not None:
        raw = collector.docker(("container", "cp", admission.PINNED_CONTAINER_ID + ":" + CATALOG_ROOT, "-"),
                               CATALOG_TAR_BYTE_LIMIT)
        catalog = _decode_catalog(raw, budget)
        # HEAD uses Go FileMode; USTAR stores only Unix permissions. Both refer
        # to the same directory, while the directory inode size is not tar size.
        head = parents_before[1]
        if (catalog["root"]["mode"] != head["mode"] & 0o777
                or catalog["root"]["mtime"] != _head_mtime_seconds(head["mtime"])):
            raise admission.AdmissionError("AGENT_CATALOG_ROOT_CHANGED")
    parents_after = (_catalog_head(collector, "state_root"), _catalog_head(collector, "agent_profiles"))
    if parents_after != parents_before:
        raise admission.AdmissionError("AGENT_PARENT_DIRECTORY_CHANGED")
    if collector.head(admission.STATE_PATHS["settings.json"], state.MEMBER_LIMITS["settings.json"]) != settings_stat:
        raise admission.AdmissionError("AGENT_SETTINGS_BINDING_CHANGED")
    return catalog, {"parents": parents_before, "settings": settings_stat}


def _head_mtime_seconds(value):
    from datetime import datetime
    try:
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())
    except (ValueError, OverflowError, OSError):
        raise admission.AdmissionError("AGENT_CATALOG_ROOT_TIME_UNQUALIFIED") from None


def _verify_agent_sources(collector, contract):
    for item in contract["files"]:
        raw = collector.docker(("container", "cp", admission.PINNED_CONTAINER_ID + ":" + item["path"], "-"),
                               item["bytes"] + 10240)
        body = admission.read_exact_tar(raw, PurePosixPath(item["path"]).name, max_file_bytes=item["bytes"])
        if len(body) != item["bytes"] or hashlib.sha256(body).hexdigest() != item["sha256"]:
            raise admission.AdmissionError("INSTALLED_AGENT_SOURCE_MISMATCH")


def observe_stopped_agent_profile(snapshot_dir, *, timeout_seconds=120.0, runner=admission.run_bounded):
    """Bind two complete in-memory catalog observations to one saved selection.

    The fresh private scope is settings plus the bounded recursive catalog
    archive. Old snapshot members are integrity-checked; no database is opened
    or freshly copied. Matching observations are not an atomic snapshot/lock.
    """
    seconds = admission._positive_number(timeout_seconds, maximum=300.0)
    budget = state.Budget(seconds)
    collector = admission.Collector(runner, seconds)
    collector.deadline = min(collector.deadline, budget.deadline)
    report = _report()
    try:
        root = Path(snapshot_dir)
        agent_contract = _read_contract(budget)
        profile_contract = llm_profile._read_contract(budget)
        original_contract = admission._read_contract()
        settings, identifier, llm_name, identities, members = _read_inputs(root, budget)
        before = collector.guard()
        sources_before = collector.verify_sources(original_contract)
        llm_profile._verify_profile_sources(collector, profile_contract)
        _verify_agent_sources(collector, agent_contract)
        environment = llm_profile._observed_environment(collector, before)
        root_component = llm_profile._root_projection(environment)
        if collector.guard() != before:
            raise admission.AdmissionError("AGENT_IDENTITY_CHANGED")
        first, first_stat = _catalog_round(collector, settings, budget)
        if collector.guard() != before:
            raise admission.AdmissionError("AGENT_IDENTITY_CHANGED")
        second, second_stat = _catalog_round(collector, settings, budget)
        if second != first or second_stat != first_stat:
            raise admission.AdmissionError("AGENT_CATALOG_CHANGED")
        del second
        _verify_agent_sources(collector, agent_contract)
        llm_profile._verify_profile_sources(collector, profile_contract)
        if collector.verify_sources(original_contract) != sources_before:
            raise admission.AdmissionError("AGENT_SOURCE_CHANGED")
        if llm_profile._observed_environment(collector, before) != environment or collector.guard() != before:
            raise admission.AdmissionError("AGENT_IDENTITY_CHANGED")
        if first is None:
            report["components"]["agent_catalog"] = _component("blocked", "AGENT_CATALOG_ABSENT_AT_REFERENCE_ROOT")
            report["components"]["saved_agent_profile"] = _component("blocked", "SELECTED_AGENT_PROFILE_ABSENT_AT_REFERENCE_ROOT")
        else:
            report["components"].update(_project_catalog(first, identifier, llm_name, budget))
        report["components"]["profile_root"] = root_component
        state._unchanged(root, identities, members, budget)
        budget.check()
        report.update(snapshot_integrity_verified=True, source_contract_supported=True,
                      stopped_observation_complete=True, settings_binding_verified=True,
                      installed_agent_sources_matched=True, configured_environment_observed=True,
                      selected_reference_validated=True, agent_catalog_directory_present=first is not None,
                      capture_evidence="two_matching_stopped_observations_not_atomic_or_runtime_attested",
                      inventory_count=len(before["ids"]), shared_state_containers=len(before["shared"]),
                      installed_public_files_matched=len(original_contract["files"])
                          + len(profile_contract["files"]) + len(agent_contract["files"]))
    except (state.ProjectionError, admission.AdmissionError) as error:
        _invalidate(report, error.code)
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        _invalidate(report, "AGENT_PROFILE_OBSERVATION_FAILED")
    report["command_count"] = collector.command_count
    return report


def main(argv=None):
    parser = admission.SafeArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--observe-stopped-container", action="store_true",
                        help="Read the bounded agent catalog from the pinned stopped target.")
    parser.add_argument("--timeout-seconds", type=float, default=120.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.observe_stopped_container:
        parser.error("Explicit observation flag required")
    try:
        admission._positive_number(args.timeout_seconds, maximum=300.0)
    except admission.AdmissionError:
        parser.error("Invalid budget")
    report = observe_stopped_agent_profile(args.snapshot, timeout_seconds=args.timeout_seconds)
    if args.json:
        print(json.dumps(report, sort_keys=True))
    else:
        print("Saved agent profile: startup admission remains BLOCKED.")
        for name, component in report["components"].items():
            print(name + ": " + component["status"] + " (" + ", ".join(component["codes"]) + ")")
        if report["errors"]:
            print("Report codes: " + ", ".join(report["errors"]))
    return 3 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
