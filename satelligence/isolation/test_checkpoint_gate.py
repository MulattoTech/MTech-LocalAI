'''Host-only inference-admission barrier tests; no network or inference.'''
import json
import pathlib
import tempfile
import threading
import time
import unittest
import uuid

from checkpoint_gate import CheckpointGate, publish_grant, GateRefusal, checkpoint_message


CID='550e8400-e29b-41d4-a716-446655440000'
RUN='gate2-unit'
HEAD='a'*40
DIGEST='b'*64
CONDENSER_SYSTEM='You are maintaining a context-aware state summary for an interactive agent.\\nPreserve TASK_TRACKING.'
def request(kind='agent',cid=CID):
    if kind=='agent':
        return {'prompt_cache_key':cid,'tools':[{'type':'function','function':{'name':'terminal','parameters':{}}}],
                'messages':[{'role':'system','content':'Follow instructions'},{'role':'user','content':'Observe files'}]}
    if kind=='condenser':
        return {'tools':[],'messages':[{'role':'system','content':CONDENSER_SYSTEM},
                       {'role':'user','content':'Events to summarize'}]}
    return {'tools':[],'messages':[{'role':'system','content':'ordinary LLM agent'},
                    {'role':'user','content':'Go'}]}

def grant(revision=1,checkpoint='verified=[]; next=inspect: AGENTS.md',
          conversation_id=CID,run_id=RUN,expires=None,digest=DIGEST):
    return {'version':1,'run_id':run_id,'conversation_id':conversation_id,
            'task_id':'gate2-unit-task','head':HEAD,'revision':revision,
            'receipt_digest':digest,'checkpoint':checkpoint,
            'expires_at':expires if expires is not None else time.time()+120}

class TestCheckpointGate(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=pathlib.Path(self.tmp.name)
        self.gate=CheckpointGate(self.root,RUN,wait_seconds=0)
    def tearDown(self):
        self.tmp.cleanup()
    def publish(self,revision=1,**kw):
        publish_grant(self.root,RUN,grant(revision,**kw))
    def test_fail_closed_without_grant(self):
        with self.assertRaises(GateRefusal):self.gate.admit(request(),wait_seconds=0)
        self.assertFalse((self.root/(RUN+'.admission.json')).exists())
    def test_one_agent_request_per_verification_revision(self):
        self.publish()
        kind,checkpoint=self.gate.admit(request())
        self.assertEqual(kind,'agent')
        self.assertIn('next=inspect',checkpoint)
        with self.assertRaises(GateRefusal):self.gate.admit(request())
        self.publish(2,checkpoint='verified=[AGENTS.md]; next=inspect: README.md',digest='c'*64)
        _,text=self.gate.admit(request())
        self.assertIn('README.md',text)
    def test_condenser_requires_exact_template_and_is_bounded(self):
        self.publish()
        self.assertEqual(self.gate.admit(request('condenser'))[0],'condenser')
        self.assertEqual(self.gate.admit(request('condenser'))[0],'condenser')
        with self.assertRaises(GateRefusal):self.gate.admit(request('condenser'))
        self.assertEqual(self.gate.admit(request())[0],'agent')
        with self.assertRaises(GateRefusal):self.gate.admit(request('condenser'))
    def test_invalid_no_tools_is_not_unbounded_condensation(self):
        self.publish()
        with self.assertRaises(GateRefusal):self.gate.admit(request('other'))
    def test_wrong_conversation_id_is_rejected(self):
        self.publish()
        with self.assertRaises(GateRefusal):self.gate.admit(request(cid=str(uuid.uuid4())))
        self.assertEqual(self.gate.admit(request())[0],'agent')
    def test_grant_run_id_and_session_validated(self):
        with self.assertRaises(ValueError):publish_grant(self.root,RUN,grant(run_id='other'))
        with self.assertRaises(ValueError):publish_grant(self.root,RUN,grant(conversation_id='invalid'))
        self.assertFalse((self.root/(RUN+'.authority.json')).exists())
    def test_grant_expiry_is_a_hard_stop(self):
        with self.assertRaises(ValueError):publish_grant(self.root,RUN,grant(expires=time.time()-1))
    def test_same_revision_cannot_change_checkpoint(self):
        self.publish()
        with self.assertRaises(ValueError):self.publish(checkpoint='changed')
        self.assertEqual(self.gate.admit(request())[0],'agent')
    def test_persist_consumption_across_relay_restart(self):
        self.publish()
        self.gate.admit(request())
        replacement=CheckpointGate(self.root,RUN,wait_seconds=0)
        with self.assertRaises(GateRefusal):replacement.admit(request())
        self.publish(2,checkpoint='verified=[step1]; next=step2',digest='c'*64)
        self.assertEqual(replacement.admit(request())[0],'agent')
    def test_replay_of_old_revision_is_rejected(self):
        self.publish()
        self.gate.admit(request())
        self.publish(2,checkpoint='verified=[step1]',digest='c'*64)
        self.gate.admit(request())
        # Simulate privileged filesystem rollback; the relay must still fail closed.
        (self.root/(RUN+'.authority.json')).write_text(json.dumps(grant()))
        with self.assertRaises(GateRefusal):self.gate.admit(request())
    def test_concurrent_requests_only_one_primary_admitted(self):
        self.publish()
        answers=[]
        def take():
            try:answers.append(self.gate.admit(request(),wait_seconds=0)[0])
            except GateRefusal:answers.append('denied')
        a=threading.Thread(target=take);b=threading.Thread(target=take)
        a.start();b.start();a.join();b.join()
        self.assertEqual(sorted(answers),['agent','denied'])
    def test_checkpoint_is_injected_from_host_not_worker(self):
        self.publish()
        kind,body=checkpoint_message(self.gate,request())
        self.assertEqual(kind,'agent')
        self.assertEqual([m['role'] for m in body['messages']],['system','user'])
        self.assertTrue(body['messages'][0]['content'].startswith('Follow instructions'))
        self.assertIn('HOST-VERIFIED',body['messages'][0]['content'])
        self.assertIn('next=inspect: AGENTS.md',body['messages'][0]['content'])
        self.assertEqual(request()['messages'][0]['content'],'Follow instructions')
    def test_structured_system_content_is_not_reordered(self):
        self.publish()
        original=request()
        original['messages'][0]['content']=[{'type':'text','text':'Original pinned system instructions'}]
        kind,out=checkpoint_message(self.gate,original)
        self.assertEqual(kind,'agent')
        self.assertEqual([m['role'] for m in out['messages']],['system','user'])
        self.assertEqual(out['messages'][0]['content'][0]['text'],'Original pinned system instructions')
        self.assertEqual(out['messages'][0]['content'][-1]['type'],'text')
        self.assertIn('HOST-VERIFIED CHECKPOINT',out['messages'][0]['content'][-1]['text'])
        self.assertEqual(len(original['messages'][0]['content']),1)

    def test_invalid_system_does_not_consume_valid_grant(self):
        self.publish()
        bad=request()
        bad['messages'][0]['content']=None
        with self.assertRaises(GateRefusal):
            checkpoint_message(self.gate,bad)
        good=request()
        self.assertEqual(checkpoint_message(self.gate,good)[0],'agent')
        with self.assertRaises(GateRefusal):
            checkpoint_message(self.gate,good)

    def test_retry_waits_for_real_host_grant(self):
        results=[]
        def take():
            try:results.append(self.gate.admit(request(),wait_seconds=1)[0])
            except GateRefusal:results.append('denied')
        thread=threading.Thread(target=take);thread.start()
        time.sleep(.1);self.publish()
        thread.join(2)
        self.assertEqual(results,['agent'])
    def test_authority_path_symlink_is_rejected(self):
        src=self.root/'outside.json';src.write_text(json.dumps(grant()))
        p=self.root/(RUN+'.authority.json')
        try:p.symlink_to(src)
        except OSError:self.skipTest('symlink unavailable')
        with self.assertRaises(GateRefusal):self.gate.admit(request(),wait_seconds=0)
    def test_authority_payload_tamper_detected(self):
        self.publish()
        self.gate.admit(request())
        p=self.root/(RUN+'.authority.json')
        changed=grant(checkpoint='tampered grant value')
        p.write_text(json.dumps(changed))
        with self.assertRaises(GateRefusal):self.gate.admit(request('condenser'))

    def test_duplicated_json_authority_keys_refused(self):
        p=self.root/(RUN+'.authority.json')
        p.write_text('{"version":1,"version":1}')
        with self.assertRaises(GateRefusal):self.gate.admit(request(),wait_seconds=0)

    def test_stage_skips_rejected_without_durable_host_update(self):
        self.publish()
        self.gate.admit(request())
        with self.assertRaises(GateRefusal):self.gate.admit(request())
        self.assertEqual(json.loads((self.root/(RUN+'.admission.json')).read_text())['agent'],1)

if __name__=='__main__':unittest.main()
