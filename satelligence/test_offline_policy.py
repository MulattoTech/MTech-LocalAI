"""Independent synthetic tests for a stdout-only, non-executable policy review."""
import contextlib
import copy
import io
import json
from pathlib import Path
import sqlite3
import time
import unittest
from unittest import mock

import offline_admission_state as state
import offline_policy_proposal as policy
from test_offline_state import PRIVATE as STATE_PRIVATE, SnapshotFixture, fingerprint, selected_settings
import tempfile


PRIVATE = "policy-private-canary-6be23"
PROFILE = PRIVATE + "-profile"
PROFILE_ID = "713d5f86-3289-4c21-a499-12154405f048"
EXPECTED_ASSIGNMENTS = {
    "/agent_settings/llm/num_retries": ("integer", 0),
    "/agent_settings/llm/timeout": ("integer", 180),
    "/agent_settings/llm/caching_prompt": ("boolean", False),
    "/agent_settings/tools": ("array", [{"name": "terminal", "params": {}}]),
    "/agent_settings/condenser/enabled": ("boolean", False),
    "/conversation_settings/confirmation_mode": ("boolean", True),
    "/conversation_settings/security_analyzer": ("string", "none"),
}
EXPECTED_GROUPS = {
    "normal_retries_disabled", "request_timeout_matches", "prompt_cache_disabled",
    "terminal_spec_only", "condenser_has_no_llm_under_reference_mapping",
    "always_confirm_under_reference_mapping",
}
EXPECTED_DEPENDENCIES = {
    "active_profile", "active_agent_profile_id", "effective_policy", "active_binary_semantics",
    "runtime_features", "automation", "conversations", "retention", "accounting", "cleanup", "application",
}
PUBLIC_KEYS = {
    "schema_version", "mode", "proposal_id", "admission", "executable", "application_scope",
    "capture_evidence", "status", "file_integrity_verified", "source_contract_supported",
    "simulation_completed", "errors", "targets", "target_counts", "comparison_scope",
    "before", "simulated_after", "preservation", "dependencies",
}


def observed_policy():
    """Match the eight observed comparison failures without any private input."""
    value = selected_settings()
    value["active_profile"] = PROFILE
    value["active_agent_profile_id"] = PROFILE_ID
    llm = value["agent_settings"]["llm"]
    llm.update(num_retries=2, timeout=60, caching_prompt=True, api_key=PRIVATE,
               opaque_private={"nested": [PRIVATE, {"keep": True, "number": 23}]})
    value["agent_settings"]["tools"].append({"name": "file_editor", "params": {"private": PRIVATE}})
    value["agent_settings"]["condenser"].update(enabled=True, private_sibling={"token": PRIVATE})
    value["conversation_settings"].update(confirmation_mode=False, security_analyzer="llm")
    value["misc_settings"] = {"keep_exactly": [PRIVATE, False, 17, None, {"opaque": PROFILE_ID}]}
    value["unknown_future_field"] = {"preserve": PRIVATE}
    return value


class PolicyProposalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="policy-review-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = SnapshotFixture(self.root / "snapshot")
        # These public labels are caller claims, never installed-source attestation.
        self.fixture.capture["source_contract"] = {
            "id": state.SUPPORTED_CONTRACT_ID, "matched": True,
            "fingerprint_sha256": state.SUPPORTED_CONTRACT_SHA256,
        }
        self.value = observed_policy()
        self.save()

    def save(self):
        self.fixture.put("settings.json", json.dumps(self.value).encode("utf-8"))

    def safe(self, *, root=None, timeout=5.0, unchanged=True):
        root = self.fixture.root if root is None else root
        before = fingerprint(self.fixture.root)
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            result = policy.propose_snapshot(root, timeout_seconds=timeout)
        public = json.dumps(result)
        for private in (PRIVATE, STATE_PRIVATE, PROFILE_ID, str(self.fixture.root)):
            self.assertNotIn(private, public + stdout.getvalue() + stderr.getvalue())
        self.assertEqual(stdout.getvalue() + stderr.getvalue(), "")
        self.assertEqual(set(result), PUBLIC_KEYS)
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertIs(result["executable"], False)
        self.assertEqual(result["application_scope"], "new_conversation_only")
        self.assertEqual(result["capture_evidence"], "caller_supplied_not_runtime_attested")
        self.assertEqual(set(result["dependencies"]), EXPECTED_DEPENDENCIES)
        self.assertTrue(all(item["status"] == "unresolved" for item in result["dependencies"].values()))
        self.assertTrue(all(isinstance(code, str) and len(code) <= 80 for code in result["errors"]))
        for name in ("before", "simulated_after"):
            self.assertTrue(all(type(value) in (bool, type(None))
                                for value in result[name]["observations"].values()))
        if unchanged:
            self.assertEqual(fingerprint(self.fixture.root), before)
        return result

    def test_eight_failed_comparisons_become_six_proposed_controls_and_two_unresolved_profiles(self):
        result = self.safe()
        self.assertEqual(result["status"], "review_only")
        self.assertTrue(result["simulation_completed"])
        self.assertEqual(result["before"]["counts"], {
            "matched_fields": 37, "mismatched_fields": 8, "unverified_fields": 0,
        })
        self.assertEqual(result["simulated_after"]["counts"], {
            "matched_fields": 43, "mismatched_fields": 2, "unverified_fields": 0,
        })
        self.assertEqual(result["simulated_after"]["status"], "blocked")
        for name in ("active_profile", "active_agent_profile_id"):
            self.assertIs(result["dependencies"][name]["saved_reference_absent"], False)
        self.assertEqual(result["preservation"], {
            "profile_references_preserved": True, "untargeted_fields_preserved": True,
            "snapshot_unchanged": True,
        })

    def test_exact_public_targets_have_six_groups_and_seven_assignments(self):
        result = self.safe()
        self.assertEqual(result["target_counts"], {"comparison_groups": 6, "field_assignments": 7})
        self.assertEqual({target["comparison"] for target in result["targets"]}, EXPECTED_GROUPS)
        assignments = {}
        for target in result["targets"]:
            self.assertEqual(set(target), {"comparison", "assignments"})
            for assignment in target["assignments"]:
                self.assertEqual(set(assignment), {"path", "type", "value"})
                self.assertNotIn(assignment["path"], assignments)
                assignments[assignment["path"]] = (assignment["type"], assignment["value"])
        self.assertEqual(assignments, EXPECTED_ASSIGNMENTS)
        self.assertNotIn("/active_profile", assignments)
        self.assertNotIn("/active_agent_profile_id", assignments)

    def test_actual_in_memory_copy_preserves_every_untargeted_private_field_and_original_bytes(self):
        projected = []
        actual = state._settings_projection
        def observe(data, budget):
            projected.append(json.loads(data))
            return actual(data, budget)
        with mock.patch.object(policy, "_load_state", return_value=state), \
                mock.patch.object(state, "_settings_projection", side_effect=observe):
            self.safe()
        self.assertEqual(len(projected), 2)
        expected = copy.deepcopy(self.value)
        for pointer, (_kind, target) in EXPECTED_ASSIGNMENTS.items():
            path = pointer.strip("/").split("/")
            parent = expected
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = copy.deepcopy(target)
        self.assertEqual(projected[0], self.value)
        self.assertEqual(projected[1], expected)
        self.assertEqual(projected[1]["active_profile"], PROFILE)
        self.assertEqual(projected[1]["active_agent_profile_id"], PROFILE_ID)
        self.assertEqual(projected[1]["agent_settings"]["condenser"]["private_sibling"], {"token": PRIVATE})
        self.assertEqual(self.value, observed_policy())

    def test_already_matching_controls_still_do_not_resolve_profile_selection(self):
        self.value = selected_settings()
        self.value.update(active_profile=PROFILE, active_agent_profile_id=PROFILE_ID)
        self.save()
        result = self.safe()
        self.assertEqual(result["before"]["counts"], result["simulated_after"]["counts"])
        self.assertEqual(result["simulated_after"]["counts"]["mismatched_fields"], 2)

    def test_preexisting_null_references_can_match_all_saved_checks_without_runtime_admission(self):
        self.value.update(active_profile=None, active_agent_profile_id=None)
        self.save()
        result = self.safe()
        self.assertEqual(result["simulated_after"]["counts"], {
            "matched_fields": 45, "mismatched_fields": 0, "unverified_fields": 0,
        })
        for name in ("active_profile", "active_agent_profile_id"):
            self.assertIs(result["dependencies"][name]["saved_reference_absent"], True)

    def test_other_known_risks_are_preserved_in_simulation(self):
        self.value["agent_settings"]["mcp_config"] = {"private_server": PRIVATE}
        self.value["agent_settings"]["llm"]["fallback_strategy"] = {"token": PRIVATE}
        self.save()
        result = self.safe()
        self.assertTrue(result["simulation_completed"])
        after = result["simulated_after"]
        self.assertEqual(after["status"], "blocked")
        self.assertIs(after["observations"]["mcp_servers_empty"], False)
        self.assertIs(after["observations"]["explicit_fallback_absent"], False)

    def test_missing_or_type_invalid_controls_do_not_get_fabricated_defaults(self):
        for kind in ("missing-model", "bad-retry-type", "unknown-condenser", "malformed-tools"):
            with self.subTest(kind=kind):
                self.value = observed_policy()
                if kind == "missing-model": del self.value["agent_settings"]["llm"]["model"]
                elif kind == "bad-retry-type": self.value["agent_settings"]["llm"]["num_retries"] = False
                elif kind == "unknown-condenser": self.value["agent_settings"]["condenser"]["condenser_kind"] = PRIVATE
                else: self.value["agent_settings"]["tools"] = [PRIVATE]
                self.save()
                result = self.safe()
                self.assertEqual(result["status"], "unknown")
                self.assertFalse(result["simulation_completed"])
                self.assertEqual(result["simulated_after"]["observations"], {})
                self.assertIn("PROPOSAL_FIELDS_UNVERIFIED", result["errors"])

    def test_malformed_analyzer_cannot_hide_behind_disabled_confirmation(self):
        self.value["conversation_settings"].update(confirmation_mode=False, security_analyzer={"private": PRIVATE})
        self.save()
        result = self.safe()
        self.assertFalse(result["simulation_completed"])
        self.assertIn("PROPOSAL_TARGET_SHAPE_UNSUPPORTED", result["errors"])

    def test_unsupported_schema_is_not_rewritten_into_a_supported_one(self):
        self.value["schema_version"] = 999
        self.save()
        result = self.safe()
        self.assertFalse(result["simulation_completed"])
        self.assertIn("SETTINGS_SCHEMA_UNSUPPORTED", result["errors"])

    def test_strict_private_json_errors_remain_generic_and_do_not_simulate(self):
        variants = (
            b'{"private":"' + PRIVATE.encode() + b'","private":false}',
            b'{"private":NaN}', b'{"private":1e999}', b"\xff",
            b"[" * 1000 + PRIVATE.encode() + b"]" * 1000,
        )
        for raw in variants:
            with self.subTest(length=len(raw)):
                self.fixture.put("settings.json", raw)
                result = self.safe()
                self.assertEqual(result["status"], "unknown")
                self.assertFalse(result["simulation_completed"])
                self.assertTrue(result["errors"])

    def test_unknown_source_incomplete_capture_and_changed_hash_block_analysis(self):
        original = copy.deepcopy(self.fixture.capture)
        for kind in ("unknown-source", "incomplete", "unstable", "changed-hash", "out-of-scope"):
            with self.subTest(kind=kind):
                self.fixture.capture = copy.deepcopy(original)
                if kind == "unknown-source": self.fixture.capture["source_contract"]["fingerprint_sha256"] = "0" * 64
                elif kind == "incomplete": self.fixture.capture["capture_complete"] = False
                elif kind == "unstable": self.fixture.capture["container_stable"] = False
                elif kind == "changed-hash": self.fixture.capture["files"]["settings.json"]["sha256"] = "0" * 64
                else: self.fixture.capture["projection_scope"] = ["automation"]
                self.fixture.save()
                result = self.safe()
                self.assertFalse(result["simulation_completed"])
                self.assertEqual(result["status"], "unknown")
                self.assertTrue(result["errors"])
                self.assertEqual(result["before"]["observations"], {})

    def test_missing_snapshot_and_extra_member_are_not_created_or_deleted(self):
        absent = self.root / "absent"
        result = self.safe(root=absent)
        self.assertFalse(result["simulation_completed"])
        self.assertFalse(absent.exists())
        sentinel = self.fixture.root / "unrequested-private-file"
        sentinel.write_text(PRIVATE)
        result = self.safe()
        self.assertFalse(result["simulation_completed"])
        self.assertEqual(sentinel.read_text(), PRIVATE)

    def test_final_snapshot_replacement_invalidates_simulation(self):
        actual = state._settings_projection
        calls = 0
        def replace_after_first_projection(data, budget):
            nonlocal calls
            calls += 1
            result = actual(data, budget)
            if calls == 1:
                replacement = self.root / "replacement.json"
                replacement.write_bytes((self.fixture.root / "settings.json").read_bytes())
                replacement.replace(self.fixture.root / "settings.json")
            return result
        with mock.patch.object(policy, "_load_state", return_value=state), \
                mock.patch.object(state, "_settings_projection", side_effect=replace_after_first_projection):
            result = self.safe(unchanged=False)
        self.assertIn("SNAPSHOT_CHANGED", result["errors"])
        self.assertEqual(result["status"], "unknown")
        self.assertFalse(result["simulation_completed"])
        self.assertFalse(result["file_integrity_verified"])
        self.assertFalse(result["preservation"]["snapshot_unchanged"])
        self.assertEqual(result["simulated_after"]["observations"], {})

    def test_cooperative_deadline_clears_partial_simulation(self):
        actual = state._settings_projection
        def delayed(data, budget):
            result = actual(data, budget)
            time.sleep(0.03)
            return result
        started = time.monotonic()
        with mock.patch.object(policy, "_load_state", return_value=state), \
                mock.patch.object(state, "_settings_projection", side_effect=delayed):
            result = self.safe(timeout=0.02)
        self.assertLess(time.monotonic() - started, 1)
        self.assertIn("TIME_BUDGET_EXHAUSTED", result["errors"])
        self.assertFalse(result["simulation_completed"])

    def test_database_is_integrity_checked_but_never_opened_or_claimed_qualified(self):
        self.fixture.put("automations.db", b"intentionally not SQLite " + PRIVATE.encode())
        with mock.patch.object(sqlite3, "connect", side_effect=AssertionError("Policy review must not open SQLite")) as connect:
            result = self.safe()
        connect.assert_not_called()
        self.assertTrue(result["simulation_completed"])
        self.assertEqual(result["dependencies"]["automation"]["status"], "unresolved")

    def test_unreviewed_inspector_bytes_are_rejected_without_execution(self):
        folder = self.root / "untrusted-code"
        folder.mkdir()
        sentinel = folder / "executed"
        malicious = "from pathlib import Path\nPath(" + repr(str(sentinel)) + ").write_text('executed')\nprint(" + repr(PRIVATE) + ")\n"
        (folder / "offline_admission_state.py").write_text(malicious)
        with mock.patch.object(policy, "__file__", str(folder / "offline_policy_proposal.py")):
            result = self.safe()
        self.assertIn("INSPECTOR_SOURCE_UNQUALIFIED", result["errors"])
        self.assertFalse(result["simulation_completed"])
        self.assertFalse(sentinel.exists())
        self.assertFalse((folder / "__pycache__").exists())

    def test_mutating_a_returned_public_target_cannot_change_later_proposals(self):
        first = self.safe()
        tools = next(item for item in first["targets"] if item["comparison"] == "terminal_spec_only")
        tools["assignments"][0]["value"].append({"name": PRIVATE})
        second = self.safe()
        tools = next(item for item in second["targets"] if item["comparison"] == "terminal_spec_only")
        self.assertEqual(tools["assignments"][0]["value"], [{"name": "terminal", "params": {}}])

    def test_invalid_public_budgets_reject_before_inspector_or_snapshot_reads(self):
        for value in (True, 0, -1, float("nan"), float("inf"), 31, 10 ** 1000, PRIVATE):
            with self.subTest(type=type(value).__name__), mock.patch.object(policy, "_load_state") as loader:
                with self.assertRaises(ValueError) as caught:
                    policy.propose_snapshot(self.fixture.root, timeout_seconds=value)
                self.assertNotIn(PRIVATE, str(caught.exception))
                loader.assert_not_called()

    def test_cli_outputs_only_safe_report_and_zero_means_review_produced(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        before = fingerprint(self.fixture.root)
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            exit_code = policy.main(["--snapshot", str(self.fixture.root), "--json"])
        self.assertEqual(exit_code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["admission"], "BLOCKED")
        self.assertNotIn(PRIVATE, stdout.getvalue() + stderr.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(fingerprint(self.fixture.root), before)

    def test_cli_has_no_apply_output_or_arbitrary_target_path(self):
        for extra in (["--apply"], ["--output", str(self.root / PRIVATE)],
                      ["--target", PRIVATE], ["--timeout-seconds", "nan"]):
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch.object(policy, "_load_state") as loader, \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                with self.assertRaises(SystemExit) as caught:
                    policy.main(["--snapshot", str(self.fixture.root), *extra])
            self.assertEqual(caught.exception.code, 2)
            self.assertNotIn(PRIVATE, stdout.getvalue() + stderr.getvalue())
            loader.assert_not_called()
            self.assertFalse((self.root / PRIVATE).exists())


if __name__ == "__main__":
    unittest.main()
