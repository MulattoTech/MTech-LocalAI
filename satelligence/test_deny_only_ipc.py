"""SAT-B01m2f-f-h source-bound deny-only authenticated Unix IPC tests.

Source-only and read-only native receipt checks. Never starts Docker,
the installed OpenHands SDK, a terminal action, a model, or any socket.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WORKER=HERE/"deny_only_ipc_worker.py"
CONTRACT=HERE/"deny-only-ipc-source-contract-20261120.json"
NATIVE=ROOT/".state/b01m2f-f-h-native"
PARENT=HERE/"isolated-terminal-source-contract-20261120.json"
SOURCE_SHA="70875ea20478b62dc92bd152687cafc3819c919c1ca80cda9ee97f859947deaf"
MANIFEST_SHA="0a1bae8c35f97e5eb42c93e475e8afa90b992301992e5ec3a725c240b6c40a56"
PREVIOUS_SHA="4c9da1e3b1e7f2f1a3f4e0cdbd1d6d3fa059359d74ceb288a00d66a0a2434a03"
RESULT="REAL_TERMINAL_INJECTION_AUTHENTICATED_UNIX_PEERCRED_DENY_ONLY_HANDSHAKE_QUALIFIED"

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def native(n:int)->dict:
    return json.loads((NATIVE/f"attempt-{n:02d}.json").read_bytes())

def logs(n:int,role:str)->list[dict]:
    file=NATIVE/f"attempt-{n:02d}-{role}.log"
    return [json.loads(line) for line in file.read_bytes().splitlines()
            if line.startswith(b'{"') and b'"milestone":"SAT-B01m2f-f-h"' in line]

spec=importlib.util.spec_from_file_location("sat_b01m2f_h_pure_worker",WORKER)
assert spec is not None and spec.loader is not None
POLICY=importlib.util.module_from_spec(spec)
spec.loader.exec_module(POLICY)

class SourceAndManifest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m=json.loads(CONTRACT.read_bytes())

    def test_worker_exact_sha_and_ast(self):
        self.assertEqual(sha(WORKER.read_bytes()),SOURCE_SHA)
        ast.parse(WORKER.read_bytes())

    def test_source_manifest_exact_sha(self):
        self.assertEqual(sha(CONTRACT.read_bytes()),MANIFEST_SHA)

    def test_parent_and_image_pinned(self):
        self.assertEqual(self.m["parent_commit"],
                         "141e2e9f6219b2264a9d15cd6fbc505da16d8712")
        self.assertEqual(self.m["image_id"],
          "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertEqual(self.m["worker_sha256"],SOURCE_SHA)
        self.assertEqual(self.m["worker_bytes"],WORKER.stat().st_size)

    def test_original_installed_terminal_contract_preserved(self):
        self.assertEqual(sha(PARENT.read_bytes()),PREVIOUS_SHA)
        self.assertEqual(self.m["prior_terminal_boundary_source_contract_sha256"],
                         PREVIOUS_SHA)

    def test_exact_twelve_installed_sources_pinned_from_prior(self):
        prev=json.loads(PARENT.read_bytes())
        self.assertEqual(len(self.m["installed_source_files"]),12)
        self.assertEqual(self.m["installed_source_files"],prev["installed_source_files"])

    def test_fixed_uid_and_group_identities(self):
        self.assertEqual(self.m["controller_uid"],10001)
        self.assertEqual(self.m["backend_uid"],10002)
        self.assertEqual(self.m["outsider_uid"],10003)
        self.assertEqual(self.m["ipc_group_gid"],10003)

    def test_protocol_and_limits_are_exact(self):
        self.assertEqual(self.m["protocol"],"SAT-B01m2f-f-h/1")
        self.assertEqual(self.m["transport"],
                         "AF_UNIX_filesystem_on_new_named_disposable_volume")
        self.assertEqual(self.m["request_max_bytes"],192)
        self.assertEqual(self.m["fresh_client_nonce_hex_chars"],32)
        self.assertEqual(self.m["total_expected_connections"],5)
        self.assertEqual(self.m["backend_socket_parent_mode_oct"],"0710")
        self.assertEqual(self.m["backend_socket_mode_oct"],"0660")

    def test_admission_and_tool_and_model_all_blocked(self):
        self.assertFalse(self.m["SDK_terminal_actions_allowed"])
        self.assertFalse(self.m["model_requests_allowed"])
        self.assertFalse(self.m["agent_runs_allowed"])
        self.assertFalse(self.m["actual_remote_terminal_action_transport_implemented"])
        self.assertFalse(self.m["live_isolation_deployed"])
        self.assertFalse(self.m["full_AgentServerApp_two_instances_qualified"])
        self.assertEqual(self.m["application_admission"],"BLOCKED")

    def test_unix_peer_credentials_both_directions(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('socket.SO_PEERCRED',s)
        self.assertIn('sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED',s)
        self.assertIn('uid==BACKEND_UID and gid==IPC_GID',s)
        self.assertIn('uid!=OWNER_UID or gid!=IPC_GID',s)

    def test_client_nonce_replayed_only_once(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('n=secrets.token_hex(16)',s)
        self.assertIn('if req_nonce in seen:',s)
        self.assertIn('status="REPLAY_REFUSED"',s)
        self.assertIn('seen.add(req_nonce)',s)

    def test_reject_action_shaped_payload_and_extra_fields(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('set(doc)=={"protocol","op","nonce"}',s)
        self.assertIn('doc["op"]=="HELLO"',s)
        self.assertIn('"op":"ACTION"',s)
        self.assertIn('"payload_type":"forbidden"',s)
        self.assertIn('status="SCHEMA_REFUSED"',s)

    def test_reject_oversized_unauthorized_request(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('MAX_REQUEST=192',s)
        self.assertIn('len(raw)>MAX_REQUEST',s)
        self.assertIn('status="SIZE_REFUSED"',s)
        self.assertIn('status="PEER_UID_REFUSED"',s)

    def test_private_socket_path_and_access_mode(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('IPC.mkdir(mode=0o710)',s)
        self.assertIn('SOCK.chmod(0o660)',s)
        self.assertIn('stat.S_ISSOCK(f.st_mode)',s)
        self.assertIn('not Path("/var/run/docker.sock").exists()',s)

    def test_no_remote_public_listener(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)',s)
        self.assertIn('listener.bind(str(SOCK))',s)
        self.assertNotIn("socket.AF_INET",s)
        self.assertNotIn("socket.AF_INET6",s)
        self.assertNotIn("0.0.0.0",s)
        self.assertNotIn("http://",s)

    def test_denial_only_successful_operation(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('DENY="DENY_ALL_ACTIONS"',s)
        self.assertIn('"actions_allowed":False',s)
        self.assertIn('counts={"DENY_ALL_ACTIONS":0',s)
        self.assertIn('check(all(value==1 for value in counts.values())',s)

    def test_no_unsafe_terminal_action_route(self):
        s=WORKER.read_text("utf-8")
        for pattern in ("TerminalAction(", "executor.execute(", "tool.execute(",
                        "os.system(", "subprocess.Popen(", "subprocess.run(",
                        "shell=True","docker run"):
            with self.subTest(pattern=pattern):
                self.assertNotIn(pattern,s)

    def test_actual_tool_injection_and_real_idle_terminal_executor(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('class DenyOnlyHandshakeExecutor(ToolExecutor):',s)
        self.assertIn('tools=TerminalTool.create(',s)
        self.assertIn('executor=deny,username=None,terminal_type="tmux"',s)
        self.assertIn('executor=TerminalExecutor(working_dir=str(work)',s)
        self.assertIn('type(pool) is TmuxPanePool',s)
        self.assertIn('len(pool._all_panes)==0',s)

    def test_fixed_roles_and_timeout_budgets(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('listener.settimeout(18.0)',s)
        self.assertIn('client.settimeout(4.0)',s)
        self.assertIn('conn.settimeout(4.0)',s)
        self.assertIn('time.monotonic()-start<30',s)
        self.assertEqual(POLICY.EXPECTED_CONNECTIONS,5)

class PurePolicy(unittest.TestCase):
    def test_hello_schema_contains_no_user_command(self):
        n="abcdef0123456789abcdef0123456789"
        msg=POLICY.hello(n)
        self.assertEqual(json.loads(msg),
           {"protocol":"SAT-B01m2f-f-h/1","op":"HELLO","nonce":n})
        self.assertNotIn(b"command",msg)
        self.assertNotIn(b"shell",msg)

    def test_hello_rejects_invalid_nonce_values(self):
        for n in ("", "A"*32, "0"*31, "0"*33, "g"*32, None,1234):
            with self.subTest(nonce=n):
                with self.assertRaises(RuntimeError):
                    POLICY.hello(n)

    def test_denial_message_and_protocol_fixed(self):
        self.assertEqual(POLICY.DENY,"DENY_ALL_ACTIONS")
        self.assertEqual(POLICY.PROTO,"SAT-B01m2f-f-h/1")
        self.assertEqual(POLICY.MAX_REQUEST,192)

    def test_role_identity_contract_fixed(self):
        self.assertEqual(POLICY.ROLES,{"controller":10001,"backend":10002,
                                      "backend-stop":10002,"outsider":10003})
        self.assertEqual(POLICY.IPC_GID,10003)

    def test_no_unexpected_temporary_file_path(self):
        self.assertEqual(POLICY.IPC.parent.name,"tmp")
        self.assertEqual(POLICY.IPC.name,"sat-b01m2f-f-h")
        self.assertEqual(POLICY.SOCK.name,"control.sock")

class NativeEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first=native(1)
        cls.latest=native(2)
        cls.d=cls.latest

    def test_both_attempts_pass_and_resources_removed(self):
        for n,d in ((1,self.first),(2,self.latest)):
            with self.subTest(attempt=n):
                self.assertEqual(d["result"],RESULT)
                self.assertTrue(all(d["resources_removed"].values()))
                self.assertTrue(d["created_ipc_volume"])
                self.assertEqual(d["application_admission"],"BLOCKED")

    def test_final_current_source_hashes(self):
        self.assertEqual(self.d["source_sha256"],{
          "deny_only_ipc_worker.py":SOURCE_SHA,
          "deny-only-ipc-source-contract-20261120.json":MANIFEST_SHA
        })

    def test_real_terminal_backend_is_idle(self):
        b=self.d["backend"]
        self.assertEqual(b["uid"],10002)
        self.assertTrue(b["actual_TerminalExecutor_initialized"])
        self.assertTrue(b["real_TmuxPanePool_zero_command_panes"])
        self.assertTrue(b["unix_socket_private_dir_0710"])

    def test_controller_actual_TerminalTool_with_deny_executor(self):
        c=self.d["controller"]
        self.assertEqual(c["uid"],10001)
        self.assertTrue(c["real_TerminalTool_injected_denial_only_executor"])
        self.assertFalse(c["local_backend_action_transport_connected"])

    def test_kernel_backend_peer_uid_and_client_fresh_nonce(self):
        c=self.d["controller"]
        self.assertTrue(c["kernel_authenticated_backend_peer"])
        self.assertTrue(c["fresh_nonce_matched"])

    def test_replay_action_schema_oversize_refused(self):
        c=self.d["controller"]
        self.assertTrue(c["replay_refused"])
        self.assertTrue(c["action_schema_refused"])
        self.assertTrue(c["oversized_message_refused"])

    def test_outsider_kernel_uid_refusal_and_socket_path_protection(self):
        c=self.d["outsider"]
        self.assertEqual(c["uid"],10003)
        self.assertTrue(c["unauthorized_peer_refused"])
        self.assertTrue(c["backend_socket_dir_not_writable_by_outsider"])

    def test_actual_distinct_controller_backend_mount_namespaces(self):
        self.assertNotEqual(self.d["controller"]["controller_mount_namespace"],
                            self.d["backend"]["mount_namespace"])

    def test_backend_observed_five_denials_and_idle_close(self):
        self.assertTrue(self.d["cleanup"]["five_connections_and_denials"])
        self.assertTrue(self.d["cleanup"]["real_TerminalExecutor_close_invoked"])
        self.assertEqual(self.d["cleanup"]["exact_owned_backend_exit_code"],0)

    def test_controller_and_backend_raw_logs_hash_verified(self):
        for role,key in (("controller","log_sha256"),("outsider","log_sha256")):
            with self.subTest(role=role):
                p=NATIVE/f"attempt-02-{role}.log"
                self.assertEqual(sha(p.read_bytes()),self.d[role][key])
        self.assertEqual(sha((NATIVE/"attempt-02-backend.log").read_bytes()),
                         self.d["cleanup"]["backend_log_sha256"])

    def test_backend_raw_log_all_five_statuses_exact(self):
        b=logs(2,"backend")
        self.assertEqual([x["status"] for x in b],
            ["idle-backend-unix-control-ready",
             "all-five-control-cases-refused-or-denied",
             "real-idle-terminal-backend-closed"])
        checks=b[1]["checks"]
        self.assertEqual(checks["total_connections"],5)
        for value in checks.values():
            self.assertIs(value,True) if type(value) is bool else None

    def test_controller_raw_log_contains_no_TerminalAction(self):
        c=logs(2,"controller")
        self.assertEqual(len(c),1)
        self.assertEqual(c[0]["status"],"authenticated-deny-only-handshake-verified")
        self.assertEqual(c[0]["TerminalAction_calls"],0)
        self.assertEqual(c[0]["sdk_tool_actions"],0)
        self.assertEqual(c[0]["user_shell_commands"],0)

    def test_prior_successful_receipt_distinct_no_source_drift(self):
        self.assertEqual(self.first["source_sha256"],self.latest["source_sha256"])
        self.assertNotEqual(
          sha((NATIVE/"attempt-01.json").read_bytes()),
          sha((NATIVE/"attempt-02.json").read_bytes()))
        self.assertEqual(self.first["controller"]["uid"],10001)

    def test_worker_output_no_model_or_agent_steps(self):
        for role in ("controller","backend","outsider"):
            for data in logs(2,role):
                self.assertEqual(data["sdk_tool_actions"],0)
                self.assertEqual(data["model_requests"],0)
                self.assertEqual(data["agent_runs"],0)
                self.assertFalse(data["actions_allowed"])
                self.assertFalse(data["live_transport_deployed"])

if __name__=="__main__":
    unittest.main()
