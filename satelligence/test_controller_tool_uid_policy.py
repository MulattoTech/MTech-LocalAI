"""SAT-B01m2f-f-e offline controller/tool-role UID and mount regressions.

Source/receipt checks only; tests NEVER invoke Docker, installed OpenHands,
a terminal tool, a model, a host service or the native coordinator.
"""
from __future__ import annotations
import ast
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/"satelligence"
SOURCE=HERE/"controller_tool_uid_policy.py"
WORKER=HERE/"uid_role_worker.py"
MANIFEST=HERE/"uid-isolation-source-contract-20261120.json"
NATIVE=ROOT/".state/b01m2f-f-e-native"

SHA_SOURCE="f48427a8fbdefba5200a416ec90a1a9d2a654337872ddcefe826a48d3aa62761"
SHA_WORKER="e9dd12cd6c53baf55d38a3d71f8a04d0661752ede53936a9ab177e4e2235d2a4"
SHA_MANIFEST="87eacc5377c7d1b82e465f3685e66d304179e18290c68012fbf8689de78dcd26"
HISTORICAL_NATIVE_POLICY_SHA="7eb6b28fc9e2abd44708fc2e5a29e675567707cd55c31bca2e295e1208b1d03b"
HISTORICAL_NATIVE_MANIFEST_SHA="caa855c059a28f96af9d88f8919ee5eeb5f9c17efae3d678f6025be6e8b59b9a"
SHA_STRICT="d22a98b79905e65a446da8e1d330f8ae1fd1e8022a4fb6f0ea52e2c3b7f7d3fb"
SHA_ATOMIC="2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2"

def sha(raw):return hashlib.sha256(raw).hexdigest()

sys.path.insert(0,str(HERE))
from controller_tool_uid_policy import (
   owned_names,make_plan,controller_exec,assert_role_mounts,SOURCE_NAMES,
   _canonical_inspect_source,
)

def read(n):
 return json.loads((NATIVE/f"attempt-{n:02d}.json").read_bytes())

def mock_mounts(volume,read_only=False):
 rows=[{"Type":"volume","Destination":"/tmp","Name":volume,"RW":not read_only}]
 for filename in SOURCE_NAMES:
  source=(ROOT/"satelligence"/filename).resolve()
  rows.append({"Type":"bind","Source":str(source),
               "Destination":"/opt/pilot/"+filename,"RW":False})
 return rows

class ContractTests(unittest.TestCase):
    def test_source_identity_and_syntax(self):
        self.assertEqual(sha(SOURCE.read_bytes()),SHA_SOURCE)
        ast.parse(SOURCE.read_bytes())

    def test_worker_identity_and_syntax(self):
        self.assertEqual(sha(WORKER.read_bytes()),SHA_WORKER)
        ast.parse(WORKER.read_bytes())

    def test_manifest_identity_and_pins(self):
        self.assertEqual(sha(MANIFEST.read_bytes()),SHA_MANIFEST)
        m=json.loads(MANIFEST.read_bytes())
        self.assertEqual(m["policy_sha256"],SHA_SOURCE)
        self.assertEqual(m["worker_sha256"],SHA_WORKER)
        self.assertEqual(m["strict_lock_sha256"],SHA_STRICT)
        self.assertEqual(m["atomic_lease_sha256"],SHA_ATOMIC)
        self.assertEqual(m["parent_commit"],
                         "0379653b42802b9fc8371f0d9841e2d70ed185a4")
        self.assertEqual(m["source_input_mount_count"],5)
        self.assertEqual(m["maximum_bounded_attempts"],5)
        self.assertFalse(m["additional_anonymous_writable_volumes_allowed"])

    def test_original_lease_sources_preserved(self):
        self.assertEqual(sha((HERE/"strict_native_lease_lock.py").read_bytes()),SHA_STRICT)
        self.assertEqual(sha((HERE/"fail_closed_atomic_lease.py").read_bytes()),SHA_ATOMIC)

    def test_all_source_inputs_pinned_readonly(self):
        self.assertEqual(len(SOURCE_NAMES),5)
        self.assertIn("controller_tool_uid_policy.py",SOURCE_NAMES)
        self.assertIn("uid_role_worker.py",SOURCE_NAMES)
        self.assertIn("uid-isolation-source-contract-20261120.json",SOURCE_NAMES)
        source=SOURCE.read_text("utf-8")
        self.assertIn("target={INPUT_TARGET}/{filename},readonly",source)

    def test_launch_has_both_image_implicit_volume_tmpfs_overrides(self):
        s=SOURCE.read_text("utf-8")
        self.assertIn('"/projects:rw,nosuid,nodev,size=1048576,mode=1777"',s)
        self.assertIn('"/home/openhands/.openhands:rw,nosuid,nodev,size=1048576,mode=1777"',s)
        m=json.loads(MANIFEST.read_bytes())
        self.assertEqual(set(m["image_implicit_volume_targets_overridden_with_ephemeral_tmpfs"]),
                         {"/projects","/home/openhands/.openhands"})

    def test_plan_controller_and_tool_have_different_users_and_volumes(self):
        owner=make_plan(ROOT,role="controller",attempt=4,mode="detach")
        tool=make_plan(ROOT,role="tool",attempt=4,mode="run")
        self.assertEqual(owner.uid,10001)
        self.assertEqual(tool.uid,10002)
        self.assertNotEqual(owner.mount_volume,tool.mount_volume)
        self.assertIn("--detach",owner.args)
        self.assertNotIn("--detach",tool.args)
        self.assertNotIn("--rm",owner.args)
        self.assertIn("--rm",tool.args)

    def test_tool_has_no_controller_volume_string_anywhere_in_command(self):
        names=owned_names(4)
        cmd=make_plan(ROOT,role="tool",attempt=4,mode="run").args
        self.assertNotIn(names["controller_volume"]," ".join(cmd))
        self.assertIn(names["tool_volume"]," ".join(cmd))

    def test_all_roles_require_nonroot_network_none_and_readonly(self):
        for role,mode in (("controller","detach"),("tool","run"),("outsider","run")):
            with self.subTest(role=role):
                args=make_plan(ROOT,role=role,attempt=4,mode=mode).args
                self.assertEqual(args[args.index("--network")+1],"none")
                self.assertIn("--read-only",args)
                self.assertIn("no-new-privileges",args)
                self.assertIn("--cap-drop",args)
                self.assertIn("ALL",args)
                self.assertNotIn("--privileged",args)
                self.assertNotIn("--publish",args)
                self.assertNotIn("--gpus",args)

    def test_outsider_vol_readonly_and_untrusted_uid(self):
        p=make_plan(ROOT,role="outsider",attempt=4,mode="run")
        self.assertEqual(p.uid,10002)
        self.assertIn(",readonly"," ".join(p.args))
        self.assertEqual(p.mount_volume,owned_names(4)["controller_volume"])

    def test_no_arbitrary_attempt_or_role(self):
        for attempt in (0,-1,6,"1",True):
            with self.subTest(attempt=attempt):
                with self.assertRaises(ValueError):
                    owned_names(attempt)
        with self.assertRaises(ValueError):
            make_plan(ROOT,role="shell",attempt=4,mode="run")
        with self.assertRaises(ValueError):
            make_plan(ROOT,role="tool",attempt=4,mode="detach")

    def test_fixed_controller_exec_only_health_stop(self):
        name=owned_names(4)["controller"]
        self.assertEqual(controller_exec(name,"health")[-1],"--health")
        self.assertEqual(controller_exec(name,"stop")[-1],"--stop")
        with self.assertRaises(ValueError):
            controller_exec(name,"shell")
        with self.assertRaises(ValueError):
            controller_exec("unowned-container","stop")

    def test_mounts_exact_control_group(self):
        owner=owned_names(4)
        assert_role_mounts("controller",owner["controller_volume"],
                           mock_mounts(owner["controller_volume"]),source_root=ROOT)
        assert_role_mounts("tool",owner["tool_volume"],
                           mock_mounts(owner["tool_volume"]),source_root=ROOT)
        assert_role_mounts("outsider",owner["controller_volume"],
                           mock_mounts(owner["controller_volume"],read_only=True),
                           source_root=ROOT)

    def test_mounts_default_to_module_checkout_for_legacy_callers(self):
        volume=owned_names(4)["tool_volume"]
        assert_role_mounts("tool",volume,mock_mounts(volume))

    def test_docker_desktop_inspect_source_spellings_compare_canonically(self):
        windows=r"C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114\satelligence\uid_role_worker.py"
        daemon="/run/desktop/mnt/host/c/Tools/Dev/MTech-LocalAI-Satelligence-20261114/satelligence/uid_role_worker.py"
        legacy_daemon="/host_mnt/c/Tools/Dev/MTech-LocalAI-Satelligence-20261114/satelligence/uid_role_worker.py"
        self.assertEqual(_canonical_inspect_source(windows,windows_checkout=True),
                         _canonical_inspect_source(daemon,windows_checkout=True))
        self.assertEqual(_canonical_inspect_source(windows,windows_checkout=True),
                         _canonical_inspect_source(legacy_daemon,windows_checkout=True))

    def test_posix_inspect_sources_keep_backslash_as_a_literal(self):
        literal="/tmp/satelligence\\uid_role_worker.py"
        separated="/tmp/satelligence/uid_role_worker.py"
        self.assertNotEqual(_canonical_inspect_source(literal),
                            _canonical_inspect_source(separated))

    def test_desktop_drive_mapping_is_only_for_windows_checkouts(self):
        daemon="/run/desktop/mnt/host/c/Tools/Dev/Satelligence/uid_role_worker.py"
        self.assertEqual(_canonical_inspect_source(daemon),
                         ("posix",daemon))
        self.assertIsNone(_canonical_inspect_source("C:/Tools/Dev/Satelligence/uid_role_worker.py"))

    def test_mounts_reject_relative_or_dot_segment_sources(self):
        volume=owned_names(4)["tool_volume"]
        for source in ("satelligence/uid_role_worker.py",
                       r"C:\Tools\..\uid_role_worker.py",
                       "/run/desktop/mnt/host/c/Tools/../uid_role_worker.py"):
            with self.subTest(source=source):
                bad=mock_mounts(volume)
                bad[1]["Source"]=source
                with self.assertRaises(ValueError):
                    assert_role_mounts("tool",volume,bad,source_root=ROOT)

    def test_mounts_reject_malformed_mount_rows_predictably(self):
        volume=owned_names(4)["tool_volume"]
        for malformed in (None,"not-a-mount",["not-a-mount"]):
            with self.subTest(malformed=malformed):
                bad=mock_mounts(volume)
                bad[1]=malformed
                with self.assertRaisesRegex(ValueError,"MOUNT_ROW_INVALID"):
                    assert_role_mounts("tool",volume,bad,source_root=ROOT)

    def test_mounts_refuse_anonymous_and_wrong_controller_volume(self):
        owner=owned_names(4)
        good=mock_mounts(owner["controller_volume"])
        with self.assertRaises(ValueError):
            assert_role_mounts("controller",owner["controller_volume"],
                               good+[{"Type":"volume","Destination":"/projects",
                                      "Name":"implicit-anonymous","RW":True}],
                               source_root=ROOT)
        with self.assertRaises(ValueError):
            assert_role_mounts("tool",owner["tool_volume"],good,source_root=ROOT)

    def test_mounts_refuse_writable_source_or_missing_source(self):
        volume=owned_names(4)["tool_volume"]
        good=mock_mounts(volume)
        bad=[dict(x) for x in good]
        bad[-1]["RW"]=True
        with self.assertRaises(ValueError):
            assert_role_mounts("tool",volume,bad,source_root=ROOT)
        with self.assertRaises(ValueError):
            assert_role_mounts("tool",volume,good[:-1],source_root=ROOT)
        missing_source=[dict(x) for x in good]
        del missing_source[1]["Source"]
        with self.assertRaises(ValueError):
            assert_role_mounts("tool",volume,missing_source,source_root=ROOT)

    def test_mounts_refuse_unpinned_host_source(self):
        volume=owned_names(4)["tool_volume"]
        bad=mock_mounts(volume)
        bad[1]["Source"]=str((ROOT/"satelligence"/"controller_tool_uid_policy.py").resolve())
        with self.assertRaises(ValueError):
            assert_role_mounts("tool",volume,bad,source_root=ROOT)

    def test_mounts_refuse_nested_target_with_expected_basename(self):
        volume=owned_names(4)["tool_volume"]
        bad=mock_mounts(volume)
        bad[1]["Destination"]="/opt/pilot/untrusted/"+SOURCE_NAMES[0]
        with self.assertRaises(ValueError):
            assert_role_mounts("tool",volume,bad,source_root=ROOT)

    def test_worker_does_not_use_actual_terminal_or_model(self):
        s=WORKER.read_text("utf-8")
        self.assertIn('"actual_SDK_terminal_tool_invoked":False',s)
        self.assertIn('"model_requests":0',s)
        self.assertIn('"sdk_tool_actions":0',s)
        self.assertNotIn("TerminalExecutor(",s)
        self.assertNotIn("send_message(",s)
        self.assertNotIn("subprocess.Popen(",s)
        self.assertNotIn("os.system(",s)

    def test_worker_controller_holds_guarded_write_until_stop(self):
        s=WORKER.read_text("utf-8")
        self.assertIn("with lease.guarded_write(1):",s)
        self.assertIn("while not done.exists():",s)
        self.assertIn("lease.release(1)",s)
        self.assertIn("CONTROLLER_STOP_DEADLINE_EXCEEDED",s)

class NativeReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.latest=read(5)
        cls.steps={s["role"]:s for s in cls.latest["steps"]}

    def test_native_success_has_five_actual_stages(self):
        d=self.latest
        self.assertEqual(len(d["steps"]),5)
        self.assertEqual([v["role"] for v in d["steps"]],
          ["controller-started","controller-health","tool","outsider",
           "controller-released"])
        self.assertTrue(d["controller_and_tool_concurrent"])

    def test_controller_actual_mounts_inspected(self):
        self.assertTrue(self.steps["controller-started"]["mount_policy_verified"])
        self.assertEqual(self.steps["controller-started"]["uid"],10001)
        self.assertTrue(self.steps["controller-health"]["strict_real_lease_record_alive"])

    def test_tool_distinct_uid_and_volume_while_controller_running(self):
        t=self.steps["tool"]
        self.assertEqual(t["uid"],10002)
        self.assertTrue(t["controller_still_running"])
        self.assertTrue(t["controller_volume_isolated_from_tool_role"])
        self.assertTrue(t["role_container_removed"])
        self.assertTrue(t["checks"]["controller_private_state_absent"])
        self.assertTrue(t["checks"]["tool_only_has_its_own_named_volume"])
        self.assertTrue(t["checks"]["tool_synthetic_scratch_write_passed"])
        self.assertFalse(t["checks"]["executed_actual_OpenHands_terminal_tool"])

    def test_readonly_negative_UID_dac_denials_concurrent(self):
        t=self.steps["outsider"]
        self.assertEqual(t["uid"],10002)
        self.assertTrue(t["controller_still_running"])
        self.assertEqual(set(t["checks"]),{
            "cannot_create_controller_child",
            "cannot_open_controller_directory",
            "cannot_read_lease",
            "cannot_write_controller_lock",
        })
        self.assertTrue(all(t["checks"].values()))

    def test_controller_exact_release_and_log(self):
        self.assertTrue(self.steps["controller-released"]["real_strict_lease_released"])
        self.assertEqual(self.steps["controller-released"]["uid"],10001)
        log=NATIVE/"attempt-05-controller.log"
        self.assertEqual(sha(log.read_bytes()),
                         self.steps["controller-released"]["log_sha256"])
        lines=[x for x in log.read_bytes().splitlines() if x.startswith(b"{")]
        messages=[json.loads(x) for x in lines]
        self.assertEqual([x["status"] for x in messages],
                         ["controller-ready","controller-released"])

    def test_success_receipt_pins_qualified_historical_source(self):
        d=self.latest
        self.assertEqual(d["source_sha256"]["policy_sha256"],
                         HISTORICAL_NATIVE_POLICY_SHA)
        self.assertEqual(d["source_sha256"]["worker_sha256"],SHA_WORKER)
        self.assertEqual(d["source_sha256"]["strict_lock_sha256"],SHA_STRICT)
        self.assertEqual(d["source_sha256"]["atomic_lease_sha256"],SHA_ATOMIC)
        self.assertEqual(d["manifest_sha256"],HISTORICAL_NATIVE_MANIFEST_SHA)
        self.assertNotEqual(HISTORICAL_NATIVE_POLICY_SHA,SHA_SOURCE)
        self.assertNotEqual(HISTORICAL_NATIVE_MANIFEST_SHA,SHA_MANIFEST)

    def test_final_native_owned_resources_all_gone(self):
        self.assertTrue(self.latest["owned_containers_removed"])
        self.assertTrue(self.latest["owned_volumes_removed"])
        self.assertEqual(len(self.latest["created_volumes"]),2)

    def test_success_raw_tool_role_logs_verified(self):
        for role in ("tool","outsider"):
            with self.subTest(role=role):
                step=self.steps[role]
                raw=(NATIVE/f"attempt-05-{role}.log").read_bytes()
                self.assertEqual(sha(raw),step["raw_log_sha256"])

    def test_previously_passing_fourth_attempt_preserved(self):
        prior=read(4)
        self.assertTrue(prior["controller_and_tool_concurrent"])
        self.assertTrue(prior["owned_containers_removed"])
        self.assertTrue(prior["owned_volumes_removed"])
        self.assertNotEqual(prior["source_sha256"]["policy_sha256"],SHA_SOURCE)
        self.assertEqual(prior["steps"][-1]["role"],"controller-released")

    def test_earlier_three_attempts_refused_and_cleaned(self):
        for n in (1,2,3):
            with self.subTest(n=n):
                d=read(n)
                self.assertFalse(d["controller_and_tool_concurrent"])
                self.assertTrue(d["owned_containers_removed"])
                self.assertTrue(d["owned_volumes_removed"])
                self.assertIn("refused_error",d)

    def test_no_full_app_approval_or_model_actions(self):
        d=self.latest
        self.assertFalse(d["two_full_AgentServerApp_processes_qualified"])
        self.assertFalse(d["actual_OpenHands_tool_executed"])
        self.assertEqual(d["application_admission"],"BLOCKED")
        self.assertFalse(d["ready_for_unattended_coding"])
        self.assertEqual(d["sdk_tool_actions"],0)
        self.assertEqual(d["model_requests"],0)
        self.assertEqual(d["agent_runs"],0)

if __name__=="__main__":
    unittest.main()
