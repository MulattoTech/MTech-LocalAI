"""Independent hostile archives and synthetic ledgers for an agent catalog.

No application store, native container, private deployment state, process, or
endpoint is used. Catalog bodies are fixtures in memory, never extracted.
"""
import base64
import contextlib
import copy
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import time
import unittest
from unittest import mock

import offline_admission as admission
import offline_admission_state as state
import offline_agent_profile as agent_profile
import offline_llm_profile as llm_profile
from test_offline_admission import FakeDockerLedger, PRIVATE as LEDGER_PRIVATE, encoded
from test_offline_state import PRIVATE as STATE_PRIVATE, SnapshotFixture, fingerprint, selected_settings


PRIVATE = "agent-catalog-private-canary-8c71"
SELECTED_ID = "12345678-1234-4234-8234-123456789abc"
OTHER_ID = "22345678-1234-4234-8234-123456789abc"
SELECTED_NAME = "PrivatePilot8c71"
LLM_NAME = "PrivateLlm8c71"
ROOT = "agent-profiles"
LOCK = ".agent-profiles.lock"
CATALOG_PATH = "/home/openhands/.openhands/agent-profiles"
GO_MODE_DIR = 1 << 31
GO_MODE_SYMLINK = 1 << 27
POLICY_KEYS = {
    "openhands_agent", "expected_agent_class", "terminal_spec_only",
    "one_tool_at_a_time", "classifier_disabled", "meta_profile_reference_absent",
    "mcp_server_selection_empty", "secret_selection_empty", "integration_selection_empty",
    "persona_override_absent", "system_suffix_absent",
    "condenser_has_no_llm_under_reference_mapping", "critic_disabled",
    "iterative_refinement_disabled", "public_skill_selection_empty",
}
PUBLIC_AGENT_PATHS = (
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/profiles/agent_profile_store.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/profiles/agent_profile.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/profiles/resolver.py",
    "/usr/local/lib/python3.13/site-packages/openhands/agent_server/agent_profiles_router.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/tool/spec.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/tool/defaults.py",
)
PUBLIC_LLM_PATH = "/usr/local/lib/python3.13/site-packages/openhands/sdk/llm/llm_profile_store.py"


def saved_agent(*, name=SELECTED_NAME, identifier=SELECTED_ID):
    """Explicit schema-4 fixture transcribed from the pinned source contract."""
    return {
        "schema_version": 4, "agent_kind": "openhands", "id": identifier,
        "name": name, "revision": 0, "llm_profile_ref": LLM_NAME,
        "agent": "CodeActAgent", "tools": [{"name": "terminal", "params": {}}],
        "persona": None, "system_message_suffix": None,
        "disabled_skills": [], "public_skills": [],
        "condenser": {"condenser_kind": "no_op", "enabled": False},
        "verification": {"critic_enabled": False, "critic_mode": "finish_and_message",
                         "enable_iterative_refinement": False, "critic_threshold": 0.6,
                         "max_refinement_iterations": 3, "critic_server_url": None,
                         "critic_model_name": None},
        "enable_classify_and_switch_llm_tool": False, "meta_profile_ref": None,
        "tool_concurrency_limit": 1, "mcp_server_refs": [], "secret_refs": [],
        "integration_refs": [],
    }


def member(name, body=b"", *, kind=tarfile.REGTYPE, mode=0o600, linkname="", mtime=1795165200):
    info = tarfile.TarInfo(name)
    info.type = kind
    info.mode = mode
    info.size = len(body)
    info.uid = 1000
    info.gid = 1000
    info.mtime = mtime
    info.linkname = linkname
    return info, body


def catalog_archive(entries=(), *, root=True, root_name=ROOT + "/", archive_format=tarfile.USTAR_FORMAT):
    """Create real tar records through stdlib, independent of decoder internals."""
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w", format=archive_format) as writer:
        if root:
            info, body = member(root_name, kind=tarfile.DIRTYPE, mode=0o700)
            writer.addfile(info, io.BytesIO(body))
        for info, body in entries:
            writer.addfile(info, io.BytesIO(body))
    return output.getvalue()


def profile_member(name=SELECTED_NAME, value=None, **metadata):
    if value is None:
        value = saved_agent(name=name)
    body = value if isinstance(value, bytes) else encoded(value)
    return member(ROOT + "/" + name + ".json", body, **metadata)


def changed_checksum_header(raw, offset, field_slice, value):
    result = bytearray(raw)
    start, end = field_slice
    result[offset + start:offset + end] = value
    result[offset + 148:offset + 156] = b" " * 8
    result[offset + 148:offset + 156] = ("%06o\0 " % sum(result[offset:offset + 512])).encode("ascii")
    return bytes(result)


class CatalogArchiveTests(unittest.TestCase):
    def decode(self, raw):
        return agent_profile._decode_catalog(raw, state.Budget(2))

    def rejects(self, raw):
        with self.assertRaises((state.ProjectionError, admission.AdmissionError)) as failure:
            self.decode(raw)
        self.assertNotIn(PRIVATE, str(failure.exception))
        self.assertLess(len(str(failure.exception)), 100)

    def test_root_json_and_optional_zero_byte_lock_are_preserved_as_distinct_evidence(self):
        body = encoded(saved_agent())
        raw = catalog_archive([profile_member(value=body), member(ROOT + "/" + LOCK)])
        catalog = self.decode(raw)
        self.assertEqual(set(catalog), {"root", "lock", "members"})
        self.assertEqual(set(catalog["members"]), {SELECTED_NAME + ".json"})
        self.assertEqual(catalog["members"][SELECTED_NAME + ".json"]["body"], body)
        for metadata in (catalog["root"], catalog["lock"], catalog["members"][SELECTED_NAME + ".json"]["metadata"]):
            self.assertEqual(set(metadata), {"mode", "uid", "gid", "mtime", "size"})
        self.assertEqual(catalog["lock"]["size"], 0)
        without = self.decode(catalog_archive([profile_member(value=body)]))
        self.assertIsNone(without["lock"])
        self.assertNotEqual(catalog, without)

    def test_empty_catalog_requires_a_real_root_record(self):
        for root_name in (ROOT, ROOT + "/"):
            value = self.decode(catalog_archive(root_name=root_name))
            self.assertEqual(value["members"], {})
            self.assertIsNone(value["lock"])
        for raw in (b"", b"\0" * 10240, catalog_archive([profile_member()], root=False)):
            self.rejects(raw)

    def test_exact_case_names_are_distinct_and_member_order_is_not_meaning(self):
        entries = [profile_member("Pilot", saved_agent(name="Pilot", identifier=SELECTED_ID)),
                   profile_member("pilot", saved_agent(name="pilot", identifier=OTHER_ID))]
        first = self.decode(catalog_archive(entries))
        second = self.decode(catalog_archive(list(reversed(entries))))
        self.assertEqual(set(first["members"]), {"Pilot.json", "pilot.json"})
        self.assertEqual(first, second)

    def test_50_json_leaves_are_accepted_but_51_are_not_even_with_tiny_bodies(self):
        entries = [profile_member("p" + str(index), b"{}") for index in range(50)]
        self.assertEqual(len(self.decode(catalog_archive(entries))["members"]), 50)
        self.assertEqual(len(self.decode(catalog_archive([*entries, member(ROOT + "/" + LOCK)]))["members"]), 50)
        self.rejects(catalog_archive([*entries, profile_member("p50", b"{}")]))

    def test_per_file_and_aggregate_content_caps_are_independent(self):
        at_cap = b"x" * (128 * 1024)
        self.assertEqual(len(self.decode(catalog_archive([profile_member(value=at_cap)]))["members"][SELECTED_NAME + ".json"]["body"]), len(at_cap))
        self.rejects(catalog_archive([profile_member(value=at_cap + b"x")]))
        entries = [profile_member("p" + str(index), at_cap) for index in range(16)]
        self.assertEqual(sum(len(item["body"]) for item in self.decode(catalog_archive(entries))["members"].values()), 2 * 1024 * 1024)
        self.rejects(catalog_archive([*entries, profile_member("last", b"x")]))

    def test_raw_archive_cap_applies_even_to_zero_padding(self):
        valid = catalog_archive([profile_member()])
        raw = valid + b"\0" * (3 * 1024 * 1024 - len(valid))
        self.assertIn(SELECTED_NAME + ".json", self.decode(raw)["members"])
        self.rejects(raw + b"\0" * 512)

    def test_duplicate_paths_roots_and_locks_are_never_silently_overwritten(self):
        duplicate = profile_member()
        cases = ([duplicate, duplicate],
                 [duplicate, member(ROOT + "/", kind=tarfile.DIRTYPE, mode=0o700)],
                 [member(ROOT + "/" + LOCK), member(ROOT + "/" + LOCK)])
        for entries in cases:
            self.rejects(catalog_archive(entries))

    def test_traversal_nested_unknown_and_temporary_members_are_rejected(self):
        names = (
            "../outside.json", "/" + ROOT + "/a.json", "./" + ROOT + "/a.json",
            ROOT + "//a.json", ROOT + "/./a.json", ROOT + "/../a.json",
            ROOT + "/sub/../a.json", ROOT + "/sub/a.json", ROOT + "/a\\b.json",
            ROOT + "/a%2fb.json", ROOT + "/aé.json", ROOT + "/.hidden.json",
            ROOT + "/README.txt", ROOT + "/random.tmp", ROOT + "/" + LOCK + ".tmp",
            ROOT + "/.DS_Store", "another-root/a.json",
        )
        for name in names:
            with self.subTest(name_shape=name.split("/")[-1]):
                self.rejects(catalog_archive([member(name, PRIVATE.encode())]))
        self.rejects(catalog_archive([member(ROOT + "/nested/", kind=tarfile.DIRTYPE)]))

    def test_lowercase_double_json_suffix_cannot_be_accepted_as_a_round_trip_name(self):
        self.rejects(catalog_archive([profile_member("a.json", saved_agent(name="a.json"))]))
        upper = self.decode(catalog_archive([profile_member("a.JSON", saved_agent(name="a.JSON"))]))
        self.assertIn("a.JSON.json", upper["members"])

    def test_links_special_files_and_nonzero_lock_are_rejected_without_extraction(self):
        for kind in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.CHRTYPE, tarfile.BLKTYPE,
                     tarfile.FIFOTYPE, tarfile.GNUTYPE_SPARSE):
            with self.subTest(kind=kind):
                self.rejects(catalog_archive([member(ROOT + "/a.json", kind=kind, linkname="/outside/" + PRIVATE)]))
                self.rejects(catalog_archive([member(ROOT + "/" + LOCK, kind=kind, linkname=PRIVATE)]))
        self.rejects(catalog_archive([member(ROOT + "/" + LOCK, PRIVATE.encode())]))
        self.rejects(catalog_archive([member(ROOT + "/a.json", b"{}", linkname=PRIVATE)]))

    def test_root_must_be_first_exact_zero_size_ordinary_directory(self):
        for name in ("wrong-root/", "../" + ROOT, "/" + ROOT, "./" + ROOT):
            self.rejects(catalog_archive(root_name=name))
        self.rejects(catalog_archive([member(ROOT, b"{}")], root=False))
        self.rejects(catalog_archive([member(ROOT, b"x", kind=tarfile.DIRTYPE)], root=False))
        self.rejects(catalog_archive([profile_member(), member(ROOT, kind=tarfile.DIRTYPE)], root=False))

    def test_extensions_nonustar_headers_and_base256_numbers_are_not_hidden_entries(self):
        item, body = profile_member()
        item.pax_headers = {"comment": PRIVATE}
        self.rejects(catalog_archive([(item, body)], archive_format=tarfile.PAX_FORMAT))
        self.rejects(catalog_archive([profile_member()], archive_format=tarfile.GNU_FORMAT))
        raw = catalog_archive([profile_member()])
        self.rejects(changed_checksum_header(raw, 0, (263, 265), b"99"))
        self.rejects(changed_checksum_header(raw, 512, (108, 116), b"\x80" + b"\0" * 7))

    def test_checksum_truncation_padding_and_post_terminator_data_are_rejected(self):
        raw = catalog_archive([profile_member(value=b"{}")])
        corrupted = bytearray(raw)
        corrupted[512] ^= 1
        for damaged in (bytes(corrupted), raw[:511], raw[:1025], raw[:1536], raw[:2048],
                        raw + b"x" * 512, raw + catalog_archive([profile_member()])):
            self.rejects(damaged)
        padding = bytearray(raw)
        padding[512 + 512 + 2] = 1
        self.rejects(bytes(padding))


class CatalogProjectionTests(unittest.TestCase):
    def project(self, entries=None, *, identifier=SELECTED_ID, llm_name=LLM_NAME):
        if entries is None:
            entries = [profile_member()]
        catalog = agent_profile._decode_catalog(catalog_archive(entries), state.Budget(2))
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = agent_profile._project_catalog(catalog, identifier, llm_name, state.Budget(2))
        public = json.dumps(result) + output.getvalue() + errors.getvalue()
        for secret in (PRIVATE, SELECTED_ID, OTHER_ID, SELECTED_NAME, LLM_NAME):
            self.assertNotIn(secret, public)
        self.assertEqual(output.getvalue() + errors.getvalue(), "")
        self.assertEqual(set(result), {"agent_catalog", "saved_agent_profile", "llm_selection", "skills"})
        for component in result.values():
            self.assertTrue(all(type(item) in (bool, type(None)) for item in component["observations"].values()))
        self.assertEqual(result["skills"]["status"], "unknown")
        self.assertFalse(result["skills"]["observations"]["all_skill_loading_disabled_verified"])
        self.assertFalse(result["skills"]["observations"]["skill_catalog_read"])
        self.assertFalse(result["llm_selection"]["observations"]["llm_profile_body_read"])
        self.assertFalse(result["llm_selection"]["observations"]["effective_endpoint_qualified"])
        return result

    def reject(self, entries, **options):
        with self.assertRaises((state.ProjectionError, admission.AdmissionError)) as failure:
            self.project(entries, **options)
        self.assertNotIn(PRIVATE, str(failure.exception))
        self.assertLess(len(str(failure.exception)), 100)

    def test_all_fifteen_explicit_controls_match_without_claiming_skills_or_runtime_are_disabled(self):
        value = saved_agent()
        value["opaque_private_sibling"] = {"credential": PRIVATE, "prompt": PRIVATE}
        result = self.project([profile_member(value=value), member(ROOT + "/" + LOCK)])
        policy = result["saved_agent_profile"]
        self.assertEqual(policy["status"], "verified")
        self.assertEqual(policy["counts"], {"matched_fields": 15, "mismatched_fields": 0, "unverified_fields": 0})
        self.assertEqual(set(policy["observations"]), POLICY_KEYS)
        self.assertTrue(all(policy["observations"].values()))
        catalog = result["agent_catalog"]
        self.assertEqual(catalog["counts"], {"profile_files": 1, "selected_id_matches": 1})
        self.assertTrue(catalog["observations"]["complete_catalog_validated"])
        self.assertTrue(catalog["observations"]["lock_file_present"])
        self.assertFalse(catalog["observations"]["lock_ownership_verified"])
        self.assertTrue(result["skills"]["observations"]["no_discovered_skill_exclusions"])
        self.assertTrue(result["skills"]["observations"]["reference_mapping_loads_project_skills"])

    def test_exact_uuid_selects_case_distinct_names_without_first_member_or_name_fallback(self):
        first = saved_agent(name="Pilot", identifier=OTHER_ID)
        first["agent"] = "OtherAgent"
        second = saved_agent(name="pilot", identifier=SELECTED_ID)
        entries = [profile_member("Pilot", first), profile_member("pilot", second)]
        result = self.project(entries)
        self.assertEqual(result["saved_agent_profile"]["counts"]["matched_fields"], 15)
        self.assertEqual(result["agent_catalog"]["counts"]["profile_files"], 2)
        for entries_without_selected in ([], [entries[0]]):
            result = self.project(entries_without_selected)
            self.assertEqual(result["saved_agent_profile"]["status"], "blocked")
            self.assertFalse(result["agent_catalog"]["observations"]["selected_id_found"])
            self.assertFalse(result["agent_catalog"]["observations"]["selected_id_unique"])
            self.assertIsNone(result["llm_selection"]["observations"]["canonical_reference_matches_settings"])

    def test_duplicate_uuids_are_rejected_globally_even_when_unrelated_to_selection(self):
        for duplicate in (SELECTED_ID, OTHER_ID):
            entries = [profile_member(), profile_member("Other", saved_agent(name="Other", identifier=duplicate))]
            if duplicate == OTHER_ID:
                entries.append(profile_member("Third", saved_agent(name="Third", identifier=OTHER_ID)))
            self.reject(entries)

    def test_uuid_spelling_is_not_normalized_in_saved_identity_or_selected_reference(self):
        variants = (SELECTED_ID.upper(), "{" + SELECTED_ID + "}", SELECTED_ID.replace("-", ""),
                    SELECTED_ID + "\n", None, True, PRIVATE)
        for identifier in variants:
            with self.subTest(kind=type(identifier).__name__):
                value = saved_agent(identifier=identifier)
                self.reject([profile_member(value=value)])
                self.reject([profile_member()], identifier=identifier)

    def test_every_unselected_member_requires_supported_identity_and_exact_filename_name(self):
        mutations = (
            ("schema_version", None), ("schema_version", True), ("schema_version", 3),
            ("revision", None), ("revision", True), ("revision", -1),
            ("name", "other"), ("name", "Other.json"), ("name", PRIVATE),
            ("id", None), ("id", OTHER_ID.upper()), ("agent_kind", "unknown"),
            ("llm_profile_ref", None), ("llm_profile_ref", "../" + PRIVATE),
        )
        for field, replacement in mutations:
            with self.subTest(field=field, kind=type(replacement).__name__):
                other = saved_agent(name="Other", identifier=OTHER_ID)
                other[field] = replacement
                self.reject([profile_member(), profile_member("Other", other)])
        for field in ("schema_version", "id", "name", "revision", "agent_kind", "llm_profile_ref"):
            other = saved_agent(name="Other", identifier=OTHER_ID)
            del other[field]
            self.reject([profile_member(), profile_member("Other", other)])

    def test_acp_identity_is_supported_but_selected_policy_is_blocked_and_never_run(self):
        acp = {"schema_version": 4, "agent_kind": "acp", "id": OTHER_ID,
               "name": "Other", "revision": 0, "opaque_process_settings": PRIVATE}
        result = self.project([profile_member(), profile_member("Other", acp)])
        self.assertEqual(result["saved_agent_profile"]["counts"]["matched_fields"], 15)
        result = self.project([profile_member("Other", acp)], identifier=OTHER_ID)
        self.assertEqual(result["saved_agent_profile"]["status"], "blocked")
        self.assertIs(result["saved_agent_profile"]["observations"]["openhands_agent"], False)
        self.assertEqual(result["llm_selection"]["status"], "blocked")
        self.assertIsNone(result["llm_selection"]["observations"]["canonical_reference_matches_settings"])
        for forbidden in (None, LLM_NAME):
            self.reject([profile_member("Other", {**acp, "llm_profile_ref": forbidden})])

    def test_missing_policy_fields_never_acquire_application_defaults(self):
        value = {key: saved_agent()[key] for key in
                 ("schema_version", "agent_kind", "id", "name", "revision", "llm_profile_ref")}
        result = self.project([profile_member(value=value)])
        self.assertEqual(result["saved_agent_profile"]["status"], "unknown")
        self.assertEqual(result["saved_agent_profile"]["counts"],
                         {"matched_fields": 1, "mismatched_fields": 0, "unverified_fields": 14})

    def test_wrong_types_and_null_tool_params_do_not_become_successful_controls(self):
        cases = (
            ("tools", [{"name": "terminal"}], "terminal_spec_only"),
            ("tools", [{"name": "terminal", "params": None}], "terminal_spec_only"),
            ("tool_concurrency_limit", True, "one_tool_at_a_time"),
            ("tool_concurrency_limit", "1", "one_tool_at_a_time"),
            ("enable_classify_and_switch_llm_tool", 0, "classifier_disabled"),
            ("verification", {"critic_enabled": 0}, "critic_disabled"),
            ("condenser", {"condenser_kind": "no_op", "enabled": 0}, "condenser_has_no_llm_under_reference_mapping"),
        )
        for field, invalid, label in cases:
            with self.subTest(label=label):
                value = saved_agent()
                value[field] = invalid
                result = self.project([profile_member(value=value)])
                self.assertIsNone(result["saved_agent_profile"]["observations"][label])
                self.assertNotEqual(result["saved_agent_profile"]["status"], "verified")

    def test_null_resource_selectors_are_not_mistaken_for_explicit_empty_selection(self):
        for field, label in (("mcp_server_refs", "mcp_server_selection_empty"),
                             ("secret_refs", "secret_selection_empty"),
                             ("integration_refs", "integration_selection_empty"),
                             ("public_skills", "public_skill_selection_empty")):
            for raw, expected in (([], True), (None, False), ([PRIVATE], False), (PRIVATE, None), ([1], None)):
                with self.subTest(field=field, kind=type(raw).__name__):
                    value = saved_agent()
                    value[field] = raw
                    result = self.project([profile_member(value=value)])
                    self.assertIs(result["saved_agent_profile"]["observations"][label], expected)

    def test_known_policy_deviations_are_adverse_without_disclosing_private_values(self):
        value = saved_agent()
        value.update(agent="OtherAgent", persona=PRIVATE, system_message_suffix=PRIVATE,
                     tools=[{"name": "file_editor", "params": {}}], tool_concurrency_limit=2,
                     meta_profile_ref=PRIVATE, enable_classify_and_switch_llm_tool=True,
                     condenser={"condenser_kind": "llm_summarizing", "enabled": True},
                     verification={"critic_enabled": True, "enable_iterative_refinement": True})
        result = self.project([profile_member(value=value)])
        self.assertEqual(result["saved_agent_profile"]["status"], "blocked")
        self.assertEqual(result["saved_agent_profile"]["counts"]["mismatched_fields"], 10)

    def test_llm_reference_canonicalizes_once_and_preserves_case_without_reading_the_llm_body(self):
        for reference, selected, expected in ((LLM_NAME + ".json", LLM_NAME, True),
                                             ("a.json.json", "a.json", True),
                                             ("a.json.json", "a", False),
                                             ("Pilot", "pilot", False)):
            value = saved_agent()
            value["llm_profile_ref"] = reference
            result = self.project([profile_member(value=value)], llm_name=selected)
            self.assertIs(result["llm_selection"]["observations"]["canonical_reference_matches_settings"], expected)

    def test_empty_and_nonempty_skill_exclusions_never_prove_all_skill_loading_off(self):
        for exclusions, expected in (([], True), ([PRIVATE], False), (None, None), ([1], None)):
            value = saved_agent()
            value["disabled_skills"] = exclusions
            result = self.project([profile_member(value=value)])
            self.assertIs(result["skills"]["observations"]["no_discovered_skill_exclusions"], expected)
            self.assertTrue(result["skills"]["observations"]["public_catalog_disabled"])
            self.assertTrue(result["skills"]["observations"]["reference_mapping_loads_project_skills"])

    def test_strict_json_validation_includes_unselected_members_and_unknown_siblings(self):
        for invalid in (b"{", b"\xff", b'{"schema_version":4,"schema_version":4}',
                        b'{"x":NaN}', b'{"x":1e999}', b'{"x":' + b"9" * 100 + b"}",
                        b"[" * 40 + b"0" + b"]" * 40):
            self.reject([profile_member(), profile_member("Other", invalid)])


def directory_response(value):
    return encoded({"status": 200, "stat_base64": base64.b64encode(encoded(value)).decode("ascii")})


class CatalogLedger(FakeDockerLedger):
    """Allow only fixed public files, settings, and this one catalog archive."""
    def __init__(self, snapshot_root, raw_catalog):
        super().__init__()
        self.contents[admission.STATE_PATHS["settings.json"]] = (snapshot_root / "settings.json").read_bytes()
        self.raw_catalog = raw_catalog
        self.alternate_archive = None
        self.catalog_copy_count = 0
        self.catalog_output_limits = []
        self.directory_counts = {}
        self.directory_hook = None
        self.archive_hook = None
        self.absent_roles = set()
        timestamp = datetime.fromtimestamp(1795165200, timezone.utc).isoformat().replace("+00:00", ".123456789Z")
        self.directory_stats = {
            kind: {"name": name, "size": 4096, "mode": GO_MODE_DIR | 0o700,
                   "mtime": timestamp, "linkTarget": ""}
            for kind, name in (("state_root", ".openhands"), ("agent_profiles", ROOT))
        }
        llm_sources = {PUBLIC_LLM_PATH: b"# independent synthetic LLM store source\n"}
        agent_sources = {path: f"# independent synthetic agent source {index}\n".encode()
                         for index, path in enumerate(PUBLIC_AGENT_PATHS)}
        self.sources.update(llm_sources)
        self.sources.update(agent_sources)
        self.contents.update(self.sources)
        def contract(contents):
            return {"files": [{"path": path, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                               "reference_url": "https://example.invalid/public-fixture"}
                              for path, body in contents.items()]}
        self.llm_contract = contract(llm_sources)
        self.agent_contract = contract(agent_sources)

    def __call__(self, argv, *, timeout_seconds, max_stdout_bytes, max_stderr_bytes):
        argv = tuple(argv)
        metadata_prefix = ("pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
                           str(agent_profile.AGENT_HEAD_HELPER))
        catalog_argv = ("docker", "--context", "desktop-linux", "container", "cp",
                        admission.PINNED_CONTAINER_ID + ":" + CATALOG_PATH, "-")
        if argv[:6] == metadata_prefix or argv == catalog_argv:
            if not (0 < timeout_seconds <= 10 and max_stderr_bytes == 8192):
                raise AssertionError("Unbounded catalog command")
            self.events.append(argv)
            if argv == catalog_argv:
                if max_stdout_bytes != 3 * 1024 * 1024:
                    raise AssertionError("Catalog stdout bound changed")
                self.catalog_output_limits.append(max_stdout_bytes)
                self.catalog_copy_count += 1
                if self.archive_hook:
                    replacement = self.archive_hook(self, self.catalog_copy_count)
                    if replacement is not None:
                        return replacement
                raw = self.alternate_archive if self.catalog_copy_count > 1 and self.alternate_archive is not None else self.raw_catalog
                if len(raw) > max_stdout_bytes:
                    raise admission.AdmissionError("PROCESS_OUTPUT_LIMIT")
                return raw
            if (len(argv) != 10 or argv[6] != "-Kind" or argv[7] not in self.directory_stats
                    or argv[8:] != ("-TimeoutSeconds", "8") or not 0 < max_stdout_bytes <= 32768):
                raise AssertionError("Arbitrary catalog metadata parameters forbidden")
            kind = argv[7]
            count = self.directory_counts.get(kind, 0) + 1
            self.directory_counts[kind] = count
            if self.directory_hook:
                replacement = self.directory_hook(self, kind, count)
                if replacement is not None:
                    return replacement
            if kind in self.absent_roles:
                return encoded({"status": 404, "stat_base64": None})
            return directory_response(self.directory_stats[kind])
        if argv[3:5] == ("container", "cp"):
            permitted = {admission.PINNED_CONTAINER_ID + ":" + path
                         for path in set(self.sources) | {admission.STATE_PATHS["settings.json"]}}
            if len(argv) != 7 or argv[5] not in permitted or argv[6] != "-":
                raise AssertionError("Unexpected private or public file copy; no fallback permitted")
        return super().__call__(argv, timeout_seconds=timeout_seconds,
                                max_stdout_bytes=max_stdout_bytes, max_stderr_bytes=max_stderr_bytes)


class CatalogObservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="agent-catalog-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = SnapshotFixture(self.root / "snapshot")
        self.fixture.capture["source_contract"] = {
            "id": state.SUPPORTED_CONTRACT_ID, "matched": True,
            "fingerprint_sha256": state.SUPPORTED_CONTRACT_SHA256,
        }
        self.settings = selected_settings()
        self.settings["active_profile"] = LLM_NAME
        self.settings["active_agent_profile_id"] = SELECTED_ID
        self.save_settings()
        self.fixture.put("automations.db", b"Not SQLite; integrity checked but never opened " + PRIVATE.encode())

    def save_settings(self):
        self.fixture.put("settings.json", encoded(self.settings))

    def ledger(self, entries=None):
        if entries is None:
            entries = [profile_member(), member(ROOT + "/" + LOCK)]
        return CatalogLedger(self.fixture.root, catalog_archive(entries))

    def report(self, ledger, *, timeout_seconds=120, unchanged=True):
        before = fingerprint(self.fixture.root)
        names_before = sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*"))
        output, errors = io.StringIO(), io.StringIO()
        with mock.patch.object(agent_profile, "_read_contract", return_value=ledger.agent_contract), \
                mock.patch.object(llm_profile, "_read_contract", return_value=ledger.llm_contract), \
                mock.patch.object(admission, "_read_contract", return_value=ledger.contract), \
                mock.patch("subprocess.Popen", side_effect=AssertionError("Native fallback forbidden")), \
                mock.patch("socket.create_connection", side_effect=AssertionError("Network forbidden")), \
                mock.patch("sqlite3.connect", side_effect=AssertionError("Catalog observer must not open SQLite")), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = agent_profile.observe_stopped_agent_profile(
                self.fixture.root, timeout_seconds=timeout_seconds, runner=ledger)
        public = json.dumps(result) + output.getvalue() + errors.getvalue()
        for private in (PRIVATE, SELECTED_ID, OTHER_ID, SELECTED_NAME, LLM_NAME,
                        STATE_PRIVATE, LEDGER_PRIVATE, str(self.root), CATALOG_PATH):
            self.assertNotIn(private, public)
        self.assertNotIn("Traceback", public)
        self.assertEqual(output.getvalue() + errors.getvalue(), "")
        self.assertEqual(result["admission"], "BLOCKED")
        for flag in ("executable", "effective_profile_verified", "catalog_contents_persisted", "fresh_database_members_read"):
            self.assertIs(result[flag], False)
        self.assertEqual(result["scope"], "selected_saved_agent_fields_at_captured_reference_root")
        self.assertEqual(result["command_count"], len(ledger.events))
        self.assertEqual(result["components"]["startup_effects"]["status"], "blocked")
        for name in ("skills", "credentials", "effective_policy", "runtime"):
            self.assertEqual(result["components"][name]["status"], "unknown")
        self.assertTrue(all(value is False for value in result["components"]["credentials"]["observations"].values()))
        if unchanged:
            self.assertEqual(fingerprint(self.fixture.root), before)
            self.assertEqual(sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*")), names_before)
        forbidden_members = {path for name, path in admission.STATE_PATHS.items() if name != "settings.json"}
        for argv in ledger.events:
            if argv[0] == "docker":
                self.assertNotIn(argv[3:5], (("container", "start"), ("container", "exec"),
                                           ("container", "stop"), ("container", "rm")))
                if argv[3:5] == ("container", "cp"):
                    self.assertNotIn(argv[5].split(":", 1)[1], forbidden_members)
            elif str(admission.HEAD_HELPER) in argv:
                self.assertNotIn(argv[9], forbidden_members)
        return result

    def failed(self, result):
        self.assertTrue(result["errors"])
        for flag in ("snapshot_integrity_verified", "source_contract_supported", "stopped_observation_complete",
                     "settings_binding_verified", "installed_agent_sources_matched", "configured_environment_observed",
                     "selected_reference_validated"):
            self.assertFalse(result[flag])
        self.assertIsNone(result["agent_catalog_directory_present"])
        for name in ("saved_agent_profile", "agent_catalog", "llm_selection"):
            self.assertEqual(result["components"][name]["observations"], {})

    def no_private_body(self, ledger):
        self.assertEqual(ledger.catalog_copy_count, 0)
        self.assertNotIn(admission.STATE_PATHS["settings.json"], ledger.copy_counts)

    def test_four_guards_two_settings_and_two_catalog_reads_preserve_snapshot_and_never_admit_startup(self):
        ledger = self.ledger()
        result = self.report(ledger)
        self.assertEqual(result["errors"], [])
        for flag in ("snapshot_integrity_verified", "source_contract_supported", "stopped_observation_complete",
                     "settings_binding_verified", "installed_agent_sources_matched", "configured_environment_observed",
                     "selected_reference_validated", "agent_catalog_directory_present"):
            self.assertIs(result[flag], True)
        self.assertEqual(ledger.guard_number, 4)
        self.assertEqual(ledger.catalog_copy_count, 2)
        self.assertEqual(ledger.copy_counts[admission.STATE_PATHS["settings.json"]], 2)
        self.assertEqual(ledger.directory_counts, {"state_root": 4, "agent_profiles": 4})
        self.assertEqual(result["installed_public_files_matched"], 9)
        for path in ledger.sources:
            self.assertEqual(ledger.copy_counts[path], 2)
        self.assertEqual(result["components"]["saved_agent_profile"]["counts"],
                         {"matched_fields": 15, "mismatched_fields": 0, "unverified_fields": 0})
        self.assertEqual(result["capture_evidence"], "two_matching_stopped_observations_not_atomic_or_runtime_attested")

    def test_missing_environment_base_remains_unknown_without_searching_or_guessing_another_root(self):
        ledger = self.ledger()
        ledger.config["Env"] = [entry for entry in ledger.config["Env"]
                                if entry.split("=", 1)[0] not in ("HOME", "OH_PERSISTENCE_DIR")]
        result = self.report(ledger)
        self.assertTrue(result["stopped_observation_complete"])
        root = result["components"]["profile_root"]
        self.assertEqual(root["status"], "unknown")
        self.assertIsNone(root["observations"]["configured_base_matches_reference_root"])
        self.assertFalse(root["observations"]["effective_runtime_base_attested"])
        self.assertFalse(root["observations"]["other_roots_searched"])

    def test_bad_or_missing_agent_selection_stops_before_external_calls(self):
        for identifier in (None, True, PRIVATE, SELECTED_ID.upper(), SELECTED_ID.replace("-", ""),
                           "{" + SELECTED_ID + "}", "../" + PRIVATE, SELECTED_ID + "\n"):
            with self.subTest(kind=type(identifier).__name__):
                self.settings["active_agent_profile_id"] = identifier
                self.save_settings()
                ledger = self.ledger()
                self.failed(self.report(ledger))
                self.assertEqual(ledger.events, [])

    def test_untrusted_incomplete_or_changed_snapshot_stops_before_external_calls(self):
        original = copy.deepcopy(self.fixture.capture)
        for mutation in ("source", "incomplete", "unstable", "scope", "hash", "unknown_member"):
            with self.subTest(mutation=mutation):
                self.fixture.capture = copy.deepcopy(original)
                if mutation == "source":
                    self.fixture.capture["source_contract"]["fingerprint_sha256"] = "f" * 64
                elif mutation == "incomplete":
                    self.fixture.capture["capture_complete"] = False
                elif mutation == "unstable":
                    self.fixture.capture["container_stable"] = False
                elif mutation == "scope":
                    self.fixture.capture["projection_scope"] = ["automation"]
                elif mutation == "hash":
                    self.fixture.capture["files"]["settings.json"]["sha256"] = "f" * 64
                else:
                    self.fixture.capture["files"]["automations.db-wal"] = {"state": "unknown"}
                self.fixture.save()
                ledger = self.ledger()
                self.failed(self.report(ledger))
                self.assertEqual(ledger.events, [])

    def test_wrong_image_running_target_or_running_shared_mount_blocks_before_private_reads(self):
        for mutation in ("image", "running", "shared_running_readonly"):
            with self.subTest(mutation=mutation):
                ledger = self.ledger()
                if mutation == "image":
                    ledger.containers[ledger.target_id]["Image"] = "sha256:" + "f" * 64
                elif mutation == "running":
                    ledger.containers[ledger.target_id]["State"].update(Running=True, Status="running", Pid=123)
                else:
                    ledger.add_peer(running=True, shared=True, readonly=True)
                self.failed(self.report(ledger))
                self.no_private_body(ledger)
                self.assertEqual(ledger.directory_counts, {})

    def test_ancestor_links_non_directory_modes_and_malformed_metadata_block_before_private_bodies(self):
        changes = (("mode", 0o700), ("mode", GO_MODE_SYMLINK | 0o700),
                   ("mode", GO_MODE_DIR | GO_MODE_SYMLINK | 0o700), ("mode", GO_MODE_DIR | 0o4700),
                   ("linkTarget", "/outside/" + PRIVATE), ("name", PRIVATE), ("mtime", PRIVATE))
        for kind in ("state_root", "agent_profiles"):
            for field, value in changes:
                with self.subTest(kind=kind, field=field):
                    ledger = self.ledger()
                    ledger.directory_stats[kind][field] = value
                    self.failed(self.report(ledger))
                    self.no_private_body(ledger)

    def test_only_stable_404_is_absence_and_empty_catalog_is_a_different_complete_observation(self):
        ledger = self.ledger()
        ledger.absent_roles.add("agent_profiles")
        result = self.report(ledger)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["stopped_observation_complete"])
        self.assertIs(result["agent_catalog_directory_present"], False)
        self.assertEqual(ledger.catalog_copy_count, 0)
        self.assertEqual(result["components"]["agent_catalog"]["status"], "blocked")
        empty = self.report(self.ledger([]))
        self.assertIs(empty["agent_catalog_directory_present"], True)
        self.assertEqual(empty["components"]["agent_catalog"]["counts"], {"profile_files": 0, "selected_id_matches": 0})
        self.assertEqual(empty["components"]["saved_agent_profile"]["status"], "blocked")
        for raw in (encoded({"status": 403, "stat_base64": None}),
                    encoded({"status": 404, "stat_base64": "e30="}),
                    encoded({"status": 200, "stat_base64": None}), encoded({"error": PRIVATE}), b"[null,{}]"):
            ledger = self.ledger()
            ledger.directory_hook = lambda current, kind, count: raw if kind == "agent_profiles" else None
            self.failed(self.report(ledger))
            self.no_private_body(ledger)
        ledger = self.ledger()
        ledger.absent_roles.add("state_root")
        self.failed(self.report(ledger))
        self.no_private_body(ledger)

    def test_directory_head_and_tar_root_permissions_and_whole_second_time_must_agree(self):
        for field, value in (("mode", GO_MODE_DIR | 0o755), ("mtime", "2026-11-20T10:00:01Z")):
            ledger = self.ledger()
            ledger.directory_stats["agent_profiles"][field] = value
            result = self.report(ledger)
            self.failed(result)
            self.assertEqual(result["errors"], ["AGENT_CATALOG_ROOT_CHANGED"])
            self.assertEqual(ledger.catalog_copy_count, 1)

    def test_parent_directory_changes_or_appearance_during_read_invalidate_all_positive_flags(self):
        for role, when, action in (("state_root", 2, "time"), ("agent_profiles", 2, "time"),
                                   ("agent_profiles", 3, "size"), ("agent_profiles", 2, "appear")):
            ledger = self.ledger()
            if action == "appear":
                ledger.absent_roles.add(role)
            def change(current, kind, count):
                if kind == role and count == when:
                    if action == "appear":
                        current.absent_roles.remove(role)
                    elif action == "size":
                        current.directory_stats[role]["size"] += 1
                    else:
                        current.directory_stats[role]["mtime"] = "2026-11-20T10:00:01Z"
                return None
            ledger.directory_hook = change
            self.failed(self.report(ledger))

    def test_second_capture_compares_all_member_root_and_lock_evidence_but_not_entry_order(self):
        ordinary = [profile_member(), member(ROOT + "/" + LOCK)]
        other = profile_member("Other", saved_agent(name="Other", identifier=OTHER_ID))
        for variant in ("body", "member_metadata", "root_metadata", "lock_metadata", "lock_presence", "new_member"):
            with self.subTest(variant=variant):
                ledger = self.ledger()
                alternate = copy.deepcopy(ordinary)
                if variant == "body":
                    value = saved_agent()
                    value["revision"] = 1
                    alternate[0] = profile_member(value=value)
                elif variant == "member_metadata":
                    alternate[0][0].uid += 1
                elif variant == "root_metadata":
                    raw = catalog_archive(alternate)
                    ledger.alternate_archive = changed_checksum_header(raw, 0, (108, 116), b"0001751\0")
                elif variant == "lock_metadata":
                    alternate[1][0].mtime += 1
                elif variant == "lock_presence":
                    alternate.pop()
                else:
                    alternate.append(other)
                if ledger.alternate_archive is None:
                    ledger.alternate_archive = catalog_archive(alternate)
                result = self.report(ledger)
                self.failed(result)
                self.assertEqual(result["errors"], ["AGENT_CATALOG_CHANGED"])
        ledger = self.ledger([*ordinary, other])
        ledger.alternate_archive = catalog_archive([other, ordinary[1], ordinary[0]])
        self.assertEqual(self.report(ledger)["errors"], [])

    def test_recursive_unexpected_member_or_output_overflow_is_not_skipped_as_a_complete_catalog(self):
        for raw in (catalog_archive([profile_member(), member(ROOT + "/nested/private.json", PRIVATE.encode())]),
                    catalog_archive([profile_member(), member(ROOT + "/random.tmp", PRIVATE.encode())]),
                    catalog_archive([profile_member(value=b"{")]), b"x" * (3 * 1024 * 1024 + 1)):
            ledger = self.ledger()
            ledger.raw_catalog = raw
            self.failed(self.report(ledger))
            self.assertGreaterEqual(ledger.catalog_copy_count, 1)

    def test_changed_settings_uuid_stops_binding_without_guessing_a_profile_filename(self):
        for when in ("first", "second"):
            ledger = self.ledger()
            changed = {**self.settings, "active_agent_profile_id": OTHER_ID}
            if when == "first":
                ledger.contents[admission.STATE_PATHS["settings.json"]] = encoded(changed)
            else:
                ledger.alternate[admission.STATE_PATHS["settings.json"]] = encoded(changed)
            self.failed(self.report(ledger))
            self.assertLessEqual(ledger.catalog_copy_count, 1)

    def test_first_and_second_source_mismatch_or_environment_and_identity_drift_invalidate_report(self):
        for change in ("first_source", "second_source", "environment", "identity"):
            with self.subTest(change=change):
                ledger = self.ledger()
                if change == "first_source":
                    ledger.contents[PUBLIC_AGENT_PATHS[0]] += b"# drift"
                elif change == "second_source":
                    ledger.alternate[PUBLIC_AGENT_PATHS[0]] = ledger.contents[PUBLIC_AGENT_PATHS[0]].replace(b"0", b"1")
                elif change == "identity":
                    def hook(current, argv):
                        if argv[3:5] == ("context", "inspect") and current.guard_number == 2:
                            current.daemon = "fixture-daemon-CHANGED00000000002"
                        return None
                    ledger.hook = hook
                else:
                    def hook(current, argv):
                        if argv[3:7] == ("container", "inspect", "--format", admission.TARGET_CONFIG_FORMAT) and current.guard_number == 3:
                            changed = copy.deepcopy(current.config)
                            changed["Env"].append("PRIVATE_CHANGED=" + PRIVATE)
                            return encoded(changed)
                        return None
                    ledger.hook = hook
                self.failed(self.report(ledger))
                if change == "first_source":
                    self.no_private_body(ledger)

    def test_final_snapshot_replacement_clears_valid_projection_without_writing_catalog_artifacts(self):
        ledger = self.ledger()
        original = agent_profile._project_catalog
        def replace_after(catalog, identifier, llm_name, budget):
            result = original(catalog, identifier, llm_name, budget)
            path = self.fixture.root / "settings.json"
            replacement = self.root / "replace-settings"
            replacement.write_bytes(path.read_bytes())
            replacement.replace(path)
            return result
        with mock.patch.object(agent_profile, "_project_catalog", side_effect=replace_after):
            result = self.report(ledger, unchanged=False)
        self.failed(result)
        self.assertEqual(result["errors"], ["SNAPSHOT_CHANGED"])

    def test_shared_deadline_stops_before_next_native_call_and_invalid_limits_never_start(self):
        ledger = self.ledger()
        def delay(current, argv):
            if len(current.events) == 1:
                time.sleep(0.04)
            return None
        ledger.hook = delay
        started = time.monotonic()
        self.failed(self.report(ledger, timeout_seconds=0.02))
        self.assertLess(time.monotonic() - started, 1)
        self.assertEqual(len(ledger.events), 1)
        self.no_private_body(ledger)
        for seconds in (True, 0, -1, float("nan"), float("inf"), 301, 10 ** 1000):
            with self.subTest(kind=type(seconds).__name__), \
                    mock.patch.object(agent_profile, "_read_contract") as contract, \
                    self.assertRaises(admission.AdmissionError):
                agent_profile.observe_stopped_agent_profile(self.fixture.root, timeout_seconds=seconds, runner=ledger)
            contract.assert_not_called()

    def test_actual_contract_and_helper_pin_survive_crlf_but_refuse_drift_before_private_or_native_reads(self):
        contract = agent_profile._read_contract(state.Budget(2))
        self.assertEqual({item["path"] for item in contract["files"]}, set(PUBLIC_AGENT_PATHS))
        self.assertEqual(sum(item["bytes"] for item in contract["files"]), 89131)
        raw = agent_profile.AGENT_HEAD_HELPER.read_bytes()
        temporary_helper = self.root / "public-helper.ps1"
        temporary_helper.write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        with mock.patch.object(agent_profile, "AGENT_HEAD_HELPER", temporary_helper):
            self.assertEqual(agent_profile._read_contract(state.Budget(2)), contract)
        for changed_bytes in (raw + b"# changed\n", raw.replace(b"\n", b"\r", 1)):
            temporary_helper.write_bytes(changed_bytes)
            runner = mock.Mock(side_effect=AssertionError("Unqualified helper reached native call"))
            with mock.patch.object(agent_profile, "AGENT_HEAD_HELPER", temporary_helper), \
                    mock.patch.object(state, "_read_snapshot", side_effect=AssertionError("Unqualified helper reached private inputs")):
                result = agent_profile.observe_stopped_agent_profile(self.fixture.root, runner=runner)
            self.failed(result)
            runner.assert_not_called()
        altered = self.root / "public-contract.json"
        contract["files"][0]["sha256"] = "f" * 64
        altered.write_bytes(encoded(contract))
        with mock.patch.object(agent_profile, "AGENT_CONTRACT", altered), \
                mock.patch.object(state, "_read_snapshot", side_effect=AssertionError("Unqualified contract reached private inputs")):
            result = agent_profile.observe_stopped_agent_profile(self.fixture.root, runner=runner)
        self.failed(result)
        runner.assert_not_called()

    def test_cli_requires_explicit_observation_and_exposes_no_apply_path_root_or_target_override(self):
        for extra in ([], ["--catalog", PRIVATE], ["--profile-file", PRIVATE], ["--output", PRIVATE],
                      ["--apply"], ["--root", PRIVATE], ["--target", PRIVATE], ["--timeout-seconds", "nan"]):
            arguments = ["--snapshot", str(self.fixture.root)]
            if extra:
                arguments.append("--observe-stopped-container")
            output, errors = io.StringIO(), io.StringIO()
            with mock.patch.object(agent_profile, "observe_stopped_agent_profile") as observe, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors), \
                    self.assertRaises(SystemExit) as failure:
                agent_profile.main(arguments + extra)
            self.assertEqual(failure.exception.code, 2)
            observe.assert_not_called()
            self.assertNotIn(PRIVATE, output.getvalue() + errors.getvalue())

    def test_cli_completion_and_operational_failure_both_keep_admission_blocked(self):
        for failed in (False, True):
            result = {"admission": "BLOCKED", "errors": ["AGENT_CATALOG_CHANGED"] if failed else []}
            output, errors = io.StringIO(), io.StringIO()
            with mock.patch.object(agent_profile, "observe_stopped_agent_profile", return_value=result) as observe, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                code = agent_profile.main(["--snapshot", str(self.fixture.root), "--observe-stopped-container", "--json"])
            observe.assert_called_once()
            self.assertEqual(code, 3 if failed else 0)
            self.assertEqual(json.loads(output.getvalue())["admission"], "BLOCKED")
            self.assertEqual(errors.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
