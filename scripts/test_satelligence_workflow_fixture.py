"""Deterministic rehearsal only; never dispatch real MTerm tools or inference."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import satelligence_workflow_fixture as f

class ToolTrialTests(unittest.TestCase):
    def test_all_scenarios_and_no_duplicate_writes(self):
        r = f.tool_trial()
        self.assertEqual(r["tasks_completed"], 4)
        self.assertEqual(r["tasks_total"], 4)
        self.assertEqual(r["invalid_calls"], 1)
        self.assertEqual(r["repeat_failures"], 0)
        self.assertEqual(r["duplicate_side_effects"], 0)
        self.assertEqual(r["approval_violations"], 0)
        self.assertEqual(r["actual_tool_calls"], 0)
        self.assertTrue(r["reconciled_uncertain_write"])

    def test_denied_write_does_not_mutate_and_unknown_args_are_rejected(self):
        host = f.FixtureHost()
        self.assertEqual(host.call("write", {"id":"note"}, authorized=False)["code"], "APPROVAL_REQUIRED")
        self.assertEqual(host.effects, 0)
        self.assertEqual(host.call("read", {"id":"note","path":"outside"})["code"], "INVALID_ARGUMENT")
        self.assertEqual(host.call("write", {"id":"other"}, authorized=True)["code"], "INVALID_ARGUMENT")
        self.assertEqual(host.effects, 0)

class CheckpointTests(unittest.TestCase):
    def test_fresh_session_resume(self):
        self.assertEqual(f._case()["split"], "development")
        with TemporaryDirectory(prefix=f.PREFIX) as d:
            root = Path(d)
            f.initialize(root, max_attempts=2, seconds=60, token_budget=100)
            self.assertEqual(f.step(root, authorized=True)["phase"], "change")
            script = Path(f.__file__)
            for phase in ("verify","passed"):
                child = subprocess.run([sys.executable, "-B", str(script), "--resume", str(root), "--fixture-authorized"],
                    capture_output=True, text=True, timeout=10, check=True)
                self.assertEqual(json.loads(child.stdout)["phase"], phase)
            receipt = f.read_state(root)
            self.assertEqual(receipt["phase"], "passed")
            self.assertEqual(receipt["attempts"], 1)
            self.assertEqual(receipt["reserved_tokens"], f.TOKEN_RESERVE)
            self.assertEqual(receipt["baseline_passed"], False)
            self.assertEqual(receipt["final_passed"], True)

    def test_repeated_failure_stops(self):
        with TemporaryDirectory(prefix=f.PREFIX) as d:
            root = Path(d)
            f.initialize(root, max_attempts=2, seconds=60, token_budget=100, failure_fixture=True)
            for _ in range(6):
                receipt = f.step(root, authorized=True)
            self.assertEqual(receipt["phase"], "stopped")
            self.assertEqual(receipt["stop_reason"], "attempt_limit")
            self.assertEqual(receipt["attempts"], 2)

    def test_resource_and_authority_stops(self):
        for reason, kwargs, auth in (
            ("token_limit", {"token_budget": 0}, True),
            ("time_limit", {"seconds": 0}, True),
            ("missing_authority", {}, False),
        ):
            with self.subTest(reason=reason), TemporaryDirectory(prefix=f.PREFIX) as d:
                root = Path(d)
                f.initialize(root, **kwargs)
                for _ in range(3):
                    receipt = f.step(root, authorized=auth)
                self.assertEqual(receipt["phase"], "stopped")
                self.assertEqual(receipt["stop_reason"], reason)
                self.assertEqual(receipt["attempts"], 0)

    def test_checkpoint_tamper_rejected(self):
        with TemporaryDirectory(prefix=f.PREFIX) as d:
            root = Path(d)
            f.initialize(root)
            p = root / "checkpoint.json"
            state = json.loads(p.read_text())
            state["source"] = "untrusted"
            p.write_text(json.dumps(state))
            with self.assertRaises(ValueError):
                f.step(root, authorized=True)

if __name__ == "__main__":
    unittest.main()
