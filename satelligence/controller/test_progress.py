"""Progress-gate regressions with host-owned state and SDK-shaped event fixtures.

These are deterministic controller tests, not claims of live Qwen acceptance.
"""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import uuid

import progress as pg
import contract_gate as cg
import satelligence_controller as sc
from progress_actions import classify_action, unmatched_actions


HEAD = "a" * 40


def focused_tap(phase):
    """SDK-shaped deterministic fixture, never evidence of a live test run."""
    lines = ["TAP version 13"]
    for i, name in enumerate(list(pg.BASELINE_TEST_NAMES) + list(cg.TEST_NAMES), 1):
        missing = phase == "red" and i > 2
        lines.append(("not ok" if missing else "ok") + f" {i} - {name}")
        if missing:
            lines.extend(["  ---", "  error: '" + cg.MISSING_MARKER + "'", "  code: 'ERR_ASSERTION'",
                          "  actual: 'undefined'", "  expected: 'function'", "  ..."])
    lines.extend(["1..4", "# tests 4", "# pass " + ("2" if phase == "red" else "4"),
                  "# fail " + ("2" if phase == "red" else "0"), "# skipped 0", "# cancelled 0", "# todo 0"])
    return "\n".join(lines) + "\n"


def action(ident, command, tool="terminal", response=None):
    payload = {"command": command, "is_input": False, "reset": False, "timeout": 90} if tool == "terminal" else command
    return {"id": ident, "kind": "ActionEvent", "source": "agent", "tool_name": tool,
            "tool_call_id": "call-" + ident, "llm_response_id": response or "gen-" + ident,
            "action": payload}


def observation(a, text="observed", code=0):
    return {"id": "obs-" + a["id"], "kind": "ObservationEvent", "source": "environment",
            "tool_name": a["tool_name"], "action_id": a["id"], "tool_call_id": a["tool_call_id"],
            "observation": {"exit_code": code, "is_error": False, "content": [{"type": "text", "text": text}]}}


class FakeAPI:
    def __init__(self):
        self.history = []
        self.confirmations = []
        self.messages = []
        self.fail_confirmation = False
        self.fail_feedback = False

    def events(self, cid):
        return copy.deepcopy(self.history)

    def message(self, cid, text):
        self.messages.append(text)
        self.history.append({"id": "message-" + str(len(self.messages)), "kind": "MessageEvent", "source": "user",
                             "llm_message": {"role": "user", "content": [{"type": "text", "text": text}]}})
        if self.fail_feedback:
            raise sc.Stop("api_uncertain", "Lost response after saved message")

    def confirm(self, cid, accept, reason):
        self.confirmations.append({"accept": accept, "reason": reason, "ids": [a["id"] for a in unmatched_actions(self.history)]})
        if self.fail_confirmation:
            raise sc.Stop("api_uncertain", "Lost confirmation response")
        if not accept:
            for a in unmatched_actions(self.history):
                self.history.append({"id": "reject-" + a["id"], "kind": "UserRejectObservation",
                                     "source": "user", "tool_name": a["tool_name"], "action_id": a["id"],
                                     "tool_call_id": a["tool_call_id"], "rejection_reason": reason})


class Harness:
    def __init__(self, temp, helper=False):
        self.root = Path(temp) / "workspace"
        self.root.mkdir()
        baseline = Path(__file__).parent / "fixtures" / "npm-baseline"
        originals = {pg.SOURCE: (baseline / pg.SOURCE).read_text(), pg.TEST: (baseline / pg.TEST).read_text(),
                     pg.HANDOFF: "# Existing handoff\n", pg.REVIEW: "{}\n", "AGENTS.md": "# Policy\n", "README.md": "# Read me\n"}
        for name, text in originals.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        files = {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest() for name in originals}
        plan = {"version": 1, "kind": "npm_metadata_helper" if helper else "inspection_probe",
                "receipt": {"base_head": HEAD, "files": files,
                            "summary": "Host reviewed the exact policy, source baseline, file scope and existing validation evidence.",
                            "reviewed_at": "2026-11-15T00:00:00Z", "reviewer": "root"},
                "inspections": [pg.SOURCE, pg.TEST] if helper else ["AGENTS.md", "README.md"],
                "require_condensation": not helper, "require_duplicate_rejection": not helper}
        if helper:
            plan["prerequisite_task"] = "unit-qualification-fixture"
            plan["test_contract"] = pg.contract_identity()
        self.spec = {"id": "progress-test", "objective": "Qualify durable progress without repeating completed work.",
                     "allowed_paths": pg.EDITABLE if helper else [], "validators": ["npm_metadata_contract"] if helper else ["orchestration"],
                     "strategies": [{"name": "ordered", "approach": "Use the reviewed progress plan and complete the next milestone only."}],
                     "progress": plan, "max_iterations": 8}
        self.store = sc.Store(Path(temp) / "state")
        if helper:
            prior = {"status": "complete", "qualification_only": True, "head": HEAD,
                     "spec": {"id": "unit-qualification-fixture", "progress": {"kind": "inspection_probe"}},
                     "progress_state": {"condensations": [{"id": "unit-condensation"}], "duplicate_denials": 1}}
            self.store.db.execute("INSERT INTO tasks VALUES (?, ?)", ("unit-qualification-fixture", sc.canonical(prior)))
            self.store.db.commit()
        self.task = self.store.add(self.spec)
        self.task.update(head=HEAD, base_head=HEAD, conversation_id=str(uuid.uuid4()), started=100, deadline=1000,
                         attempts=[{"conversation_id": "saved", "strategy": "ordered"}], status="running")
        self.api = FakeAPI()
        self.c = SimpleNamespace(workspace_source=str(self.root), store=self.store, api=self.api, clock=lambda: 100,
                                 boundary=lambda: None, budget=lambda t: None, check_head=lambda t: None, changed=lambda t: [])
        def checkpoint(task, name, details):
            task["checkpoints"].append({"name": name, "details": details})
            self.store.save(task)
        self.c.checkpoint = checkpoint
        self.guard = pg.ProgressGuard(self.c, self.task)
        self.guard.initialize()

    def close(self):
        self.store.close()

    def propose(self, *actions):
        self.api.history.extend(actions)
        self.guard.handle_pending(list(actions), self.api.events(self.task["conversation_id"]), "waiting_for_confirmation")

    def observe(self, a, text="observed", code=0):
        if text == "observed":
            inspected = [op for op in classify_action(a) if op["kind"] == "inspect"]
            if inspected:
                text = "\n".join("\n".join((self.root / op["path"]).read_text().splitlines()[op["start"] - 1:op["end"]]) for op in inspected)
        self.api.history.append(observation(a, text, code))
        return self.store.progress_events(self.task, self.api.events(self.task["conversation_id"]), self.guard)

    def reload(self):
        self.task = self.store.get(self.spec["id"])
        self.guard = pg.ProgressGuard(self.c, self.task)
        self.guard.initialize()

    def inspect_helper(self):
        a = action("inspect", "cat " + pg.SOURCE + " " + pg.TEST)
        self.propose(a)
        self.observe(a)

    def edit_tests(self, proposal=None):
        proposal = cg.render_proposal(cg.example_fixtures()) if proposal is None else proposal
        a = action("tests", {"command": "insert", "path": "/projects/MTerm-CLI/" + pg.TEST,
                              "insert_line": len(self.guard.state["original_text"][pg.TEST].splitlines()), "new_str": proposal}, "file_editor")
        self.propose(a)
        p = self.root / pg.TEST
        with p.open("a", encoding="utf-8", newline="") as stream:
            stream.write(proposal)
        self.observe(a)

    def red(self):
        if self.guard.phase()[0] == "contract_review":
            self.store.review_test_proposal(self.task, self.guard)
        a = action("red", pg.FOCUSED)
        self.propose(a)
        return a


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.h = Harness(self.temp.name)

    def tearDown(self):
        self.h.close()
        self.temp.cleanup()

    def helper(self):
        self.h.close()
        self.temp.cleanup()
        self.temp = tempfile.TemporaryDirectory()
        self.h = Harness(self.temp.name, helper=True)
        return self.h

    def test_model_claim_does_not_advance(self):
        h = self.h
        h.guard.reconcile([{"id": "claim", "kind": "MessageEvent", "source": "agent", "llm_response_id": "gen-claim",
                            "llm_message": {"role": "assistant", "content": [{"type": "text", "text": "All files inspected and all tests passed."}]}}])
        self.assertEqual(h.guard.phase(), ("inspect", "AGENTS.md"))
        self.assertFalse(h.guard.state["receipts"])

    def test_duplicate_equivalent_read_rejected_before_execution(self):
        h = self.h
        first = action("first", "cat AGENTS.md")
        h.propose(first)
        h.observe(first)
        repeat = action("repeat", {"command": "view", "path": "/projects/MTerm-CLI/AGENTS.md"}, "file_editor")
        h.propose(repeat)
        self.assertFalse(h.api.confirmations[-1]["accept"])
        h.store.progress_events(h.task, h.api.history, h.guard)
        self.assertEqual(h.guard.state["duplicate_denials"], 1)
        self.assertEqual(h.guard.phase(), ("inspect", "README.md"))
        self.assertFalse(any(e.get("kind") == "ObservationEvent" and e.get("action_id") == "repeat" for e in h.api.history))

    def test_inspection_feedback_predicts_successor_conditionally(self):
        # Regression: the live third-file checkpoint named the file *being* read.
        # After condensation, Qwen repeated AGENTS.md instead of reading the fourth.
        h = self.h
        first = action("first", "cat AGENTS.md")
        h.propose(first)
        for feedback in (h.api.messages[-1], h.api.confirmations[-1]["reason"]):
            self.assertIn("IF this authorized inspection succeeds", feedback)
            self.assertIn("next required inspection: README.md", feedback)
            self.assertIn("Do not repeat AGENTS.md", feedback)
        # A prediction is not a receipt: actual tool observations remain authoritative.
        self.assertEqual(h.guard.phase(), ("inspect", "AGENTS.md"))
        self.assertFalse(h.guard.state["receipts"])
        h.observe(first)
        self.assertEqual(h.guard.phase(), ("inspect", "README.md"))
        second = action("second", "cat README.md")
        h.propose(second)
        for feedback in (h.api.messages[-1], h.api.confirmations[-1]["reason"]):
            self.assertIn("IF this authorized inspection succeeds", feedback)
            self.assertIn("next required action: finish normally", feedback)
            self.assertIn("Do not repeat README.md", feedback)
        self.assertEqual(h.guard.phase(), ("inspect", "README.md"))
        self.assertEqual(len(h.guard.state["receipts"]), 1)

    def test_denied_duplicate_has_no_false_successor_prediction(self):
        h = self.h
        first = action("first", "cat AGENTS.md")
        h.propose(first)
        h.observe(first)
        repeat = action("repeat", {"command": "view", "path": "/projects/MTerm-CLI/AGENTS.md"}, "file_editor")
        h.propose(repeat)
        self.assertFalse(h.api.confirmations[-1]["accept"])
        for feedback in (h.api.messages[-1], h.api.confirmations[-1]["reason"]):
            self.assertIn("Completed inspection refused before execution", feedback)
            self.assertNotIn("IF this authorized inspection succeeds", feedback)
        self.assertEqual(h.guard.phase(), ("inspect", "README.md"))

    def test_second_duplicate_stops_before_another_confirmation(self):
        h = self.h
        a = action("first", "cat AGENTS.md")
        h.propose(a); h.observe(a)
        h.propose(action("repeat", "head -n 100 AGENTS.md"))
        h.store.progress_events(h.task, h.api.history, h.guard)
        count = len(h.api.confirmations)
        with self.assertRaisesRegex(pg.ProgressError, "proposed repeatedly"):
            h.propose(action("again", "cat ./AGENTS.md"))
        self.assertEqual(len(h.api.confirmations), count)

    def test_unknown_mixed_batch_stops_without_approval(self):
        h = self.h
        with self.assertRaises(pg.ProgressError):
            h.propose(action("valid", "cat AGENTS.md"), action("unknown", "touch unexpected"))
        self.assertFalse(h.api.confirmations)

    def test_completed_milestones_reject_extra_research_once_then_stop(self):
        h = self.h
        for ident, path in [("first", "AGENTS.md"), ("second", "README.md")]:
            a = action(ident, "cat " + path)
            h.propose(a)
            h.observe(a, (h.root / path).read_text())
        self.assertEqual(h.guard.phase()[0], "finish")
        h.propose(action("extra", "git status && echo done | head -20"))
        self.assertFalse(h.api.confirmations[-1]["accept"])
        h.store.progress_events(h.task, h.api.history, h.guard)
        self.assertEqual(h.guard.state["finish_denials"], 1)
        self.assertEqual(h.guard.state["duplicate_denials"], 0)
        count = len(h.api.confirmations)
        with self.assertRaisesRegex(pg.ProgressError, "proposed repeatedly"):
            h.propose(action("again-extra", "git status"))
        self.assertEqual(len(h.api.confirmations), count)

    def test_early_finish_is_not_accepted(self):
        with self.assertRaisesRegex(pg.ProgressError, "before verified milestones"):
            self.h.guard.verify_complete([])

    def test_ambiguous_confirmation_never_resent(self):
        h = self.h
        h.api.fail_confirmation = True
        a = action("first", "cat AGENTS.md")
        with self.assertRaises(sc.Stop):
            h.propose(a)
        h.reload()
        self.assertEqual(h.guard.state["active_decision"]["dispatch"], "sent")
        with self.assertRaisesRegex(pg.ProgressError, "will not be resent"):
            h.guard.handle_pending([a], h.api.history, "waiting_for_confirmation")
        self.assertEqual(len(h.api.confirmations), 1)

    def test_ambiguous_confirmation_resolves_from_same_observation(self):
        h = self.h
        h.api.fail_confirmation = True
        a = action("first", "cat AGENTS.md")
        with self.assertRaises(sc.Stop):
            h.propose(a)
        cid, deadline, attempts = h.task["conversation_id"], h.task["deadline"], copy.deepcopy(h.task["attempts"])
        h.reload()
        h.observe(a)
        self.assertEqual(h.guard.phase(), ("inspect", "README.md"))
        self.assertEqual((h.task["conversation_id"], h.task["deadline"], h.task["attempts"]), (cid, deadline, attempts))
        self.assertEqual(len(h.api.confirmations), 1)

    def test_lost_feedback_response_reconciles_by_marker(self):
        h = self.h
        h.api.fail_feedback = True
        a = action("first", "cat AGENTS.md")
        with self.assertRaises(sc.Stop):
            h.propose(a)
        h.reload()
        h.api.fail_feedback = False
        h.guard.handle_pending([a], h.api.history, "waiting_for_confirmation")
        self.assertEqual(len(h.api.messages), 1)
        self.assertEqual(len(h.api.confirmations), 1)

    def test_event_replay_does_not_duplicate_receipt(self):
        h = self.h
        a = action("first", "cat AGENTS.md")
        h.propose(a); h.observe(a)
        h.reload()
        h.store.progress_events(h.task, h.api.history, h.guard)
        self.assertEqual(len(h.guard.state["receipts"]), 1)

    def test_unadmitted_byte_drift_stops_before_approval(self):
        h = self.h
        (h.root / "AGENTS.md").write_text("changed")
        with self.assertRaisesRegex(pg.ProgressError, "outside an admitted"):
            h.propose(action("first", "cat AGENTS.md"))
        self.assertFalse(h.api.confirmations)

    def test_pending_batch_change_before_dispatch_stops(self):
        h = self.h
        a = action("first", "cat AGENTS.md")
        original = h.api.message
        def change_pending(cid, text):
            original(cid, text)
            h.api.history.append(action("unreviewed", "cat README.md"))
        h.api.message = change_pending
        with self.assertRaisesRegex(pg.ProgressError, "Pending batch changed"):
            h.propose(a)
        self.assertFalse(h.api.confirmations)

    def test_soft_timeout_is_not_a_completed_milestone(self):
        h = self.h
        a = action("first", "cat AGENTS.md")
        h.propose(a)
        with self.assertRaisesRegex(pg.ProgressError, "remains running"):
            h.observe(a, code=-1)
        self.assertFalse(h.guard.state["receipts"])

    def test_source_edit_before_red_is_refused(self):
        h = self.helper(); h.inspect_helper(); h.edit_tests()
        with self.assertRaises(pg.ProgressError):
            h.propose(action("source-too-early", {"command": "insert", "path": "/projects/MTerm-CLI/" + pg.SOURCE,
                                                  "insert_line": 1, "new_str": "export function npmMajorFromMetadata() {}"}, "file_editor"))

    def test_wrong_red_failure_does_not_advance(self):
        h = self.helper(); h.inspect_helper(); h.edit_tests()
        a = h.red()
        with self.assertRaisesRegex(pg.ProgressError, "Focused TAP test identities"):
            h.observe(a, "ReferenceError: typo\n# tests 4\n# pass 2\n# fail 2\n# skipped 0\n# cancelled 0\n", 1)
        self.assertEqual(h.guard.phase()[0], "red")

    def test_sdk_shaped_red_green_receipts_bind_unchanged_tests(self):
        h = self.helper(); h.inspect_helper(); h.edit_tests()
        a = h.red()
        h.observe(a, focused_tap("red"), 1)
        self.assertEqual(h.guard.phase()[0], "implementation")
        code = action("implementation", {"command": "insert", "path": "/projects/MTerm-CLI/" + pg.SOURCE,
                                         "insert_line": 1, "new_str": "export function npmMajorFromMetadata() {}"}, "file_editor")
        h.propose(code)
        p = h.root / pg.SOURCE
        with p.open("a", encoding="utf-8", newline="") as stream:
            stream.write("export function npmMajorFromMetadata() {}\n")
        h.observe(code)
        green = action("green", pg.FOCUSED)
        h.propose(green)
        h.observe(green, focused_tap("green"))
        self.assertEqual(h.guard.phase()[0], "metadata")
        red_receipt = next(r for r in h.guard.state["receipts"] if r["milestone"] == "red")
        green_receipt = next(r for r in h.guard.state["receipts"] if r["milestone"] == "green")
        self.assertEqual(red_receipt["hashes"][pg.TEST], green_receipt["hashes"][pg.TEST])

    def test_generation_count_persists_and_groups_batched_actions(self):
        h = self.h
        events = [action("one", "cat AGENTS.md", response="same-generation"), action("two", "cat README.md", response="same-generation")]
        h.store.progress_events(h.task, events, h.guard)
        h.reload()
        self.assertEqual(h.guard.state["generation_ids"], ["same-generation"])
        with self.assertRaisesRegex(pg.ProgressError, "generation cap"):
            h.store.progress_events(h.task, [action("more-" + str(i), "cat README.md") for i in range(8)], h.guard)

    def test_receipt_digest_covers_red_command_counts_and_output(self):
        h = self.helper(); h.inspect_helper(); h.edit_tests()
        a = h.red()
        h.observe(a, focused_tap("red"), 1)
        receipt = next(r for r in h.guard.state["receipts"] if r["milestone"] == "red")
        self.assertEqual(receipt["receipt_digest"], pg.digest({k: v for k, v in receipt.items() if k != "receipt_digest"}))

    def test_condensation_in_same_fetch_keeps_causal_completed_receipt(self):
        h = self.h
        a = action("first", "cat AGENTS.md")
        h.propose(a)
        h.api.history.extend([observation(a, (h.root / "AGENTS.md").read_text()), {"id": "condensed", "kind": "Condensation", "source": "environment",
                                              "forgotten_event_ids": ["first", "obs-first"], "summary": "Policy read completed.",
                                              "summary_offset": 2, "llm_response_id": "condenser-response"}])
        h.store.progress_events(h.task, h.api.history, h.guard)
        c = h.guard.state["condensations"][0]
        self.assertTrue(c["receipts_at_observation"], "Polling must not erase the causal relation between tool completion and subsequent condensation")
        self.assertEqual(c["forgotten_receipts"], c["receipts_at_observation"])
        second = action("second", "cat README.md")
        h.propose(second); h.observe(second)
        self.assertEqual(len(c["later_receipts"]), 1)

    def test_missing_inspection_content_cannot_verify_claimed_read(self):
        h = self.h
        a = action("first", "cat AGENTS.md")
        h.propose(a)
        with self.assertRaisesRegex(pg.ProgressError, "content is not present"):
            h.observe(a, "Command succeeded, trust me")
        self.assertFalse(h.guard.state["receipts"])

    def test_file_editor_numbered_content_qualifies_inspection(self):
        h = self.h
        a = action("first", {"command": "view", "path": "/projects/MTerm-CLI/AGENTS.md"}, "file_editor")
        h.propose(a)
        h.observe(a, "Here's the result of running cat -n on /projects/MTerm-CLI/AGENTS.md:\n     1\t# Policy\n")
        self.assertTrue(h.guard.state["inspections"]["AGENTS.md"]["complete"])

    def test_changed_bytes_after_feedback_are_not_approved(self):
        h = self.h
        original = h.api.message
        def drift(cid, text):
            original(cid, text)
            (h.root / "AGENTS.md").write_text("new unreviewed policy")
        h.api.message = drift
        with self.assertRaisesRegex(pg.ProgressError, "Files changed after"):
            h.propose(action("first", "cat AGENTS.md"))
        self.assertFalse(h.api.confirmations)

    def test_eighth_nonfinish_generation_is_not_approved_for_ninth_sampling(self):
        h = self.h
        h.guard.state["generation_ids"] = ["generation-" + str(i) for i in range(8)]
        with self.assertRaisesRegex(pg.ProgressError, "generation"):
            h.propose(action("last", "cat AGENTS.md", response="generation-7"))
        self.assertFalse(h.api.confirmations)

    def test_duplicate_path_inside_same_batch_is_not_approved(self):
        h = self.helper()
        try:
            h.propose(action("duplicate-batch", "cat " + pg.SOURCE + " " + pg.SOURCE + " " + pg.TEST))
        except pg.ProgressError:
            pass
        self.assertFalse(any(c["accept"] for c in h.api.confirmations), "Duplicate inspection in a single batch must be refused before execution")

    def metadata_fixture(self):
        h = self.helper()
        # The equality checks below exercise provenance binding. These receipts
        # are explicit fixtures; the separate RED/GREEN test obtains them through
        # SDK-shaped tool observations and source hashes.
        h.guard.state["receipts"] = [
            {"milestone": "red", "command": pg.FOCUSED, "exit_code": 1, "counts": {"tests": 4, "pass": 2, "fail": 2}},
            {"milestone": "green", "command": pg.FOCUSED, "exit_code": 0, "counts": {"tests": 4, "pass": 4, "fail": 0}},
        ]
        value = {"change_id": pg.CHANGE_ID, "base_sha": HEAD, "provider": "local LM Studio", "model": "mtech-local",
                 "files": list(pg.EDITABLE), "started_at_utc": "2026-11-15T02:00:00Z",
                 "tests": [{"phase": "RED", "command": pg.FOCUSED, "exit_code": 1, "tests": 4, "passed": 2, "failed": 2},
                           {"phase": "GREEN", "command": pg.FOCUSED, "exit_code": 0, "tests": 4, "passed": 4, "failed": 0}],
                 "decisions": ["Pure metadata helper only"], "limitations": ["No installation policy wiring"],
                 "next_unverified_action": "Review the independent verification evidence",
                 "roadmap_updates": [{"id": ident, "stage_change": False, "reason": "Source review; no capability acceptance"} for ident in sorted(pg.IDS)]}
        return h, value

    def test_metadata_matching_external_test_receipts_is_accepted(self):
        h, value = self.metadata_fixture()
        h.guard.check_metadata(json.dumps(value))

    def test_metadata_fabricated_test_results_are_refused(self):
        h, value = self.metadata_fixture()
        value["tests"][0].update(exit_code=0, passed=4, failed=0)
        with self.assertRaisesRegex(pg.ProgressError, "do not match the external RED/GREEN"):
            h.guard.check_metadata(json.dumps(value))

    def test_metadata_stage_increase_is_refused(self):
        h, value = self.metadata_fixture()
        value["roadmap_updates"][0]["stage_change"] = True
        with self.assertRaisesRegex(pg.ProgressError, "retain its stage"):
            h.guard.check_metadata(json.dumps(value))

    def test_metadata_non_utc_timestamp_is_refused(self):
        h, value = self.metadata_fixture()
        value["started_at_utc"] = "2026-11-15T02:00:00"
        with self.assertRaisesRegex(pg.ProgressError, "UTC timestamp"):
            h.guard.check_metadata(json.dumps(value))

    def test_exhausted_task_returns_unchanged_without_worker_access(self):
        h = self.h
        h.task.update(status="blocked_agent_error", attempts=[{"id": str(i)} for i in range(3)], deadline=0,
                      last_error={"code": "agent_error", "detail": "MaxIterationsReached"})
        h.store.save(h.task)
        before = h.store.db.execute("SELECT value FROM tasks WHERE id=?", (h.spec["id"],)).fetchone()[0]
        def no_worker():
            raise AssertionError("The exhausted task must not access a worker")
        c = sc.Controller(h.store, SimpleNamespace(inspect=no_worker), SimpleNamespace(), clock=lambda: 1000)
        returned = c.run(h.spec["id"])
        after = h.store.db.execute("SELECT value FROM tasks WHERE id=?", (h.spec["id"],)).fetchone()[0]
        self.assertEqual(before, after)
        self.assertEqual(returned["status"], "blocked_agent_error")

    def test_attested_generic_unattended_task_cannot_bypass_progress_gate(self):
        from test_controller import FakeAPI as ControllerAPI, FakeDocker, FakeDiskWatchdog, spec
        h = self.h
        generic = h.store.add(spec())
        docker = FakeDocker()
        api = ControllerAPI(docker)
        controller = sc.Controller(h.store, docker, api, unattended=True,
                                   clock=lambda: 1000, sleeper=lambda _: None,
                                   disk_watchdog=FakeDiskWatchdog())
        # This regression isolates the progress requirement after a successful
        # sandbox verification. Actual attestation validation has separate tests.
        controller.boundary = lambda: docker.inspect()
        returned = controller.run(generic["spec"]["id"])
        self.assertTrue(returned["status"].startswith("blocked_"))
        self.assertIn("progress", returned["last_error"]["code"])
        self.assertEqual(returned["attempts"], [])
        self.assertFalse(api.created)
        self.assertFalse(api.runs)
        self.assertFalse(any(call[:2] == ["switch", "-c"] for call in docker.calls))

    def test_generation_history_is_global_but_each_conversation_keeps_its_cap(self):
        h = self.h
        def messages(prefix, count):
            return [{"id": prefix + str(i), "kind": "MessageEvent", "source": "agent",
                     "llm_response_id": "generation-" + prefix + str(i),
                     "llm_message": {"role": "assistant", "content": [{"type": "text", "text": "Progress evidence fixture"}]}}
                    for i in range(count)]
        first_cid = h.task["conversation_id"]
        first = messages("first-", 8)
        h.store.progress_events(h.task, first, h.guard)
        original_deadline = h.task["deadline"]
        second_cid = str(uuid.uuid4())
        h.task["conversation_id"] = second_cid
        h.task["attempts"].append({"conversation_id": second_cid, "strategy": "reviewed-second"})
        h.store.save(h.task)
        second = messages("second-", 8)
        h.store.progress_events(h.task, second, h.guard)
        h.reload()
        self.assertEqual(h.guard.generation_count(), 8)
        self.assertEqual(len(h.guard.state["generation_ids"]), 16)
        self.assertEqual(len(h.guard.state["generations_by_conversation"][first_cid]), 8)
        self.assertEqual(len(h.guard.state["generations_by_conversation"][second_cid]), 8)
        self.assertEqual(h.task["deadline"], original_deadline)
        self.assertEqual(len(h.task["attempts"]), 2)
        with self.assertRaisesRegex(pg.ProgressError, "generation cap"):
            h.store.progress_events(h.task, messages("second-", 9), h.guard)
        self.assertEqual(len(h.guard.state["generation_ids"]), 16, "Rejected ninth generation must not corrupt the durable progress transaction")
        self.assertEqual(h.guard.generation_count(), 8)

    def test_read_only_qualifier_does_not_offer_shell_research_or_ambiguous_tools(self):
        h = self.h
        prompt = pg.progress_prompt(h.spec["progress"], h.guard.state)
        self.assertIn("Never invoke terminal", prompt)
        self.assertIn("file_editor", prompt)
        self.assertIn("view", prompt)
        self.assertIn("command=view, path=/projects/MTerm-CLI/AGENTS.md", prompt)
        self.assertIn("Never invoke terminal, shell, git", prompt)
        self.assertNotIn("Use file_editor for edits and the exact fixed commands", prompt)
        self.assertEqual(h.guard.phase(), ("inspect", "AGENTS.md"))
        checkpoint = h.guard.checkpoint_text()
        self.assertIn("file_editor", checkpoint)
        self.assertIn("AGENTS.md", checkpoint)
        self.assertIn("Never invoke terminal", checkpoint)
        read = action("first-authorized", {"command": "view", "path": "/projects/MTerm-CLI/AGENTS.md"}, "file_editor")
        h.propose(read)
        h.observe(read)
        checkpoint_after = h.guard.checkpoint_text()
        self.assertIn("README.md", checkpoint_after)
        self.assertIn("Never invoke terminal", checkpoint_after)
        self.assertEqual(len(h.guard.state["receipts"]), 1)

    def test_read_only_resume_prompt_uses_first_unverified_file_not_first_plan_file(self):
        h = self.h
        first = action("resume-first", {"command": "view", "path": "/projects/MTerm-CLI/AGENTS.md"}, "file_editor")
        h.propose(first)
        h.observe(first)
        h.reload()  # Real host checkpoint reload; no second task attempt.
        self.assertEqual(h.guard.phase(), ("inspect", "README.md"))
        next_prompt = pg.progress_prompt(h.spec["progress"], h.guard.state)
        self.assertIn("command=view, path=/projects/MTerm-CLI/README.md", next_prompt)
        self.assertNotIn("command=view, path=/projects/MTerm-CLI/AGENTS.md", next_prompt)
        repeat = action("resume-repeat", {"command": "view", "path": "/projects/MTerm-CLI/AGENTS.md"}, "file_editor")
        h.propose(repeat)
        self.assertFalse(h.api.confirmations[-1]["accept"])
        h.store.progress_events(h.task, h.api.history, h.guard)
        h.reload()
        self.assertEqual(h.guard.state["duplicate_denials"], 1)
        after_denial = pg.progress_prompt(h.spec["progress"], h.guard.state)
        self.assertIn("one deliberate equivalent-read rejection was already verified", after_denial)
        self.assertIn("command=view, path=/projects/MTerm-CLI/README.md", after_denial)
        self.assertNotIn("After the first verified inspection, propose exactly one", after_denial)
        next_read = action("resume-next", {"command": "view", "path": "/projects/MTerm-CLI/README.md"}, "file_editor")
        h.propose(next_read)
        h.observe(next_read)
        self.assertEqual(h.guard.phase()[0], "finish")
        all_done_prompt = pg.progress_prompt(h.spec["progress"], h.guard.state)
        self.assertIn("all reviewed inspections are already complete", all_done_prompt)
        self.assertNotIn("command=view, path=/projects/MTerm-CLI/AGENTS.md", all_done_prompt)
        self.assertNotIn("command=view, path=/projects/MTerm-CLI/README.md", all_done_prompt)
        self.assertIn("normal finish", all_done_prompt)
        self.assertEqual(len(h.guard.state["receipts"]), 2)

    def test_retry_prompt_retains_completed_inspections_without_reissuing_reads(self):
        h = self.helper()
        first_prompt = pg.progress_prompt(h.spec["progress"], h.guard.state)
        self.assertIn("Perform both source inspections", first_prompt)
        h.inspect_helper()
        prompt = pg.progress_prompt(h.spec["progress"], h.guard.state)
        self.assertNotIn("Perform both source inspections", prompt)
        self.assertNotIn("Ordered full-file inspections, once each", prompt)
        self.assertIn("DO NOT repeat", prompt)
        self.assertIn("Start with the test edit", prompt)
        self.assertIn(h.guard.state["original_text"][pg.SOURCE], prompt)
        self.assertIn(h.guard.state["original_text"][pg.TEST], prompt)

    def test_new_conversation_does_not_erase_prior_condensation_links(self):
        h = self.h
        a = action("first", "cat AGENTS.md")
        h.propose(a)
        h.api.history.extend([observation(a, (h.root / "AGENTS.md").read_text()),
                              {"id": "old-condensation", "kind": "Condensation", "source": "environment",
                               "forgotten_event_ids": ["first", "obs-first"], "summary": "Policy inspected.",
                               "summary_offset": 2, "llm_response_id": "old-condenser-response"}])
        h.store.progress_events(h.task, h.api.history, h.guard)
        old_links = copy.deepcopy(h.guard.state["condensations"])
        h.task["conversation_id"] = str(uuid.uuid4())
        h.task["attempts"].append({"conversation_id": h.task["conversation_id"], "strategy": "reviewed-second"})
        h.store.save(h.task)
        h.store.progress_events(h.task, [], h.guard)
        self.assertEqual(h.guard.state["condensations"], old_links)

    def test_file_growth_after_stat_cannot_exceed_bounded_host_read(self):
        h = self.h
        target = h.root / "README.md"
        original_open = Path.open
        lengths = []

        class ObservedReader:
            def __init__(self, stream):
                self.stream = stream

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.stream.close()

            def read(self, size=-1):
                data = self.stream.read(size)
                lengths.append(len(data))
                return data

        def grow_before_open(path, mode="r", *args, **kwargs):
            if path == target and mode == "rb":
                # The ordinary-file and size checks have already passed. Model
                # concurrent growth at the next IO boundary without a live worker.
                with open(path, "ab") as writer:
                    writer.write(b"x" * (pg.MAX_FILE + 8192))
                return ObservedReader(original_open(path, mode, *args, **kwargs))
            return original_open(path, mode, *args, **kwargs)

        with mock.patch.object(Path, "open", grow_before_open):
            with self.assertRaisesRegex(pg.ProgressError, "grew beyond the bound"):
                pg.read_file(h.root, "README.md")
        self.assertEqual(lengths, [pg.MAX_FILE + 1])


if __name__ == "__main__":
    unittest.main()
