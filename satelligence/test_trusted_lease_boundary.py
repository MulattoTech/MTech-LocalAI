"""SAT-B01m2f-f-d offline trusted-UID directory evidence and source tests.

No connected app, Docker command, user lease, model, agent run or SDK tool.
POSIX temporary-directory tests are isolated, owned and removed on exit.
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
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/"satelligence"
POLICY=HERE/"trusted_lease_boundary.py"
WORKER=HERE/"trusted_directory_worker.py"
MANIFEST=HERE/"trusted-directory-source-contract-20261120.json"
NATIVE=ROOT/".state/b01m2f-f-d-native"

POLICY_SHA="e53a9123154464629ba4c1fa80c4c730d0d890f66ad2d748bebe31361a89d026"
WORKER_SHA="f760dbafeca3848043922d2d534ea6e2c6a4d39063385cbd05c198414e1196e7"
MANIFEST_SHA="e899d1f4869c3d120ad49add02a23f1976e1b67dcbf97405b3bce3efa7405bd3"
STRICT_SHA="d22a98b79905e65a446da8e1d330f8ae1fd1e8022a4fb6f0ea52e2c3b7f7d3fb"
ATOMIC_SHA="2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2"

def sha(raw):return hashlib.sha256(raw).hexdigest()

spec=importlib.util.spec_from_file_location("trusted_lease_boundary_fixture",POLICY)
assert spec is not None and spec.loader is not None
# Dataclasses consult the importing module in sys.modules.
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)

class SourceContractTests(unittest.TestCase):
    def test_policy_sha_and_syntax(self):
        self.assertEqual(sha(POLICY.read_bytes()),POLICY_SHA)
        ast.parse(POLICY.read_bytes())

    def test_worker_sha_and_syntax(self):
        self.assertEqual(sha(WORKER.read_bytes()),WORKER_SHA)
        ast.parse(WORKER.read_bytes())

    def test_manifest_exact_sha_and_contract(self):
        self.assertEqual(sha(MANIFEST.read_bytes()),MANIFEST_SHA)
        j=json.loads(MANIFEST.read_bytes())
        self.assertEqual(j["parent_commit"],"f47c7f3bcbb2bbca91f902428f6c04aee6a2a989")
        self.assertEqual(j["image_id"],
          "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertEqual(j["controller_uid"],10001)
        self.assertEqual(j["untrusted_uid"],10002)
        self.assertEqual(j["maximum_test_containers"],3)
        self.assertFalse(j["model_requests_allowed"])
        self.assertFalse(j["sdk_tool_actions_allowed"])
        self.assertFalse(j["agent_runs_allowed"])
        self.assertFalse(j["same_uid_lock_path_replacement_prevented"])
        self.assertFalse(j["two_full_AgentServerApp_instances_qualified"])
        self.assertEqual(j["application_admission"],"BLOCKED")

    def test_previous_lock_source_hash_preserved(self):
        self.assertEqual(sha((HERE/"strict_native_lease_lock.py").read_bytes()),STRICT_SHA)
        self.assertEqual(sha((HERE/"fail_closed_atomic_lease.py").read_bytes()),ATOMIC_SHA)

    def test_manifest_pins_all_four_sources(self):
        m=json.loads(MANIFEST.read_bytes())
        self.assertEqual(m["policy_sha256"],POLICY_SHA)
        self.assertEqual(m["worker_sha256"],WORKER_SHA)
        self.assertEqual(m["strict_candidate_sha256"],STRICT_SHA)
        self.assertEqual(m["atomic_candidate_sha256"],ATOMIC_SHA)

    def test_policy_checks_parent_and_dirfd_nofollow(self):
        s=POLICY.read_text("utf-8")
        for term in ("tmp.st_uid==0","0o1777","O_NOFOLLOW","O_DIRECTORY",
                     "os.fstat(fd)","before.st_ino","after.st_ino",
                     "stat.S_IMODE(before.st_mode) == 0o700",
                     "LOCK_REPLACED_DURING_CHECK"):
            with self.subTest(term=term):self.assertIn(term,s)

    def test_policy_does_not_claim_hostile_same_uid_fencing(self):
        s=POLICY.read_text("utf-8")
        self.assertIn('"untrusted_same_UID_excluded":False',s)
        self.assertIn('"noncooperating_path_replacement_prevented":False',s)
        self.assertIn('"cross_host_or_NFS_qualified":False',s)
        self.assertIn("A successful preflight cannot prevent later pathname replacement.",s)

    def test_worker_uses_only_three_fixed_roles(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('("--controller","--outside-uid","--same-uid")',s)
        self.assertIn("expected=10002 if role",s)
        self.assertIn('strict_native_lease_lock import StrictNativeLockConversationLease',s)
        self.assertIn("model_requests",s)
        self.assertNotIn("os.system(",s)
        self.assertNotIn("subprocess.Popen(",s)

    def test_worker_other_uid_denial_cases_are_enforced(self):
        s=WORKER.read_text("utf-8")
        for token in ("UNTRUSTED_OPEN_DIR","UNTRUSTED_READ_LEASE",
                      "UNTRUSTED_WRITE_LOCK","UNTRUSTED_CREATE_CHILD",
                      "UNTRUSTED_RENAME_ROOT","UNTRUSTED_STAT_LEASE"):
            self.assertIn(token,s)
        self.assertIn("except PermissionError as exc:",s)

    def test_worker_same_uid_counterexample_is_expected(self):
        s=WORKER.read_text("utf-8")
        self.assertIn("os.replace(replace,LOCK)",s)
        self.assertIn("after.st_ino!=previous.st_ino",s)
        self.assertIn('"same_uid_exclusion_qualified":False',s)

class PureDirectoryTests(unittest.TestCase):
    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid")
                         and os.geteuid()==10001,
                         "Private POSIX UID-10001 test container required")
    def test_fresh_private_tree_and_then_valid_lock(self):
        with tempfile.TemporaryDirectory(dir="/tmp",prefix="sat-trust-test-") as tmp:
            root=Path(tmp)
            p=root/"controller";p.mkdir(mode=0o700)
            c=p/"owned-conversation";c.mkdir(mode=0o700)
            with patch.object(module,"ROOT",root), \
                 patch.object(module,"PRIVATE",p), \
                 patch.object(module,"CONVERSATION",c):
                initial=module.verify_private_boundary(require_lock=False)
                self.assertEqual(initial["root_inodes_verified"],3)
                self.assertFalse(initial["untrusted_same_UID_excluded"])
                lock=c/module.LOCK_NAME
                lock.write_bytes(b"")
                lock.chmod(0o600)
                later=module.verify_private_boundary(require_lock=True)
                self.assertTrue(later["lock_regular_nofollow_if_present"])
                self.assertFalse(later["noncooperating_path_replacement_prevented"])

    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid")
                         and os.geteuid()==10001,
                         "Private POSIX UID-10001 test container required")
    def test_world_writable_controller_path_refused(self):
        with tempfile.TemporaryDirectory(dir="/tmp",prefix="sat-trust-test-") as tmp:
            root=Path(tmp)
            p=root/"controller";p.mkdir(mode=0o700)
            c=p/"owned-conversation";c.mkdir(mode=0o700)
            p.chmod(0o777)
            with patch.object(module,"ROOT",root), \
                 patch.object(module,"PRIVATE",p), \
                 patch.object(module,"CONVERSATION",c):
                with self.assertRaises(module.UntrustedDirectoryError):
                    module.verify_private_boundary(require_lock=False)

    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid")
                         and os.geteuid()==10001,
                         "Private POSIX UID-10001 test container required")
    def test_symlinked_private_directory_refused(self):
        with tempfile.TemporaryDirectory(dir="/tmp",prefix="sat-trust-test-") as tmp:
            root=Path(tmp)
            actual=root/"actual";actual.mkdir(mode=0o700)
            symlink=root/"controller";symlink.symlink_to(actual,target_is_directory=True)
            c=actual/"owned-conversation";c.mkdir(mode=0o700)
            with patch.object(module,"ROOT",root), \
                 patch.object(module,"PRIVATE",symlink), \
                 patch.object(module,"CONVERSATION",symlink/"owned-conversation"):
                with self.assertRaises(module.UntrustedDirectoryError):
                    module.verify_private_boundary(require_lock=False)

    @unittest.skipUnless(os.name=="posix" and hasattr(os,"geteuid")
                         and os.geteuid()==10001,
                         "Private POSIX UID-10001 test container required")
    def test_bad_lock_symlink_refused(self):
        with tempfile.TemporaryDirectory(dir="/tmp",prefix="sat-trust-test-") as tmp:
            root=Path(tmp)
            p=root/"controller";p.mkdir(mode=0o700)
            c=p/"owned-conversation";c.mkdir(mode=0o700)
            lock=c/module.LOCK_NAME
            sentinel=c/"sentinel";sentinel.write_bytes(b"safe")
            lock.symlink_to(sentinel)
            with patch.object(module,"ROOT",root), \
                 patch.object(module,"PRIVATE",p), \
                 patch.object(module,"CONVERSATION",c):
                with self.assertRaises(module.UntrustedDirectoryError):
                    module.verify_private_boundary(require_lock=True)
            self.assertEqual(sentinel.read_bytes(),b"safe")

    def test_unsupported_uid_never_accepted(self):
        with self.assertRaises(module.UntrustedDirectoryError):
            module.verify_private_boundary(owner_uid=10002,owner_gid=10002)

class NativeEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=NATIVE/"attempt-02.json"
        cls.r=json.loads(cls.p.read_bytes())

    def test_latest_native_three_distinct_roles_pass(self):
        self.assertEqual(self.r["completed_steps"],3)
        self.assertEqual([x["role"] for x in self.r["steps"]],
                         ["controller","outside-uid","same-uid"])
        self.assertEqual([x["uid"] for x in self.r["steps"]],[10001,10002,10001])
        self.assertTrue(all(x["exit_code"]==0 and
                            x["container_removed"] for x in self.r["steps"]))

    def test_controller_real_strict_lease_and_permissions(self):
        j=self.r["steps"][0]["result"]
        self.assertEqual(j["result"],"QUALIFIED_SYNTHETIC_UID_BOUNDARY")
        c=j["checks"]
        self.assertTrue(c["controller_owned_private_root_mode_0700"])
        self.assertTrue(c["strict_native_lease_claim_generation_one"])
        self.assertTrue(c["strict_native_lease_guard_succeeded"])
        self.assertEqual(c["three_real_owned_private_dir_inodes"],3)

    def test_other_uid_five_access_denials(self):
        j=self.r["steps"][1]["result"]
        c=j["checks"]
        for name in ("untrusted_uid_cannot_open_controller_dir",
                     "untrusted_uid_cannot_read_lease",
                     "untrusted_uid_cannot_write_lock",
                     "untrusted_uid_cannot_create_inside_controller",
                     "untrusted_uid_cannot_rename_owned_root",
                     "untrusted_uid_cannot_stat_private_lease"):
            with self.subTest(name=name):self.assertTrue(c[name])
        self.assertEqual(c["different_UID"],10002)

    def test_same_uid_can_replace_lock_despite_directory_preflight(self):
        c=self.r["steps"][2]["result"]["checks"]
        self.assertTrue(c["separate_same_UID_process_can_replace_lock_inode"])
        self.assertTrue(c["one_time_directory_preflight_did_not_prevent_replacement"])
        self.assertFalse(c["same_uid_exclusion_qualified"])

    def test_all_owned_containers_and_volume_removed(self):
        self.assertTrue(self.r["all_test_containers_removed"])
        self.assertTrue(self.r["owned_named_volume_removed"])
        self.assertEqual(self.r["volume_cleanup_exit_code"],0)

    def test_native_source_and_raw_logs_exact(self):
        contract=json.loads(MANIFEST.read_bytes())
        expected={
          "trusted_directory_worker.py":WORKER_SHA,
          "trusted_lease_boundary.py":POLICY_SHA,
          "strict_native_lease_lock.py":STRICT_SHA,
          "fail_closed_atomic_lease.py":ATOMIC_SHA,
          "trusted-directory-source-contract-20261120.json":MANIFEST_SHA,
        }
        self.assertEqual(self.r["source_sha256"],expected)
        for step in self.r["steps"]:
            log=NATIVE/f"attempt-02-{step['role']}.log"
            self.assertEqual(step["raw_log_sha256"],sha(log.read_bytes()))

    def test_initial_denial_fixture_failure_retained(self):
        r=json.loads((NATIVE/"attempt-01.json").read_bytes())
        self.assertEqual(r["completed_steps"],2)
        self.assertEqual(r["steps"][0]["exit_code"],0)
        self.assertEqual(r["steps"][1]["exit_code"],4)
        self.assertEqual(r["steps"][1]["result"]["error_type"],"PermissionError")
        self.assertTrue(r["owned_named_volume_removed"])
        self.assertTrue(r["all_test_containers_removed"])
        for step in r["steps"]:
            self.assertEqual(step["raw_log_sha256"],
               sha((NATIVE/f"attempt-01-{step['role']}.log").read_bytes()))

    def test_no_models_tools_or_app_qualification(self):
        self.assertFalse(self.r["full_AgentServerApp_two_processes_qualified"])
        self.assertFalse(self.r["same_uid_hostile_writer_exclusion_qualified"])
        self.assertEqual(self.r["application_admission"],"BLOCKED")
        self.assertFalse(self.r["ready_for_unattended_coding"])
        self.assertEqual(self.r["model_requests"],0)
        self.assertEqual(self.r["agent_runs"],0)
        self.assertEqual(self.r["sdk_tool_actions"],0)

if __name__=="__main__":
    unittest.main()
