"""SAT-B01m2f-f-g offline real terminal initializer isolation regressions.

Source and receipt checks only: DO NOT start Docker, any OpenHands terminal
backend, SDK TerminalAction, model or host process. Historical native
attempts and exact public installed source snapshots are read-only.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/"satelligence"
WORKER=HERE/"isolated_terminal_initializer.py"
MANIFEST=HERE/"isolated-terminal-source-contract-20261120.json"
PARENT=HERE/"terminal-uid-source-contract-20261120.json"
NATIVE=ROOT/".state/b01m2f-f-g-native"
SNAPSHOT=ROOT/".state/b01m2f-f-f-terminal-source"
SDK_TOOL=ROOT/".state/b01m2f-f-g-interface/tool"

WORKER_SHA="5d02354d09366484553adf4e5a6b02a6083a2e57f08c995a675763dd98977427"
MANIFEST_SHA="4c9da1e3b1e7f2f1a3f4e0cdbd1d6d3fa059359d74ceb288a00d66a0a2434a03"
PARENT_SHA="8c69e3a7a79996db638701fea7910673a607e95a4f656ecd2f51ca3e18fda6b2"
RESULT="REAL_TERMINAL_TOOL_INJECTED_DENY_EXECUTOR_SEPARATE_REAL_BACKEND_UID_MOUNT_INITIALIZED_NO_ACTIONS"

def sha(v):return hashlib.sha256(v).hexdigest()

def receipt(number):
    return json.loads((NATIVE/f"attempt-{number:02d}.json").read_bytes())

def source_of(name):
    if name.startswith("openhands/sdk/tool/"):
        return SDK_TOOL/Path(name).name
    return SNAPSHOT/name.replace("/","__")

class PinnedSources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=json.loads(MANIFEST.read_bytes())

    def test_exact_worker_sha_and_ast(self):
        self.assertEqual(sha(WORKER.read_bytes()),WORKER_SHA)
        ast.parse(WORKER.read_bytes())

    def test_exact_manifest_sha(self):
        self.assertEqual(sha(MANIFEST.read_bytes()),MANIFEST_SHA)

    def test_exact_prior_terminal_contract_unchanged(self):
        self.assertEqual(sha(PARENT.read_bytes()),PARENT_SHA)
        self.assertEqual(self.m["prior_actual_terminal_source_manifest_sha256"],PARENT_SHA)

    def test_parent_commit_and_image_exact(self):
        self.assertEqual(self.m["parent_commit"],"e968e516659f6dfc05df65699ac917cec0e6beaf")
        self.assertEqual(self.m["image_id"],
                         "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")

    def test_installed_sources_twelve_hashes(self):
        self.assertEqual(len(self.m["installed_source_files"]),12)
        self.assertEqual(self.m["installed_source_count"],12)
        for item in self.m["installed_source_files"]:
            with self.subTest(path=item["path"]):
                rel=item["path"].split("/site-packages/",1)[1]
                file=source_of(rel)
                self.assertEqual(file.stat().st_size,item["bytes"])
                self.assertEqual(sha(file.read_bytes()),item["sha256"])
                ast.parse(file.read_bytes())

    def test_actual_ToolExecutor_abstract_interface_source_pinned(self):
        rel="openhands/sdk/tool/tool.py"
        item=next(x for x in self.m["installed_source_files"] if x["path"].endswith(rel))
        s=source_of(rel).read_text(encoding="utf-8")
        tree=ast.parse(s)
        cls=next(x for x in tree.body if isinstance(x,ast.ClassDef)
                 and x.name=="ToolExecutor")
        method=next(x for x in cls.body if isinstance(x,ast.FunctionDef)
                    and x.name=="__call__")
        self.assertTrue(any(isinstance(d,ast.Name) and d.id=="abstractmethod"
                            for d in method.decorator_list))
        self.assertEqual(item["sha256"],"a64a09f179873de01dea635d315923453c8fe0f90ea7ca2c13404c1334d43c32")

    def test_real_TerminalTool_create_injection_branch_in_installed_source(self):
        s=source_of("openhands/tools/terminal/definition.py").read_text(encoding="utf-8")
        self.assertIn("if executor is None:",s)
        self.assertIn("executor = TerminalExecutor(",s)
        self.assertIn("executor=executor,",s)

    def test_real_executor_creates_tmux_pool_when_selected(self):
        s=source_of("openhands/tools/terminal/impl.py").read_text(encoding="utf-8")
        self.assertIn("self._pool = TmuxPanePool(",s)
        self.assertIn("self._pool.initialize()",s)

    def test_default_terminal_uid_not_separated_in_prior_native_result(self):
        prior=ROOT/".state/b01m2f-f-f-native/attempt-03.json"
        data=json.loads(prior.read_bytes())["native_result"]
        self.assertEqual(data["controller_uid"],10001)
        self.assertEqual(data["terminal_backend_uid"],10001)
        self.assertFalse(data["terminal_backend_distinct_UID"])
        self.assertFalse(data["terminal_backend_distinct_mount_namespace"])

    def test_manifest_disallows_tool_action_and_inference(self):
        m=self.m
        self.assertFalse(m["user_actions_allowed"])
        self.assertFalse(m["SDK_tool_execution_allowed"])
        self.assertFalse(m["model_requests_allowed"])
        self.assertFalse(m["agent_runs_allowed"])
        self.assertFalse(m["live_isolation_deployed"])
        self.assertTrue(m["remote_tool_transport_not_implemented"])
        self.assertFalse(m["full_AgentServerApp_two_instances_qualified"])
        self.assertEqual(m["application_admission"],"BLOCKED")

class WorkerSafety(unittest.TestCase):
    def test_worker_controller_injects_actual_ToolExecutor_subclass(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn("from openhands.sdk.tool import ToolExecutor",s)
        self.assertIn("class DenyOnlyExecutor(ToolExecutor):",s)
        self.assertIn('created=TerminalTool.create(',s)
        self.assertIn("executor=deny,env={}",s)

    def test_worker_action_rejected_by_default(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn('raise PermissionError("TOOL_ACTIONS_NOT_AUTHORIZED")',s)
        self.assertIn("deny.calls==0",s)
        self.assertIn("def __call__(self,action,conversation=None):",s)

    def test_worker_no_backend_transport_connection(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn('"backend_transport_connected":False',s)
        self.assertNotIn("socket.connect(",s)
        self.assertNotIn("requests.post(",s)
        self.assertNotIn("httpx.post(",s)

    def test_controller_checks_no_local_tmux_process(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn("before=tmux_processes()",s)
        self.assertIn("after=tmux_processes()",s)
        self.assertIn("require(not after and deny.calls==0",s)

    def test_backend_is_real_TerminalExecutor_pool(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn("executor=TerminalExecutor(",s)
        self.assertIn('terminal_type="tmux"',s)
        self.assertIn("type(pool) is TmuxPanePool",s)
        self.assertIn("len(pool._all_panes)==0",s)

    def test_backend_UID_is_checked_against_actual_tmux_process(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn('child["uid"][:2]==[10002,10002]',s)
        self.assertIn('child["mount_ns"]==me["mount_ns"]',s)
        self.assertIn("len(fresh)==1",s)

    def test_two_distinct_worker_roles_fixed(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn('"controller":10001',s)
        self.assertIn('"backend":10002',s)
        self.assertIn('"backend-stop":10002',s)
        self.assertIn('sys.argv==[str(SELF),"--"+role]',s)

    def test_no_SDK_TerminalAction_or_user_shell_entrypoint(self):
        s=WORKER.read_text(encoding="utf-8")
        for forbidden in ("TerminalAction(","executor.execute(","tool.execute(",
                          "send_message(","os.system(","subprocess.Popen(",
                          "subprocess.run(","shell=True","docker run"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden,s)

    def test_backend_stop_owned_marker_only(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn("marker.open(\"x\",encoding=\"ascii\")",s)
        self.assertIn("marker.chmod(0o600)",s)
        self.assertIn("done.unlink()",s)

    def test_backend_shutdown_requires_owned_tmux_process_absent(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn("executor.close()",s)
        self.assertIn("IDLE_BACKEND_SDK_CLOSE_LEFT_TMUX_PROCESS",s)
        self.assertIn('server.cmd("kill-server")',s)
        self.assertNotIn("os.kill(",s)

    def test_worker_private_tmpfs_and_no_docker_sock(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn('not Path("/var/run/docker.sock").exists()',s)
        self.assertIn('ROOT=Path("/tmp/sat-b01m2f-f-g")',s)
        self.assertIn('ROOT.lstat().st_uid==os.geteuid()',s)

    def test_narrow_no_live_status(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn('"two_full_AgentServerApp_instances_qualified":False',s)
        self.assertIn('"live_tool_UID_isolation_deployed":False',s)
        self.assertIn('"application_admission":"BLOCKED"',s)

class NativeEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first=receipt(1)
        cls.latest=receipt(2)

    def test_final_current_source_and_manifest_sha_match(self):
        data=self.latest
        self.assertEqual(data["result"],RESULT)
        self.assertEqual(data["source_sha256"],
                         {"isolated_terminal_initializer.py":WORKER_SHA,
                          "isolated-terminal-source-contract-20261120.json":MANIFEST_SHA})
        self.assertEqual(data["parent_commit"],"e968e516659f6dfc05df65699ac917cec0e6beaf")

    def test_native_controller_real_tool_deny_executor_no_tmux(self):
        c=self.latest["controller"]
        self.assertEqual(c["uid"],10001)
        self.assertTrue(c["real_TerminalTool_create_with_injected_executor"])
        self.assertTrue(c["injected_deny_only_ToolExecutor"])
        self.assertEqual(c["controller_local_tmux_processes"],0)
        self.assertEqual(c["actual_tool_actions"],0)

    def test_actual_backend_real_tmux_pool_under_uid10002(self):
        b=self.latest["backend"]
        self.assertEqual(b["uid"],10002)
        self.assertTrue(b["real_executor_initialized"])
        self.assertTrue(b["real_tmux_pool_initialized"])
        self.assertTrue(b["backend_and_tmux_share_backend_mount_namespace"])

    def test_controller_backend_distinct_mount_namespaces(self):
        self.assertTrue(self.latest["controller"]["actual_distinct_mount_namespaces"])
        self.assertTrue(self.latest["controller"]["controller_container_inspected"])
        self.assertTrue(self.latest["backend"]["backend_container_inspected"])

    def test_backend_cleanup_real_executor_close_absent_tmux(self):
        c=self.latest["backend_cleanup"]
        self.assertTrue(c["actual_executor_close"])
        self.assertTrue(c["owned_tmux_server_absent"])
        self.assertEqual(c["backend_process_exit_code"],0)

    def test_both_exact_owned_containers_removed(self):
        self.assertTrue(self.latest["container_removal"]["controller"])
        self.assertTrue(self.latest["container_removal"]["backend"])

    def test_no_tool_commands_model_requests_or_live_app(self):
        d=self.latest
        self.assertTrue(d["all_inference_and_tool_execution_zero"])
        self.assertEqual(d["application_admission"],"BLOCKED")
        self.assertFalse(d["ready_for_unattended_coding"])

    def test_raw_logs_exact_sha_match(self):
        d=self.latest
        self.assertEqual(sha((NATIVE/"attempt-02-controller.log").read_bytes()),
                         d["controller"]["controller_log_sha256"])
        self.assertEqual(sha((NATIVE/"attempt-02-backend.log").read_bytes()),
                         d["backend_cleanup"]["backend_log_sha256"])

    def test_earlier_narrower_manifest_pass_retained(self):
        d=self.first
        self.assertEqual(d["result"],RESULT)
        self.assertTrue(all(d["container_removal"].values()))
        self.assertEqual(d["source_sha256"]["isolated_terminal_initializer.py"],
                         WORKER_SHA)
        self.assertNotEqual(d["source_sha256"]["isolated-terminal-source-contract-20261120.json"],
                            MANIFEST_SHA)

    def test_actual_controller_and_backend_report_distinct_namespaces(self):
        c_log=(NATIVE/"attempt-02-controller.log").read_bytes()
        b_log=(NATIVE/"attempt-02-backend.log").read_bytes()
        def values(raw):
            return [json.loads(line) for line in raw.splitlines()
                    if line.startswith(b'{"') and b'"milestone":"SAT-B01m2f-f-g"' in line]
        c=values(c_log)
        b=values(b_log)
        self.assertEqual(len(c),1)
        self.assertEqual(len(b),2)
        ctrl=c[0]["checks"]["controller_mount_namespace"]
        back=b[0]["checks"]["backend_mount_namespace"]
        tmux=b[0]["checks"]["tmux_server_mount_namespace"]
        self.assertNotEqual(ctrl,back)
        self.assertEqual(back,tmux)
        self.assertEqual(c[0]["checks"]["injected_executor_action_calls"],0)

if __name__=="__main__":
    unittest.main()
