"""Real SQLite and owned-process tests; these do not claim live Qwen acceptance."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import qualify_progress as qp


FIXTURE_CONTROLLER = r'''
import argparse, hashlib, json, os, sqlite3, time
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--state');p.add_argument('--task');p.add_argument('--relay')
p.add_argument('--corrupt-original', action='store_true')
a=p.parse_args()
db=sqlite3.connect(Path(a.state)/'tasks.sqlite3')
def get(tid): return json.loads(db.execute('select value from tasks where id=?',(tid,)).fetchone()[0])
def save(tid,value):
 db.execute('update tasks set value=? where id=?',(json.dumps(value),tid));db.commit()
def receipt(number):
 value={'milestone':'inspect:fixture'+str(number),'observation_ids':['obs'+str(number)],'action_ids':['act'+str(number)]}
 value['receipt_digest']=hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
 return value
t=get(a.task)
if not t['attempts']:
 t.update(status='running',conversation_id='7ff19d6f-69ea-4df8-8320-f4f1cc7ac679',deadline=time.time()+900)
 t['attempts']=[{'conversation_id':t['conversation_id']}]
 t['controller_sessions']=[{'pid':os.getpid(),'conversation_id':None,'attempts':0,'deadline':t['deadline'],'receipts_at_start':0}]
 t['progress_state']={'receipts':[receipt(1)],'phase':'inspect','next':'fixture2','generation_ids':['gen1'],'condensations':[],'duplicate_denials':0}
 relay=json.loads(Path(a.relay).read_text());relay['reserved']=1;relay['started_at']=time.time();Path(a.relay).write_text(json.dumps(relay))
 if a.corrupt_original:
  old=get('npm12-bootstrap-v1');old['deadline']+=1;save('npm12-bootstrap-v1',old)
 save(a.task,t)
 while True:time.sleep(1)
else:
 t['controller_sessions'].append({'pid':os.getpid(),'conversation_id':t['conversation_id'],'attempts':len(t['attempts']),'deadline':t['deadline'],'receipts_at_start':len(t['progress_state']['receipts'])})
 save(a.task,t)
 time.sleep(0.35)
 t['progress_state']['receipts'].append(receipt(2))
 t['progress_state'].update(condensations=[{'id':'cond1'}],duplicate_denials=1,phase='finish',next='final handoff')
 t.update(status='complete',qualification_only=True)
 relay=json.loads(Path(a.relay).read_text());relay['reserved']=3;Path(a.relay).write_text(json.dumps(relay))
 save(a.task,t)
 print('Fixture controller completed; not an LLM acceptance run.')
db.close()
'''


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / 'state'
        self.state.mkdir()
        self.relay = self.root / 'relay'
        self.relay.mkdir()
        self.probe = 'test-progress-probe'
        self.target = {'spec': {'id': self.probe, 'progress': {'kind': 'inspection_probe',
                       'require_condensation': True}, 'allowed_paths': [], 'relay_run_id': 'probe-run'},
                       'status': 'queued', 'attempts': []}
        self.original = {'spec': {'id': qp.ORIGINAL_TASK}, 'status': 'blocked_agent_error',
                         'attempts': [{}, {}, {}], 'deadline': 12345}
        with closing(sqlite3.connect(self.state / 'tasks.sqlite3')) as db, db:
            db.execute('create table tasks (id text primary key, value text not null)')
            db.executemany('insert into tasks values (?,?)', [
                (self.probe, json.dumps(self.target)), (qp.ORIGINAL_TASK, json.dumps(self.original))])
        (self.relay / qp.ORIGINAL_RELAY).write_text('{"reserved":8}', encoding='utf-8')
        self.relay_state = self.relay / 'probe.json'
        self.relay_state.write_text(json.dumps({'run_id': 'probe-run', 'reserved': 0,
                                    'fingerprint': 'fixture-fingerprint', 'started_at': None}), encoding='utf-8')
        self.fixture = self.root / 'fixture_controller.py'
        self.fixture.write_text(FIXTURE_CONTROLLER, encoding='utf-8')
        self.args = argparse.Namespace(state=str(self.state), task=self.probe,
                    attestation=str(self.root / 'not-read-proof.json'),
                    attestation_key=str(self.root / 'not-read-key'),
                    relay_state=str(self.relay_state), output_dir=str(self.root / 'new-evidence'),
                    timeout_seconds=10)

    def fixture_argv(self, *extra):
        return [sys.executable, str(self.fixture), '--state', str(self.state), '--task', self.probe,
                '--relay', str(self.relay_state), *extra]

    def test_read_only_sqlite_observation_preserves_exact_original_value(self):
        first = qp.protected_snapshot(self.state, self.relay_state)
        value, _ = qp.read_task(self.state, self.probe)
        self.assertEqual(value, self.target)
        self.assertEqual(qp.protected_snapshot(self.state, self.relay_state), first)
        with closing(sqlite3.connect(self.state / 'tasks.sqlite3')) as db:
            tables = db.execute("select name from sqlite_master where type='table'").fetchall()
        self.assertEqual(tables, [('tasks',)])

    def test_read_task_closes_sqlite_handle_on_success_and_missing_task(self):
        for task_id in (self.probe, 'missing-task'):
            connection = sqlite3.connect(self.state / 'tasks.sqlite3')
            with mock.patch.object(qp.sqlite3, 'connect', return_value=connection):
                if task_id == self.probe:
                    self.assertEqual(qp.read_task(self.state, task_id)[0], self.target)
                else:
                    with self.assertRaises(qp.QualificationError):
                        qp.read_task(self.state, task_id)
            with self.assertRaises(sqlite3.ProgrammingError):
                connection.execute('select 1')

    def test_actual_child_kill_and_restart_preserves_sqlite_checkpoint(self):
        with mock.patch.object(qp, 'controller_argv', return_value=self.fixture_argv()):
            result = qp.qualify(self.args)
        self.assertEqual(result['status'], 'PASS', result)
        self.assertTrue(result['interrupted'])
        self.assertTrue(result['resumed'])
        self.assertTrue(result['original_preserved'])
        self.assertEqual(result['attempts'], 1)
        self.assertEqual(result['receipt_count'], 2)
        output = Path(self.args.output_dir)
        before = json.loads((output / 'interruption-checkpoint.json').read_text())
        resume = json.loads((output / 'resumption-observed.json').read_text())
        final = json.loads((output / 'final-task-observation.json').read_text())
        self.assertEqual(before['conversation_id'], resume['session']['conversation_id'])
        self.assertEqual(before['deadline'], final['deadline'])
        self.assertEqual(final['receipt_digests'][:1], before['receipt_digests'])
        self.assertEqual(result['resumed_returncode'], 0)

    def test_changed_original_deadline_fails_without_starting_a_second_child(self):
        with mock.patch.object(qp, 'controller_argv', return_value=self.fixture_argv('--corrupt-original')):
            result = qp.qualify(self.args)
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['interrupted'])
        self.assertFalse(result['resumed'])
        self.assertFalse(result['original_preserved'])
        self.assertFalse((Path(self.args.output_dir) / 'resumed-process.json').exists())

    def test_existing_evidence_directory_is_never_overwritten(self):
        output = Path(self.args.output_dir)
        output.mkdir()
        sentinel = output / 'summary.json'
        sentinel.write_text('retain prior evidence', encoding='utf-8')
        with mock.patch.object(qp, 'launch') as launch:
            with self.assertRaises(FileExistsError):
                qp.qualify(self.args)
        launch.assert_not_called()
        self.assertEqual(sentinel.read_text(), 'retain prior evidence')

    def test_receipt_digest_does_not_accept_tampered_progress(self):
        value = {'milestone': 'inspect:first', 'observation_ids': ['obs1']}
        value['receipt_digest'] = qp.digest(value)
        task = {'progress_state': {'receipts': [value]}}
        self.assertEqual(len(qp.receipt_digests(task)), 1)
        value['observation_ids'] = ['invented-other-observation']
        with self.assertRaisesRegex(qp.QualificationError, 'digest'):
            qp.receipt_digests(task)

    def test_exhausted_original_task_cannot_be_selected(self):
        self.args.task = qp.ORIGINAL_TASK
        with mock.patch.object(qp, 'launch') as launch:
            with self.assertRaisesRegex(qp.QualificationError, 'new inspection'):
                qp.qualify(self.args)
        launch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
