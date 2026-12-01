"""Independent deterministic checks for the public-only joint policy preview.

Fixtures use published Boolean evidence and owned temporary public files. No
private application state, container, endpoint, or profile store is requested.
"""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
from types import ModuleType, SimpleNamespace
import unittest
from unittest import mock

import offline_joint_policy as joint
import offline_admission_state as state
import offline_llm_profile as llm_profile
import offline_agent_profile as agent_profile


PRIVATE = "joint-preview-private-canary-19d2"
EVIDENCE_SHA256 = "d1938e0ac039d19b52b47e757f848ee4ac1e1fcdf10c2bdc894b9f3922bac8ff"
LLM_COMPARISONS = {
    "local_model_matches": True, "local_base_url_matches": True,
    "chat_api_explicit": False, "direct_api_auth": True,
    "subscription_disabled": True, "input_limit_matches": None,
    "output_limit_matches": False, "message_limit_matches": False,
    "normal_retries_disabled": False, "request_timeout_matches": False,
    "streaming_disabled": True, "prompt_cache_disabled": False,
    "native_tool_calls_enabled": True, "provider_connection_absent": None,
    "subscription_vendor_absent": None, "extra_headers_empty": None,
    "extra_body_empty": True,
}
AGENT_COMPARISONS = {
    "openhands_agent": True, "expected_agent_class": True,
    "terminal_spec_only": None, "one_tool_at_a_time": True,
    "classifier_disabled": True, "meta_profile_reference_absent": True,
    "mcp_server_selection_empty": False, "secret_selection_empty": False,
    "integration_selection_empty": False, "persona_override_absent": True,
    "system_suffix_absent": True,
    "condenser_has_no_llm_under_reference_mapping": False,
    "critic_disabled": True, "iterative_refinement_disabled": True,
    "public_skill_selection_empty": False,
}
# Independent requirements transcribed from the earlier pilot comparisons,
# not generated from the new preview's target constants.
LLM_FIELDS = {
    "model": "openai/mtech-local", "base_url": "http://host.docker.internal:1234/v1",
    "api_mode": "chat", "auth_type": "api_key", "is_subscription": False,
    "max_input_tokens": 24576, "max_output_tokens": 4096, "max_message_chars": 8000,
    "num_retries": 0, "timeout": 180, "stream": False, "caching_prompt": False,
    "native_tool_calling": True, "provider_connection_id": None,
    "subscription_vendor": None, "extra_headers": {}, "litellm_extra_body": {},
}
AGENT_FIELDS = {
    "agent_kind": "openhands", "agent": "CodeActAgent",
    "tools": [{"name": "terminal", "params": {}}], "tool_concurrency_limit": 1,
    "enable_classify_and_switch_llm_tool": False, "meta_profile_ref": None,
    "mcp_server_refs": [], "secret_refs": [], "integration_refs": [],
    "persona": None, "system_message_suffix": None,
    "condenser": {"condenser_kind": "no_op", "enabled": False},
    "verification.critic_enabled": False,
    "verification.enable_iterative_refinement": False, "public_skills": [],
}
FALSE_FLAGS = {
    "executable", "runtime_freshness_verified", "joint_snapshot_binding_verified",
    "candidate_document_validated", "existing_refs_modified", "raw_profile_values_reconstructed",
    "private_files_read", "historical_receipt_files_read", "settings_applied",
    "request_submitted", "construction_plan_installed_semantics_qualified",
}


def published_ledger():
    raw = Path(__file__).with_name("joint-policy-evidence-20261120.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != EVIDENCE_SHA256:
        raise AssertionError("Independent fixture's reviewed public ledger changed")
    return json.loads(raw)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def count_checks(checks):
    return {"matched_fields": sum(value is True for value in checks.values()),
            "mismatched_fields": sum(value is False for value in checks.values()),
            "unverified_fields": sum(value is None for value in checks.values())}


def file_hashes(directory):
    return {str(path.relative_to(directory)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in directory.rglob("*") if path.is_file()}


class PreviewAssertions:
    def safe(self, result):
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertEqual(result["application_scope"], "future_new_isolated_conversation_only")
        self.assertEqual(result["comparison_scope"], "historical_saved_fields_not_a_simulated_document")
        self.assertEqual(result["target_scope"], "saved_schema_comparison_values_not_a_launch_schema")
        for flag in FALSE_FLAGS:
            self.assertIs(result[flag], False, flag)
        self.assertTrue(all(item["status"] == "unresolved" for item in result["dependencies"]))
        public = json.dumps(result, allow_nan=False)
        self.assertNotIn(PRIVATE, public)
        self.assertNotIn("Traceback", public)
        for forbidden in ("simulated_after", "candidate_document", "launch_request", "after_counts",
                          "global_settings_replacement", "untargeted_fields_preserved"):
            self.assertNotIn(forbidden, result)
        return result

    def failed(self, result):
        self.safe(result)
        self.assertEqual(result["status"], "unknown")
        self.assertFalse(result["ledger_integrity_verified"])
        self.assertFalse(result["preview_completed"])
        self.assertEqual(result["sources"], {})
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["historical_counts"], {})
        self.assertTrue(result["errors"])
        self.assertTrue(all(type(code) is str and len(code) < 80 for code in result["errors"]))

    def rejects(self, operation):
        with self.assertRaises(joint.PreviewError) as failure:
            operation()
        self.assertNotIn(PRIVATE, str(failure.exception))
        self.assertLess(len(str(failure.exception)), 100)
        return failure.exception


@contextlib.contextmanager
def windows_stat_observations(module, path, *, path_change=None, handle_change=None, platform="win32"):
    """Real opened file, with the documented Python3.12 Windows stat disparity.

    Only stat observations and the selected platform are synthetic. The before,
    opened, after, and closed-path checks still surround a real file read.
    """
    counts = {"path": 0, "handle": 0}
    proxy = SimpleNamespace(**vars(os))
    real_fstat = os.fstat

    def metadata(info, *, handle=False):
        fields = {key: getattr(info, key) for key in dir(info) if key.startswith("st_")}
        fields.update(st_ctime_ns=1795161197430672500 if handle else 1795160267666684200,
                      st_birthtime_ns=1795160267666684200)
        return SimpleNamespace(**fields)

    def handle_stat(descriptor):
        counts["handle"] += 1
        value = metadata(real_fstat(descriptor), handle=True)
        return handle_change(counts["handle"], value) if handle_change else value

    class ObservedPath:
        def __fspath__(self):
            return str(path)

        def lstat(self):
            counts["path"] += 1
            value = metadata(path.lstat())
            return path_change(counts["path"], value) if path_change else value

    proxy.fstat = handle_stat
    with mock.patch.object(module, "os", proxy), \
            mock.patch.object(module, "sys", SimpleNamespace(platform=platform), create=True), \
            mock.patch.object(module, "EVIDENCE_PATH", ObservedPath()):
        yield counts, proxy


class InitialRegressionTests(unittest.TestCase):
    def test_proposed_condenser_uses_the_frozen_saved_schema_and_satisfies_its_comparison(self):
        targets = {comparison: value for comparison, _field, value in joint.AGENT_TARGETS}
        condenser = targets["condenser_has_no_llm_under_reference_mapping"]
        # This oracle predates B01h and expects the persisted schema name;
        # an illustrative spelling that its own comparator rejects is not useful.
        self.assertIs(state._condenser_no_llm(condenser), True)
        self.assertEqual(condenser, {"condenser_kind": "no_op", "enabled": False})

    def test_windows_path_birth_ctime_and_handle_change_ctime_can_describe_one_unchanged_file(self):
        raw = joint.EVIDENCE_PATH.read_bytes()
        with tempfile.TemporaryDirectory(prefix="joint-windows-stat-") as directory:
            path = Path(directory) / "public-evidence.json"
            path.write_bytes(raw)
            with windows_stat_observations(joint, path) as (counts, _proxy):
                self.assertEqual(joint._read_evidence(time.monotonic() + 2), raw)
            self.assertEqual(counts, {"path": 2, "handle": 2})
            self.assertEqual(path.read_bytes(), raw)

    def test_strict_json_rejects_overflow_exponents_even_though_public_pin_and_schema_also_guard_them(self):
        with self.assertRaises(joint.PreviewError):
            joint._strict_json(b'{"value":1e999}')


class JointPreviewTests(PreviewAssertions, unittest.TestCase):
    def test_published_matrices_preserve_32_historical_results_and_three_review_actions(self):
        result = self.safe(joint.preview())
        self.assertTrue(result["preview_completed"])
        self.assertTrue(result["ledger_integrity_verified"])
        self.assertEqual(result["status"], "review_only")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["target_coverage"], {"llm": 17, "agent": 15, "total": 32})
        self.assertEqual(result["historical_counts"],
                         {"matched_fields": 16, "mismatched_fields": 11, "unverified_fields": 5})
        self.assertEqual(len(result["rows"]), 32)
        pairs = {(row["source"], row["comparison"]) for row in result["rows"]}
        self.assertEqual(len(pairs), 32)
        for name, expected in (("llm", LLM_COMPARISONS), ("agent", AGENT_COMPARISONS)):
            rows = [row for row in result["rows"] if row["source"] == name]
            self.assertEqual({row["comparison"]: row["historical_comparison_matched"] for row in rows}, expected)
            self.assertEqual(result["sources"][name]["counts"], count_checks(expected))
            for row in rows:
                before = expected[row["comparison"]]
                action = "retain_policy_intent" if before is True else "propose_explicit_target" if before is False else "explicit_target_before_unknown"
                self.assertEqual(row["review_action"], action)
                self.assertEqual(set(row), {"source", "comparison", "historical_comparison_matched",
                                            "proposed_saved_field", "proposed_value", "review_action"})

    def test_all_proposed_saved_examples_satisfy_original_comparators_without_becoming_a_launch_document(self):
        result = self.safe(joint.preview())
        fields = {name: {row["proposed_saved_field"]: row["proposed_value"] for row in result["rows"]
                         if row["source"] == name} for name in ("llm", "agent")}
        self.assertEqual(fields["llm"], LLM_FIELDS)
        self.assertEqual(fields["agent"], AGENT_FIELDS)
        llm_result = llm_profile._project_profile(encoded({"schema_version": 1, **fields["llm"]}), state.Budget(1))
        self.assertEqual(llm_result["counts"], {"matched_fields": 17, "mismatched_fields": 0, "unverified_fields": 0})
        # Only the test builds a synthetic saved profile to check example
        # consistency. Production must never emit this reconstructed document.
        identifier = "72345678-1234-4234-8234-123456789abc"
        agent = {"schema_version": 4, "id": identifier, "name": "Example", "revision": 0,
                 "llm_profile_ref": "ExampleLLM"}
        for field, target in fields["agent"].items():
            owner = agent
            parts = field.split(".")
            for part in parts[:-1]:
                owner = owner.setdefault(part, {})
            owner[parts[-1]] = target
        catalog = {"root": {}, "lock": None,
                   "members": {"Example.json": {"body": encoded(agent), "metadata": {}}}}
        projected = agent_profile._project_catalog(catalog, identifier, "ExampleLLM", state.Budget(1))
        self.assertEqual(projected["saved_agent_profile"]["counts"],
                         {"matched_fields": 15, "mismatched_fields": 0, "unverified_fields": 0})
        self.assertNotIn(identifier, json.dumps(result))
        self.assertFalse(result["candidate_document_validated"])

    def test_unknown_comparisons_and_narrow_provider_reference_evidence_remain_distinct(self):
        result = self.safe(joint.preview())
        rows = {(row["source"], row["comparison"]): row for row in result["rows"]}
        expected_unknown = {("llm", key) for key in ("input_limit_matches", "provider_connection_absent",
                            "subscription_vendor_absent", "extra_headers_empty")} | {("agent", "terminal_spec_only")}
        self.assertEqual({key for key, row in rows.items() if row["historical_comparison_matched"] is None}, expected_unknown)
        provider = result["sources"]["llm"]["narrow_observations"]
        self.assertFalse(provider["reference_present"])
        self.assertFalse(provider["reference_field_present"])
        self.assertFalse(provider["lookup_performed"])
        agent = result["sources"]["agent"]["narrow_observations"]
        self.assertTrue(agent["canonical_reference_matches_settings"])
        self.assertFalse(agent["llm_profile_body_read"])
        self.assertFalse(agent["effective_endpoint_qualified"])
        self.assertTrue(agent["no_discovered_skill_exclusions"])
        self.assertFalse(agent["all_skill_loading_disabled_verified"])

    def test_a_broad_historical_match_retains_policy_intent_without_claiming_exact_serialized_value(self):
        ledger = published_ledger()
        ledger["sources"]["llm"]["comparisons"]["extra_headers_empty"] = True
        ledger["sources"]["llm"]["counts"] = count_checks(ledger["sources"]["llm"]["comparisons"])
        ledger["sources"]["agent"]["comparisons"]["condenser_has_no_llm_under_reference_mapping"] = True
        ledger["sources"]["agent"]["counts"] = count_checks(ledger["sources"]["agent"]["comparisons"])
        result = self.safe(joint._compose(ledger))
        self.assertTrue(state._empty(None, dict, nullable=True))
        self.assertTrue(state._empty({}, dict, nullable=True))
        self.assertTrue(state._condenser_no_llm({"condenser_kind": "llm_summarizing", "enabled": False}))
        for row in result["rows"]:
            self.assertNotIn("historical_matches_target", row)
            self.assertNotIn("historical_value", row)
            if row["comparison"] in ("extra_headers_empty", "condenser_has_no_llm_under_reference_mapping"):
                self.assertIs(row["historical_comparison_matched"], True)
                self.assertEqual(row["review_action"], "retain_policy_intent")
        self.assertFalse(result["ledger_integrity_verified"])
        self.assertFalse(result["preview_completed"])

    def test_each_source_retains_its_own_historical_window_and_provenance_without_freshness_promotion(self):
        ledger = published_ledger()
        result = self.safe(joint.preview())
        for name in ("llm", "agent"):
            for field in ("observed_start", "observed_end", "receipt_sha256", "source_contract_sha256",
                          "observer_source_sha256", "publication_commit", "checkpoint_url"):
                self.assertEqual(result["sources"][name][field], ledger["sources"][name][field])
        self.assertNotEqual(result["sources"]["llm"]["observed_end"], result["sources"]["agent"]["observed_start"])
        self.assertNotIn("observed_at", result)
        self.assertFalse(result["joint_snapshot_binding_verified"])
        self.assertFalse(result["runtime_freshness_verified"])

    def test_repeated_output_is_deterministic_and_mutable_targets_never_change_future_previews(self):
        expected = self.safe(joint.preview())
        altered = joint.preview()
        next(row for row in altered["rows"] if row["proposed_saved_field"] == "tools")["proposed_value"][0]["params"]["private"] = PRIVATE
        next(row for row in altered["rows"] if row["proposed_saved_field"] == "extra_headers")["proposed_value"]["private"] = PRIVATE
        altered["sources"]["llm"]["counts"]["matched_fields"] = 999
        self.assertEqual(joint.preview(), expected)
        ledger = published_ledger()
        before = copy.deepcopy(ledger)
        joint._compose(ledger)
        self.assertEqual(ledger, before)

    def test_standalone_import_and_preview_request_no_nonstdlib_modules_processes_network_or_database(self):
        import builtins
        original_import = builtins.__import__
        imported = []
        def stdlib_only(name, *args, **kwargs):
            imported.append(name)
            if name.split(".")[0] not in sys.stdlib_module_names:
                raise AssertionError("Preview imported a collector or application dependency")
            return original_import(name, *args, **kwargs)
        raw = Path(joint.__file__).read_bytes()
        cold = ModuleType("isolated_public_joint_preview")
        cold.__file__ = joint.__file__
        before = joint.EVIDENCE_PATH.read_bytes()
        output, errors = io.StringIO(), io.StringIO()
        with mock.patch.object(builtins, "__import__", side_effect=stdlib_only), \
                mock.patch("subprocess.Popen", side_effect=AssertionError("Process forbidden")), \
                mock.patch("socket.socket", side_effect=AssertionError("Network forbidden")), \
                mock.patch("sqlite3.connect", side_effect=AssertionError("Database forbidden")), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            exec(compile(raw, cold.__file__, "exec"), cold.__dict__)
            self.safe(cold.preview())
        self.assertTrue(imported)
        self.assertEqual(joint.EVIDENCE_PATH.read_bytes(), before)
        self.assertEqual(output.getvalue() + errors.getvalue(), "")

    def test_expired_budget_after_composition_clears_all_positive_evidence(self):
        instant = [1.0]
        original = joint._compose
        def expire(ledger):
            result = original(ledger)
            instant[0] = 100.0
            return result
        with mock.patch.object(joint.time, "monotonic", side_effect=lambda: instant[0]), \
                mock.patch.object(joint, "_compose", side_effect=expire):
            result = joint.preview(timeout_seconds=5)
        self.failed(result)
        self.assertEqual(result["errors"], ["PREVIEW_TIME_LIMIT"])


class LedgerValidationTests(PreviewAssertions, unittest.TestCase):
    def test_duplicate_nonfinite_invalid_utf8_and_deep_invalid_ledger_fail_with_fixed_errors(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}',
                    b'{"x":-1e999}', b"\xff"):
            self.rejects(lambda: joint._strict_json(raw))
        # This is valid JSON, with no application-ledger shape. Some decoder
        # builds parse it iteratively; either parser or schema must reject it.
        deep_wrong_shape = b"[" * 2000 + b"0" + b"]" * 2000
        self.rejects(lambda: joint._validate_ledger(joint._strict_json(deep_wrong_shape)))
        self.assertEqual(joint._strict_json(b'{"x":1.5,"text":"literal NaN"}'), {"x": 1.5, "text": "literal NaN"})

    def test_future_schema_missing_or_extra_sections_are_not_silently_normalized(self):
        for mutation in ("schema_bool", "schema_future", "missing_source", "extra_source", "extra_root", "extra_field"):
            ledger = published_ledger()
            if mutation == "schema_bool": ledger["schema_version"] = True
            elif mutation == "schema_future": ledger["schema_version"] = 2
            elif mutation == "missing_source": del ledger["sources"]["agent"]
            elif mutation == "extra_source": ledger["sources"]["private"] = PRIVATE
            elif mutation == "extra_root": ledger["private"] = PRIVATE
            else: ledger["sources"]["llm"]["private"] = PRIVATE
            self.rejects(lambda: joint._validate_ledger(ledger))

    def test_comparison_keys_types_and_counts_must_agree_without_numeric_or_null_coercion(self):
        for mutation in ("missing", "extra", "int", "string", "float", "count_bool", "count_wrong", "count_negative"):
            ledger = published_ledger()
            source = ledger["sources"]["llm"]
            if mutation == "missing": del source["comparisons"]["chat_api_explicit"]
            elif mutation == "extra": source["comparisons"]["unexpected"] = True
            elif mutation in ("int", "string", "float"):
                source["comparisons"]["local_model_matches"] = {"int": 1, "string": PRIVATE, "float": 1.0}[mutation]
            elif mutation == "count_bool": source["counts"]["matched_fields"] = True
            elif mutation == "count_wrong": source["counts"]["matched_fields"] += 1
            else: source["counts"]["unverified_fields"] = -1
            self.rejects(lambda: joint._validate_ledger(ledger))

    def test_receipt_contract_observer_schema_publication_and_binding_provenance_cannot_be_substituted(self):
        mutations = {"receipt_sha256": "f" * 64, "source_contract_sha256": "f" * 64,
                     "observer_source_sha256": "f" * 64, "publication_commit": "f" * 40,
                     "source_contract_id": PRIVATE, "saved_schema_version": True,
                     "installed_public_files_matched": 18,
                     "checkpoint_url": "https://example.invalid/" + PRIVATE,
                     "capture_evidence": "fresh_atomic_snapshot",
                     "historical_settings_binding_verified": False,
                     "historical_effective_profile_verified": True}
        for field, changed in mutations.items():
            ledger = published_ledger()
            ledger["sources"]["llm"][field] = changed
            self.rejects(lambda: joint._validate_ledger(ledger))

    def test_malformed_reversed_and_overlong_observation_windows_are_rejected(self):
        for start, end in ((PRIVATE, "2026-11-20T09:09:38.316100+00:00"),
                           ("2026-99-20T09:09:01.013145+00:00", "2026-11-20T09:09:38.316100+00:00"),
                           ("2026-11-20T10:00:00.000000+00:00", "2026-11-20T09:00:00.000000+00:00"),
                           ("2026-11-20T09:00:00.000000+00:00", "2026-11-20T09:06:00.000000+00:00")):
            ledger = published_ledger()
            ledger["sources"]["llm"].update(observed_start=start, observed_end=end)
            self.rejects(lambda: joint._validate_ledger(ledger))

    def test_narrow_reference_and_skill_observations_cannot_promote_effective_or_joint_readiness(self):
        for name, field in (("llm", "reference_present"), ("llm", "effective_endpoint_qualified"),
                            ("agent", "all_skill_loading_disabled_verified"), ("agent", "llm_profile_body_read")):
            ledger = published_ledger()
            ledger["sources"][name]["narrow_observations"][field] = True
            self.rejects(lambda: joint._validate_ledger(ledger))
        ledger = published_ledger()
        ledger["sources"]["agent"]["narrow_observations"]["canonical_reference_matches_settings"] = 1
        self.rejects(lambda: joint._validate_ledger(ledger))

    def test_schema_failure_never_echoes_nested_values_or_retains_partial_rows(self):
        ledger = published_ledger()
        ledger["sources"]["agent"]["comparisons"]["terminal_spec_only"] = {"credential": PRIVATE}
        with mock.patch.object(joint, "_read_evidence", return_value=encoded(ledger)):
            result = joint.preview()
        self.failed(result)
        with mock.patch.object(joint, "_read_evidence", side_effect=OSError(PRIVATE)):
            self.failed(joint.preview())


class PublicFileReaderTests(PreviewAssertions, unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="joint-public-reader-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / "public-evidence.json"
        self.raw = joint.EVIDENCE_PATH.read_bytes()
        self.path.write_bytes(self.raw)

    def read(self):
        with mock.patch.object(joint, "EVIDENCE_PATH", self.path):
            return joint._read_evidence(time.monotonic() + 2)

    def test_pinned_regular_file_read_is_unchanged_and_semantic_drift_is_rejected_before_parse(self):
        before = file_hashes(self.root)
        self.assertEqual(self.read(), self.raw)
        self.assertEqual(file_hashes(self.root), before)
        self.path.write_bytes(self.raw.replace(b'"matched_fields": 9', b'"matched_fields": 8'))
        with mock.patch.object(joint, "EVIDENCE_PATH", self.path), \
                mock.patch.object(joint, "_strict_json", side_effect=AssertionError("Unpinned bytes reached parser")):
            result = joint.preview()
        self.failed(result)
        self.assertEqual(result["errors"], ["PUBLIC_EVIDENCE_PIN_MISMATCH"])

    def test_missing_empty_and_oversize_files_are_not_created_repaired_or_parsed(self):
        for content in (None, b"", b"x" * (65536 + 1)):
            if content is None: self.path.unlink()
            else: self.path.write_bytes(content)
            before = file_hashes(self.root)
            with mock.patch.object(joint, "EVIDENCE_PATH", self.path), \
                    mock.patch.object(joint, "_strict_json", side_effect=AssertionError("Invalid file reached parser")):
                self.failed(joint.preview())
            self.assertEqual(file_hashes(self.root), before)

    def test_exact_byte_cap_is_accepted_only_with_its_explicit_test_pin(self):
        padded = self.raw + b" " * (65536 - len(self.raw))
        self.path.write_bytes(padded)
        with mock.patch.object(joint, "EVIDENCE_SHA256", hashlib.sha256(padded).hexdigest()):
            self.assertEqual(self.read(), padded)
        self.rejects(self.read)

    def test_symlink_reparse_and_multiple_link_metadata_refuse_before_open(self):
        for field, changed in (("st_mode", stat.S_IFLNK | 0o777), ("st_file_attributes", 0x400), ("st_nlink", 2)):
            def unsafe(_count, info):
                setattr(info, field, changed)
                return info
            with windows_stat_observations(joint, self.path, path_change=unsafe) as (_counts, proxy), \
                    mock.patch.object(proxy, "open", side_effect=AssertionError("Unsafe metadata reached file open")):
                self.rejects(lambda: joint._read_evidence(time.monotonic() + 2))
            self.assertEqual(self.path.read_bytes(), self.raw)

    def test_shared_birth_inode_size_and_same_api_change_time_differences_remain_rejected(self):
        for stage, field, when in (("handle", "st_birthtime_ns", 1), ("handle", "st_ino", 1),
                                   ("handle", "st_size", 1), ("handle", "st_ctime_ns", 2),
                                   ("path", "st_ctime_ns", 2), ("handle", "st_file_attributes", 1)):
            def changed(count, info):
                if count == when:
                    setattr(info, field, getattr(info, field, 0) + (0x400 if field == "st_file_attributes" else 1))
                return info
            with windows_stat_observations(joint, self.path,
                    handle_change=changed if stage == "handle" else None,
                    path_change=changed if stage == "path" else None):
                self.rejects(lambda: joint._read_evidence(time.monotonic() + 2))

    def test_real_same_length_replacement_between_path_check_and_open_is_rejected(self):
        replacement = self.root / "replacement.json"
        replacement.write_bytes(self.raw)
        before = self.path.stat()
        os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
        real_open = os.open
        with windows_stat_observations(joint, self.path) as (_counts, proxy):
            def replace_and_open(path, flags):
                replacement.replace(self.path)
                return real_open(path, flags)
            proxy.open = replace_and_open
            self.rejects(lambda: joint._read_evidence(time.monotonic() + 2))

    def test_nonwindows_path_handle_identity_is_still_strict_and_expired_read_never_opens(self):
        with windows_stat_observations(joint, self.path, platform="linux"):
            self.rejects(lambda: joint._read_evidence(time.monotonic() + 2))
        with mock.patch.object(joint.os, "open", side_effect=AssertionError("Expired read opened file")):
            self.rejects(lambda: joint._read_evidence(time.monotonic() - 1))


class PreviewCliTests(PreviewAssertions, unittest.TestCase):
    def invoke(self, arguments):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            code = joint.main(arguments)
        self.assertEqual(errors.getvalue(), "")
        self.assertNotIn(PRIVATE, output.getvalue())
        result = self.safe(json.loads(output.getvalue()))
        return code, result

    def test_default_and_json_modes_match_and_operational_failure_has_no_partial_success(self):
        code, result = self.invoke([])
        self.assertEqual(code, 0)
        self.assertEqual(self.invoke(["--json"]), (code, result))
        with mock.patch.object(joint, "_read_evidence", side_effect=OSError(PRIVATE)):
            code, result = self.invoke(["--json"])
        self.assertEqual(code, 3)
        self.failed(result)

    def test_cli_rejects_path_target_apply_output_activation_and_abbreviated_options(self):
        for arguments in (["--snapshot", PRIVATE], ["--input", PRIVATE], ["--ledger", PRIVATE],
                          ["--target", PRIVATE], ["--apply"], ["--output", PRIVATE],
                          ["--observe-stopped-container"], ["--start"], ["--j"],
                          ["--timeout-seconds", "nan"], ["--timeout-seconds", "31"]):
            with mock.patch.object(joint, "_read_evidence", side_effect=AssertionError("Invalid options read evidence")):
                code, result = self.invoke(arguments)
            self.assertEqual(code, 2)
            self.failed(result)
            self.assertEqual(result["errors"], ["PREVIEW_OPTIONS_INVALID"])

    def test_invalid_programmatic_budgets_refuse_before_evidence_access(self):
        for seconds in (True, 0, -1, float("nan"), float("inf"), 31, 10 ** 1000, PRIVATE):
            with mock.patch.object(joint, "_read_evidence", side_effect=AssertionError("Invalid budget read evidence")), \
                    self.assertRaises(ValueError) as failure:
                joint.preview(timeout_seconds=seconds)
            self.assertNotIn(PRIVATE, str(failure.exception))


if __name__ == "__main__":
    unittest.main()
