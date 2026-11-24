"""Offline-only Responses API adapter qualification. No network, SDK, or real credentials."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import hashlib
import hmac
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from satelligence_budget import BudgetDenied, USD
from satelligence_credit_gate import FixtureLedger, FixturePolicy
from satelligence_openai_adapter import (
    AdapterDenied, FixtureExchange, FixtureResponsesAdapter, PreparedRequest,
    ResponseStream, build_request, estimate_reference_micros, production_transport,
)

NOW=1_800_000_000
KEY=b"\x53"*32  # Public synthetic fixture key, never a live credential.
MODEL="gpt-6.2-sol"
POLICY=FixturePolicy("fixture-adapter","fixture-grant","fixture-org","fixture-project",
                     "fixture-gpt-6-2-sol","/v1/responses",NOW+3600)
SOURCE=hashlib.sha256(b"synthetic credit fixture").hexdigest()

def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")

def sign(kind, p):
    seal=hmac.new(KEY,b"satelligence-fixture-v2:"+kind.encode("ascii")+b"\0"+canonical(p),hashlib.sha256).hexdigest()
    return {"kind":kind,"payload":p,"mac":seal}

def credit(**overrides):
    p=dict(scope=POLICY.digest(),observed_at=NOW,remaining_micros=100*USD,
           price_valid_until=NOW+1800,input_price=2_500_000,output_price=10_000_000,
           verified=True,promotional_only=True,cash_blocked=True,
           all_consumers_governed=True,eligible=True,source_sha256=SOURCE)
    p.update(overrides)
    return sign("credit",p)

def plan(key="request-a",model=MODEL,effort="medium",bound=4096,output=512):
    return build_request(key=key,category="satelligence",model=model,effort=effort,
                         messages=[{"role":"user","content":"Synthetic hello"}],
                         input_token_bound=bound,max_output_tokens=output,deadline_seconds=30)

def response(status="completed",output=None,usage=None,**kw):
    r=dict(id="resp_fixture",model=MODEL,status=status,service_tier="default",
           tools=[],store=False,output=[] if output is None else output,
           usage=usage,error=None,incomplete_details=None)
    r.update(kw)
    return r

def usage(inp=100,out=30,reasoning=12,cache=0):
    return {"input_tokens":inp,"output_tokens":out,"total_tokens":inp+out,
            "input_tokens_details":{"cached_tokens":cache},
            "output_tokens_details":{"reasoning_tokens":reasoning}}

def events(text="caf\u00e9",status="completed",**terminal_overrides):
    part={"type":"output_text","text":text,"annotations":[]}
    item={"type":"message","id":"msg_fixture","role":"assistant",
          "status":"completed","content":[part]}
    end=response(status,[item],usage())
    if status=="incomplete":
        end["incomplete_details"]={"reason":"max_output_tokens"}
    end.update(terminal_overrides)
    seq=[
        ("response.created",{"response":response("in_progress")}),
        ("response.in_progress",{"response":response("in_progress")}),
        ("response.output_item.added",{"output_index":0,"item":{"type":"message","id":"msg_fixture","role":"assistant","status":"in_progress","content":[]}}),
        ("response.content_part.added",{"output_index":0,"item_id":"msg_fixture","content_index":0,"part":{"type":"output_text","text":"","annotations":[]}}),
        ("response.output_text.delta",{"output_index":0,"item_id":"msg_fixture","content_index":0,"delta":text[:2],"logprobs":[]}),
        ("response.output_text.delta",{"output_index":0,"item_id":"msg_fixture","content_index":0,"delta":text[2:],"logprobs":[]}),
        ("response.output_text.done",{"output_index":0,"item_id":"msg_fixture","content_index":0,"text":text,"logprobs":[]}),
        ("response.content_part.done",{"output_index":0,"item_id":"msg_fixture","content_index":0,"part":part}),
        ("response.output_item.done",{"output_index":0,"item":item}),
        ("response."+status,{"response":end}),
    ]
    return [dict(type=t,sequence_number=i,**fields) for i,(t,fields) in enumerate(seq)]

def frame(event,crlf=False):
    sep=b"\r\n" if crlf else b"\n"
    return b"event: "+event["type"].encode("ascii")+sep+b"data: "+json.dumps(event,ensure_ascii=False,separators=(",",":")).encode("utf-8")+sep+sep

def wire(es=None):
    return b"".join(frame(e,i%2==0) for i,e in enumerate(events() if es is None else es))

def fixture(p,es=None,**kw):
    raw=wire(es)
    return FixtureExchange(p.payload_sha256,tuple(raw[i:i+17] for i in range(0,len(raw),17)),**kw)


class RequestTests(unittest.TestCase):
    def test_canonical_allowlist_and_cache_pricing(self):
        p=plan()
        body=json.loads(p.body)
        self.assertEqual(body,{"model":MODEL,"input":[{"role":"user","content":"Synthetic hello"}],
            "reasoning":{"effort":"medium"},"max_output_tokens":512,"stream":True,
            "store":False,"background":False,"tools":[],"tool_choice":"none",
            "service_tier":"default","truncation":"disabled","prompt_cache_options":{"ttl":"30m"}})
        self.assertEqual(hashlib.sha256(p.body).hexdigest(),p.payload_sha256)
        self.assertEqual(p.fixture_request().payload_sha256,p.payload_sha256)
        self.assertEqual(p.fixture_request().model,POLICY.model)
        self.assertEqual(estimate_reference_micros(MODEL,1000,1000),12500)
        self.assertEqual(estimate_reference_micros("gpt-6.2-astra",1000,1000),50000)

    def test_reject_model_effort_bounds_and_non_text(self):
        for model,effort,bound,out in [("gpt-unknown","medium",4096,512),(MODEL,"none",4096,512),
                 (MODEL,"auto",4096,512),(MODEL,"high",True,512),(MODEL,"high",272001,512),
                 (MODEL,"high",4096,32769),(MODEL,"high",4096,0)]:
            with self.subTest(model=model,effort=effort,bound=bound,out=out),self.assertRaises(AdapterDenied):
                plan(model=model,effort=effort,bound=bound,output=out)
        for msgs in ([{"role":"tool","content":"x"}],[{"role":"user","content":[{"type":"input_image"}]}],
                     [{"role":"assistant","content":"x"}],[{"role":"user","content":"x","tools":[]}],
                     [{"role":"user","content":"a"*31000}],[{"role":"user","content":"\0"}]):
            with self.assertRaises(AdapterDenied):
                build_request(key="a",category="satelligence",model=MODEL,effort="low",
                              messages=msgs,input_token_bound=4096,max_output_tokens=512,deadline_seconds=30)

    def test_model_is_pinned_not_overridable(self):
        p=plan(model="gpt-6.2-astra",effort="xhigh")
        self.assertEqual(p.fixture_request().model,"fixture-gpt-6-2-astra")
        self.assertEqual(json.loads(p.body)["reasoning"]["effort"],"xhigh")
        with self.assertRaises(AdapterDenied):
            replace(p,body=p.body.replace(b"xhigh",b"high")).validate()

    def test_production_and_credentials_unconditionally_denied(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"synthetic-do-not-read"}):
            with self.assertRaises(AdapterDenied):
                production_transport()
            with self.assertRaises(AdapterDenied):
                production_transport(api_key="synthetic",enabled=True)
        self.assertNotIn("authorization",plan().body.decode().lower())


class StreamTests(unittest.TestCase):
    def test_fragmented_unicode_terminal_eof(self):
        p=plan(); n=ResponseStream(p); visible=[]
        for b in wire():
            visible.extend(n.feed(bytes([b])))
        self.assertEqual("".join(visible),"caf\u00e9")
        r=n.finish()
        self.assertEqual(r.status,"complete");self.assertEqual(r.reason,"stop")
        self.assertEqual(r.usage["output_tokens"],30)
        self.assertEqual(r.usage["output_tokens_details"]["reasoning_tokens"],12)
        self.assertFalse(r.to_json()["external_api_used"])
        self.assertTrue(r.to_json()["testOnly"])

    def test_incomplete_and_failed_no_fabricated_usage(self):
        p=plan();n=ResponseStream(p)
        n.feed(wire(events(status="incomplete")));r=n.finish()
        self.assertEqual((r.status,r.reason),("incomplete","token_limit"))
        es=events()[:2]+[dict(type="response.failed",sequence_number=2,response=response("failed",error={"code":"server_error"}))]
        n=ResponseStream(p);n.feed(wire(es));r=n.finish()
        self.assertEqual(r.status,"failed");self.assertIsNone(r.usage)

    def test_missing_terminal_and_unterminated_frame(self):
        for raw in (wire(events()[:-1]),wire()[:-1]):
            n=ResponseStream(plan());n.feed(raw)
            with self.assertRaises(AdapterDenied):n.finish()

    def test_reject_sequence_duplicate_and_trailing(self):
        es=events();es[5]["sequence_number"]=es[4]["sequence_number"]
        for raw in (wire(es),wire()+frame(events()[-1]),wire()+b"data: {}"):
            n=ResponseStream(plan())
            with self.assertRaises(AdapterDenied):
                n.feed(raw);n.finish()

    def test_wrong_response_identity_and_tier(self):
        for changes in ({"id":"resp_other"},{"model":"gpt-6.2-astra"},{"service_tier":"fast"},
                        {"tools":[{"type":"web_search"}]},{"store":True}):
            n=ResponseStream(plan())
            with self.assertRaises(AdapterDenied):n.feed(wire(events(**changes)))

    def test_refuse_tool_hidden_reasoning_and_unknown_events(self):
        for kind in ("response.function_call_arguments.delta","response.reasoning_summary_text.delta",
                     "response.refusal.delta","response.audio.delta","response.unknown"):
            es=events();es[4]=dict(type=kind,sequence_number=4,delta="do not display")
            n=ResponseStream(plan())
            with self.assertRaises(AdapterDenied):n.feed(wire(es))

    def test_reasoning_item_without_exposure(self):
        es=events(); reasoning={"type":"reasoning","id":"rs_fixture","summary":[]}
        insert=[dict(type="response.output_item.added",output_index=0,item=reasoning),
                dict(type="response.output_item.done",output_index=0,item=reasoning)]
        for e in es[2:]:
            if "output_index" in e:e["output_index"]=1
        es[-1]["response"]["output"].insert(0,reasoning)
        es=es[:2]+insert+es[2:]
        for i,e in enumerate(es):e["sequence_number"]=i
        n=ResponseStream(plan());self.assertEqual("".join(n.feed(wire(es))),"caf\u00e9")
        self.assertEqual(n.finish().status,"complete")

    def test_contradictory_item_status_cannot_complete(self):
        es=events()
        es[8]["item"]=dict(es[8]["item"],status="incomplete")
        with self.assertRaises(AdapterDenied):
            ResponseStream(plan()).feed(wire(es))

    def test_digest_recomputed_cannot_override_policy(self):
        p=plan()
        body=json.loads(p.body)
        body["service_tier"]="fast"
        changed=canonical(body)
        with self.assertRaises(AdapterDenied):
            replace(p,body=changed,payload_sha256=hashlib.sha256(changed).hexdigest()).validate()

    def test_terminal_usage_bounds_and_shape(self):
        for bad in (None,usage(out=513),usage(inp=4097),usage(reasoning=31),usage(cache=101),
                    {"input_tokens":True,"output_tokens":1,"total_tokens":2}):
            n=ResponseStream(plan())
            with self.assertRaises(AdapterDenied):n.feed(wire(events(usage=bad)))

    def test_terminal_text_mismatch_and_bad_json(self):
        es=events();es[-1]["response"]["output"][0]["content"][0]["text"]="other"
        for raw in (wire(es),b'data: {"type":"response.created","type":"response.failed"}\n\n',
                    b'data: {"type":NaN}\n\n',b"data: \xff\n\n",b"event: wrong\n"+frame(events()[0])):
            n=ResponseStream(plan())
            with self.assertRaises(AdapterDenied):n.feed(raw)

    def test_stream_limit_and_sticky_failure(self):
        n=ResponseStream(plan())
        with self.assertRaises(AdapterDenied):n.feed(b"x"*262145)
        with self.assertRaises(AdapterDenied):n.feed(wire())
        with self.assertRaises(AdapterDenied):n.finish()


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name);(root/"anchor").mkdir()
        self.ledger=FixtureLedger.enroll(root/"ledger.sqlite",root/"anchor"/"anchor.sqlite",
                                         POLICY,KEY,clock=lambda:NOW)
        self.adapter=FixtureResponsesAdapter(self.ledger)
    def tearDown(self):
        self.tmp.cleanup()

    def test_exact_dispatch_claim_and_no_automatic_settlement(self):
        p=plan();r=self.adapter.run(p,credit(),fixture(p))
        self.assertEqual(r.terminal.status,"complete")
        self.assertEqual("".join(r.visible_deltas),"caf\u00e9")
        self.assertEqual(r.reserved_micros,estimate_reference_micros(MODEL,4096,512))
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],r.reserved_micros)
        self.assertEqual(self.ledger.inspect()["dispatched_count"],1)
        with self.assertRaises(BudgetDenied):self.adapter.run(p,credit(),fixture(p))
        # Only the separate authenticated fixture authority may settle.
        receipt=sign("settlement",dict(scope=POLICY.digest(),key=p.key,
            dispatch_token=r.dispatch_token,payload_sha256=p.payload_sha256,
            provider_receipt_id="fixture-receipt-adapter",observed_at=NOW,
            actual_micros=550,outcome="billed",source_sha256=SOURCE))
        self.ledger.settle(receipt)
        self.assertEqual(self.ledger.inspect()["unresolved_micros"],0)

    def test_invalid_binding_or_quote_cannot_dispatch(self):
        p=plan()
        with self.assertRaises(AdapterDenied):
            self.adapter.run(p,credit(),replace(fixture(p),expected_sha256="a"*64))
        with self.assertRaises(AdapterDenied):
            self.adapter.run(p,credit(input_price=2_000_000),fixture(p))
        forged=credit();forged["mac"]="a"*64
        with self.assertRaises(BudgetDenied):self.adapter.run(p,forged,fixture(p))
        self.assertEqual(self.ledger.inspect()["count"],0)

    def test_failure_cancel_and_http_error_keep_holds(self):
        for key,options in (("bad",{"chunks":(b"invalid\n\n",)}),("cancel",{"cancel_after_chunks":1}),
                            ("http",{"http_status":429})):
            p=plan(key)
            r=self.adapter.run(p,credit(),replace(fixture(p),**options))
            self.assertIn(r.terminal.status,("failed","cancelled"))
            self.assertIsNone(r.terminal.usage)
            self.assertEqual(r.visible_deltas,())
        self.assertEqual(self.ledger.inspect()["dispatched_count"],3)
        self.assertGreater(self.ledger.inspect()["unresolved_micros"],0)

if __name__=="__main__":
    unittest.main(verbosity=2)
