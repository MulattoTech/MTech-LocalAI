"""SAT-B01m2f-f-b: offline source, atomic-write and native evidence tests.

No installed SDK imports, Docker launches, live model, user file, or SDK tool
action. Linux-only tempfile tests use a synthetic class base and fake host.
"""
from __future__ import annotations
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CANDIDATE=HERE/"fail_closed_atomic_lease.py"
PREVIOUS=HERE/"fail_closed_lease.py"
PROBE=HERE/"lease_write_probe.py"
MANIFEST=HERE/"lease-write-source-contract-20261120.json"
NATIVE=ROOT/".state/b01m2f-f-b-native"
APP=ROOT/".state/b01m2f-f-b-app"
INSTALLED=ROOT/".state/b01m2f-f-b-installed/conversation_lease.py"

OLD_SHA="c4e51c46afe6f5937eb8f3bbaa579ef11d257516d6d1e41670d7e23170f587d3"
CANDIDATE_SHA="2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2"
PROBE_SHA="8c745d2374d25c04d9a61fb7ab0d03e674020897e6c584c664772dfa9a2cac37"
MANIFEST_SHA="6ffa1cc0b6c93822f169cc68a81f78a8e8aa692b87ab580e94cdbf606d581660"
INSTALLED_SHA="df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43"

def sha(raw:bytes)->str:
    return hashlib.sha256(raw).hexdigest()

def fake_import():
    parent=types.ModuleType("openhands"); parent.__path__=[]
    agent=types.ModuleType("openhands.agent_server");agent.__path__=[]
    lease=types.ModuleType("openhands.agent_server.conversation_lease")
    class Base:
        def __init__(self,path,owner="fixture-owner"):
            self._lease_path=Path(path)
            self._conversation_dir=Path(path).parent
            self._owner_instance_id=owner
            self._ttl_seconds=45
    lease.ConversationLease=Base
    lease._current_host=lambda:"fixture-host"
    name="satb01m2ffb_pure_candidate"
    spec=importlib.util.spec_from_file_location(name,CANDIDATE)
    assert spec is not None and spec.loader is not None
    module=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{
        "openhands":parent,"openhands.agent_server":agent,
        "openhands.agent_server.conversation_lease":lease,name:module
    }):
        spec.loader.exec_module(module)
    return module

P=fake_import()

class SourceIdentity(unittest.TestCase):
    def test_candidate_exact_bytes_and_ast(self):
        self.assertEqual(sha(CANDIDATE.read_bytes()),CANDIDATE_SHA)
        ast.parse(CANDIDATE.read_bytes())
    def test_previous_candidate_exact_bytes_preserved(self):
        self.assertEqual(sha(PREVIOUS.read_bytes()),OLD_SHA)
        ast.parse(PREVIOUS.read_bytes())
    def test_native_source_exact_bytes(self):
        self.assertEqual(sha(PROBE.read_bytes()),PROBE_SHA)
        ast.parse(PROBE.read_bytes())
    def test_manifest_exact_bytes(self):
        self.assertEqual(sha(MANIFEST.read_bytes()),MANIFEST_SHA)
        m=json.loads(MANIFEST.read_bytes())
        self.assertEqual(m["parent_commit"],"30302d28dcdd01354a5ce1e5726b820f0cf093e5")
        self.assertEqual(m["candidate_filename"],"satelligence/fail_closed_atomic_lease.py")
        self.assertEqual(m["candidate_source_sha256"],CANDIDATE_SHA)
        self.assertEqual(m["original_candidate_sha256"],OLD_SHA)
        self.assertFalse(m["candidate_deployed_to_live_runtime"])
    def test_installed_source_identity_retained(self):
        self.assertEqual(sha(INSTALLED.read_bytes()),INSTALLED_SHA)
        ast.parse(INSTALLED.read_bytes())
    def test_original_installed_tmp_follows_symlinks(self):
        source=INSTALLED.read_text("utf-8")
        self.assertIn('tmp_path = self._lease_path.with_suffix(".tmp")',source)
        self.assertIn('tmp_path.write_text(json.dumps(payload))',source)
        self.assertIn("tmp_path.replace(self._lease_path)",source)
    def test_candidate_unique_nofollow_exclusive_tmp(self):
        source=CANDIDATE.read_text("utf-8")
        for token in ("secrets.token_hex(16)","os.O_CREAT","os.O_EXCL",
                      "os.O_NOFOLLOW","os.replace(temp, self._lease_path)",
                      "os.fsync(fd)","os.fsync(dirfd)"):
            self.assertIn(token,source)
        self.assertNotIn('self._lease_path.with_suffix(".tmp")',source)
    def test_candidate_posix_only_guard(self):
        source=CANDIDATE.read_text("utf-8")
        self.assertIn('os.name != "posix"',source)
        self.assertIn("SECURE_LEASE_WRITE_REQUIRES_POSIX",source)
        self.assertIn("SECURE_LEASE_READ_REQUIRES_POSIX",source)
        self.assertIn("parent_info.st_uid != os.geteuid()",source)
        self.assertIn('flags = os.O_RDONLY | os.O_NOFOLLOW',source)
    def test_candidate_checks_owned_private_directory(self):
        source=CANDIDATE.read_text("utf-8")
        self.assertIn("parent_info.st_uid != os.geteuid()",source)
        self.assertIn("stat.S_IMODE(parent_info.st_mode) & 0o022",source)
        self.assertIn("LEASE_PARENT_IDENTITY_UNSAFE",source)
    def test_candidate_checks_existing_record_identity(self):
        source=CANDIDATE.read_text("utf-8")
        self.assertIn("LEASE_REPLACEMENT_TARGET_UNSAFE",source)
        self.assertIn("existing.st_ino != current.st_ino",source)
        self.assertIn("LEASE_TARGET_REPLACED",source)
    def test_new_source_is_not_a_runtime_monkeypatch(self):
        source=CANDIDATE.read_text("utf-8")
        self.assertIn("Not installed in OpenHands or production.",source)
        self.assertIn("class FailClosedConversationLease(ConversationLease)",source)
        self.assertNotIn("sys.modules[",source)
        self.assertNotIn("def claim(",source)
    def test_probes_explicit_no_model_or_agent(self):
        source=PROBE.read_text("utf-8")
        self.assertIn('"model_requests":0',source)
        self.assertIn('"sdk_tool_actions":0',source)
        self.assertIn('"agent_runs":0',source)
        self.assertIn('"full_AgentServerApp_two_processes_qualified":False',source)
    def test_prior_malformed_contract_and_source_unchanged(self):
        old=HERE/"lease-integrity-source-contract-20261120.json"
        self.assertEqual(sha(old.read_bytes()),
           "3fba76b81aa2250002b7596e677e6e48fb847f0d98eda96baeb338cb107e5d08")

class PureAtomic(unittest.TestCase):
    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid") and
                         hasattr(os,"O_NOFOLLOW"),"POSIX test")
    def test_atomic_write_owned_regular_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent=Path(tmp)/"lease";parent.mkdir(mode=0o700)
            file=parent/"owner_lease.json"
            c=P.FailClosedConversationLease(file)
            c._write_payload(generation=1,expires_at=time.time()+60)
            data=json.loads(file.read_bytes())
            self.assertEqual(data["owner_instance_id"],"fixture-owner")
            self.assertEqual(data["generation"],1)
            self.assertTrue(stat.S_ISREG(file.lstat().st_mode))
            self.assertEqual(stat.S_IMODE(file.stat().st_mode),0o600)
            self.assertFalse(list(parent.glob(".owner_lease.json.*.tmp")))
    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid") and
                         hasattr(os,"O_NOFOLLOW"),"POSIX test")
    def test_fixed_temp_symlink_target_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent=Path(tmp)/"lease";parent.mkdir(mode=0o700)
            sentinel=parent/"sentinel"
            sentinel.write_bytes(b"untouched")
            planted=parent/"owner_lease.tmp"
            planted.symlink_to(sentinel)
            c=P.FailClosedConversationLease(parent/"owner_lease.json")
            c._write_payload(generation=1,expires_at=time.time()+60)
            self.assertEqual(sentinel.read_bytes(),b"untouched")
            self.assertTrue(planted.is_symlink())
            self.assertTrue((parent/"owner_lease.json").is_file())
    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid") and
                         hasattr(os,"O_NOFOLLOW"),"POSIX test")
    def test_unsafe_parent_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent=Path(tmp)/"lease";parent.mkdir(mode=0o700)
            parent.chmod(0o777)
            c=P.FailClosedConversationLease(parent/"owner_lease.json")
            with self.assertRaises(P.UnsafeLeaseRecordError):
                c._write_payload(generation=1,expires_at=time.time()+60)
            self.assertFalse((parent/"owner_lease.json").exists())
    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid") and
                         hasattr(os,"O_NOFOLLOW"),"POSIX test")
    def test_bad_existing_symlink_record_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent=Path(tmp)/"lease";parent.mkdir(mode=0o700)
            target=parent/"sentinel"
            target.write_bytes(b"sentinel")
            link=parent/"owner_lease.json"
            link.symlink_to(target)
            c=P.FailClosedConversationLease(link)
            with self.assertRaises(P.UnsafeLeaseRecordError):
                c._write_payload(generation=1,expires_at=time.time()+60)
            self.assertEqual(target.read_bytes(),b"sentinel")

class NativeQualification(unittest.TestCase):
    def test_latest_source_and_receipt(self):
        item=json.loads((NATIVE/"attempt-03.json").read_bytes())
        self.assertEqual(item["exit_code"],0)
        self.assertTrue(item["container_removed"])
        self.assertEqual(item["source_sha256"],PROBE_SHA)
        self.assertEqual(item["candidate_sha256"],CANDIDATE_SHA)
        self.assertEqual(item["manifest_sha256"],MANIFEST_SHA)
        self.assertEqual(item["raw_log_sha256"],
                         sha((NATIVE/"attempt-02.log").read_bytes()))
    def test_original_source_symlink_unsafe_reproduced(self):
        v=json.loads((NATIVE/"attempt-03.json").read_bytes())["native_result"]
        self.assertEqual(v["result"],"ORIGINAL_PREDICTABLE_TMP_SYMLINK_UNSAFE_CANDIDATE_ATOMIC_WRITE_REFUSED")
        self.assertTrue(v["original_installed_tmp_symlink_follow_reproduced"])
    def test_candidate_prevents_sentinel_overwrite(self):
        v=json.loads((NATIVE/"attempt-03.json").read_bytes())["native_result"]
        for key in ("candidate_no_follow_tmp_symlink",
                    "candidate_renewal_preserved_synthetic_sentinel",
                    "candidate_regular_atomic_lease_written",
                    "candidate_rejected_existing_target_symlink",
                    "candidate_rejected_unsafe_parent_permissions",
                    "candidate_preserved_valid_claim_renew_guard_release"):
            with self.subTest(key=key):self.assertTrue(v[key])
        self.assertEqual(v["temporary_files_left"],0)
    def test_native_no_live_app_or_agent_activity(self):
        v=json.loads((NATIVE/"attempt-03.json").read_bytes())["native_result"]
        self.assertFalse(v["candidate_deployed_to_live_runtime"])
        self.assertFalse(v["full_AgentServerApp_two_processes_qualified"])
        self.assertFalse(v["hostile_noncooperating_writer_races_qualified"])
        self.assertEqual(v["model_requests"],0)
        self.assertEqual(v["sdk_tool_actions"],0)
        self.assertEqual(v["agent_runs"],0)
        self.assertEqual(v["application_admission"],"BLOCKED")
    def test_previous_native_attempts_preserved(self):
        latest=json.loads((NATIVE/"attempt-03.json").read_bytes())
        for number in (1,2):
            with self.subTest(attempt=number):
                v=json.loads((NATIVE/f"attempt-{number:02d}.json").read_bytes())
                self.assertEqual(v["exit_code"],0)
                self.assertTrue(v["container_removed"])
                self.assertEqual(v["raw_log_sha256"],
                                 sha((NATIVE/f"attempt-{number:02d}.log").read_bytes()))
                self.assertNotEqual(v["manifest_sha256"],latest["manifest_sha256"])
    def test_full_app_integration_attempts_were_not_qualified(self):
        records=[json.loads((APP/f"attempt-{n:02d}.json").read_bytes()) for n in (1,2)]
        self.assertTrue(all(r["container_removed"] for r in records))
        self.assertEqual([r["report"]["baseline"]["error_code"] for r in records],
                         ["ADDITIONAL_MODULE_ORIGIN_INVALID","PROBE_DEADLINE"])
        self.assertEqual([r["report"]["application"]["error_code"] for r in records],
                         ["BASELINE_QUALIFICATION_REQUIRED"]*2)
        for n,r in enumerate(records,1):
            self.assertEqual(r["log_sha256"],
                             sha((APP/f"attempt-{n:02d}.log").read_bytes()))

if __name__=="__main__":
    unittest.main()
