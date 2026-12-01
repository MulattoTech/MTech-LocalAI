"""Offline SAT-B01m2f-f strict lease record and native evidence regressions.

These tests do not import installed OpenHands, run Docker, start an agent,
claim a live conversation lease or call a model. A tiny fake base class allows
pure validation of the opt-in candidate on Windows and Linux.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
POLICY=HERE/"fail_closed_lease.py"
PROBE=HERE/"lease_malformed_probe.py"
MANIFEST=HERE/"lease-integrity-source-contract-20261120.json"
SNAPSHOT=ROOT/".state/b01m2f-f-installed/conversation_lease.py"
NATIVE=ROOT/".state/b01m2f-f-native"
SOURCE_SHA="c4e51c46afe6f5937eb8f3bbaa579ef11d257516d6d1e41670d7e23170f587d3"
PROBE_SHA="7957e2f30f683840fbe1e159d41da21cbea52291a012f0407943e93628ca2251"
MANIFEST_SHA="3fba76b81aa2250002b7596e677e6e48fb847f0d98eda96baeb338cb107e5d08"
INSTALLED_SHA="df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43"

def sha(data):return hashlib.sha256(data).hexdigest()

def import_pure_policy():
    fake_root=types.ModuleType("openhands")
    fake_root.__path__=[]
    fake_server=types.ModuleType("openhands.agent_server")
    fake_server.__path__=[]
    fake_lease=types.ModuleType("openhands.agent_server.conversation_lease")
    class FakeLeaseBase:
        def __init__(self, lease_path):
            self._lease_path=Path(lease_path)
    fake_lease.ConversationLease=FakeLeaseBase
    module_name="sat_b01m2f_f_pure_policy"
    spec=importlib.util.spec_from_file_location(module_name,POLICY)
    assert spec is not None and spec.loader is not None
    module=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        "openhands":fake_root,
        "openhands.agent_server":fake_server,
        "openhands.agent_server.conversation_lease":fake_lease,
        module_name:module,
    }):
        spec.loader.exec_module(module)
    return module

P=import_pure_policy()
GOOD={
 "owner_instance_id":"safe-owner","generation":1,"expires_at":10000000000.0,
 "owner_host":"synthetic-host","owner_pid":10001,
}

class SourceTests(unittest.TestCase):
    def test_candidate_exact_sha_and_ast(self):
        self.assertEqual(sha(POLICY.read_bytes()),SOURCE_SHA)
        ast.parse(POLICY.read_bytes())

    def test_probe_exact_sha_and_ast(self):
        self.assertEqual(sha(PROBE.read_bytes()),PROBE_SHA)
        ast.parse(PROBE.read_bytes())

    def test_manifest_exact_sha(self):
        self.assertEqual(sha(MANIFEST.read_bytes()),MANIFEST_SHA)

    def test_original_installed_lease_exact_sha(self):
        self.assertEqual(sha(SNAPSHOT.read_bytes()),INSTALLED_SHA)
        ast.parse(SNAPSHOT.read_bytes())

    def test_exact_manifest_declares_non_deployment(self):
        m=json.loads(MANIFEST.read_bytes())
        self.assertEqual(m["parent_commit"],"b7c3b4bf5f41fd67f6c30725c51cb2fa19eaffdd")
        self.assertEqual(m["installed_lease_sha256"],INSTALLED_SHA)
        self.assertEqual(m["candidate_source_sha256"],SOURCE_SHA)
        self.assertEqual(m["native_probe_sha256"],PROBE_SHA)
        self.assertEqual(m["image_id"],
                         "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertFalse(m["candidate_deployed_to_live_runtime"])
        self.assertFalse(m["model_requests_allowed"])
        self.assertFalse(m["agent_tool_actions_allowed"])
        self.assertFalse(m["full_ApplicationServer_multiprocess_qualified"])
        self.assertEqual(m["application_admission"],"BLOCKED")
        self.assertEqual(len(m["malformed_variants"]),15)

    def test_installed_parser_actually_catches_all_errors_as_absent(self):
        src=SNAPSHOT.read_text("utf-8")
        self.assertIn("Failed to parse conversation lease file; treating as stale",src)
        self.assertIn("except Exception:",src)
        self.assertIn("return None",src)
        self.assertIn("generation = 1",src)

    def test_candidate_not_a_deployed_patch(self):
        src=POLICY.read_text("utf-8")
        self.assertIn("Not installed in OpenHands or production.",src)
        self.assertIn("class FailClosedConversationLease(ConversationLease)",src)
        self.assertIn("raise UnsafeLeaseRecordError",src)
        self.assertNotIn("sys.modules[",src)
        self.assertNotIn("monkeypatch",src)

    def test_candidate_uses_existing_lease_lock(self):
        src=POLICY.read_text("utf-8")
        self.assertIn("Inherited claim() acquires FileLock",src)
        self.assertNotIn("def claim(",src)
        self.assertNotIn("def renew(",src)
        self.assertNotIn("def release(",src)

    def test_candidate_rejects_symlink_and_fd_identity_change(self):
        src=POLICY.read_text("utf-8")
        for fragment in ("path.lstat()","stat.S_ISREG","stat.S_ISREG(inside.st_mode)",
                         'getattr(os, "O_NOFOLLOW", 0)',"os.fstat(fd)","inside.st_ino != info.st_ino",
                         "inside.st_dev != info.st_dev","MAX_LEASE_RECORD_BYTES + 1"):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment,src)

    def test_candidate_rejects_nonfinite_and_duplicate_json(self):
        src=POLICY.read_text("utf-8")
        self.assertIn("object_pairs_hook=_reject_duplicate_keys",src)
        self.assertIn("parse_constant=_reject_constant",src)
        self.assertIn("math.isfinite(expiry)",src)
        self.assertIn("expiry <= 0",src)

    def test_fixed_native_scope_no_actual_agent_execution(self):
        src=PROBE.read_text("utf-8")
        self.assertIn('model_requests":0',src)
        self.assertIn('agent_runs":0',src)
        self.assertIn('sdk_tool_actions":0',src)
        self.assertIn('candidate_deployed_to_live_runtime":False',src)
        self.assertIn('corrupted_record_production_fail_closed_qualified":False',src)
        self.assertIn('cross_process_full_app_qualified":False',src)
        self.assertNotIn("send_message(",src)
        self.assertNotIn("AgentServerApp(",src)

class PurePolicyTests(unittest.TestCase):
    def test_valid_payload_preserved(self):
        self.assertEqual(P._validate_lease_payload(GOOD),GOOD)

    def test_only_mandatory_valid_payload_accepted(self):
        minimal={k:GOOD[k] for k in ("owner_instance_id","generation","expires_at")}
        self.assertEqual(P._validate_lease_payload(minimal),minimal)

    def test_invalid_variants_refused(self):
        cases=[
          None,[],123,{}, {"owner_instance_id":"safe","generation":1},
          {**GOOD,"owner_instance_id":""},
          {**GOOD,"owner_instance_id":[]},
          {**GOOD,"owner_instance_id":"A"*161},
          {**GOOD,"owner_instance_id":"safe\nbad"},
          {**GOOD,"generation":True},
          {**GOOD,"generation":0},
          {**GOOD,"generation":-9},
          {**GOOD,"generation":float(1)},
          {**GOOD,"generation":1<<63},
          {**GOOD,"expires_at":float("nan")},
          {**GOOD,"expires_at":float("inf")},
          {**GOOD,"expires_at":-1},
          {**GOOD,"expires_at":0},
          {**GOOD,"expires_at":"never"},
          {**GOOD,"owner_pid":True},
          {**GOOD,"owner_pid":-1},
          {**GOOD,"owner_pid":"10001"},
          {**GOOD,"owner_host":[]},
          {**GOOD,"owner_host":"h"*257},
          {**GOOD,"unknown":1},
        ]
        for index,case in enumerate(cases):
            with self.subTest(index=index):
                with self.assertRaises(P.UnsafeLeaseRecordError):
                    P._validate_lease_payload(case)

    def test_duplicate_fields_fail_closed(self):
        with self.assertRaises(P.UnsafeLeaseRecordError):
            P._reject_duplicate_keys([("owner_instance_id","a"),
                                      ("owner_instance_id","b")])

    def test_nonfinite_json_constant_rejected(self):
        with self.assertRaises(P.UnsafeLeaseRecordError):
            P._reject_constant("NaN")

    @unittest.skipUnless(hasattr(os,"geteuid") and hasattr(os,"O_NOFOLLOW"),
                         "POSIX no-follow and UID needed")
    def test_valid_actual_disk_readback(self):
        with tempfile.TemporaryDirectory(prefix="sat-lease-pure-") as tmp:
            file=Path(tmp)/"owner_lease.json"
            file.write_text(json.dumps(GOOD),encoding="utf-8")
            obj=P.FailClosedConversationLease(file)
            self.assertEqual(obj._read_payload(),GOOD)

    @unittest.skipUnless(hasattr(os,"geteuid") and hasattr(os,"O_NOFOLLOW"),
                         "POSIX no-follow and UID needed")
    def test_invalid_disk_record_is_not_absent(self):
        with tempfile.TemporaryDirectory(prefix="sat-lease-pure-") as tmp:
            file=Path(tmp)/"owner_lease.json"
            file.write_bytes(b"{truncated")
            obj=P.FailClosedConversationLease(file)
            with self.assertRaises(P.UnsafeLeaseRecordError):
                obj._read_payload()
            self.assertEqual(file.read_bytes(),b"{truncated")

    @unittest.skipUnless(hasattr(os,"geteuid") and hasattr(os,"O_NOFOLLOW"),
                         "POSIX no-follow and UID needed")
    def test_absent_file_returns_none_only(self):
        with tempfile.TemporaryDirectory(prefix="sat-lease-pure-") as tmp:
            obj=P.FailClosedConversationLease(Path(tmp)/"owner_lease.json")
            self.assertIsNone(obj._read_payload())

    @unittest.skipUnless(hasattr(os,"geteuid") and hasattr(os,"O_NOFOLLOW"),
                         "POSIX no-follow and UID needed")
    def test_owned_symlink_record_refused_without_target_mutation(self):
        with tempfile.TemporaryDirectory(prefix="sat-lease-pure-") as tmp:
            folder=Path(tmp)
            target=folder/"target"
            target.write_text(json.dumps(GOOD),encoding="utf-8")
            link=folder/"owner_lease.json"
            link.symlink_to(target)
            obj=P.FailClosedConversationLease(link)
            with self.assertRaises(P.UnsafeLeaseRecordError):
                obj._read_payload()
            self.assertEqual(json.loads(target.read_bytes()),GOOD)

class NativeReceipts(unittest.TestCase):
    def test_latest_receipt_matches_current_source_and_logs(self):
        file=NATIVE/"attempt-02.json"
        d=json.loads(file.read_bytes())
        self.assertEqual(d["exit_code"],0)
        self.assertTrue(d["container_removed"])
        self.assertEqual(d["source_sha256"],PROBE_SHA)
        self.assertEqual(d["candidate_sha256"],SOURCE_SHA)
        self.assertEqual(d["manifest_sha256"],MANIFEST_SHA)
        self.assertEqual(d["raw_log_sha256"],
                         sha((NATIVE/"attempt-02.log").read_bytes()))

    def test_original_installed_fail_open_reproduced(self):
        d=json.loads((NATIVE/"attempt-02.json").read_bytes())["native_result"]
        self.assertEqual(d["result"],
          "INSTALLED_MALFORMED_LEASE_FAIL_OPEN_REPRODUCED_AND_OPT_IN_GUARD_REFUSED")
        self.assertTrue(d["original_installed_parser_fail_open_reproduced"])
        self.assertTrue(d["original_leased_owner_still_alive_during_corruption"])

    def test_candidate_fifteen_negative_cases_retained(self):
        d=json.loads((NATIVE/"attempt-02.json").read_bytes())["native_result"]
        names=set(d["candidate_rejected_case_names"])
        expected=set(json.loads(MANIFEST.read_bytes())["malformed_variants"])
        self.assertEqual(names,expected)
        self.assertEqual(len(names),15)
        self.assertTrue(d["candidate_preserved_corrupt_bytes"])

    def test_normal_installed_lease_operations_still_work_with_candidate(self):
        d=json.loads((NATIVE/"attempt-02.json").read_bytes())["native_result"]
        self.assertTrue(d["candidate_valid_claim_renew_guard_release"])

    def test_candidate_never_deployed_to_live_runtime(self):
        d=json.loads((NATIVE/"attempt-02.json").read_bytes())["native_result"]
        self.assertFalse(d["candidate_deployed_to_live_runtime"])
        self.assertFalse(d["corrupted_record_production_fail_closed_qualified"])
        self.assertFalse(d["cross_process_full_app_qualified"])
        self.assertEqual(d["application_admission"],"BLOCKED")
        self.assertFalse(d["ready_for_unattended_coding"])

    def test_native_not_an_agent_run(self):
        d=json.loads((NATIVE/"attempt-02.json").read_bytes())["native_result"]
        self.assertEqual(d["model_requests"],0)
        self.assertEqual(d["sdk_tool_actions"],0)
        self.assertEqual(d["agent_runs"],0)

    def test_previous_thirteen_case_native_receipt_retained(self):
        a=json.loads((NATIVE/"attempt-01.json").read_bytes())
        b=json.loads((NATIVE/"attempt-02.json").read_bytes())
        self.assertEqual(a["exit_code"],0)
        self.assertTrue(a["container_removed"])
        self.assertEqual(a["native_result"]["candidate_rejected_count"],13)
        self.assertEqual(b["native_result"]["candidate_rejected_count"],15)
        self.assertNotEqual(a["source_sha256"],b["source_sha256"])
        self.assertEqual(a["raw_log_sha256"],
                         sha((NATIVE/"attempt-01.log").read_bytes()))

if __name__=="__main__":
    unittest.main()
