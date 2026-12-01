"""No-network HTTP relay integration checks for host-authorized inference."""
import io
import json
from email.message import Message
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest import mock

import relay
from checkpoint_gate import CheckpointGate, publish_grant
from test_checkpoint_gate import CID, RUN, grant, request


class Socket:
    def settimeout(self,value):
        pass


class Conn:
    def __init__(self,observer):
        self.observer=observer
        self.sock=Socket()
    def request(self,method,path,body=None,headers=None):
        self.observer.append({'method':method,'path':path,'body':json.loads(body),'headers':headers})
    def getresponse(self):
        return SimpleNamespace(status=200,length=0,isclosed=lambda: True)
    def close(self):
        pass


class CountingBudget:
    def __init__(self):
        self.total=0
    def reserve(self):
        self.total+=1
        return self.total,time.time()+60


class TestHTTPCheckpoint(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.gate=CheckpointGate(self.root,RUN,wait_seconds=0)
        self.budget=CountingBudget()
        self.observed=[]
        self.cfg={'mode':'inference','model':'mtech-local','run_id':RUN,
                  'upstream_host':'mock-local','upstream_port':1234,
                  'request_timeout_seconds':180,'max_output_tokens':4096}
        self.server=SimpleNamespace(cfg=self.cfg,checkpoint_gate=self.gate,
                   inflight=threading.BoundedSemaphore(1),denied=[],budget=self.budget)
    def tearDown(self):
        self.tmp.cleanup()
    def call(self,payload):
        body=dict(payload)
        body['model']='mtech-local'
        body.setdefault('max_tokens',1024)
        body['stream']=False
        encoded=json.dumps(body).encode()
        h=object.__new__(relay.Handler)
        h.server=self.server
        h.client_address=('10.254.250.3',12345)
        h.path='/v1/chat/completions'
        h.command='POST'
        h.headers=Message()
        h.headers['Content-Type']='application/json'
        h.headers['Content-Length']=str(len(encoded))
        h.rfile=io.BytesIO(encoded)
        h.wfile=io.BytesIO()
        responses=[]
        def reply(status,body,content_type='application/json'):
            responses.append((status,body))
        h._reply=reply
        h._reject=lambda status,code:responses.append((status,code))
        with mock.patch.object(relay.http.client,'HTTPConnection',side_effect=lambda *a,**kw:Conn(self.observed)):
            h._handle()
        return responses
    def test_primary_denied_without_authorization_without_spending_budget(self):
        replies=self.call(request())
        self.assertEqual(replies[0][0],403)
        self.assertEqual(self.budget.total,0)
        self.assertFalse(self.observed)
    def test_granted_primary_forwarded_with_untampered_host_checkpoint(self):
        publish_grant(self.root,RUN,grant())
        replies=self.call(request())
        self.assertEqual(replies[0][0],200)
        self.assertEqual(self.budget.total,1)
        outgoing=self.observed[0]['body']
        self.assertEqual([m['role'] for m in outgoing['messages']],['system','user'])
        self.assertIn('HOST-VERIFIED CHECKPOINT',outgoing['messages'][0]['content'])
        self.assertIn('AGENTS.md',outgoing['messages'][0]['content'])
        self.assertNotIn('prompt_cache_key',outgoing)
    def test_replayed_primary_denied_before_upstream_or_budget(self):
        publish_grant(self.root,RUN,grant())
        self.call(request())
        second=self.call(request())
        self.assertEqual(second[0][0],403)
        self.assertEqual(self.budget.total,1)
        self.assertEqual(len(self.observed),1)
    def test_invalid_request_does_not_burn_host_grant(self):
        publish_grant(self.root,RUN,grant())
        bad=request()
        bad['max_tokens']=-10
        self.assertEqual(self.call(bad)[0][0],400)
        self.assertEqual(self.call(request())[0][0],200)
        self.assertEqual(self.budget.total,1)
    def test_no_tool_fake_agent_rejected_before_upstream(self):
        publish_grant(self.root,RUN,grant())
        self.assertEqual(self.call(request('other'))[0][0],403)
        self.assertEqual(self.budget.total,0)
    def test_model_failure_still_consumes_one_authorization(self):
        publish_grant(self.root,RUN,grant())
        self.assertEqual(self.call(request())[0][0],200)
        self.assertEqual(self.call(request())[0][0],403)

if __name__=='__main__':unittest.main()
