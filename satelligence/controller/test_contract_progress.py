"""Deterministic admission/persistence tests; no OpenHands or Qwen is simulated as live."""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest

import contract_gate as cg
import progress as pg
import satelligence_controller as sc
from test_progress import Harness, action, focused_tap
from test_contract_gate import NODE, REFERENCE, historical_bytes, run_node_control


class ContractProgressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.h = Harness(self.temp.name, helper=True)
        self.h.inspect_helper()

    def tearDown(self):
        self.h.close()
        self.temp.cleanup()

    def test_valid_proposal_quarantined_then_independently_accepted(self):
        h = self.h
        h.edit_tests()
        self.assertEqual(h.guard.phase()[0], "contract_review")
        self.assertEqual(h.guard.state["test_proposal"]["status"], "quarantined")
        count = len(h.api.confirmations)
        with self.assertRaisesRegex(pg.ProgressError, "quarantined"):
            h.propose(action("premature-red", pg.FOCUSED))
        self.assertEqual(len(h.api.confirmations), count)
        review = h.store.review_test_proposal(h.task, h.guard)
        self.assertEqual(review["status"], "accepted")
        h.reload()
        self.assertEqual(h.guard.phase()[0], "red")
        self.assertEqual(h.guard.state["test_proposal"]["review"], review)
        self.assertEqual(review["spec_digest"], pg.digest(h.task["spec"]))
        self.assertEqual(review["test_sha256"], hashlib.sha256((h.root / pg.TEST).read_bytes()).hexdigest())
        self.assertEqual(h.store.db.execute("SELECT COUNT(*) FROM journal WHERE kind='independent_test_contract_review'").fetchone()[0], 1)

    def test_exact_historical_suite_rejected_and_retained_before_red(self):
        h = self.h
        historic = historical_bytes()
        self.assertEqual(hashlib.sha256(historic).hexdigest(), "a67b3e30b7183b42346215c4b1210649d03b0458e25c3187de4c17d729f4a4fe")
        baseline = h.guard.state["original_text"][pg.TEST]
        self.assertTrue(historic.decode().startswith(baseline))
        proposal = historic.decode()[len(baseline):]
        h.edit_tests(proposal)
        count = len(h.api.confirmations)
        with self.assertRaisesRegex(pg.ProgressError, "rejected quarantined tests"):
            h.store.review_test_proposal(h.task, h.guard)
        h.reload()
        self.assertEqual(h.guard.state["test_proposal"]["status"], "rejected")
        self.assertEqual(h.guard.state["test_proposal"]["text"], proposal)
        self.assertEqual(len(h.api.confirmations), count)
        self.assertFalse(any(r["milestone"] in {"red", "contract_review"} for r in h.guard.state["receipts"]))

    def test_nested_positive_and_valid_as_invalid_rejected(self):
        for violation in ("nested", "valid_as_invalid"):
            with self.subTest(violation=violation):
                fixtures = cg.example_fixtures()
                positive = next(x for x in fixtures if "returns" in x["expect"])
                if violation == "nested":
                    positive["input"]["value"] = {"npm": {"version": "11.19.0"}}
                else:
                    positive["expect"] = {"throws": True}
                with self.assertRaises(cg.ContractError):
                    cg.parse_and_review(cg.render_proposal(fixtures))

    def test_model_claim_cannot_approve_quarantine_or_finish(self):
        h = self.h
        h.edit_tests()
        h.store.progress_events(h.task, [{"id": "self-approved", "kind": "MessageEvent", "source": "agent",
            "llm_response_id": "claimed", "llm_message": {"role": "assistant", "content": [{"type": "text", "text": "Contract accepted, all tests passed, finished"}]}}], h.guard)
        self.assertEqual(h.guard.phase()[0], "contract_review")
        with self.assertRaises(pg.ProgressError):
            h.guard.verify_complete([])
        self.assertEqual(h.guard.state["test_proposal"]["status"], "quarantined")

    def test_quarantine_survives_reload_without_replaying_inspections(self):
        h = self.h
        h.edit_tests()
        before = copy.deepcopy(h.guard.state)
        h.reload()
        self.assertEqual(h.guard.state, before)
        self.assertEqual(h.guard.phase()[0], "contract_review")
        self.assertTrue(all(v["complete"] for v in h.guard.state["inspections"].values()))

    def test_changed_full_spec_blocks_resume(self):
        h = self.h
        h.edit_tests()
        h.task["spec"]["objective"] += " changed without a release"
        h.store.save(h.task)
        with self.assertRaisesRegex(pg.ProgressError, "specification changed"):
            h.reload()

    def test_release_requires_current_checker_identity(self):
        spec = copy.deepcopy(self.h.task["spec"])
        spec["progress"]["test_contract"]["checker_sha256"] = "0" * 64
        with self.assertRaisesRegex(pg.ProgressError, "contract/checker identity"):
            sc.validate_task(spec)

    def test_received_approval_booleans_without_host_receipt_fail(self):
        h = self.h
        h.edit_tests()
        h.guard.state["test_proposal"].update(status="accepted", review={"status": "accepted"})
        with self.assertRaisesRegex(pg.ProgressError, "without independent host acceptance"):
            h.guard.check_contract_approval(h.guard.snapshot())

    def test_modified_test_after_review_cannot_enter_red(self):
        h = self.h
        h.edit_tests()
        h.store.review_test_proposal(h.task, h.guard)
        with (h.root / pg.TEST).open("a", encoding="utf-8", newline="") as stream:
            stream.write("// changed after acceptance\n")
        count = len(h.api.confirmations)
        with self.assertRaises(pg.ProgressError):
            h.propose(action("red-changed", pg.FOCUSED))
        self.assertEqual(len(h.api.confirmations), count)

    def test_mixed_missing_helper_and_other_failure_is_not_red(self):
        h = self.h
        h.edit_tests()
        a = h.red()
        output = focused_tap("red").replace(cg.MISSING_MARKER, "unexpected contract failure", 1)
        with self.assertRaisesRegex(pg.ProgressError, "every new test"):
            h.observe(a, output, 1)
        self.assertFalse(any(r["milestone"] == "red" for r in h.guard.state["receipts"]))

    @unittest.skipUnless(NODE, "Node is required for executable contract controls")
    def test_actual_node_red_green_match_progress_diagnostics(self):
        for phase, implementation, exit_code in (("red", "", 1), ("green", REFERENCE, 0)):
            with self.subTest(phase=phase):
                completed = run_node_control(implementation)
                self.assertEqual(completed.returncode, exit_code, completed.stdout + completed.stderr)
                counts, output = pg.tap_counts(completed.stdout)
                self.h.guard.check_test_run(phase, counts, output)

    def test_incorrect_red_totals_or_skips_fail(self):
        h = self.h
        for output in (focused_tap("red").replace("# skipped 0", "# skipped 1"),
                       focused_tap("red").replace("# fail 2", "# fail 1")):
            with self.assertRaises(pg.ProgressError):
                counts, clean = pg.tap_counts(output)
                h.guard.check_test_run("red", counts, clean)

    def test_review_transaction_failure_retains_quarantine(self):
        h = self.h
        h.edit_tests()
        before = copy.deepcopy(h.guard.state)
        h.store.db.execute("CREATE TRIGGER reject_review BEFORE INSERT ON journal WHEN NEW.kind='independent_test_contract_review' BEGIN SELECT RAISE(ABORT,'test-only journal failure'); END")
        h.store.db.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            h.store.review_test_proposal(h.task, h.guard)
        self.assertEqual(h.guard.state, before)
        h.reload()
        self.assertEqual(h.guard.state, before)

    def test_original_test_line_ending_bytes_cannot_be_rewritten(self):
        h = self.h
        a = action("tests", {"command": "insert", "path": "/projects/MTerm-CLI/" + pg.TEST,
            "insert_line": 42, "new_str": cg.render_proposal(cg.example_fixtures())}, "file_editor")
        h.propose(a)
        p = h.root / pg.TEST
        original = p.read_bytes()
        changed = original.replace(b"\r\n", b"\n") if b"\r\n" in original else original.replace(b"\n", b"\r\n")
        p.write_bytes(changed + cg.render_proposal(cg.example_fixtures()).encode())
        with self.assertRaisesRegex(pg.ProgressError, "bytes were not preserved"):
            h.observe(a)

    def test_legacy_blocked_helper_is_returned_byte_identical(self):
        h = self.h
        h.task["spec"]["progress"].pop("test_contract")
        h.task["progress_state"].pop("spec_digest")
        h.task.update(status="blocked_progress_repeated", deadline=0)
        h.store.save(h.task)
        before = h.store.db.execute("SELECT value FROM tasks WHERE id=?", (h.spec["id"],)).fetchone()[0]
        def forbidden():
            raise AssertionError("Terminal task must not inspect or start worker")
        c = sc.Controller(h.store, SimpleNamespace(inspect=forbidden), SimpleNamespace())
        self.assertEqual(c.run(h.spec["id"])["status"], "blocked_progress_repeated")
        after = h.store.db.execute("SELECT value FROM tasks WHERE id=?", (h.spec["id"],)).fetchone()[0]
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
