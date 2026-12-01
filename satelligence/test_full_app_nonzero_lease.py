"""SAT-B01m2f-d offline full-app nonzero-lease regression/evidence checks.

Source-only and synthetic readback. Does not launch installed OpenHands,
run tmux/Git, access a real model, or mutate a conversation.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = HERE / "full_app_nonzero_lease_probe.py"
MANIFEST = HERE / "full-app-lease-source-contract-20261120.json"
PUBLIC_SNAPSHOT = ROOT / ".state/b01m2f-d-source"
NATIVE = ROOT / ".state/b01m2f-d-native"
EXPECTED_SOURCE_SHA = "4bbb5ae32de2edfbc30935a627dfa0dc8af68185218c16ddac934a74c36d11e4"
EXPECTED_MANIFEST_SHA = "68fb4c5d743369a942fabca4c6797a3c7052f46a9509c01f60633cd4d328e423"
HTTP_MATRIX = [
    ["message_no_header",401],
    ["message_wrong_header",401],
    ["message_cookie_only",401],
    ["message_wrong_plus_cookie",401],
    ["message_valid_header",200],
]

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def read_receipt(n: int):
    return json.loads((NATIVE / f"attempt-{n:02d}.json").read_bytes())

class SourceReview(unittest.TestCase):
    def test_tested_source_exact_hash(self):
        self.assertEqual(sha(SOURCE.read_bytes()), EXPECTED_SOURCE_SHA)

    def test_source_parses_without_loading_sdk(self):
        ast.parse(SOURCE.read_bytes(), filename=str(SOURCE))

    def test_additional_source_contract_exact_hash(self):
        self.assertEqual(sha(MANIFEST.read_bytes()), EXPECTED_MANIFEST_SHA)

    def test_manifest_preserves_blocked_admission(self):
        m = json.loads(MANIFEST.read_bytes())
        self.assertEqual(m["schema_version"],1)
        self.assertEqual(m["parent_commit"],
                         "b490e0612cc9794299d60514a806be0af536f480")
        self.assertEqual(m["image_id"],
                         "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertEqual(m["target_full_app_lease_ttl_seconds"],60)
        self.assertEqual(m["application_admission"],"BLOCKED")
        self.assertFalse(m["model_requests_allowed"])
        self.assertFalse(m["agent_runs_allowed"])
        self.assertFalse(m["sdk_tool_actions_allowed"])

    def test_five_public_installed_sources_match_exact_pins(self):
        files=json.loads(MANIFEST.read_bytes())["files"]
        self.assertEqual(len(files),5)
        for record in files:
            filename=record["path"].split("/site-packages/",1)[1].replace("/","__")
            path=PUBLIC_SNAPSHOT/filename
            with self.subTest(path=filename):
                raw=path.read_bytes()
                self.assertEqual(len(raw),record["bytes"])
                self.assertEqual(sha(raw),record["sha256"])
                ast.parse(raw,filename=filename)

    def test_previous_lease_disabled_full_app_source_not_rewritten(self):
        previous=HERE/"full_app_http_no_run_probe.py"
        self.assertEqual(sha(previous.read_bytes()),
          "726be465e45b6f02f29f088e132a1525dc2d3be17b78b832400d4689f3c5f3d9")
        self.assertIn('"lease_ttl_seconds": 0,',previous.read_text("utf-8"))
        self.assertIn('"lease_ttl_seconds": 60,',SOURCE.read_text("utf-8"))

    def test_native_entry_alias_is_same_as_original(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn('ENTRY_PATH = Path("/opt/pilot/application_session_probe.py")',raw)
        self.assertIn("base._read_regular(ENTRY_PATH, 196608)",raw)
        self.assertIn('"origin": "probe/application_session_probe.py"',raw)

    def test_lease_contract_checked_before_reading_installed_sources(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn('doc.get("target_full_app_lease_ttl_seconds")==60',raw)
        self.assertIn("LEASE_CONTRACT_SHA256",raw)
        self.assertIn('expected_sha256=record["sha256"],image_file=True',raw)
        self.assertIn('"FULL_APP_LEASE_INSTALLED_SOURCE_CHANGED"',raw)

    def test_original_credentials_and_llm_guards_preserved(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn("return super().audit(event,args)",raw)
        self.assertIn("return super().profile(frame,event,arg)",raw)
        self.assertIn("NO_RUN_MODEL_OR_AGENT_EXECUTION_DENIED",raw)
        self.assertIn('"sdk_tool_actions":0',raw)
        self.assertIn('"model_requests":0',raw)
        self.assertIn('"agent_runs":0',raw)

    def test_hostname_allowance_only_exact_pinned_helper(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn('if self.active and event=="socket.gethostname":',raw)
        self.assertIn('frame.f_code.co_name=="_current_host"',raw)
        self.assertIn('frame.f_code.co_firstlineno==40',raw)
        self.assertIn("self._lease_hostname_calls<12",raw)
        self.assertIn("FULL_APP_UNQUALIFIED_HOSTNAME_CALL",raw)
        self.assertNotIn('if event.startswith("socket."):\n            return',raw)

    def test_wrong_owner_write_and_release_checked_without_mutation(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn("except ConversationLeaseHeldError as caught:",raw)
        self.assertIn("except ConversationOwnershipLostError as lost:",raw)
        self.assertIn("contestant.release(1)",raw)
        self.assertIn("base._read_regular(lease._lease_path,8192)==data",raw)
        self.assertIn("FULL_APP_WRONG_OWNER_RELEASE_MUTATED_LEASE",raw)

    def test_original_owner_guarded_before_and_after_message(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn("with event_service._write_guard():",raw)
        self.assertIn('controls["full_app_lease_claim"]["original_owner_post_message_guarded_write"]=True',raw)
        self.assertIn("FULL_APP_LEASE_LOST_AFTER_MESSAGE",raw)

    def test_competitor_can_only_reclaim_after_original_shutdown(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn("service._lease_renewal_task is None",raw)
        self.assertIn("event_service._lease_generation is None",raw)
        self.assertIn("claim=contestant.claim()",raw)
        self.assertIn("contestant.release(claim.generation)",raw)
        self.assertIn('"FULL_APP_COMPETING_OWNER_RELEASE_FAILED"',raw)

    def test_qualification_remains_false_if_any_lease_control_false(self):
        raw=SOURCE.read_text("utf-8")
        self.assertIn('application["qualifications"]["real_full_app_nonzero_lease_competing_owner_qualified"]',raw)
        self.assertIn('claimed.get("competing_owner_claim_refused") is True',raw)
        self.assertIn('claimed.get("wrong_owner_guarded_write_refused") is True',raw)
        self.assertIn('claimed.get("original_owner_post_message_guarded_write") is True',raw)
        self.assertIn('released.get("competing_owner_release_cleared_file") is True',raw)

    def test_original_app_source_contract_still_pinned(self):
        contract=HERE/"application-session-contract.json"
        self.assertEqual(sha(contract.read_bytes()),
                         "b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad")
        self.assertEqual(len(json.loads(contract.read_bytes())["files"]),73)

class NativeLeaseEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=read_receipt(2)
        cls.app=cls.r["report"]["application"]
        cls.a=cls.app["controls"]["full_app_lease_claim"]
        cls.b=cls.app["controls"]["full_app_lease_release"]
        cls.message=cls.app["controls"]["authenticated_message"]

    def test_native_source_and_log_bytes_match(self):
        record=self.r
        self.assertEqual(record["exit_code"],0)
        self.assertTrue(record["container_removed"])
        self.assertEqual(sha((NATIVE/"input/application_session_probe.py").read_bytes()),
                         EXPECTED_SOURCE_SHA)
        self.assertEqual(sha((NATIVE/"attempt-02.log").read_bytes()),record["log_sha256"])

    def test_native_ten_stages_all_pass(self):
        self.assertEqual(len(self.app["stages"]),10)
        self.assertTrue(all(item["status"]=="PASS" for item in self.app["stages"]))
        self.assertIsNone(self.app["error_code"])
        self.assertTrue(self.app["qualifications"]["real_full_app_http_no_run_message_qualified"])
        self.assertTrue(self.app["qualifications"]["real_full_app_nonzero_lease_competing_owner_qualified"])
        self.assertEqual(self.r["report"]["admission"],"BLOCKED")

    def test_native_real_lease_claim_finite_ttl(self):
        self.assertEqual(self.a["ttl_seconds"],60)
        self.assertTrue(self.a["generation_one"])
        self.assertTrue(self.a["original_owner_lease_file_present"])
        self.assertTrue(self.a["central_renewal_task_alive"])

    def test_native_competitor_claim_denied(self):
        self.assertTrue(self.a["competing_owner_claim_refused"])
        self.assertTrue(self.a["lease_payload_unchanged"])
        self.assertTrue(self.a["wrong_owner_guarded_write_refused"])
        self.assertTrue(self.a["wrong_owner_release_is_noop"])

    def test_native_owner_write_guard_works_before_and_after_event(self):
        self.assertTrue(self.a["original_owner_guarded_write_succeeded"])
        self.assertTrue(self.a["original_owner_post_message_guarded_write"])

    def test_native_shutdown_lease_release_and_reclaim(self):
        for flag in ("original_service_lease_released","central_renewal_task_cancelled",
                     "original_EventService_lease_generation_cleared",
                     "competing_owner_claim_after_release",
                     "competing_owner_release_cleared_file"):
            with self.subTest(flag=flag):self.assertTrue(self.b[flag])

    def test_native_http_matrix_unchanged(self):
        self.assertEqual(self.message["http_status_matrix"],[
            ["message_no_header",401],["message_wrong_header",401],
            ["message_cookie_only",401],["message_wrong_plus_cookie",401],
            ["message_valid_header",200],
        ])
        self.assertEqual(self.message["synthetic_user_messages_persisted"],1)
        self.assertTrue(self.message["independent_EventLog_disk_readback"])

    def test_native_zero_agent_model_tool_actions(self):
        self.assertEqual(self.message["model_requests"],0)
        self.assertEqual(self.message["sdk_tool_actions"],0)
        self.assertEqual(self.message["agent_runs"],0)
        self.assertEqual(self.message["server_run_branch_calls"],0)
        self.assertEqual(self.app["guard"]["unexpected_denials"],0)
        self.assertEqual(self.app["guard"]["counts"],{})

    def test_bounded_local_hostname_only_three_calls(self):
        self.assertEqual(self.app["guard"]["full_app_bounded_lease_hostname_calls"],3)

    def test_tmux_cleanup_still_explicit_not_sdk_only(self):
        cleanup=self.message["terminal_cleanup"]
        self.assertTrue(cleanup["explicit_owned_server_kill"])
        self.assertTrue(cleanup["same_owned_socket_removed"])
        self.assertFalse(cleanup["owned_socket_leftover"])
        self.assertFalse(cleanup["sdk_only_shutdown_qualified"])

    def test_first_refused_attempt_kept_and_container_removed(self):
        first=read_receipt(1)
        self.assertTrue(first["container_removed"])
        self.assertEqual(first["report"]["error_code"],"NETWORK_OPERATION_DENIED")
        self.assertEqual(first["log_sha256"],sha((NATIVE/"attempt-01.log").read_bytes()))
        self.assertNotEqual(first["report"]["application"]["error_code"],None)

if __name__=="__main__":
    unittest.main()
