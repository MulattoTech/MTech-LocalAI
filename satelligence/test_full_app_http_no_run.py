"""SAT-B01m2f-c full AgentServerApp HTTP no-run regression (offline only)."""
from __future__ import annotations
import ast,hashlib,json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parent.parent
P=ROOT/"satelligence/full_app_http_no_run_probe.py"
N=ROOT/".state/b01m2f-c-native"
B=ROOT/".state/b01m2f-c-baseline"
H=lambda x:hashlib.sha256(x).hexdigest()
MATRIX=[["message_no_header",401],["message_wrong_header",401],
        ["message_cookie_only",401],["message_wrong_plus_cookie",401],
        ["message_valid_header",200]]

def record(n):return json.loads((N/f"attempt-{n:02d}.json").read_bytes())["report"]

class Source(unittest.TestCase):
 def test_source_hash_pinned(self):
  self.assertEqual(H(P.read_bytes()),"726be465e45b6f02f29f088e132a1525dc2d3be17b78b832400d4689f3c5f3d9")
  ast.parse(P.read_bytes())
 def test_original_contract_unchanged(self):
  f=ROOT/"satelligence/application-session-contract.json"
  self.assertEqual(H(f.read_bytes()),"b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad")
  self.assertEqual(len(json.loads(f.read_bytes())["files"]),73)
 def test_extra_contracts_pinned(self):
  for name,h,count in (
   ("http-route-source-contract-20261120.json","23c233d7429c28bb30aca367b3659e4b07212c7a8a3f7618e6363559ddb4d57f",7),
   ("server-message-source-contract-20261120.json","fb9aebed2ce6cdebce4e75a60c7ff8b0de7f79029d4b88b07bffcda004738e61",6),
   ("terminal-backend-source-contract-20261120.json","1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9",10)):
   with self.subTest(name=name):
    p=ROOT/"satelligence"/name
    self.assertEqual(H(p.read_bytes()),h)
    self.assertEqual(len(json.loads(p.read_bytes())["files"]),count)
 def test_entry_uses_safe_historical_alias(self):
  s=P.read_text("utf-8")
  self.assertIn('ENTRY_PATH = Path("/opt/pilot/application_session_probe.py")',s)
  self.assertIn("base._read_regular(ENTRY_PATH, 196608)",s)
  self.assertIn("if path == ENTRY_PATH else 131072",s)
 def test_no_run_only_payload(self):
  s=P.read_text("utf-8")
  self.assertIn('"role":"user","run":False',s)
  self.assertNotIn("send_message(message,run=True)",s)
  self.assertNotIn("uvicorn.run(",s)
 def test_guard_model_and_tool_denials_preserved(self):
  s=P.read_text("utf-8")
  self.assertIn("return super().profile(frame,event,arg)",s)
  self.assertIn("return super().audit(event,args)",s)
  self.assertIn('"send-keys","run-shell","source-file"',s)
  self.assertIn("NO_RUN_MODEL_OR_AGENT_EXECUTION_DENIED",s)
  self.assertIn("NO_RUN_UNQUALIFIED_PROCESS_SPAWN",s)
 def test_full_real_app_and_disk_event_checks(self):
  s=P.read_text("utf-8")
  self.assertIn('real_AgentServerApp_type',s)
  self.assertIn('real_ConversationService_lookup',s)
  self.assertIn('EventLog(LocalFileStore(str(root)),dir_path="events")',s)
  self.assertIn("matches[0].id==user[0].id",s)
 def test_qualification_only_after_all_pass(self):
  s=P.read_text("utf-8")
  self.assertIn('new_message.get("synthetic_user_messages_persisted") == 1',s)
  self.assertIn('new_message.get("model_requests") == 0',s)
  self.assertIn('new_message.get("sdk_tool_actions") == 0',s)
  self.assertIn('new_message.get("application_admission") == "BLOCKED"',s)
 def test_exact_owner_server_cleanup(self):
  s=P.read_text("utf-8")
  for token in ("server_obj.kill()","executor.close()","socket_file.unlink()",
                "after.st_ino==info.st_ino","sdk_only_shutdown_qualified"):
   self.assertIn(token,s)

class Native(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.a=record(8)["application"]
  cls.m=cls.a["controls"]["authenticated_message"]
 def test_native_source_and_log_identity(self):
  item=json.loads((N/"attempt-08.json").read_bytes())
  self.assertEqual(item["exit_code"],0)
  self.assertTrue(item["container_removed"])
  self.assertEqual(item["log_sha256"],H((N/"attempt-08.log").read_bytes()))
  self.assertEqual(H(P.read_bytes()),H((N/"input/application_session_probe.py").read_bytes()))
 def test_ten_real_lifecycle_stages_passed(self):
  self.assertEqual(len(self.a["stages"]),10)
  self.assertTrue(all(x["status"]=="PASS" for x in self.a["stages"]))
  self.assertTrue(self.a["qualifications"]["real_full_app_http_no_run_message_qualified"])
 def test_http_auth_matrix(self):
  self.assertEqual(self.m["http_status_matrix"],MATRIX)
  self.assertTrue(self.m["real_AgentServerApp_type"])
  self.assertTrue(self.m["real_ConversationService_lookup"])
  self.assertTrue(self.m["workspace_cookie_rejected"])
 def test_one_durable_synthetic_message(self):
  self.assertEqual(self.m["synthetic_user_messages_persisted"],1)
  self.assertTrue(self.m["independent_EventLog_disk_readback"])
 def test_zero_model_tool_run(self):
  self.assertEqual(self.m["model_requests"],0)
  self.assertEqual(self.m["sdk_tool_actions"],0)
  self.assertEqual(self.m["agent_runs"],0)
  self.assertEqual(self.m["server_run_branch_calls"],0)
  self.assertEqual(self.a["guard"]["counts"],{})
 def test_initialized_tool_map_and_owned_cleanup(self):
  self.assertEqual(self.m["terminal_cleanup"]["real_effective_tools"],["finish","terminal"])
  self.assertTrue(self.m["terminal_cleanup"]["explicit_owned_server_kill"])
  self.assertTrue(self.m["terminal_cleanup"]["same_owned_socket_removed"])
  self.assertFalse(self.m["terminal_cleanup"]["owned_socket_leftover"])
  self.assertFalse(self.m["terminal_cleanup"]["sdk_only_shutdown_qualified"])
 def test_profile_coroutine_resumption_counts(self):
  self.assertEqual(self.a["guard"]["no_run_source_bounded_method_calls"],{
   "openhands.agent_server.event_service.send_message":2,
   "openhands.sdk.agent.base._initialize":2,
   "openhands.sdk.conversation.impl.local_conversation._ensure_agent_ready":1,
   "openhands.sdk.conversation.impl.local_conversation.send_message":1,
  })
 def test_one_owned_tmux_session_lifecycle(self):
  acts=self.a["guard"]["no_run_tmux_commands"]
  self.assertEqual(acts.count("new-session"),1)
  self.assertEqual(acts.count("kill-session"),1)
  self.assertEqual(acts.count("kill-server"),1)
  self.assertNotIn("send-keys",acts)
  self.assertNotIn("run-shell",acts)
  self.assertEqual(self.a["guard"]["no_run_tmux_posix_spawns"],41)
 def test_previous_no_message_baseline_preserved(self):
  r=json.loads((B/"attempt-baseline02.json").read_bytes())["report"]
  self.assertIsNone(r["error_code"])
  self.assertEqual(len(r["application"]["stages"]),9)
  self.assertTrue(all(x["status"]=="PASS" for x in r["application"]["stages"]))
 def test_prior_modified_baseline_and_early_pass_retained(self):
  self.assertIsNone(record(2)["error_code"])
  self.assertIsNone(record(7)["error_code"])
  self.assertFalse(record(7)["application"]["qualifications"]["real_full_app_http_no_run_message_qualified"])
 def test_negative_attempts_remain_refused(self):
  for n in (1,3,4,5,6):
   with self.subTest(n=n):
    r=json.loads((N/f"attempt-{n:02d}.json").read_bytes())
    self.assertTrue(r["container_removed"])
    self.assertIsNotNone(r["report"]["error_code"])
    self.assertEqual(r["log_sha256"],H((N/f"attempt-{n:02d}.log").read_bytes()))
 def test_release_is_still_blocked(self):
  self.assertEqual(self.m["application_admission"],"BLOCKED")
  self.assertFalse(self.m["ready_for_unattended_coding"])
  self.assertFalse(self.m["full_browser_TLS_or_proxy_qualified"])
  self.assertFalse(self.m["normal_SDK_shutdown_qualified"])

if __name__=="__main__":
 unittest.main()
