"""Offline evidence/guard regressions for SAT-B01m2d exact tool map.

No actual installed OpenHands runtime, tool action, tmux process, agent run
or model inference is started by these tests.
"""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROBE = HERE / "owned_toolmap_probe.py"
POLICY = HERE / "owned_tmux_cleanup.py"
GATE = HERE / "owned_tmux_cleanup_native_probe.py"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

class SourcePolicyTests(unittest.TestCase):
    def test_fixed_source_files_compile_without_importing_sdk(self):
        for file in (PROBE, POLICY, GATE):
            ast.parse(file.read_bytes(), filename=str(file))

    def test_no_user_message_or_agent_step_call(self):
        tree = ast.parse(PROBE.read_bytes())
        actual = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Attribute):
                    actual.append(func.attr)
        for forbidden in ("send_message", "step", "arun", "execute",
                          "execute_tool", "run", "astep"):
            self.assertNotIn(forbidden, actual)
        self.assertEqual(actual.count("_ensure_agent_ready"), 1)

    def test_exact_two_named_tools_accepted_only(self):
        content = PROBE.read_text("utf-8")
        self.assertIn('map_names==["finish","terminal"]', content)
        self.assertIn('type(t).__name__=="TerminalTool"', content)
        self.assertIn('type(f).__name__=="FinishTool"', content)
        self.assertIn('"tool_count":len(map_names)', content)
        self.assertIn('"model_requests":0', content)
        self.assertIn('"sdk_tool_actions":0', content)
        self.assertIn('"runtime_admission":"BLOCKED"', content)

    def test_public_inputs_have_exact_hashes(self):
        assets = {
            "offline-pilot-candidate-20261120.json": ROOT / "agent-canvas/offline-pilot-candidate-20261120.json",
            "first-message-source-contract-20261120.json": HERE / "first-message-source-contract-20261120.json",
            "terminal-backend-source-contract-20261120.json": HERE / "terminal-backend-source-contract-20261120.json",
            "owned_tmux_cleanup.py": POLICY,
            "owned_tmux_cleanup_native_probe.py": GATE,
        }
        spec=importlib.util.spec_from_file_location("owned_toolmap_probe", PROBE)
        self.assertIsNotNone(spec)
        module=importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=module
        spec.loader.exec_module(module)
        self.assertEqual(set(module.PINS),set(assets))
        for name,file in assets.items():
            with self.subTest(name=name):
                self.assertEqual(sha(file.read_bytes()),module.PINS[name])

    def test_agent_init_requires_exact_readback_and_cleanup(self):
        source=PROBE.read_text("utf-8")
        self.assertIn("policy.capture_owned_pool(t.executor)",source)
        self.assertIn("policy.close_owned_pool(handle)",source)
        self.assertIn('gate.owned_handle=handle',source)
        self.assertIn("not any(type(e).__name__==\"MessageEvent\"",source)
        self.assertIn('conversation.close()',source)
        self.assertIn('cleanup_done=outcome["owned_recovery_qualified"]',source)

    def test_installed_sdk_wrappers_latch_ambient_failures(self):
        source=PROBE.read_text("utf-8")
        self.assertIn("except BaseException:",source)
        self.assertIn("ambient_errors+=1",source)
        self.assertIn("and ambient_errors==0",source)
        self.assertIn("orig_ambient(work_dir=work_dir",source)
        self.assertIn("orig_agents(work_dir,cipher=cipher)",source)

    def test_only_fresh_fixture_tools_are_qualified(self):
        source=PROBE.read_text("utf-8")
        for flag in ('"server_message_run_false_qualified":False',
                     '"compiled_canvas_qualified":False',
                     '"normal_interpreter_shutdown_qualified":False',
                     '"ready_for_unattended_coding":False'):
            self.assertIn(flag,source)

class NativeToolmapEvidenceTests(unittest.TestCase):
    def test_native_toolmap_receipt_exact_source_and_cleanup(self):
        folder = ROOT / ".state/b01m2d-toolmap"
        receipt = folder / "attempt-01.json"
        data=json.loads(receipt.read_bytes())
        self.assertEqual(data["exit_code"],0)
        self.assertTrue(data["container_absent"])
        self.assertEqual(data["probe_sha256"],sha(PROBE.read_bytes()))
        self.assertEqual(data["raw_log_sha256"],sha((folder/"attempt-01.log").read_bytes()))
        result=data["probe_result"]
        self.assertEqual(result["result"],"REAL_AGENT_TOOLMAP_IN_OWNED_FIXTURE_QUALIFIED")
        self.assertEqual(result["effective_tool_names"],["finish","terminal"])
        self.assertEqual(result["tool_count"],2)
        self.assertEqual(result["real_ambient_discovery_calls"],1)
        self.assertEqual(result["real_file_agent_discovery_calls"],1)
        self.assertTrue(result["actual_tmux_session_created"])
        self.assertTrue(result["reusable_cleanup_qualified"])
        self.assertEqual(result["tmux_processes_and_sockets_remaining"],0)
        self.assertEqual(result["user_messages"],0)
        self.assertEqual(result["agent_runs"],0)
        self.assertEqual(result["sdk_tool_actions"],0)
        self.assertEqual(result["model_requests"],0)
        self.assertFalse(result["server_message_run_false_qualified"])
        self.assertEqual(result["runtime_admission"],"BLOCKED")
        self.assertFalse(result["ready_for_unattended_coding"])

    def test_prior_cleanup_policy_receipt_still_pinned(self):
        file=ROOT/".state/b01m2d-native/attempt-01.json"
        data=json.loads(file.read_bytes())
        self.assertEqual(data["exit_code"],0)
        self.assertTrue(data["container_absent"])
        self.assertEqual(data["probe_sha256"],sha(GATE.read_bytes()))
        self.assertEqual(data["probe_result"]["reusable_cleanup_policy_sha256"],
                         sha(POLICY.read_bytes()))

    def test_public_model_and_tool_execution_not_proven(self):
        data=json.loads((ROOT/".state/b01m2d-toolmap/attempt-01.json").read_bytes())
        actual=data["probe_result"]
        for k in ("agent_runs","sdk_tool_actions","model_requests","user_messages"):
            self.assertEqual(actual[k],0)

if __name__=="__main__":
    unittest.main()
