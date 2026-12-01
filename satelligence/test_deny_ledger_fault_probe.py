"""SAT-B01m2f-f-j — offline regression checks for a deny-only fault fixture.

All executable tests here run without Docker, SDK tools, model inference,
network access, or user command execution. The native receipt separately
documents bounded, disposable POSIX filesystem mutation and child crashes.
"""
from __future__ import annotations

import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "satelligence"
STORE = HERE / "deny_only_session_store.py"
PROBE = HERE / "deny_ledger_fault_probe.py"
PARENT = HERE / "deny-session-lifecycle-source-contract-20261120.json"
CONTRACT = HERE / "deny-ledger-fault-source-contract-20261120.json"
PUBLIC = ROOT / "agent-canvas" / "deny-ledger-fault-qualification-20261120.json"
EXPECTED_STORE = "d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96"
EXPECTED_PARENT = "3019bed1ceb7e78e974bfefff9c1439743276d9d976c201d28e97b53050e86b4"
IMAGE = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
REFUSED = {
    "truncated_json", "invalid_utf8", "duplicate_json_key",
    "nonfinite_json", "bad_audit_hash", "bad_audit_sequence",
    "bad_session_expiry_type", "world_readable_mode",
    "symlink_ledger", "multi_link_inode", "oversized_record",
}
CRASHES = {"crash_before_replace", "crash_after_replace", "crash_post_commit"}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path: Path):
    return json.loads(path.read_bytes())

spec = importlib.util.spec_from_file_location("sat_b01m2f_j_policy", STORE)
assert spec is not None and spec.loader is not None
STORE_MODULE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(STORE_MODULE)

def empty_boot():
    data = {"schema": 1, "boot_count": 1,
            "used_nonce_hashes": [], "sessions": {}, "audit": []}
    STORE_MODULE._audit(data, "BOOT")
    STORE_MODULE.validate(data)
    return data

class SourceQualification(unittest.TestCase):
    def test_parent_store_unchanged(self):
        self.assertEqual(sha(STORE), EXPECTED_STORE)
        self.assertEqual(sha(PARENT), EXPECTED_PARENT)

    def test_native_probe_python_AST(self):
        ast.parse(PROBE.read_text(encoding="utf-8"))

    def test_testfile_python_AST(self):
        ast.parse(Path(__file__).read_text(encoding="utf-8"))

    def test_new_contract_parent_and_source_hash(self):
        c = load(CONTRACT)
        self.assertEqual(c["parent_commit"],
                         "1649dff9fc0ef88916f53bf3f1c7c95197936664")
        self.assertEqual(c["source_store_sha256"], EXPECTED_STORE)
        self.assertEqual(c["previous_contract_sha256"], EXPECTED_PARENT)
        self.assertEqual(c["probe_sha256"], sha(PROBE))
        self.assertEqual(c["new_test_sha256"], sha(Path(__file__)))
        self.assertEqual(c["image_id"], IMAGE)

    def test_new_contract_denies_execution_and_deployment(self):
        c = load(CONTRACT)
        self.assertFalse(c["SDK_tool_actions_allowed"])
        self.assertFalse(c["agent_runs_allowed"])
        self.assertFalse(c["model_requests_allowed"])
        self.assertFalse(c["user_shell_commands_allowed"])
        self.assertFalse(c["public_listeners_allowed"])
        self.assertFalse(c["production_ledger_changed"])
        self.assertFalse(c["physical_power_loss_qualified"])
        self.assertFalse(c["wall_clock_rollback_resistance_qualified"])
        self.assertFalse(c["hostile_same_UID_authenticity_qualified"])
        self.assertEqual(c["application_admission"], "BLOCKED")

    def test_probe_does_not_import_or_call_agent_or_terminal(self):
        s = PROBE.read_text(encoding="utf-8")
        for unsafe in ("TerminalAction(", "send_message(", "TerminalTool.create(",
                       "TerminalExecutor(", "subprocess.run(", "os.system(",
                       "shell=True", "socket.AF_INET"):
            with self.subTest(pattern=unsafe):
                self.assertNotIn(unsafe, s)
        self.assertIn("os.fork()", s)
        self.assertIn("os._exit(", s)
        self.assertIn("os.replace", s)
        self.assertIn("WALL_CLOCK_ROLLBACK_REVIVES_ACTIVE_STATUS", s)

    def test_native_result_has_exact_case_set(self):
        d = load(PUBLIC)
        self.assertEqual(d["milestone"], "SAT-B01m2f-f-j")
        self.assertEqual(d["test_case_count"], 16)
        self.assertEqual(set(d["cases"]), REFUSED | CRASHES |
                         {"unauthenticated_rewrite", "clock_rollback"})
        self.assertEqual(d["source_sha256"], EXPECTED_STORE)
        self.assertEqual(d["image_id"], IMAGE)

    def test_corrupt_records_fail_closed_in_native_result(self):
        d = load(PUBLIC)
        for case in REFUSED:
            with self.subTest(case=case):
                self.assertEqual(d["cases"][case]["observation"], "FAIL_CLOSED")
                self.assertTrue(d["cases"][case]["error_code"])

    def test_hazards_are_not_mislabelled_as_protection(self):
        d = load(PUBLIC)
        self.assertEqual(d["cases"]["clock_rollback"]["observation"],
                         "WALL_CLOCK_ROLLBACK_REVIVES_ACTIVE_STATUS")
        self.assertEqual(d["cases"]["unauthenticated_rewrite"]["observation"],
                         "UNKEYED_AUTHENTICITY_GAP_CONFIRMED")
        for key in ("clock_rollback_resistance_qualified",
                    "hostile_same_uid_authenticity_qualified",
                    "physical_power_loss_qualified"):
            self.assertFalse(d[key])
        self.assertFalse(d["cases"]["clock_rollback"]["actions_allowed"])
        self.assertFalse(d["cases"]["unauthenticated_rewrite"]["actions_allowed"])

    def test_process_crash_boundaries_report_honestly(self):
        d = load(PUBLIC)["cases"]
        self.assertEqual(d["crash_before_replace"]["audit_events_after_restart"], 2)
        self.assertTrue(d["crash_before_replace"]["stranded_temp_found"])
        for name in ("crash_after_replace", "crash_post_commit"):
            self.assertEqual(d[name]["audit_events_after_restart"], 3)
            self.assertFalse(d[name]["stranded_temp_found"])
        for name in CRASHES:
            self.assertFalse(d[name]["physical_power_loss_qualified"])

    def test_native_environment_and_cleanup_recorded(self):
        d = load(PUBLIC)
        self.assertTrue(d["owned_container_removed"])
        self.assertTrue(d["private_case_trees_removed_on_normal_exit"])
        self.assertTrue(d["network_disabled"])
        self.assertTrue(d["read_only_root"])
        self.assertEqual(d["backend_uid"], 10002)
        self.assertEqual(d["backend_gid"], 10003)
        self.assertEqual(d["application_admission"], "BLOCKED")
        self.assertFalse(d["ready_for_unattended_coding"])
        self.assertTrue(all(x == 0 for x in d["execution"].values()))

class InMemorySecuritySemantics(unittest.TestCase):
    def test_valid_boot_audit(self):
        self.assertEqual(empty_boot()["audit"][0]["event"], "BOOT")

    def test_modified_audit_hash_refuses_validation(self):
        d = empty_boot()
        d["audit"][0]["hash"] = "f" * 64
        with self.assertRaises(STORE_MODULE.UnsafeSessionLedger):
            STORE_MODULE.validate(d)

    def test_modified_event_order_refuses_validation(self):
        d = empty_boot()
        d["audit"][0]["seq"] = 2
        with self.assertRaises(STORE_MODULE.UnsafeSessionLedger):
            STORE_MODULE.validate(d)

    def test_bool_expiry_refused_even_though_bool_is_python_int(self):
        d = empty_boot()
        d["used_nonce_hashes"] = ["a" * 64]
        d["sessions"]["b" * 32] = {"token_hash": "c" * 64,
                                      "expires_at_ms": True, "revoked": False}
        with self.assertRaises(STORE_MODULE.UnsafeSessionLedger):
            STORE_MODULE.validate(d)

    def test_unkeyed_session_change_keeps_valid_hash_chain(self):
        d = empty_boot()
        with patch.object(STORE_MODULE, "_persist", lambda _d: None):
            issued = STORE_MODULE.handle(
                d, {"op": "HELLO", "nonce": "a" * 32, "ttl_class": "long"},
                10001,
            )
        changed = deepcopy(d)
        changed["sessions"][issued["session_id"]]["revoked"] = True
        STORE_MODULE.validate(changed)
        self.assertEqual(d["audit"], changed["audit"])

    def test_wall_clock_rollback_restores_active_status_but_no_actions(self):
        d = empty_boot()
        with patch.object(STORE_MODULE, "_persist", lambda _d: None):
            now = int(time.time() * 1000)
            with patch.object(STORE_MODULE, "now_ms", return_value=now):
                a = STORE_MODULE.handle(
                    d, {"op": "HELLO", "nonce": "a" * 32,
                        "ttl_class": "short"}, 10001)
            q = {"op": "STATUS", "session_id": a["session_id"],
                 "token": a["token"]}
            with patch.object(STORE_MODULE, "now_ms", return_value=now + 3000):
                expired = STORE_MODULE.handle(d, q, 10001)
            with patch.object(STORE_MODULE, "now_ms", return_value=now - 100):
                rolled = STORE_MODULE.handle(d, q, 10001)
        self.assertEqual(expired["status"], "SESSION_EXPIRED")
        self.assertEqual(rolled["status"], "ACTIVE_DENY_ALL_ACTIONS")
        self.assertFalse(expired["actions_allowed"])
        self.assertFalse(rolled["actions_allowed"])
        STORE_MODULE.validate(d)

if __name__ == "__main__":
    unittest.main()
