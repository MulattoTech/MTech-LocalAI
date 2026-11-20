"""SAT-B01m2f bounded started EventService and owned lease regression tests.

No installed OpenHands module, Git command, tmux process, model, or user
message is executed by this offline test module. Native evidence is read-only.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "satelligence"
PROBE = HERE / "started_event_service_probe.py"
CONTRACT = HERE / "started-event-service-source-contract-20261120.json"
STAGED = ROOT / ".state/b01m2f-public-source"
NATIVE = ROOT / ".state/b01m2f-started"

spec = importlib.util.spec_from_file_location("started_event_service_probe", PROBE)
assert spec is not None and spec.loader is not None
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class StartedServiceSourceTests(unittest.TestCase):
    def test_fixed_contract_identity(self):
        raw=CONTRACT.read_bytes()
        self.assertEqual(sha(raw),"e7e0120e3171a4feecf6b699f1d310dbfb6016658759fe1f06fb3528c1bba1b3")
        m=json.loads(raw)
        self.assertEqual(m["parent_commit"],"f6d0137ed561ff7c0c164b3c0c29ed1100f4f5c2")
        self.assertEqual(m["lease_ttl_seconds"],60)
        self.assertEqual(len(m["files"]),5)
        self.assertFalse(m["model_requests_allowed"])
        self.assertFalse(m["tool_execution_allowed"])
        self.assertFalse(m["agent_runs_allowed"])
        self.assertEqual(m["application_admission"],"BLOCKED")

    def test_five_exact_installed_sources_verified(self):
        items=json.loads(CONTRACT.read_bytes())["files"]
        for item in items:
            filename=item["path"].split("/site-packages/",1)[1].replace("/","__")
            with self.subTest(filename=filename):
                p=STAGED/filename
                raw=p.read_bytes()
                self.assertEqual(len(raw),item["bytes"])
                self.assertEqual(sha(raw),item["sha256"])
                ast.parse(raw,filename=filename)

    def test_pinned_git_binary_matches_previous_contract(self):
        m=json.loads(CONTRACT.read_bytes())
        self.assertEqual(m["git_binary"]["path"],"/usr/bin/git")
        self.assertEqual(m["git_binary"]["bytes"],4082768)
        self.assertEqual(m["git_binary"]["sha256"],
                         "356db14e102d68a1a37d8a1ac577dfd678d45d46e92f468bef8b7154e7bfdc60")
        self.assertEqual(sha((STAGED/"git-binary").read_bytes()),m["git_binary"]["sha256"])

    def test_repo_metadata_contains_no_commits_remotes_or_hooks(self):
        data=json.loads(CONTRACT.read_bytes())["git_repo_precondition"]
        files=data["synthetic_git_files"]
        self.assertEqual(set(files),{".git/HEAD",".git/config"})
        self.assertIn("refs/heads/pilot",files[".git/HEAD"])
        self.assertNotIn("remote",files[".git/config"])
        self.assertEqual(data["only_git_command_allowed"],["git","rev-parse","--git-dir"])

    def test_actual_start_and_run_false_source_paths_are_present(self):
        code=PROBE.read_text("utf-8")
        self.assertIn("await service.start()",code)
        self.assertIn("await service.send_message(message,run=False)",code)
        self.assertIn("await service.close()",code)
        self.assertIn("EventService.run=refuse_run",code)
        self.assertIn("EventService.run=original_run",code)
        self.assertIn("lease_ttl_seconds=60",code)
        self.assertIn('service._lease_generation==1',code)
        self.assertIn('lease_released=service_closed and not lease_file.exists()',code)
        self.assertNotIn("await service.run(",code)
        self.assertNotIn("send_message(message,run=True)",code)

    def test_source_uses_a_separate_persistent_event_log(self):
        code=PROBE.read_text("utf-8")
        self.assertIn('fresh=EventLog(LocalFileStore(str(disk)),dir_path="events")',code)
        self.assertIn('cold[0].id==user[0].id',code)
        self.assertIn('cold_event_readback=True',code)
        self.assertIn('with service._write_guard():',code)

    def test_source_blocks_live_inference_and_deployment(self):
        code=PROBE.read_text("utf-8")
        for clause in ('"model_requests":0','"sdk_tool_actions":0',
                       '"runtime_admission":"BLOCKED"',
                       '"ready_for_unattended_coding":False',
                       '"compiled_canvas_qualified":False',
                       '"http_request_qualified":False'):
            self.assertIn(clause,code)

    def test_source_parses_without_importing_openhands(self):
        ast.parse(PROBE.read_bytes(),filename=str(PROBE))
        funcs=[node for node in ast.walk(ast.parse(PROBE.read_bytes()))
               if isinstance(node,ast.FunctionDef)]
        names={f.name for f in funcs}
        self.assertIn("_audited_self_pipe_or_previous",names)
        self.assertIn("verify_inputs",names)
        self.assertIn("perform",names)

    def test_effective_tool_map_remains_strict(self):
        source=PROBE.read_text("utf-8")
        self.assertIn('map_names==["finish","terminal"]',source)
        self.assertIn('type(tools["finish"]).__name__=="FinishTool"',source)
        self.assertIn('type(tools["terminal"]).__name__=="TerminalTool"',source)
        self.assertIn('cleanup_done=result["owned_recovery_qualified"]',source)

    def test_event_service_real_lease_and_git_validation_sources(self):
        server=(STAGED/"openhands__agent_server__event_service.py").read_text()
        lease=(STAGED/"openhands__agent_server__conversation_lease.py").read_text()
        self.assertIn("lease_claim = self._lease.claim()",server)
        self.assertIn("self._lease.release(self._lease_generation)",server)
        self.assertIn("self._ensure_workspace_is_git_repo(working_dir)",server)
        self.assertIn("def guarded_write",lease)
        self.assertIn("def claim",lease)
        self.assertIn("def release",lease)


class AuditBoundaryTests(unittest.TestCase):
    def setUp(self):
        probe.git_process_calls=0
        probe.git_spawn_calls=0
        probe.git_rejection_shape=None
        probe.eventloop_socket_count=0
        probe.eventloop_sockets.clear()

    def test_wrong_git_arguments_are_denied(self):
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with self.assertRaisesRegex(RuntimeError,"DENIED"):
            probe._audited_self_pipe_or_previous(
                "subprocess.Popen",("git",["git","fetch"],Path("/tmp"),None),gate)
        self.assertEqual(probe.git_process_calls,0)

    def test_git_init_is_not_allowed(self):
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with self.assertRaises(RuntimeError):
            probe._audited_self_pipe_or_previous(
                "subprocess.Popen",
                ("git",["git","init"],probe.WORKSPACE,None),gate)
        self.assertEqual(probe.git_process_calls,0)

    def test_arbitrary_spawn_is_denied(self):
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with self.assertRaises(RuntimeError):
            probe._audited_self_pipe_or_previous(
                "os.posix_spawn",("/bin/sh",["sh"],None),gate)
        self.assertEqual(probe.git_spawn_calls,0)

    def test_no_duplicate_git_spawn(self):
        probe.git_process_calls=1
        probe.git_spawn_calls=1
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with self.assertRaises(RuntimeError):
            probe._audited_self_pipe_or_previous(
                "os.posix_spawn",("/usr/bin/git",["git","rev-parse","--git-dir"],None),gate)

    def test_outbound_network_denied_by_inherited_guard(self):
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with self.assertRaises(RuntimeError):
            probe._audited_self_pipe_or_previous(
                "socket.connect",(object(),("127.0.0.1",8080)),gate)

    @unittest.skipUnless(hasattr(socket,"AF_UNIX"),"AF_UNIX unavailable on Windows Python")
    def test_only_two_owned_eventloop_selfpipe_sockets(self):
        gate=mock.Mock()
        with mock.patch.object(probe,"_eventloop_self_pipe_caller",return_value=True):
            for _ in range(2):
                probe._audited_self_pipe_or_previous(
                    "socket.__new__",(object(),socket.AF_UNIX,socket.SOCK_STREAM,0),gate)
        self.assertEqual(probe.eventloop_socket_count,2)
        gate.audit.assert_not_called()


class NativeReceiptTests(unittest.TestCase):
    def test_real_started_service_and_lease_release_passed(self):
        f=NATIVE/"attempt-06.json"
        record=json.loads(f.read_bytes())
        self.assertEqual(record["exit_code"],0)
        self.assertTrue(record["container_absent"])
        self.assertEqual(record["probe_sha256"],sha(PROBE.read_bytes()))
        self.assertEqual(record["raw_log_sha256"],
                         sha((NATIVE/"attempt-06.log").read_bytes()))
        p=record["probe_result"]
        self.assertEqual(p["result"],"REAL_STARTED_EVENT_SERVICE_LEASE_NO_RUN_QUALIFIED")
        for key in ("real_event_service_start_observed","owned_lease_claimed",
                    "owned_lease_released","server_service_closed",
                    "event_log_independent_disk_readback",
                    "server_message_run_false_qualified","reusable_cleanup_qualified"):
            self.assertTrue(p[key],key)
        self.assertEqual(p["effective_tool_names"],["finish","terminal"])
        self.assertEqual(p["tool_count"],2)
        self.assertEqual(p["user_messages"],1)
        self.assertEqual(p["git_validation_subprocess_calls"],1)
        self.assertEqual(p["git_validation_posix_spawn_calls"],0)
        self.assertEqual(p["bounded_asyncio_self_pipe_sockets_created_and_closed"],2)
        self.assertEqual(p["server_run_branch_calls"],0)
        self.assertEqual(p["agent_runs"],0)
        self.assertEqual(p["sdk_tool_actions"],0)
        self.assertEqual(p["model_requests"],0)
        self.assertEqual(p["tmux_processes_and_sockets_remaining"],0)
        self.assertFalse(p["http_request_qualified"])
        self.assertEqual(p["runtime_admission"],"BLOCKED")

    def test_five_negative_trials_retained_and_cleaned(self):
        for number in range(1,6):
            with self.subTest(attempt=number):
                p=NATIVE/f"attempt-{number:02d}.json"
                record=json.loads(p.read_bytes())
                self.assertNotEqual(record["exit_code"],0)
                self.assertTrue(record["container_absent"])
                self.assertEqual(record["raw_log_sha256"],
                                 sha((NATIVE/f"attempt-{number:02d}.log").read_bytes()))
                self.assertEqual(record["runtime_admission"],"BLOCKED")


if __name__=="__main__":
    unittest.main()
