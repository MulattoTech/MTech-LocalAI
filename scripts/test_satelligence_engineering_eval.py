"""Original synthetic coding/review checks; no model or real repo mutation."""
import json
import unittest
from unittest.mock import patch
import satelligence_engineering_eval as ev

class EngineeringEvalTests(unittest.TestCase):
    def test_splits_and_reference_answers(self):
        corpus = ev.load_cases()
        self.assertEqual(len(corpus), 8)
        self.assertEqual(len({c["id"] for c in corpus}), 8)
        for split in ("development", "heldout"):
            subset = [c for c in corpus if c["split"] == split]
            self.assertEqual(len(subset), 4)
            self.assertEqual(sum(c["kind"] == "fix" for c in subset), 2)
        for c in corpus:
            self.assertTrue(ev.score(c, json.dumps(c["reference"]))["passed"], c["id"])

    def test_seeded_bugs_fail_and_scope_is_enforced(self):
        for c in ev.load_cases():
            if c["kind"] != "fix":
                continue
            answer = dict(c["reference"], replacement=c["original"])
            self.assertFalse(ev.score(c, json.dumps(answer))["passed"])
            for replacement in ("__import__('os')", "x**10000000", "1\nimport os", "True"):
                answer = dict(c["reference"], replacement=replacement)
                self.assertFalse(ev.score(c, json.dumps(answer))["passed"])
            self.assertFalse(ev.score(c, json.dumps(dict(c["reference"], path="../outside.py")))["passed"])
            self.assertFalse(ev.score(c, json.dumps(dict(c["reference"], extra="unexpected")))["passed"])

    def test_review_precision_and_exact_evidence(self):
        case = next(c for c in ev.load_cases() if c["kind"] == "review" and c["reference"]["findings"])
        expected = case["reference"]["findings"]
        wrong = dict(expected[0], evidence="fabricated")
        result = ev.score(case, json.dumps({"findings": [wrong]}))
        self.assertEqual(result["false_alarms"], 1)
        self.assertFalse(result["passed"])
        result = ev.score(case, json.dumps({"findings": expected + [expected[0]]}))
        self.assertEqual(result["false_alarms"], 1)
        self.assertFalse(result["passed"])

    def test_strict_json_and_no_oracle_in_prompt(self):
        case = ev.load_cases()[0]
        for result in ("", "null", '{"path":"a","path":"b"}', '{"replacement":NaN}', "x"*16385):
            self.assertFalse(ev.score(case, result)["passed"])
        for c in ev.load_cases():
            self.assertNotIn("reference", ev.prompt(c))
            self.assertNotIn("checks", ev.prompt(c))

    def test_default_offline_and_live_gate(self):
        with patch("satelligence_engineering_eval.run_local") as model:
            result = ev.run()
            self.assertEqual(result["reference_passed"], 8)
            self.assertEqual(result["model_attempted"], 0)
            model.assert_not_called()
        with patch.dict("os.environ", {"SATELLIGENCE_ENGINEERING_LIVE": "0"}), patch("satelligence_engineering_eval.run_local") as model:
            with self.assertRaises(ValueError):
                ev.run(live=True)
            model.assert_not_called()

if __name__ == "__main__":
    unittest.main()
