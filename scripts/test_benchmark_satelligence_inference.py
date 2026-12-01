"""Offline benchmark contract checks; never loads a model."""
from unittest.mock import patch
import json
import unittest

import benchmark_satelligence_inference as b
import satelligence_reasoning as r

ALIAS="satelligence-slice15-0123456789ab"

class BenchmarkTests(unittest.TestCase):
    def test_fixed_sources_and_cases_fit_both_contexts(self):
        self.assertEqual(b.verify_sources()["context_length"],24576)
        cases=b.cases()
        self.assertEqual(len(cases),6)
        self.assertEqual(len({c.id for c in cases}),6)
        for c in cases:
            a=b.plan_case(c,24576,ALIAS);d=b.plan_case(c,12288,ALIAS)
            self.assertEqual(a.body,d.body)
            self.assertEqual(a.sha256,d.sha256)
            self.assertEqual(a.max_tokens,768)
            self.assertFalse(a.fallback_selected)
            self.assertTrue(b.evaluation.score_answer(c,c.expected_bytes.decode("utf-8")))
        self.assertGreater(b.plan_case(cases[-2],12288,ALIAS).input_bytes,5000)
    def test_unqualified_context_or_alias_denied(self):
        for context,alias in ((4096,ALIAS),(24576,"mtech-local"),(12288,"cloud"),(12288,"http://127.0.0.1")):
            with self.assertRaises(b.BenchmarkDenied):b.plan_case(b.cases()[0],context,alias)
    def test_provider_usage_only(self):
        u={"prompt_tokens":22,"completion_tokens":5,"total_tokens":27}
        self.assertEqual(b.usage_fields(u),u)
        for value in (None,{},dict(u,prompt_tokens=True),dict(u,total_tokens=28),
                      dict(u,completion_tokens=769,total_tokens=791),dict(u,prompt_tokens=0,total_tokens=5)):
            self.assertIsNone(b.usage_fields(value))
    def test_observer_uses_counters_without_retaining_text(self):
        o=b.StreamObservation(768)
        def frame(obj):
            o.observe(b"data: "+json.dumps(obj).encode()+b"\n")
            o.observe(b"\n")
        frame({"choices":[{"delta":{"reasoning_content":"synthetic sentinel"}}]})
        frame({"choices":[{"delta":{"content":"visible sentinel"}}]})
        frame({"choices":[],"usage":{"prompt_tokens":22,"completion_tokens":5,"total_tokens":27}})
        result=o.metadata(1000)
        self.assertEqual(result["effective_completion_tokens_per_second"],5)
        self.assertIsNotNone(result["first_observed_generated_delta_ms"])
        self.assertEqual(result["response_frames"],3)
        self.assertNotIn("sentinel",json.dumps(result))
        frame({"choices":[],"usage":{"prompt_tokens":22,"completion_tokens":6,"total_tokens":28}})
        self.assertIsNone(o.metadata(1000)["usage"])
    def test_summary_does_not_invent_token_counts_or_score_skips(self):
        rows=[{"status":"complete","passed":True,"first_text_ms":1,"elapsed_ms":2,
               "worker_wall_ms":3,"usage":None},
              {"status":"incomplete","passed":False,"usage":None},
              {"status":"skipped","passed":False}]
        v=b.summary(rows)
        self.assertEqual((v["planned"],v["attempted"],v["completed"],v["passed"],v["skipped"]),(3,2,1,1,1))
        self.assertEqual(v["usage_reported_cases"],0)
        self.assertIsNone(v["median_effective_completion_tokens_per_second"])
    def test_never_unload_foreign_model_or_active_consumer(self):
        cfg=b.verify_sources()
        for items,connections in (([{"identifier":"foreign","path":cfg["model_path"]}],{"established":0}),
                 ([{"identifier":ALIAS,"path":cfg["model_path"]}],{"established":1})):
            with patch.object(b,"loaded",return_value=items),patch.object(b,"connections",return_value=connections),patch.object(b,"lms") as l:
                with self.assertRaises(b.BenchmarkDenied):b.unload_owned(ALIAS,cfg)
                l.assert_not_called()
    def test_nonidle_preflight_does_not_load_or_start(self):
        with patch.object(b,"loaded",return_value=[{"identifier":"already-running"}]),patch.object(b,"lms") as l:
            with self.assertRaises(b.BenchmarkDenied):b.run_live()
            l.assert_not_called()

if __name__=="__main__":unittest.main(verbosity=2)
