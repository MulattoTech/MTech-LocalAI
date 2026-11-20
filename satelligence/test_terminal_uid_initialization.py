"""SAT-B01m2f-f-f offline real TerminalTool initialization UID/mount checks.

All tests are source/receipt-only. They do NOT import OpenHands on the
Windows host, start a terminal server, run a user command, send a model
request, start Docker or alter any production configuration.
"""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/"satelligence"
PROBE=HERE/"terminal_uid_probe.py"
MANIFEST=HERE/"terminal-uid-source-contract-20261120.json"
SNAPSHOT=ROOT/".state/b01m2f-f-f-terminal-source"
NATIVE=ROOT/".state/b01m2f-f-f-native"

SHA_PROBE="b0cf1dd716c3ff9ad5eeb3b3529ed4e594bc2c93c844db1bba9089803b257cc7"
SHA_MANIFEST="8c69e3a7a79996db638701fea7910673a607e95a4f656ecd2f51ca3e18fda6b2"
SHA_TERMINAL_PARENT="1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9"
IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()

class Source(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads(MANIFEST.read_bytes())
    def test_probe_exact_hash_and_AST(self):
        self.assertEqual(sha(PROBE.read_bytes()),SHA_PROBE)
        ast.parse(PROBE.read_bytes())

    def test_source_manifest_exact_hash(self):
        self.assertEqual(sha(MANIFEST.read_bytes()),SHA_MANIFEST)

    def test_parent_and_image_identity(self):
        m=self.manifest
        self.assertEqual(m["parent_commit"],"23ee53107d2f52c1288ae1071c6d2ea4bc857c66")
        self.assertEqual(m["image_id"],IMAGE)
        self.assertEqual(m["original_terminal_contract_sha256"],SHA_TERMINAL_PARENT)

    def test_source_manifest_preserves_security_boundary(self):
        m=self.manifest
        self.assertFalse(m["SDK_tool_execution_allowed"])
        self.assertFalse(m["model_requests_allowed"])
        self.assertFalse(m["agent_runs_allowed"])
        self.assertFalse(m["tool_UID_separation_qualified"])
        self.assertFalse(m["full_AgentServerApp_two_instances_qualified"])
        self.assertEqual(m["application_admission"],"BLOCKED")
        self.assertFalse(m["ready_for_unattended_coding"])

    def test_all_ten_installed_sources_pinned_byte_exact(self):
        self.assertEqual(len(self.manifest["files"]),10)
        for source in self.manifest["files"]:
            name=source["path"].split("/site-packages/",1)[1].replace("/","__")
            with self.subTest(file=name):
                content=(SNAPSHOT/name).read_bytes()
                self.assertEqual(len(content),source["bytes"])
                self.assertEqual(sha(content),source["sha256"])
                ast.parse(content)

    def test_original_parent_terminal_source_contract_unchanged(self):
        original=HERE/"terminal-backend-source-contract-20261120.json"
        self.assertEqual(sha(original.read_bytes()),SHA_TERMINAL_PARENT)
        self.assertEqual(len(json.loads(original.read_bytes())["files"]),10)

    def test_real_installed_TerminalTool_create_constructs_executor_in_process(self):
        source=(SNAPSHOT/"openhands__tools__terminal__definition.py").read_text(encoding="utf-8")
        self.assertIn("working_dir = conv_state.workspace.working_dir",source)
        self.assertIn("executor = TerminalExecutor(",source)
        self.assertIn("return [",source)
        self.assertIn("executor=executor,",source)

    def test_no_separate_uid_or_container_parameter_in_tool_creation(self):
        source=(SNAPSHOT/"openhands__tools__terminal__definition.py").read_text(encoding="utf-8")
        tree=ast.parse(source)
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef)
                 and n.name=="TerminalTool")
        create=next(n for n in cls.body if isinstance(n,ast.FunctionDef)
                    and n.name=="create")
        args={a.arg for a in [*create.args.args,*create.args.kwonlyargs]}
        self.assertIn("username",args)
        self.assertIn("terminal_type",args)
        self.assertNotIn("container_uid",args)
        self.assertNotIn("run_as_uid",args)
        self.assertNotIn("namespace",args)

    def test_real_terminal_executor_uses_same_process_pool(self):
        source=(SNAPSHOT/"openhands__tools__terminal__impl.py").read_text(encoding="utf-8")
        self.assertIn("self._pool = TmuxPanePool(",source)
        self.assertIn("self._pool.initialize()",source)
        self.assertIn("self._session = create_terminal_session(",source)

    def test_real_tmux_factory_starts_under_current_process(self):
        source=(SNAPSHOT/"openhands__tools__terminal__terminal__tmux_terminal.py").read_text(encoding="utf-8")
        self.assertIn('os.getuid()',source)
        self.assertIn("libtmux.Server(",source)
        self.assertIn("server.new_session(",source)
        self.assertIn('if self.username in ["root", "openhands"]:',source)

    def test_pool_initializes_without_any_command_pane(self):
        s=(SNAPSHOT/"openhands__tools__terminal__terminal__tmux_pane_pool.py").read_text(encoding="utf-8")
        self.assertIn("panes are lazily added on checkout",s)
        self.assertIn("self._server, self._session = _new_owned_session(",s)

    def test_probe_calls_tool_create_with_synthetic_interface(self):
        s=PROBE.read_text(encoding="utf-8")
        self.assertIn("conv=SimpleNamespace(",s)
        self.assertIn("created=TerminalTool.create(",s)
        self.assertIn('terminal_type="tmux"',s)
        self.assertIn("type(executor) is TerminalExecutor",s)
        self.assertIn("type(pool) is TmuxPanePool",s)

    def test_probe_never_executes_terminal_action(self):
        s=PROBE.read_text(encoding="utf-8")
        for unsafe in ("executor.execute(", "tool.execute(", "TerminalAction(",
                       "send_message(", "os.system(", "subprocess.run(",
                       "Popen(", "docker run", "shell=True"):
            with self.subTest(unsafe=unsafe):self.assertNotIn(unsafe,s)
        self.assertIn('"sdk_terminal_action_execute_calls":0',s)
        self.assertIn('"user_shell_commands":0',s)

    def test_probe_process_uid_and_mount_namespace_verified(self):
        s=PROBE.read_text(encoding="utf-8")
        self.assertIn('os.readlink(directory/"ns/mnt")',s)
        self.assertIn('if "tmux" not in data["name"].lower():continue',s)
        self.assertIn('detected["mount_namespace"]==self_process["mount_namespace"]',s)
        self.assertIn('detected["gid"][:2]==[EXPECTED_UID,EXPECTED_UID]',s)

    def test_probe_requires_exact_single_owned_tmux_server(self):
        s=PROBE.read_text(encoding="utf-8")
        self.assertIn('require(len(candidates)==1,"OWNED_TMUX_SERVER_PROCESS_NOT_UNIQUE")',s)
        self.assertIn('"observed_tmux_server_processes":len(candidates)',s)

    def test_probe_cleans_up_exact_owned_server_without_PID_kill(self):
        s=PROBE.read_text(encoding="utf-8")
        self.assertIn("executor.close()",s)
        self.assertIn("OWNED_TMUX_SERVER_REMAINS_AFTER_SDK_CLOSE",s)
        self.assertIn("server.cmd(\"kill-server\")",s)
        self.assertNotIn("os.kill(",s)
        self.assertNotIn("killall",s)

    def test_source_identity_checked_before_tool_creation(self):
        s=PROBE.read_text(encoding="utf-8")
        self.assertIn('sha(path.read_bytes())==f["sha256"]',s)
        self.assertIn('path.stat().st_size==f["bytes"]',s)
        self.assertIn("NATIVE_SOURCE_OR_SECURITY_MANIFEST_CHANGED",s)

    def test_bounded_probe_has_timeout_and_no_docker_socket(self):
        s=PROBE.read_text(encoding="utf-8")
        self.assertIn("signal.alarm(55)",s)
        self.assertIn('not Path("/var/run/docker.sock").exists()',s)
        self.assertIn('"application_admission":"BLOCKED"',s)

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.latest=json.loads((NATIVE/"attempt-03.json").read_bytes())
        cls.value=cls.latest["native_result"]

    def test_native_receipt_and_current_source_match(self):
        self.assertEqual(self.latest["exit_code"],0)
        self.assertTrue(self.latest["owned_container_removed"])
        self.assertEqual(self.latest["probe_sha256"],SHA_PROBE)
        self.assertEqual(self.latest["manifest_sha256"],SHA_MANIFEST)
        self.assertEqual(self.latest["image_id"],IMAGE)
        self.assertEqual(self.latest["log_sha256"],
                         sha((NATIVE/"attempt-03.log").read_bytes()))

    def test_actual_terminal_tool_and_executor_constructed(self):
        self.assertEqual(self.value["result"],
          "REAL_TERMINAL_TOOL_INITIALIZATION_SHARES_CONTROLLER_UID_AND_MOUNT_NAMESPACE")
        for key in ("real_installed_TerminalTool_create_called",
                    "real_installed_TerminalExecutor_created",
                    "real_installed_TmuxPanePool_initialized",
                    "synthetic_conversation_state_interface_only"):
            with self.subTest(key=key):self.assertTrue(self.value[key])

    def test_real_backend_uid_equals_controller(self):
        self.assertEqual(self.value["controller_uid"],10001)
        self.assertEqual(self.value["terminal_backend_uid"],10001)
        self.assertFalse(self.value["terminal_backend_distinct_UID"])

    def test_real_backend_mount_namespace_equals_controller(self):
        self.assertTrue(self.value["controller_mount_namespace_equals_tmux_server"])
        self.assertFalse(self.value["terminal_backend_distinct_mount_namespace"])
        self.assertEqual(self.value["observed_tmux_server_processes"],1)

    def test_no_command_pane_or_user_terminal_action(self):
        self.assertTrue(self.value["tmux_pool_no_command_panes_created"])
        self.assertEqual(self.value["sdk_terminal_action_execute_calls"],0)
        self.assertEqual(self.value["user_shell_commands"],0)

    def test_cleanup_owned_terminal_server_absent(self):
        self.assertTrue(self.value["cleanup"]["real_executor_close_invoked"])
        self.assertTrue(self.value["cleanup"]["owned_tmux_server_absent_after_close"])

    def test_native_does_not_qualify_live_UID_separation(self):
        self.assertFalse(self.value["live_tool_UID_isolation_qualified"])
        self.assertFalse(self.value["two_real_AgentServerApp_processes_qualified"])
        self.assertFalse(self.value["ready_for_unattended_coding"])
        self.assertEqual(self.value["application_admission"],"BLOCKED")

    def test_zero_model_tool_and_agent_execution(self):
        self.assertEqual(self.value["model_requests"],0)
        self.assertEqual(self.value["sdk_tool_actions"],0)
        self.assertEqual(self.value["agent_runs"],0)

    def test_initial_two_attempts_still_refused(self):
        first=json.loads((NATIVE/"attempt-01.json").read_bytes())
        second=json.loads((NATIVE/"attempt-02.json").read_bytes())
        self.assertEqual(first["exit_code"],124)
        self.assertIsNone(first["native_result"])
        self.assertTrue(first["owned_container_removed"])
        self.assertEqual(second["exit_code"],4)
        self.assertEqual(second["native_result"]["error_type"],"DeprecatedError")
        self.assertTrue(second["owned_container_removed"])
        self.assertEqual(first["log_sha256"],sha((NATIVE/"attempt-01.log").read_bytes()))
        self.assertEqual(second["log_sha256"],sha((NATIVE/"attempt-02.log").read_bytes()))

if __name__=="__main__":
    unittest.main()
