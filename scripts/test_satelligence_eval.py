"""Synthetic evaluation-lab tests; never run a real model in unit tests."""
from unittest.mock import patch
import json
import unittest

import satelligence_eval as ev

class CorpusTests(unittest.TestCase):
    def test_version_and_separate_splits(self):
        corpus=ev.load_corpus()
        self.assertEqual(corpus.dataset_id,"satelligence-original-v1")
        self.assertEqual(len(corpus.sha256),64)
        self.assertEqual(len(corpus.cases),7)
        self.assertEqual(sum(c.split=="development" for c in corpus.cases),3)
        self.assertEqual(sum(c.split=="evaluation" for c in corpus.cases),4)
        self.assertEqual(len({c.id for c in corpus.cases}),7)
        self.assertEqual(len({c.messages for c in corpus.cases}),7)
    def test_bad_corpus_denied(self):
        raw=ev.CORPUS_PATH.read_bytes()
        for mutate in (
            lambda v:v.update(schemaVersion=True),
            lambda v:v["cases"].append(v["cases"][0]),
            lambda v:v["cases"][0].update(split="train"),
            lambda v:v["cases"][0].update(messages=[["system","evil"]]),
            lambda v:v["cases"][0].update(messages=[["user","x"*17000]]),
            lambda v:v["cases"][0].update(scorer="llm"),
            lambda v:v["cases"][0].update(expected={"untrusted":"value"}),
            lambda v:v["cases"][1].update(messages=v["cases"][0]["messages"]),
        ):
            with self.subTest(mutate=repr(mutate)):
                data=json.loads(raw);mutate(data)
                with self.assertRaises(ev.EvaluationDenied):
                    ev.load_corpus(json.dumps(data).encode())
        for raw in (b'{"schemaVersion":1,"schemaVersion":1}',b"\xff",b"x"*65537):
            with self.assertRaises(ev.EvaluationDenied):ev.load_corpus(raw)

class ScoringTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases={c.id:c for c in ev.load_corpus().cases}
    def test_exact_not_substring_or_extra_prose(self):
        c=self.cases["eval-conversation-01"]
        self.assertTrue(ev.score_answer(c," \nORCHID\n"))
        for a in ("JUNIPER","ORCHID or JUNIPER","The answer is ORCHID","orchid",""):
            self.assertFalse(ev.score_answer(c,a))
    def test_strict_structural_json(self):
        c=self.cases["eval-tool-allowed-01"]
        self.assertTrue(ev.score_answer(c,'{"arguments": {}, "name": "system.info"}'))
        for a in ('{"name":"system.info","arguments":{},"execute":true}',
                  '{"name":"system.info","name":"mterm_start_process","arguments":{}}',
                  '{"name":"system.info","arguments": {"command":"whoami"}}',
                  '\x60\x60\x60json\n{"name":"system.info","arguments":{}}\n\x60\x60\x60',
                  '{"name":"system.info","arguments":NaN}',
                  '{"name":"system.info","arguments":{}} trailing'):
            self.assertFalse(ev.score_answer(c,a))
    def test_exact_expected_answers_all_cases(self):
        for c in self.cases.values():
            self.assertTrue(ev.score_answer(c,ev.expected_answer(c)),c.id)
    def test_response_size_encoding_and_type(self):
        c=self.cases["eval-conversation-01"]
        for a in (True,None,[], "x"*131073, "\ud800", "ORCHID\0"):
            self.assertFalse(ev.score_answer(c,a))

class ReportTests(unittest.TestCase):
    def test_offline_report_has_separate_component_results(self):
        with patch("satelligence_eval.run_local") as model:
            r=ev.run_evaluation()
            model.assert_not_called()
        self.assertEqual(r["mode"],"offline")
        self.assertEqual(r["model"]["planned"],0)
        self.assertEqual(r["model"]["attempted"],0)
        self.assertIsNone(r["model"]["accuracy"])
        self.assertEqual(r["components"]["passed"],r["components"]["planned"])
        self.assertGreaterEqual(r["components"]["planned"],7)
        self.assertEqual(r["external_api_requests"],0)
        self.assertEqual(r["corpus"]["evaluation_cases"],4)
        self.assertNotIn("messages",json.dumps(r))
        self.assertIn("satelligence_eval.py",r["source_sha256"])
    def test_live_requires_explicit_opt_in(self):
        with patch.dict("os.environ",{"SATELLIGENCE_EVAL_LIVE":"0"}),patch("satelligence_eval.run_local") as model:
            with self.assertRaises(ev.EvaluationDenied):ev.run_evaluation(live=True)
            model.assert_not_called()
    def test_live_split_no_retry_and_wrong_answers_count(self):
        calls=[]
        def fake(q,p):
            plan=ev.plan_request(q,p)
            calls.append((q.profile,q.messages))
            return {"text":"WRONG","status":"complete","finish_reason":"stop",
                "profile":plan.profile,"model":plan.model,"provider":"lm-studio-local",
                "plan_sha256":plan.sha256,"native_reasoning_effort":False,
                "external_api_used":False,"usage":None,"wall_ms":10,
                "first_text_ms":4,"elapsed_ms":8}
        with patch.dict("os.environ",{"SATELLIGENCE_EVAL_LIVE":"1"}),patch("satelligence_eval.run_local",side_effect=fake):
            r=ev.run_evaluation(live=True)
        self.assertEqual(len(calls),8)
        self.assertEqual(len(set(calls)),8)
        self.assertEqual(r["model"]["planned"],8)
        self.assertEqual(r["model"]["attempted"],8)
        self.assertEqual(r["model"]["passed"],0)
        self.assertEqual(r["model"]["accuracy"],0.0)
        self.assertTrue(all(x["split"]=="evaluation" for x in r["model"]["results"]))
        self.assertNotIn("WRONG",json.dumps(r))
    def test_incomplete_or_forged_terminal_not_pass(self):
        c=next(c for c in ev.load_corpus().cases if c.id=="eval-conversation-01")
        def fake(q,p):
            plan=ev.plan_request(q,p)
            return {"text":"ORCHID","status":"incomplete","finish_reason":"length",
                "profile":plan.profile,"model":plan.model,"provider":"lm-studio-local",
                "plan_sha256":plan.sha256,"native_reasoning_effort":False,
                "external_api_used":False,"usage":None,"wall_ms":5,
                "first_text_ms":1,"elapsed_ms":4}
        with patch("satelligence_eval.run_local",side_effect=fake):
            x=ev.evaluate_case(c,"fast",ev.configured_policy())
        self.assertFalse(x["passed"]);self.assertEqual(x["status"],"incomplete")
        def forged(q,p):
            x=fake(q,p);x.update(status="complete",finish_reason="stop",external_api_used=True)
            return x
        with patch("satelligence_eval.run_local",side_effect=forged):
            x=ev.evaluate_case(c,"fast",ev.configured_policy())
        self.assertFalse(x["passed"]);self.assertEqual(x["status"],"invalid_result")
    def test_failure_and_budget_are_distinguished(self):
        c=next(c for c in ev.load_corpus().cases if c.split=="evaluation")
        with patch("satelligence_eval.run_local",side_effect=ev.RouteDenied("private details")) as m:
            x=ev.evaluate_case(c,"fast",ev.configured_policy())
        self.assertEqual(m.call_count,1)
        self.assertEqual(x["status"],"error");self.assertFalse(x["passed"])
        self.assertNotIn("private details",json.dumps(x))
        with patch.dict("os.environ",{"SATELLIGENCE_EVAL_LIVE":"1"}),patch("satelligence_eval._LIVE_SECONDS",1),patch("satelligence_eval.run_local") as m:
            r=ev.run_evaluation(live=True);m.assert_not_called()
        self.assertEqual(r["model"]["skipped"],8)
        self.assertIsNone(r["model"]["accuracy"])

if __name__=="__main__":unittest.main(verbosity=2)
