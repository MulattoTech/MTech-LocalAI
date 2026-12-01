"""SAT-B01m2f-f-i — offline deny-only durable lifecycle regression suite.

No Docker, OpenHands import, runtime terminal, user commands, model, network
socket or persistent state mutation from tests. Pure in-memory ledger policy
uses an intercepted persist() hook; real cross-restart durability is checked
against source-hashed read-only native receipts and raw logs.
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

ROOT=Path(__file__).resolve().parent.parent
HERE=ROOT/"satelligence"
STORE=HERE/"deny_only_session_store.py"
WORKER=HERE/"deny_lifecycle_worker.py"
CONTRACT=HERE/"deny-session-lifecycle-source-contract-20261120.json"
PARENT=HERE/"deny-only-ipc-source-contract-20261120.json"
NATIVE=ROOT/".state/b01m2f-f-i-native"

SHA_STORE="d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96"
SHA_WORKER="d258be929beccea534ef418013ec894bf901b38454c4a0639ccdf16345441237"
SHA_CONTRACT="3019bed1ceb7e78e974bfefff9c1439743276d9d976c201d28e97b53050e86b4"
SHA_PARENT="0a1bae8c35f97e5eb42c93e475e8afa90b992301992e5ec3a725c240b6c40a56"
RESULT="DURABLE_DENY_ONLY_SESSION_RESTART_REPLAY_REVOKE_EXPIRE_AUDIT_QUALIFIED"
EXPECTED=["BOOT","ISSUED","BOOT","REPLAY_REFUSED","REVOKED",
          "SESSION_REVOKED","ISSUED_SHORT","SESSION_EXPIRED","PEER_UID_REFUSED"]

def sha(raw:bytes)->str:return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_bytes())

spec=importlib.util.spec_from_file_location("sat_b01m2f_i_pure_durable_store",STORE)
assert spec is not None and spec.loader is not None
POLICY=importlib.util.module_from_spec(spec)
spec.loader.exec_module(POLICY)

def empty_state():
    state={"schema":1,"boot_count":1,
           "used_nonce_hashes":[],"sessions":{},"audit":[]}
    POLICY._audit(state,"BOOT")
    POLICY.validate(state)
    return state

class ExactSource(unittest.TestCase):
    def test_store_ast_and_sha256(self):
        self.assertEqual(sha(STORE.read_bytes()),SHA_STORE)
        ast.parse(STORE.read_bytes())

    def test_worker_ast_and_sha256(self):
        self.assertEqual(sha(WORKER.read_bytes()),SHA_WORKER)
        ast.parse(WORKER.read_bytes())

    def test_contract_exact_hash(self):
        self.assertEqual(sha(CONTRACT.read_bytes()),SHA_CONTRACT)

    def test_previous_deny_only_handshake_manifest_unchanged(self):
        self.assertEqual(sha(PARENT.read_bytes()),SHA_PARENT)
        self.assertEqual(load(CONTRACT)["prior_deny_only_IPC_source_contract_sha256"],SHA_PARENT)

    def test_pinned_twelve_installed_sources_preserved(self):
        self.assertEqual(load(CONTRACT)["installed_source_files"],
                         load(PARENT)["installed_source_files"])
        self.assertEqual(len(load(CONTRACT)["installed_source_files"]),12)

    def test_fixed_image_parent_AND_Uids(self):
        c=load(CONTRACT)
        self.assertEqual(c["parent_commit"],"18ff6e34a033be955494750a1975ab503d4e6ea3")
        self.assertEqual(c["image_id"],
         "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertEqual((c["controller_uid"],c["backend_uid"],c["outsider_uid"]),
                         (10001,10002,10003))
        self.assertEqual(c["ipc_group_gid"],10003)

    def test_fixed_TTLs_and_durable_nonce_policy(self):
        c=load(CONTRACT)
        self.assertEqual(c["long_lifetime_session_TTL_ms"],120000)
        self.assertEqual(c["short_lifetime_session_TTL_ms"],2000)
        self.assertTrue(c["audit_and_nonce_data_persists_across_one_graceful_backend_restart"])
        self.assertTrue(c["backend_session_record_replaces_atomically_with_fsync"])

    def test_no_tool_actions_or_live_admission_in_contract(self):
        c=load(CONTRACT)
        self.assertFalse(c["SDK_terminal_actions_allowed"])
        self.assertFalse(c["user_shell_commands_allowed"])
        self.assertFalse(c["model_requests_allowed"])
        self.assertFalse(c["agent_runs_allowed"])
        self.assertFalse(c["action_router_present"])
        self.assertFalse(c["live_session_storage_deployed"])
        self.assertFalse(c["two_full_AgentServerApp_instances_qualified"])
        self.assertEqual(c["application_admission"],"BLOCKED")

    def test_source_limits_bounded(self):
        self.assertEqual(POLICY.MAX_BYTES,65536)
        self.assertEqual(POLICY.MAX_EVENTS,96)
        self.assertEqual(POLICY.MAX_SESSIONS,16)
        self.assertEqual(POLICY.MAX_NONCES,32)
        self.assertEqual(POLICY.OWNER_UID,10002)

    def test_store_uses_unique_nofollow_atomic_fsync_replace(self):
        s=STORE.read_text(encoding="utf-8")
        for v in ("secrets.token_hex(16)","os.O_EXCL","os.O_NOFOLLOW",
                  "os.fsync(fd)","os.replace(temp,LEDGER)",
                  "os.fsync(dirfd)","stat.S_IMODE(info.st_mode)==0o600",
                  "LEDGER_READ_INODE_CHANGED"):
            with self.subTest(value=v):self.assertIn(v,s)

    def test_store_duplicate_key_and_invalid_nonfinite_rejected(self):
        s=STORE.read_text(encoding="utf-8")
        self.assertIn("object_pairs_hook=strict_pairs",s)
        self.assertIn("parse_constant=refuse_constant",s)
        self.assertIn('"DUPLICATE_JSON_KEY"',s)

    def test_ledger_private_owner_and_schema_checked(self):
        s=STORE.read_text(encoding="utf-8")
        self.assertIn("stat.S_IMODE(info.st_mode)==0o700",s)
        self.assertIn('stat.S_ISREG(info.st_mode)',s)
        self.assertIn('"LEDGER_AUDIT_HASH_CHAIN_INVALID"',s)
        self.assertIn('"LEDGER_NON_APPEND_UPDATE_REFUSED"',s)

    def test_worker_uses_real_idle_Executor_and_denial_only_TerminalTool(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn("tools=TerminalTool.create(",s)
        self.assertIn("class DenyOnlyExecutor(ToolExecutor)",s)
        self.assertIn("executor=TerminalExecutor(working_dir=str(work)",s)
        self.assertIn("type(pool) is TmuxPanePool",s)
        self.assertIn("len(pool._all_panes)==0",s)

    def test_fixed_native_roles_and_count(self):
        s=WORKER.read_text(encoding="utf-8")
        for v in ('"backend-a"','"backend-b"','"controller-a"',
                  '"controller-b"','"outsider"','"backend-audit"',
                  '"backend-stop"'):
            self.assertIn(v,s)
        self.assertIn('PHASE_CONNECTIONS={"backend-a":1,"backend-b":6}',s)

    def test_no_user_command_or_model_or_network_action_in_worker(self):
        s=WORKER.read_text(encoding="utf-8")
        for unsafe in ("TerminalAction(","executor.execute(","tool.execute(",
                       "send_message(","os.system(","subprocess.Popen(",
                       "subprocess.run(","shell=True","docker run",
                       "socket.AF_INET"):
            with self.subTest(token=unsafe):self.assertNotIn(unsafe,s)
        self.assertIn('"sdk_tool_actions":0',s) if False else None
        self.assertIn('"real_SDK_tool_actions":0',s)
        self.assertIn('"user_shell_commands":0',s)

    def test_controller_token_written_private_and_deleted(self):
        s=WORKER.read_text(encoding="utf-8")
        self.assertIn('CONTROLLER.mkdir(mode=0o700)',s)
        self.assertIn('os.O_CREAT|os.O_EXCL|',s)
        self.assertIn('CREDENTIAL.unlink()',s)
        self.assertIn('no_terminal_actions',s)

class PureLedger(unittest.TestCase):
    def test_empty_boot_state_hash_chain_valid(self):
        state=empty_state()
        self.assertEqual(state["boot_count"],1)
        self.assertEqual(state["audit"][0]["event"],"BOOT")
        self.assertEqual(state["audit"][0]["prev"],"0"*64)
        self.assertEqual(len(state["audit"][0]["hash"]),64)

    def test_canonical_json_is_repeatable(self):
        left=POLICY.canonical({"b":1,"a":"hello"})
        right=POLICY.canonical({"a":"hello","b":1})
        self.assertEqual(left,right)
        self.assertNotIn(b" ",left)

    def test_duplicate_json_key_rejected(self):
        with self.assertRaises(POLICY.UnsafeSessionLedger):
            POLICY.strict_pairs([("nonce","a"),("nonce","b")])

    def test_nan_and_infinity_rejected(self):
        for value in ("NaN","Infinity","-Infinity"):
            with self.subTest(value=value):
                with self.assertRaises(POLICY.UnsafeSessionLedger):
                    POLICY.refuse_constant(value)

    def test_audit_event_mutation_fail_closed(self):
        state=empty_state()
        state["audit"][0]["event"]="ISSUED"
        with self.assertRaises(POLICY.UnsafeSessionLedger):
            POLICY.validate(state)

    def test_audit_hash_mutation_fail_closed(self):
        state=empty_state()
        state["audit"][0]["hash"]="f"*64
        with self.assertRaises(POLICY.UnsafeSessionLedger):
            POLICY.validate(state)

    def test_audit_sequence_duplicate_fail_closed(self):
        state=empty_state()
        STATE=deepcopy(state["audit"][0])
        state["audit"].append(STATE)
        with self.assertRaises(POLICY.UnsafeSessionLedger):
            POLICY.validate(state)

    def test_duplicate_used_nonces_refused(self):
        state=empty_state()
        state["used_nonce_hashes"]=["0"*64,"0"*64]
        with self.assertRaises(POLICY.UnsafeSessionLedger):
            POLICY.validate(state)

    def test_unexpected_state_extra_key_refused(self):
        state=empty_state();state["unexpected"]="anything"
        with self.assertRaises(POLICY.UnsafeSessionLedger):
            POLICY.validate(state)

    def test_nonnumeric_expiry_in_session_refused(self):
        state=empty_state()
        sid="a"*32
        state["used_nonce_hashes"]=["b"*64]
        state["sessions"][sid]={"token_hash":"a"*64,
                                 "expires_at_ms":"never","revoked":False}
        with self.assertRaises(POLICY.UnsafeSessionLedger):
            POLICY.validate(state)

    def test_replay_survives_simulated_restart_without_io(self):
        state=empty_state()
        with patch.object(POLICY,"_persist",lambda _state:None):
            now=int(time.time()*1000)
            with patch.object(POLICY,"now_ms",return_value=now):
                a=POLICY.handle(state,{"op":"HELLO","nonce":"1"*32,
                    "ttl_class":"long"},10001)
            self.assertEqual(a["status"],"DENY_ALL_ACTIONS")
            copy=deepcopy(state);copy["boot_count"]=2
            POLICY._audit(copy,"BOOT")
            with patch.object(POLICY,"now_ms",return_value=now+100):
                b=POLICY.handle(copy,{"op":"HELLO","nonce":"1"*32,
                    "ttl_class":"long"},10001)
            self.assertEqual(b["status"],"REPLAY_REFUSED")
            POLICY.validate(copy)

    def test_token_revocation_and_status_denied_in_memory(self):
        state=empty_state()
        with patch.object(POLICY,"_persist",lambda _state:None):
            a=POLICY.handle(state,{"op":"HELLO","nonce":"a"*32,
                       "ttl_class":"long"},10001)
            self.assertEqual(a["status"],"DENY_ALL_ACTIONS")
            session=a["session_id"];token=a["token"]
            revoke=POLICY.handle(state,{"op":"REVOKE",
                "session_id":session,"token":token},10001)
            status=POLICY.handle(state,{"op":"STATUS",
                "session_id":session,"token":token},10001)
            self.assertEqual(revoke["status"],"SESSION_REVOKED")
            self.assertEqual(status["status"],"SESSION_REVOKED")
            POLICY.validate(state)

    def test_short_session_expiry_denied_in_memory(self):
        state=empty_state()
        with patch.object(POLICY,"_persist",lambda _state:None):
            now=int(time.time()*1000)
            with patch.object(POLICY,"now_ms",return_value=now):
                a=POLICY.handle(state,{"op":"HELLO","nonce":"a"*32,
                    "ttl_class":"short"},10001)
            with patch.object(POLICY,"now_ms",return_value=now+2500):
                status=POLICY.handle(state,{"op":"STATUS",
                    "session_id":a["session_id"],
                    "token":a["token"]},10001)
            self.assertEqual(status["status"],"SESSION_EXPIRED")
            POLICY.validate(state)

    def test_wrong_token_denied_without_server_action(self):
        state=empty_state()
        with patch.object(POLICY,"_persist",lambda _state:None):
            a=POLICY.handle(state,{"op":"HELLO","nonce":"a"*32,
                "ttl_class":"long"},10001)
            denied=POLICY.handle(state,{"op":"REVOKE",
                "session_id":a["session_id"],"token":"0"*64},10001)
            self.assertEqual(denied["status"],"AUTH_REFUSED")
            self.assertFalse(state["sessions"][a["session_id"]]["revoked"])
            POLICY.validate(state)

    def test_invalid_unicode_token_denied_and_not_crashed(self):
        state=empty_state()
        with patch.object(POLICY,"_persist",lambda _state:None):
            a=POLICY.handle(state,{"op":"HELLO","nonce":"a"*32,
                "ttl_class":"long"},10001)
            denied=POLICY.handle(state,{"op":"REVOKE",
                "session_id":a["session_id"],"token":"é"*64},10001)
            self.assertEqual(denied["status"],"AUTH_REFUSED")

    def test_unauthorized_other_uid_never_issues_session(self):
        state=empty_state()
        with patch.object(POLICY,"_persist",lambda _state:None):
            denied=POLICY.handle(state,{"op":"HELLO",
                "nonce":"a"*32,"ttl_class":"long"},10003)
            self.assertEqual(denied["status"],"PEER_UID_REFUSED")
            self.assertEqual(state["sessions"],{})
            POLICY.validate(state)

    def test_action_shaped_schema_refused(self):
        state=empty_state()
        with patch.object(POLICY,"_persist",lambda _state:None):
            denied=POLICY.handle(state,{"op":"ACTION","payload":"echo"},
                                 10001)
            self.assertEqual(denied["status"],"SCHEMA_REFUSED")
            POLICY.validate(state)

class NativeReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load(NATIVE/"attempt-04.json")
        cls.steps={x["stage"]:x for x in cls.data["steps"]}

    def test_qualifying_native_both_backends_and_controller_phase_order(self):
        self.assertEqual(self.data["result"],RESULT)
        self.assertEqual([x["stage"] for x in self.data["steps"]],
          ["backend-a-ready","controller-a","backend-a-released",
           "backend-b-ready","controller-b","outsider","backend-b-released"])

    def test_final_native_source_and_policies_exact(self):
        d=self.data
        self.assertEqual(d["parent_commit"],"18ff6e34a033be955494750a1975ab503d4e6ea3")
        self.assertEqual(d["source_sha256"],{
          "deny_lifecycle_worker.py":SHA_WORKER,
          "deny_only_session_store.py":SHA_STORE,
          "deny-session-lifecycle-source-contract-20261120.json":SHA_CONTRACT
        })
        self.assertEqual(d["application_admission"],"BLOCKED")
        self.assertEqual(d["model_requests"],0)

    def test_backend_restart_loads_durable_prior_state(self):
        self.assertFalse(self.steps["backend-a-ready"]["backend_loaded_old_ledger"])
        self.assertTrue(self.steps["backend-b-ready"]["backend_loaded_old_ledger"])
        self.assertEqual(len(self.data["recorded_audits"]),2)

    def test_first_backend_two_event_audit(self):
        first=self.data["recorded_audits"][0]
        self.assertEqual(first["audit_event_codes"],["BOOT","ISSUED"])
        self.assertEqual(first["audit_event_count"],2)
        self.assertTrue(first["audit_hash_chain_valid"])

    def test_restart_backend_nine_event_audit_exact(self):
        second=self.data["recorded_audits"][1]
        self.assertEqual(second["audit_event_codes"],EXPECTED)
        self.assertEqual(second["audit_event_count"],9)
        self.assertEqual(second["boot_count"],2)
        self.assertEqual(second["durable_nonce_hashes"],2)
        self.assertEqual(second["durable_session_count"],2)
        self.assertEqual(second["revoked_sessions"],1)
        self.assertTrue(second["audit_hash_chain_valid"])

    def test_controller_after_restart_replay_revocation_expiry(self):
        checks=self.steps["controller-b"]["protocol_checks"]
        for key in ("old_client_nonce_replayed_after_backend_restart_refused",
                    "valid_owner_token_revoked_session",
                    "revoked_session_remains_denied",
                    "new_short_lived_session_issued",
                    "short_session_expired_after_real_wall_clock",
                    "controller_synthetic_token_file_deleted"):
            with self.subTest(key=key):self.assertTrue(checks[key])

    def test_original_controller_stored_secret_0600(self):
        checks=self.steps["controller-a"]["protocol_checks"]
        self.assertTrue(checks["controller_session_secret_stored_owned_0600"])
        self.assertTrue(checks["long_lived_session_created"])
        self.assertTrue(checks["no_terminal_actions"])

    def test_backend_real_executor_closed_both_times(self):
        self.assertTrue(self.steps["backend-a-released"]["real_idle_TerminalExecutor_closed"])
        self.assertTrue(self.steps["backend-b-released"]["real_idle_TerminalExecutor_closed"])
        self.assertEqual(self.steps["backend-a-released"]["backend_process_exit_code"],0)
        self.assertEqual(self.steps["backend-b-released"]["backend_process_exit_code"],0)

    def test_outsider_cannot_read_private_ledger_or_authorize(self):
        x=self.steps["outsider"]
        self.assertTrue(x["private_backend_ledger_unreadable"])
        self.assertTrue(x["peer_UID_refused"])

    def test_owned_Docker_resources_all_removed(self):
        self.assertEqual(self.data["resources_removed"],{
          "backend-a":True,"backend-b":True,
          "controller-a":True,"controller-b":True,
          "outsider":True,"ipc_volume":True})

    def test_five_native_raw_logs_still_hash_match(self):
        for stage,role in (("backend-a-released","backend-a"),
                           ("controller-a","controller-a"),
                           ("backend-b-released","backend-b"),
                           ("controller-b","controller-b"),
                           ("outsider","outsider")):
            with self.subTest(role=role):
                raw=(NATIVE/f"attempt-04-{role}.log").read_bytes()
                self.assertEqual(sha(raw),self.steps[stage]["log_sha256"])

    def test_raw_logs_contain_zero_executions(self):
        for role in ("backend-a","controller-a","backend-b",
                     "controller-b","outsider"):
            raw=(NATIVE/f"attempt-04-{role}.log").read_bytes()
            records=[json.loads(line) for line in raw.splitlines()
               if line.startswith(b'{"') and b'"milestone":"SAT-B01m2f-f-i"' in line]
            self.assertTrue(records)
            for record in records:
                self.assertEqual(record["real_SDK_tool_actions"],0)
                self.assertEqual(record["user_shell_commands"],0)
                self.assertEqual(record["model_requests"],0)
                self.assertEqual(record["agent_runs"],0)
                self.assertEqual(record["application_admission"],"BLOCKED")

    def test_previous_two_container_refusal_receipts_retained(self):
        for n in (2,3):
            with self.subTest(n=n):
                d=load(NATIVE/f"attempt-{n:02d}.json")
                self.assertEqual(d["result"],"REFUSED")
                self.assertTrue(all(d["resources_removed"].values()))
                self.assertEqual(d["application_admission"],"BLOCKED")

if __name__=="__main__":
    unittest.main()
