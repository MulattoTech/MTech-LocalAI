"""Offline host-to-inference checkpoint tests; no live model or Docker mutation."""
import copy
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

import satelligence_controller as sc
from checkpoint_gate import CheckpointGate, GateRefusal, publish_grant
from test_progress import Harness, action

RUN='satelligence-unit-checkpoint'


def primary(conversation):
    return {'prompt_cache_key':conversation,
            'tools':[{'type':'function','function':{'name':'file_editor','parameters':{}}}],
            'messages':[{'role':'system','content':'test'}, {'role':'user','content':'test'}]}


class ControllerCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.h=Harness(self.tmp.name)
        self.root=Path(self.tmp.name)/'host-grants'
        self.root.mkdir()
        self.h.task['spec']['relay_run_id']=RUN
        self.h.task['deadline']=time.time()+100
        self.h.task['status']='running'
        self.h.store.save(self.h.task)
        self.controller=sc.Controller(self.h.store,None,None,
                                      checkpoint_gate_root=self.root,
                                      clock=time.time)
        self.gate=CheckpointGate(self.root,RUN,wait_seconds=0)
    def tearDown(self):
        self.h.close()
        self.tmp.cleanup()
    def publish(self):
        self.controller.publish_verified_checkpoint(self.h.task,self.h.guard)
    def test_initial_grant_does_not_award_receipt(self):
        self.publish()
        self.assertEqual(self.h.guard.phase(),('inspect','AGENTS.md'))
        self.assertEqual(len(self.h.guard.state['receipts']),0)
        _,checkpoint=self.gate.admit(primary(self.h.task['conversation_id']))
        self.assertIn('next=inspect: AGENTS.md',checkpoint)
        with self.assertRaises(GateRefusal):self.gate.admit(primary(self.h.task['conversation_id']))
    def test_unverified_proposal_cannot_release_next_inference(self):
        self.publish()
        self.gate.admit(primary(self.h.task['conversation_id']))
        read=action('read','cat AGENTS.md')
        self.h.propose(read)
        self.publish()
        self.assertEqual(json.loads((self.root/(RUN+'.authority.json')).read_text())['revision'],1)
        with self.assertRaises(GateRefusal):self.gate.admit(primary(self.h.task['conversation_id']))
        self.h.observe(read)
        self.publish()
        _,checkpoint=self.gate.admit(primary(self.h.task['conversation_id']))
        self.assertIn('next=inspect: README.md',checkpoint)
    def test_duplicate_refusal_gives_separate_durable_grant(self):
        self.publish()
        self.gate.admit(primary(self.h.task['conversation_id']))
        a=action('read','cat AGENTS.md')
        self.h.propose(a);self.h.observe(a)
        self.publish()
        self.gate.admit(primary(self.h.task['conversation_id']))
        duplicate=action('duplicate',{'command':'view','path':'/projects/MTerm-CLI/AGENTS.md'},'file_editor')
        self.h.propose(duplicate)
        self.h.store.progress_events(self.h.task,self.h.api.history,self.h.guard)
        self.publish()
        checkpoint=self.gate.admit(primary(self.h.task['conversation_id']))[1]
        self.assertIn('README.md',checkpoint)
        self.assertEqual(self.h.guard.state['duplicate_denials'],1)
    def test_publication_interruption_is_reconciled_without_new_revision(self):
        with mock.patch('satelligence_controller.publish_grant',side_effect=OSError('injected')):
            with self.assertRaises(sc.Stop):
                self.publish()
        previous=self.h.store.get(self.h.spec['id'])['checkpoint_gate']
        self.assertEqual(previous['revision'],1)
        self.assertFalse((self.root/(RUN+'.authority.json')).exists())
        self.h.reload()
        self.publish()
        self.assertEqual(self.h.store.get(self.h.spec['id'])['checkpoint_gate'],previous)
        self.assertEqual(self.gate.admit(primary(self.h.task['conversation_id']))[0],'agent')
    def test_no_revision_skipping_or_reset(self):
        self.publish()
        old=self.h.task['checkpoint_gate'].copy()
        self.h.guard.state['duplicate_denials']=2
        with self.assertRaises(sc.Stop):
            self.publish()
        self.assertEqual(self.h.task['checkpoint_gate'],old)
    def test_task_deadline_is_not_reset(self):
        deadline=self.h.task['deadline']
        self.publish()
        self.assertEqual(self.h.task['deadline'],deadline)
        self.assertEqual(json.loads((self.root/(RUN+'.authority.json')).read_text())['expires_at'],deadline)
    def test_missing_progress_or_relay_identity_refused(self):
        t=copy.deepcopy(self.h.task)
        del t['progress_state']
        with self.assertRaises(sc.Stop):self.controller.publish_verified_checkpoint(t,self.h.guard)
        t=copy.deepcopy(self.h.task)
        del t['spec']['relay_run_id']
        with self.assertRaises(KeyError):self.controller.publish_verified_checkpoint(t,self.h.guard)

if __name__=='__main__':unittest.main()
