"""SAT-B01m2f-e offline checks for the pinned independent-process lease trial.

No subprocess, file lock, Docker workload, socket, model or SDK tool action is
started by these tests. The recorded synthetic native receipts are read-only.
"""
from __future__ import annotations
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/"satelligence"
CHILD=HERE/"multiprocess_lease_child.py"
PROBE=HERE/"multiprocess_lease_probe.py"
CONTRACT=HERE/"multiprocess-lease-source-contract-20261120.json"
SOURCE=ROOT/".state/b01m2f-e-installed/conversation_lease.py"
NATIVE=ROOT/".state/b01m2f-e-native"
SHA_LEASE="df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43"
SHA_CHILD="ca9bd3fd35e6f626a36b556de18c954036cf4cce785c5583f96ab09b90d851d2"
SHA_PROBE="e52cff95b2e7975b9711521814864a1ed17e16402f910cb9678af4635889f1f2"
SHA_MANIFEST="a0136bec19ab54f9b997e0364c033f6a4557a226e49e9e511cf45efa6515b88f"

def sha(value):return hashlib.sha256(value).hexdigest()

class Sources(unittest.TestCase):
    def test_child_exact_source(self):
        self.assertEqual(sha(CHILD.read_bytes()),SHA_CHILD)
        ast.parse(CHILD.read_bytes(),filename=str(CHILD))

    def test_parent_exact_source(self):
        self.assertEqual(sha(PROBE.read_bytes()),SHA_PROBE)
        ast.parse(PROBE.read_bytes(),filename=str(PROBE))

    def test_manifest_exact_source(self):
        self.assertEqual(sha(CONTRACT.read_bytes()),SHA_MANIFEST)

    def test_pinned_installed_lease_exact_source(self):
        raw=SOURCE.read_bytes()
        self.assertEqual(sha(raw),SHA_LEASE)
        ast.parse(raw,filename=str(SOURCE))

    def test_image_parent_and_inference_policy(self):
        m=json.loads(CONTRACT.read_bytes())
        self.assertEqual(m["parent_commit"],"59e9d23f6df0ce128323e683115a4ecbdc197e8d")
        self.assertEqual(m["image_id"],
                         "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertFalse(m["agent_runs_allowed"])
        self.assertFalse(m["agent_tool_actions_allowed"])
        self.assertFalse(m["model_requests_allowed"])
        self.assertEqual(m["application_admission"],"BLOCKED")

    def test_child_and_lease_pins_are_in_manifest(self):
        m=json.loads(CONTRACT.read_bytes())
        self.assertEqual(m["child_source_sha256"],SHA_CHILD)
        self.assertEqual(m["child_source_bytes"],CHILD.stat().st_size)
        self.assertEqual(m["lease_source_sha256"],SHA_LEASE)
        self.assertEqual(m["bounded_test_policy"]["maximum_child_processes"],5)
        self.assertEqual(m["bounded_test_policy"]["time_budget_seconds"],65)

    def test_expected_lease_generation_source(self):
        tree=ast.parse(SOURCE.read_bytes())
        cls=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=="ConversationLease")
        method={x.name:x for x in cls.body if isinstance(x,ast.FunctionDef)}
        self.assertEqual(method["claim"].lineno,122)
        self.assertEqual(method["renew"].lineno,187)
        self.assertEqual(method["guarded_write"].lineno,197)
        self.assertEqual(method["release"].lineno,203)
        self.assertIn("current_generation + 1",SOURCE.read_text("utf-8"))

    def test_lease_owner_death_or_expiry_source(self):
        s=SOURCE.read_text("utf-8")
        self.assertIn("and expires_at > now",s)
        self.assertIn("not self._owner_is_dead(payload)",s)
        self.assertIn("owner_pid = payload.get",s)
        self.assertIn("os.kill(pid, 0)",s)
        self.assertIn("if owner_host != _current_host():",s)

    def test_child_fixed_role_and_command_budget(self):
        s=CHILD.read_text("utf-8")
        self.assertIn("range(12)",s)
        self.assertIn('op in {"claim", "renew", "guard", "release", "stop"}',s)
        self.assertIn("len(line) < 1025",s)
        self.assertIn('ttl_raw in ("2.8", "1.3")',s)
        self.assertIn("owner in OWNERS",s)

    def test_child_exit_normal_is_not_a_refusal(self):
        s=CHILD.read_text("utf-8")
        self.assertIn("except Exception as exc:",s)
        self.assertIn("sys.exit(exit_code)",s)
        self.assertNotIn("except BaseException as exc:",s)

    def test_no_user_tool_shell_or_network_client_in_child(self):
        s=CHILD.read_text("utf-8")
        for pattern in ("subprocess.Popen(", "os.system(", "socket.connect(",
                        "requests.get(", "run=True", "docker run"):
            self.assertNotIn(pattern,s)

    def test_parent_launches_fixed_interpreter_only(self):
        s=PROBE.read_text("utf-8")
        self.assertIn('cmd=["/usr/local/bin/python3.13","-I","-B",str(CHILD),scenario,owner,ttl]',s)
        self.assertIn("shell=False",s)
        self.assertIn("Child.launches<6",s)
        self.assertIn("close_fds=True",s)
        self.assertIn('not Path("/var/run/docker.sock").exists()',s)

    def test_exact_child_only_crash_and_reap(self):
        tree=ast.parse(PROBE.read_bytes())
        cls=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=="Child")
        method=next(x for x in cls.body if isinstance(x,ast.FunctionDef) and x.name=="crash")
        segment=ast.get_source_segment(PROBE.read_text("utf-8"),method)
        self.assertIn("self.process.kill()",segment)
        self.assertIn("self.process.wait(timeout=5)",segment)
        self.assertIn("self.pid>=2",segment)
        self.assertNotIn("killall",segment)
        self.assertNotIn("os.kill(-",segment)

    def test_two_distinct_scenarios_in_code(self):
        s=PROBE.read_text("utf-8")
        self.assertIn('def _renew_crash():',s)
        self.assertIn('def _live_expiry():',s)
        self.assertIn('a.crash()',s)
        self.assertIn('a.process.poll() is None',s)
        self.assertIn('Child.launches==5',s)

    def test_not_full_app_or_cross_host_claim(self):
        s=PROBE.read_text("utf-8")
        self.assertIn('"cross_host_fencing_qualified":False',s)
        self.assertIn('"full_AgentServerApp_in_separate_processes_qualified":False',s)
        self.assertIn('"crash_of_full_application_qualified":False',s)
        self.assertIn('"model_requests":0',s)

    def test_protocol_requires_exact_response_budgets(self):
        s=PROBE.read_text("utf-8")
        self.assertIn("select.select([fd]",s)
        self.assertIn('len(self.buffer)+len(raw)<=8192',s)
        self.assertIn("len(json.dumps(item))<1024",s)
        self.assertIn("CHILD_RESPONSE_TIMEOUT",s)

class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.file=NATIVE/"attempt-02.json"
        cls.raw=cls.file.read_bytes()
        cls.d=json.loads(cls.raw)
        cls.p=cls.d["probe_result"]

    def test_success_receipt_and_source_match(self):
        self.assertEqual(self.d["exit_code"],0)
        self.assertTrue(self.d["container_absent"])
        self.assertEqual(self.d["probe_sha256"],SHA_PROBE)
        self.assertEqual(self.d["child_sha256"],SHA_CHILD)
        self.assertEqual(self.d["contract_sha256"],SHA_MANIFEST)
        self.assertEqual(self.d["raw_log_sha256"],
                         sha((NATIVE/"attempt-02.log").read_bytes()))

    def test_expected_true_installed_lease_result(self):
        self.assertEqual(self.p["result"],
          "REAL_INSTALLED_CONVERSATION_LEASE_INDEPENDENT_PROCESS_RENEWAL_CRASH_AND_EXPIRY_QUALIFIED")
        self.assertEqual(self.p["source_sha256"],SHA_LEASE)
        self.assertEqual(self.p["child_source_sha256"],SHA_CHILD)

    def test_reals_five_independent_child_processes(self):
        self.assertEqual(self.p["independent_child_processes"],5)
        self.assertEqual(self.p["intentionally_killed_owned_child_processes"],1)
        self.assertTrue(self.p["all_owned_children_reaped"])
        self.assertEqual(self.p["unexpected_child_processes"],0)

    def test_live_competing_claim_and_renewals(self):
        case=self.p["renew_then_dead_process_takeover"]
        for key in ("distinct_live_owner_processes",
                    "competing_process_refused_while_owner_alive",
                    "two_real_renewals_extended_expiry",
                    "competing_process_refused_past_original_TTL"):
            with self.subTest(key=key):
                self.assertTrue(case[key])

    def test_dead_owner_takeover_generation_two_before_expiry(self):
        case=self.p["renew_then_dead_process_takeover"]
        self.assertTrue(case["exact_original_child_process_killed_and_reaped"])
        self.assertTrue(case["takeover_while_renewed_expiry_still_future"])
        self.assertEqual(case["new_owner_generation"],2)

    def test_stale_owner_write_renew_release_fenced(self):
        case=self.p["renew_then_dead_process_takeover"]
        for key in ("stale_owner_guarded_write_refused",
                    "stale_owner_renewal_refused",
                    "stale_owner_release_did_not_delete_successor_lease",
                    "successor_owner_guarded_write_and_release"):
            with self.subTest(key=key):
                self.assertTrue(case[key])
        self.assertFalse(case["remaining_lease_file"])

    def test_live_process_expiry_takeover_generation_two(self):
        case=self.p["live_process_expiry_takeover"]
        self.assertTrue(case["original_owner_process_alive_during_expiry_takeover"])
        self.assertTrue(case["competing_claim_refused_before_TTL"])
        self.assertEqual(case["competing_claim_after_TTL_took_over_generation"],2)

    def test_live_expired_owner_fenced_after_takeover(self):
        case=self.p["live_process_expiry_takeover"]
        self.assertTrue(case["live_stale_owner_write_and_renew_fenced"])
        self.assertTrue(case["old_generation_release_did_not_mutate_successor"])
        self.assertTrue(case["new_owner_guarded_write_and_release"])
        self.assertFalse(case["remaining_lease_file"])

    def test_no_model_tools_or_user_app(self):
        self.assertEqual(self.p["model_requests"],0)
        self.assertEqual(self.p["sdk_tool_actions"],0)
        self.assertEqual(self.p["agent_runs"],0)
        self.assertEqual(self.p["external_network_requests"],0)
        self.assertEqual(self.p["application_admission"],"BLOCKED")
        self.assertFalse(self.p["ready_for_unattended_coding"])

    def test_cross_host_and_full_app_unqualified(self):
        self.assertFalse(self.p["cross_host_fencing_qualified"])
        self.assertFalse(self.p["full_AgentServerApp_in_separate_processes_qualified"])
        self.assertFalse(self.p["crash_of_full_application_qualified"])

    def test_first_refused_attempt_source_and_cleanup_retained(self):
        file=NATIVE/"attempt-01.json"
        d=json.loads(file.read_bytes())
        self.assertEqual(d["exit_code"],4)
        self.assertTrue(d["container_absent"])
        self.assertEqual(d["probe_result"]["result"],"REFUSED")
        self.assertEqual(d["probe_result"]["error_code"],"CHILD_EXIT_UNQUALIFIED")
        self.assertEqual(d["raw_log_sha256"],
                         sha((NATIVE/"attempt-01.log").read_bytes()))

if __name__=="__main__":
    unittest.main()
