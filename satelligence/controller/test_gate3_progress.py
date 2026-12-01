"""Gate3 controller progress integration; synthetic fixtures, no model calls."""
import copy
import hashlib
from pathlib import Path
import tempfile
import unittest

import progress as pg
import gate3_env_contract as g
import satelligence_controller as sc
from test_progress import Harness,action,observation,HEAD


def sha(value):return hashlib.sha256(value).hexdigest()


class Gate3ProgressTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.h=Harness(self.temp.name)
        self.source=self.h.root/g.SOURCE
        self.source.parent.mkdir(parents=True,exist_ok=True)
        self.baseline=("// SPDX-License-Identifier: MIT\n"
                       "const filter = (key) => !"+g.BEFORE+";\n")
        self.source.write_text(self.baseline,encoding="utf-8",newline="\n")
        self.h.store.db.execute("INSERT INTO tasks VALUES (?,?)",
          ("release-evidence-continuity-v1",sc.canonical({
           "status":"complete","qualification_only":True,"head":HEAD,
           "spec":{"progress":{"kind":"inspection_probe"}}})))
        self.h.store.db.commit()
        self.plan=copy.deepcopy(self.h.spec['progress'])
        self.plan.update(kind='gate3_env_pilot',inspections=[g.SOURCE],
          require_condensation=False,require_duplicate_rejection=False,
          prerequisite_task="release-evidence-continuity-v1",
          test_contract=g.identity(),
          red_evidence={"source_sha256":sha(self.baseline.encode()),
            "output_sha256":sha((g.RED_MARKER+"\n").encode()),
            "test_sha256":g.identity()["node_test_sha256"],
            "exit_code":1,"marker":g.RED_MARKER})
        self.plan["receipt"]["files"][g.SOURCE]=sha(self.baseline.encode())
        self.h.spec.update(allowed_paths=[g.SOURCE],validators=['gate3_env_contract'],
                           progress=self.plan,max_seconds=900,max_requests=16,
                           max_tokens=262144,max_iterations=8,
                           relay_run_id='satelligence-gate3-fixture-v1')
        sc.validate_task(self.h.spec)
        self.h.task["spec"]=copy.deepcopy(self.h.spec)
        self.h.task.pop('progress_state')
        self.h.store.save(self.h.task)
        self.h.guard=pg.ProgressGuard(self.h.c,self.h.task)
        self.h.guard.initialize()

    def tearDown(self):
        self.h.close()
        self.temp.cleanup()

    def view(self):
        item=action("g3-view",{"command":"view","path":"/projects/MTerm-CLI/"+g.SOURCE},"file_editor")
        self.h.propose(item)
        self.h.observe(item)
        return item

    def edit(self,old=None,new=None,ident='g3-edit'):
        return action(ident,{"command":"str_replace","path":"/projects/MTerm-CLI/"+g.SOURCE,
                     "old_str":g.BEFORE if old is None else old,
                     "new_str":g.AFTER if new is None else new},"file_editor")

    def test_inspection_then_one_expression_change_then_finish(self):
        self.assertEqual(self.h.guard.phase(),("inspect",g.SOURCE))
        self.assertIn("HOST-VERIFIED",pg.progress_prompt(self.plan,self.h.guard.state))
        self.view()
        self.assertEqual(self.h.guard.phase(),("implementation",g.SOURCE))
        self.assertEqual(len(self.h.guard.state["receipts"]),1)
        edit=self.edit()
        self.h.propose(edit)
        self.source.write_text(self.baseline.replace(g.BEFORE,g.AFTER),encoding="utf-8",newline="\n")
        self.h.observe(edit,"Applied reviewed replacement")
        self.assertEqual(self.h.guard.phase()[0],"finish")
        self.assertEqual([x["milestone"] for x in self.h.guard.state["receipts"]],
                         ["inspect:"+g.SOURCE+":1-None","implementation"])
        self.h.guard.verify_complete(self.h.api.events(self.h.task["conversation_id"]))
        self.assertIn("finish",pg.progress_prompt(self.plan,self.h.guard.state))
        self.assertEqual(self.h.guard.state["host_red"],self.plan["red_evidence"])

    def test_unreviewed_new_expression_refused_before_tool_execution(self):
        self.view()
        bad=self.edit(new=g.AFTER+"; doSomething()")
        with self.assertRaisesRegex(pg.ProgressError,"exactly the reviewed"):
            self.h.propose(bad)
        self.assertEqual(self.source.read_text(),self.baseline)
        self.assertEqual(len(self.h.guard.state["receipts"]),1)
        self.assertFalse(any(x["kind"]=="ObservationEvent" and x.get("action_id")==bad["id"] for x in self.h.api.history))

    def test_other_source_change_refused_after_observation(self):
        self.view()
        edit=self.edit()
        self.h.propose(edit)
        self.source.write_text(self.baseline.replace(g.BEFORE,g.AFTER)+"\nimport 'other';\n")
        with self.assertRaisesRegex(pg.ProgressError,"unreviewed source change"):
            self.h.observe(edit,"Applied edit")
        self.assertEqual(len(self.h.guard.state["receipts"]),1)

    def test_saved_checkpoint_carries_original_red_and_implementation(self):
        self.view()
        taskid=self.h.task["spec"]["id"]
        self.h.reload()
        self.assertEqual(self.h.guard.phase(),("implementation",g.SOURCE))
        self.assertEqual(self.h.guard.state["host_red"],self.plan["red_evidence"])
        self.assertIn(g.BEFORE,self.h.guard.checkpoint_text())
        self.assertEqual(taskid,self.h.task["spec"]["id"])

    def test_no_previous_gate2_pass_refused(self):
        self.h.store.db.execute("UPDATE tasks SET value=? WHERE id=?",
          (sc.canonical({"status":"blocked","head":HEAD,"qualification_only":False}),
           "release-evidence-continuity-v1"))
        self.h.store.db.commit()
        self.h.task.pop('progress_state')
        self.h.guard=pg.ProgressGuard(self.h.c,self.h.task)
        with self.assertRaisesRegex(pg.ProgressError,"Gate 3 requires"):
            self.h.guard.initialize()

    def test_actual_controller_exposes_only_file_editor_and_fixed_contract(self):
        from test_controller import FakeDocker, FakeAPI, FakeDiskWatchdog
        docker=FakeDocker()
        api=FakeAPI(docker)
        controller=sc.Controller(self.h.store,docker,api,clock=lambda:100,
                                 sleeper=lambda _:None,disk_watchdog=FakeDiskWatchdog())
        self.h.task["attempts"]=[]
        self.h.task["branch"]=docker.branch
        self.h.task["protected_refs"]=copy.deepcopy(docker.refs)
        self.h.task["deadline"]=1000
        self.h.store.save(self.h.task)
        controller.create_attempt(self.h.task)
        payload=api.created[0]
        self.assertEqual(payload["agent_settings"]["tools"],[{"name":"file_editor"}])
        self.assertEqual(payload["confirmation_policy"],{"kind":"AlwaysConfirm"})
        self.assertEqual(payload["agent_settings"]["tool_concurrency_limit"],1)
        message=payload["initial_message"]["content"][0]["text"]
        self.assertIn(g.SOURCE,message)
        self.assertIn("RED",message)
        self.assertIn("no terminal",message.lower())
        self.assertEqual(len(self.h.task["attempts"]),1)
        self.assertEqual(sc.VALIDATORS["gate3_env_contract"],list(g.FIXED_ARGV))
        self.assertEqual(sc.VALIDATOR_TIMEOUTS["gate3_env_contract"],60)

    def test_edited_spec_red_evidence_rejected(self):
        item=copy.deepcopy(self.h.spec)
        item["progress"]["red_evidence"]["exit_code"]=0
        with self.assertRaises(pg.ProgressError):
            sc.validate_task(item)


if __name__=="__main__":
    unittest.main()
