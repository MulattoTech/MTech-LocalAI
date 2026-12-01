"""SAT-B01m2f-f-c offline FileLock/inode identity regression tests.

No SDK import, lease mutation on host, Docker invocation, model request, or
agent tool action. Native fixture receipts are consumed as read-only data.
Pure helper tests use only disposable temporary files.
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
import types
import unittest
from unittest import mock

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
STRICT=HERE/"strict_native_lease_lock.py"
PROBE=HERE/"strict_lock_native_probe.py"
CONTRACT=HERE/"strict-lock-source-contract-20261120.json"
SOURCE=ROOT/".state/b01m2f-f-c-source"
NATIVE=ROOT/".state/b01m2f-f-c-native"

SHA_STRICT="d22a98b79905e65a446da8e1d330f8ae1fd1e8022a4fb6f0ea52e2c3b7f7d3fb"
SHA_PROBE="67c96c7c0bb1367fb56476da0a016d4a12e319561dab0609309526a7d072338b"
SHA_CONTRACT="4d1c0c110ac00ee9f5716a717557d8987da8d3d5bb8c3ca07d13edf88c1934fe"
SHA_LEASE="df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43"
SHA_UNIX="5bde6028b8d88af35960b4f7eb7e28ee5d2941fbd4f127415bfd82ddba3794bc"
SHA_API="2ecb7338958fe65bb4263d4314b63e9a1d08f93a326d861625e00b6fbd53c39b"
SHA_SOFT="c9da56d79af78065b6901687863f05be7013430e7e91f5e7496c9885b11034a0"
SHA_INIT="644857d02a33bd1c45430b26f1861ceae88bbee2187be6a80f6d0009f8f28b38"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def fake_import():
    root=types.ModuleType("openhands");root.__path__=[]
    server=types.ModuleType("openhands.agent_server");server.__path__=[]
    lease=types.ModuleType("openhands.agent_server.conversation_lease")
    atomic=types.ModuleType("fail_closed_atomic_lease")
    filelock=types.ModuleType("filelock")
    class StubLease:
        def __init__(self,conversation_dir,owner_instance_id,ttl_seconds):
            self._conversation_dir=conversation_dir
            self._owner_instance_id=owner_instance_id
            self._ttl_seconds=ttl_seconds
            self._lock_path=conversation_dir/".owner_lease.lock"
            self._lease_path=conversation_dir/"owner_lease.json"
    class Failure(Exception):
        pass
    class Claim:
        def __init__(self,generation,takeover):
            self.generation=generation
            self.takeover=takeover
    lease.ConversationLeaseHeldError=Failure
    lease.ConversationOwnershipLostError=Failure
    lease.LeaseClaim=Claim
    atomic.FailClosedConversationLease=StubLease
    atomic.UnsafeLeaseRecordError=Failure
    filelock.UnixFileLock=object
    name="sat_b01m2f_fc_pure_strict_lock"
    spec=importlib.util.spec_from_file_location(name,STRICT)
    assert spec is not None and spec.loader is not None
    module=importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules,{
        "openhands":root,"openhands.agent_server":server,
        "openhands.agent_server.conversation_lease":lease,
        "fail_closed_atomic_lease":atomic,"filelock":filelock,name:module
    }):
        spec.loader.exec_module(module)
    return module

M=fake_import()

class SourceContracts(unittest.TestCase):
    def test_candidate_sha_ast(self):
        self.assertEqual(sha(STRICT.read_bytes()),SHA_STRICT)
        ast.parse(STRICT.read_bytes())

    def test_probe_sha_ast(self):
        self.assertEqual(sha(PROBE.read_bytes()),SHA_PROBE)
        ast.parse(PROBE.read_bytes())

    def test_contract_hash(self):
        self.assertEqual(sha(CONTRACT.read_bytes()),SHA_CONTRACT)

    def test_installed_filelock_source_ids(self):
        for leaf, digest in [
            ("filelock___unix.py",SHA_UNIX),
            ("filelock___api.py",SHA_API),
            ("filelock___soft.py",SHA_SOFT),
            ("filelock____init__.py",SHA_INIT),
            ("openhands__agent_server__conversation_lease.py",SHA_LEASE),
        ]:
            with self.subTest(leaf=leaf):
                raw=(SOURCE/leaf).read_bytes()
                self.assertEqual(sha(raw),digest)
                ast.parse(raw)

    def test_manifest_exact_no_inference_and_prior_parent(self):
        c=json.loads(CONTRACT.read_bytes())
        self.assertEqual(c["parent_commit"],"e94676f5813ef919e6a1a6721b8f2e185d8c0ada")
        self.assertEqual(c["image_id"],
          "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertEqual(c["strict_candidate_sha256"],SHA_STRICT)
        self.assertEqual(c["native_probe_sha256"],SHA_PROBE)
        self.assertEqual(c["filelock_unix_sha256"],SHA_UNIX)
        self.assertEqual(c["filelock_api_sha256"],SHA_API)
        self.assertEqual(c["maximum_native_child_processes"],1)
        self.assertFalse(c["model_requests_allowed"])
        self.assertFalse(c["sdk_tool_actions_allowed"])
        self.assertFalse(c["agent_runs_allowed"])
        self.assertFalse(c["cross_host_fencing_qualified"])
        self.assertFalse(c["candidate_installed_into_full_app"])
        self.assertEqual(c["application_admission"],"BLOCKED")

    def test_prior_atomic_candidate_unchanged(self):
        prior=HERE/"fail_closed_atomic_lease.py"
        self.assertEqual(sha(prior.read_bytes()),
          "2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2")

    def test_original_filelock_unix_uses_nofollow(self):
        s=(SOURCE/"filelock___unix.py").read_text()
        self.assertIn('getattr(os, "O_NOFOLLOW", None)',s)
        self.assertIn("open_flags |= o_nofollow",s)

    def test_original_filelock_retains_lock_inode(self):
        s=(SOURCE/"filelock___unix.py").read_text()
        self.assertIn("We leave the lock file in place after release",s)
        self.assertIn("os.ftruncate(fd, 0)",s)

    def test_original_filelock_can_downgrade_on_ENOSYS(self):
        s=(SOURCE/"filelock___unix.py").read_text()
        self.assertIn("if exception.errno != ENOSYS:",s)
        self.assertIn("self._switch_to_soft_lock(*missing_flock)",s)
        self.assertIn("if not self._fallback_to_soft or self._preserve_lock_file",s)

    def test_original_lease_uses_generic_FileLock(self):
        s=(SOURCE/"openhands__agent_server__conversation_lease.py").read_text()
        self.assertGreaterEqual(s.count("with FileLock(str(self._lock_path)):"),4)

    def test_candidate_refuses_soft_lock_fallback(self):
        s=STRICT.read_text()
        self.assertIn("fallback_to_soft=False",s)
        self.assertIn("preserve_lock_file=True",s)
        self.assertIn('close_error_policy="raise"',s)
        self.assertIn("LOCK_WAIT_SECONDS = 2.0",s)

    def test_candidate_checks_descriptor_and_inode(self):
        s=STRICT.read_text()
        for t in ("lock._context.lock_file_fd",
                  "os.fstat(fd)","_lock_stat(self._lock_path)",
                  "not _same_inode(held, current)",
                  "LOCK_INODE_CHANGED_ON_ACQUIRE",
                  "LOCK_INODE_REPLACED_WHILE_HELD"):
            with self.subTest(token=t):
                self.assertIn(t,s)

    def test_candidate_has_no_global_SDK_monkeypatch(self):
        s=STRICT.read_text()
        self.assertNotIn("sys.modules",s)
        self.assertNotIn("openhands.agent_server.conversation_lease.FileLock =",s)
        self.assertNotIn("patch.object",s)
        self.assertIn("class StrictNativeLockConversationLease(",s)

    def test_candidate_method_wrappers_all_strict(self):
        s=STRICT.read_text()
        self.assertGreaterEqual(s.count("with self._strict_lock():"),4)
        self.assertIn("self._assert_owner_locked(generation)",s)
        self.assertIn("ConversationLeaseHeldError(",s)
        self.assertIn("LEASE_GENERATION_OVERFLOW",s)

    def test_native_scope_source_contains_unqualified_warning(self):
        s=PROBE.read_text()
        self.assertIn('"cooperative_filelock_only_not_uncooperative_fencing":True',s)
        self.assertIn('"cross_host_fencing_qualified":False',s)
        self.assertIn('"full_AgentServerApp_two_processes_qualified":False',s)
        self.assertIn('"candidate_deployed_to_live_runtime":False',s)

    def test_native_one_exact_child_and_only_owned_kinds(self):
        s=PROBE.read_text()
        self.assertIn('"/usr/local/bin/python3.13","-I","-B"',s)
        self.assertIn('"--child","split"',s)
        self.assertIn('timeout=10,check=False',s)
        self.assertIn('"model_requests":0',s)
        self.assertNotIn("os.kill(",s)
        self.assertNotIn("shell=True",s)

class PureLockIdentity(unittest.TestCase):
    def test_same_inode_only_matching_device_inode(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/"a";b=Path(tmp)/"b"
            a.write_bytes(b"1");b.write_bytes(b"2")
            self.assertTrue(M._same_inode(a.stat(),a.stat()))
            self.assertFalse(M._same_inode(a.stat(),b.stat()))

    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid"),"POSIX identity required")
    def test_owned_private_dir_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"safe";folder.mkdir(mode=0o700)
            self.assertEqual(M._owned_private_dir(folder).st_uid,os.geteuid())

    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid"),"POSIX identity required")
    def test_group_world_writable_parent_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"unsafe";folder.mkdir(mode=0o700)
            folder.chmod(0o777)
            with self.assertRaises(M.UnsafeLeaseLockError):
                M._owned_private_dir(folder)

    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid"),"POSIX identity required")
    def test_lock_symlink_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            sentinel=root/"sentinel";sentinel.write_bytes(b"test")
            link=root/".owner_lease.lock";link.symlink_to(sentinel)
            with self.assertRaises(M.UnsafeLeaseLockError):
                M._lock_stat(link)
            self.assertEqual(sentinel.read_bytes(),b"test")

    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid"),"POSIX identity required")
    def test_lock_regular_file_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            lock=root/".owner_lease.lock";lock.write_bytes(b"")
            lock.chmod(0o600)
            self.assertEqual(M._lock_stat(lock).st_uid,os.geteuid())

class NativeReceiptTests(unittest.TestCase):
    def test_native_attempt_three_pass_source_and_log(self):
        rec=json.loads((NATIVE/"attempt-03.json").read_bytes())
        self.assertEqual(rec["exit_code"],0)
        self.assertTrue(rec["container_absent"])
        self.assertEqual(rec["native_source_sha256"],SHA_PROBE)
        self.assertEqual(rec["strict_candidate_sha256"],SHA_STRICT)
        self.assertEqual(rec["manifest_sha256"],SHA_CONTRACT)
        self.assertEqual(rec["log_sha256"],
                         sha((NATIVE/"attempt-03.log").read_bytes()))

    def test_native_real_cooperative_lock_lifecycle(self):
        v=json.loads((NATIVE/"attempt-03.json").read_bytes())["native_result"]
        self.assertEqual(v["result"],
          "STRICT_FILELOCK_CANDIDATE_TESTED_NONCOOPERATING_PATH_REPLACEMENT_REMAINS_UNSAFE")
        for name in ("native_cooperative_claim_renew_guard_release",
                     "strict_lock_inode_stable_on_cooperative_release",
                     "live_competitor_denied_during_unexpired_lease",
                     "preplanted_lock_symlink_refused",
                     "forced_ENOSYS_flock_without_soft_fallback_refused",
                     "malformed_record_still_refused"):
            with self.subTest(name=name):self.assertTrue(v[name])

    def test_native_path_replacement_detected_but_race_remains(self):
        v=json.loads((NATIVE/"attempt-03.json").read_bytes())["native_result"]
        self.assertTrue(v["noncooperating_lock_path_swap_detected"])
        self.assertTrue(v["different_child_PID_could_lock_replacement_inode"])
        self.assertTrue(v["cooperative_filelock_only_not_uncooperative_fencing"])

    def test_native_no_model_or_deployment_and_scope(self):
        v=json.loads((NATIVE/"attempt-03.json").read_bytes())["native_result"]
        self.assertEqual(v["model_requests"],0)
        self.assertEqual(v["sdk_tool_actions"],0)
        self.assertEqual(v["agent_runs"],0)
        self.assertFalse(v["candidate_deployed_to_live_runtime"])
        self.assertFalse(v["full_AgentServerApp_two_processes_qualified"])
        self.assertFalse(v["cross_host_fencing_qualified"])
        self.assertEqual(v["application_admission"],"BLOCKED")

    def test_first_two_refusals_retained(self):
        for n in (1,2):
            with self.subTest(n=n):
                rec=json.loads((NATIVE/f"attempt-{n:02d}.json").read_bytes())
                self.assertEqual(rec["exit_code"],4)
                self.assertTrue(rec["container_absent"])
                self.assertEqual(rec["native_result"]["result"],"REFUSED")
                self.assertEqual(rec["log_sha256"],
                                 sha((NATIVE/f"attempt-{n:02d}.log").read_bytes()))

if __name__=="__main__":
    unittest.main()
