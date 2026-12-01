"""SAT-B01m2f-f-k — offline, deny-only HMAC/anchor/time regressions.

Only in-memory synthetic OpenHands-shaped ledger data is manipulated by these
unit tests. Native qualification separately exercised genuine legacy durable
disk writes in one nonroot, network-disabled disposable container. Neither
test path submits a terminal action or makes a model request.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import secrets
import time
import unittest
from unittest.mock import patch

import deny_only_session_store as legacy
import deny_session_integrity_candidate as guard

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "satelligence"
CANDIDATE = HERE / "deny_session_integrity_candidate.py"
WORKER = HERE / "deny_session_authority_probe.py"
CONTRACT = HERE / "deny-session-authority-source-contract-20261120.json"
HISTORICAL_CONTRACT = HERE / "deny-session-authority-source-contract-20261120-historical.json"
CURRENT_PIN = HERE / "deny-session-authority-hardening-source-pin-20261201.json"
PUBLIC = ROOT / "agent-canvas/deny-session-authority-qualification-20261120.json"
PARENT_COMMIT = "9d03917b9c6f49a276c3c9db4d3730e4989b3ad5"
IMAGE = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
LEGACY_HASH = "d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96"
HISTORICAL_CANDIDATE_HASH = "0a3ea952fc04cf9974561fd5d6c1aa6af35746c65f8f5d8c67942b8195a9b81d"
HISTORICAL_CONTRACT_HASH = "7787f83882a5c2c4a0a63d82ee3e503e542d0fcf24c9ead78db1a669782f6c81"

EXPECTED_CASES = {
    "altered_mac", "auth_refused", "backwards_observation_before_expiry",
    "bad_session_expiry", "changed_session_state", "changed_source_hash",
    "clock_rollback_after_expiry", "duplicate_json_key",
    "expiry_latched_forward_after_rollback_refusal",
    "forward_clock_jump_hazard", "invalid_observed_bool",
    "missing_anchor", "no_observed_expiry_limitation",
    "nonfinite_json", "old_signed_replay", "revocation_irreversible",
    "unexpected_snapshot_key", "unkeyed_audit_rehash",
    "valid_authenticated_snapshot", "wrong_key_restore",
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path: Path):
    return json.loads(path.read_bytes())

def fresh(*, ttl="short", when=None):
    now = int(time.time()*1000) if when is None else when
    state = {"schema":1,"boot_count":1,
             "used_nonce_hashes":[],"sessions":{},"audit":[]}
    legacy._audit(state, "BOOT")
    with patch.object(legacy,"now_ms",return_value=now), \
         patch.object(legacy,"_persist",lambda _s:None):
        issued = legacy.handle(
            state, {"op":"HELLO","nonce":secrets.token_hex(16),
                    "ttl_class":ttl}, 10001
        )
    legacy.validate(state)
    key=secrets.token_bytes(32)
    authority,snapshot=guard.DenyOnlyAuthority.fresh(key,state,now)
    return key,authority,snapshot,issued,now


class SourceAndNativeContract(unittest.TestCase):
    def test_immutable_original_legacy_source(self):
        self.assertEqual(sha(HERE/"deny_only_session_store.py"), LEGACY_HASH)

    def test_contract_tracks_previous_commit_and_immutable_image(self):
        c=load(CONTRACT)
        self.assertEqual(c["parent_commit"],PARENT_COMMIT)
        self.assertEqual(c["image_id"],IMAGE)
        self.assertEqual(c["previous_store_sha256"],LEGACY_HASH)

    def test_exact_candidate_worker_source_hashes(self):
        c=load(CONTRACT)
        self.assertEqual(c["candidate_sha256"],sha(CANDIDATE))
        self.assertEqual(c["native_worker_sha256"],sha(WORKER))

    def test_active_worker_contract_tracks_current_deny_only_candidate(self):
        worker_source=WORKER.read_text(encoding="utf-8")
        self.assertIn('PIN = SOURCE / "deny-session-authority-source-contract-20261120.json"',worker_source)
        self.assertIn("contract = json.loads(PIN.read_bytes())",worker_source)
        self.assertIn('contract["candidate_sha256"]==sha(Path(candidate.__file__))',worker_source)
        c=load(CONTRACT)
        self.assertEqual(c["candidate_sha256"],sha(CANDIDATE))
        self.assertEqual(c["native_worker_sha256"],sha(WORKER))
        self.assertEqual(c["native_qualification"],"NOT_RUN")
        self.assertEqual(c["historical_candidate_sha256"],HISTORICAL_CANDIDATE_HASH)
        self.assertEqual(c["historical_native_synthetic_cases"],20)
        self.assertFalse("native_synthetic_cases" in c)
        self.assertFalse(c["actions_allowed"])
        self.assertEqual(c["application_admission"],"BLOCKED")

    def test_original_receipt_contract_hash_is_preserved_separately(self):
        receipt=load(PUBLIC)
        self.assertEqual(sha(HISTORICAL_CONTRACT),HISTORICAL_CONTRACT_HASH)
        self.assertEqual(receipt["source_contract_sha256"],HISTORICAL_CONTRACT_HASH)
        historical=load(HISTORICAL_CONTRACT)
        self.assertEqual(historical["candidate_sha256"],HISTORICAL_CANDIDATE_HASH)

    def test_hardening_source_pin_matches_current_candidate(self):
        pin=load(CURRENT_PIN)
        self.assertEqual(pin["base_commit"],"8ef37b2a54119e685af27faa4707d49e23a42e49")
        self.assertEqual(pin["candidate_sha256"],sha(CANDIDATE))
        self.assertEqual(pin["active_contract_sha256"],sha(CONTRACT))
        self.assertEqual(pin["historical_contract_sha256"],HISTORICAL_CONTRACT_HASH)
        self.assertEqual(pin["scope"],"authenticate status bearer before trusted-anchor mutation")
        self.assertEqual(pin["historical_candidate_sha256"],HISTORICAL_CANDIDATE_HASH)
        self.assertEqual(pin["native_qualification"],"NOT_RUN")
        self.assertFalse(pin["actions_allowed"])

    def test_contract_explicitly_blocks_execution_and_release(self):
        c=load(CONTRACT)
        for field in ("actions_allowed","terminal_actions_allowed",
                      "agent_runs_allowed","model_requests_allowed",
                      "public_listeners_allowed","production_ledger_changed",
                      "hardened_authority_UID_or_service_implemented",
                      "durable_independent_anchor_store_implemented",
                      "attested_monotonic_clock_implemented",
                      "cross_reboot_and_cross_host_fencing_qualified"):
            with self.subTest(field=field): self.assertFalse(c[field])
        self.assertEqual(c["application_admission"],"BLOCKED")

    def test_source_uses_authentic_hmac_and_strict_anchor(self):
        source=CANDIDATE.read_text(encoding="utf-8")
        for token in ("hmac.new(","hmac.compare_digest(",
                      "TrustedAnchor","TRUSTED_ANCHOR_REPLAY_OR_REPLACEMENT_REFUSED",
                      "CLOCK_ROLLBACK_REFUSED","MISSING_TRUSTED_ANCHOR_REFUSED",
                      "PINNED_LEGACY_SHA256","SESSION_REVOKED",
                      "SESSION_EXPIRED","actions_allowed"):
            self.assertIn(token,source)

    def test_candidate_and_native_worker_have_no_execution_path(self):
        for p in (CANDIDATE,WORKER):
            source=p.read_text(encoding="utf-8")
            for value in ("TerminalAction(", "TerminalTool.create(",
                          "TerminalExecutor(", "send_message(",
                          "subprocess.Popen(", "subprocess.run(",
                          "os.system(", "socket.AF_INET", "docker run"):
                with self.subTest(file=p.name,value=value):
                    self.assertNotIn(value,source)

    def test_native_receipt_source_pinned_and_complete(self):
        d=load(PUBLIC)
        self.assertEqual(d["milestone"],"SAT-B01m2f-f-k")
        self.assertEqual(d["native_attempt"],2)
        self.assertEqual(d["source_pinned_native_cases"],20)
        self.assertEqual(set(d["cases"]),EXPECTED_CASES)
        self.assertEqual(d["candidate_sha256"],HISTORICAL_CANDIDATE_HASH)
        self.assertEqual(d["worker_sha256"],sha(WORKER))
        self.assertEqual(d["source_contract_sha256"],HISTORICAL_CONTRACT_HASH)
        self.assertEqual(d["parent_commit"],PARENT_COMMIT)
        self.assertEqual(d["image_id"],IMAGE)

    def test_native_negative_history_preserved_not_accepted(self):
        d=load(PUBLIC)
        self.assertFalse(d["native_attempt_1_accepted"])
        self.assertIn("short-lived",d["native_attempt_1_reason"])

    def test_native_no_uid_isolation_claim_or_live_execution(self):
        d=load(PUBLIC)
        self.assertTrue(d["same_UID_backend_and_authority_in_fixture"])
        for field in ("protected_external_anchor_store_implemented",
                      "cross_reboot_or_cross_host_key_management_qualified",
                      "production_ledger_modified","real_agent_initialized",
                      "clock_attestation_qualified",
                      "installed_OpenHands_lease_vulnerabilities_fixed",
                      "production_action_routing_qualified"):
            with self.subTest(field=field): self.assertFalse(d[field])
        self.assertEqual(d["application_admission"],"BLOCKED")
        self.assertFalse(d["ready_for_unattended_coding"])
        self.assertTrue(d["owned_native_container_removed"])
        self.assertTrue(d["private_case_trees_removed_on_normal_exit"])
        self.assertTrue(d["network_disabled"] and d["read_only_root"])
        self.assertEqual((d["native_uid"],d["native_gid"]),(10002,10003))
        self.assertTrue(all(x==0 for x in d["execution"].values()))

    def test_native_hazards_are_admitted(self):
        d=load(PUBLIC)["cases"]
        self.assertEqual(d["no_observed_expiry_limitation"],
                         "NO_INDEPENDENT_CLOCK_ATTESTATION")
        self.assertEqual(d["forward_clock_jump_hazard"],
                         "FORWARD_CLOCK_JUMP_CAN_EXPIRE_EARLY")
        self.assertEqual(d["clock_rollback_after_expiry"],
                         "CLOCK_ROLLBACK_REFUSED")


class InMemoryCandidate(unittest.TestCase):
    def test_valid_authentic_ledger_roundtrip(self):
        key,a,blob,issued,now=fresh()
        self.assertEqual(a.verify(blob),blob["payload"])
        parsed=guard.raw_snapshot(guard.canonical(blob))
        self.assertEqual(a.verify(parsed),blob["payload"])

    def test_secret_key_format_refused(self):
        key,a,blob,issued,now=fresh()
        with self.assertRaisesRegex(guard.AdmissionRefused,"INDEPENDENT_256_BIT_KEY_REQUIRED"):
            guard.DenyOnlyAuthority.restore(b"weak",a.anchor)

    def test_snapshot_state_modification_refused(self):
        key,a,blob,issued,now=fresh()
        forged=deepcopy(blob)
        forged["payload"]["sessions"][issued["session_id"]]["revoked"]=True
        with self.assertRaisesRegex(guard.AdmissionRefused,"SNAPSHOT_HMAC_REFUSED"):
            a.verify(forged)

    def test_original_unkeyed_audit_can_be_rehashed_but_mac_refuses(self):
        key,a,blob,issued,now=fresh()
        forged=deepcopy(blob)
        entry=forged["payload"]["audit"][-1]
        entry["event"]="BAD_TOKEN_REFUSED"
        entry["hash"]=hashlib.sha256(legacy.canonical({
            "seq":entry["seq"],"event":entry["event"],
            "time_ms":entry["time_ms"],"prev":entry["prev"],
        })).hexdigest()
        legacy.validate(forged["payload"])
        with self.assertRaisesRegex(guard.AdmissionRefused,"SNAPSHOT_HMAC_REFUSED"):
            a.verify(forged)

    def test_wrong_key_denies_snapshot(self):
        key,a,blob,issued,now=fresh()
        wrong=guard.DenyOnlyAuthority.restore(secrets.token_bytes(32),a.anchor)
        with self.assertRaisesRegex(guard.AdmissionRefused,"SNAPSHOT_HMAC_REFUSED"):
            wrong.verify(blob)

    def test_missing_trusted_anchor_never_reinitializes(self):
        key,a,blob,issued,now=fresh()
        with self.assertRaisesRegex(guard.AdmissionRefused,"MISSING_TRUSTED_ANCHOR_REFUSED"):
            guard.DenyOnlyAuthority.restore(key,None)

    def test_wrong_anchor_digest_refused(self):
        key,a,blob,issued,now=fresh()
        from dataclasses import replace
        wrong=guard.DenyOnlyAuthority.restore(key,replace(a.anchor,snapshot_sha256="f"*64))
        with self.assertRaisesRegex(guard.AdmissionRefused,"TRUSTED_ANCHOR_REPLAY_OR_REPLACEMENT_REFUSED"):
            wrong.verify(blob)

    def test_noncanonical_generation_bool_refused(self):
        key,a,blob,issued,now=fresh()
        forged=deepcopy(blob);forged["generation"]=True
        with self.assertRaisesRegex(guard.AdmissionRefused,"SEALED_LEDGER_FIELD_REFUSED"):
            a.verify(forged)

    def test_source_fingerprint_change_refused(self):
        key,a,blob,issued,now=fresh()
        forged=deepcopy(blob);forged["source_sha256"]="f"*64
        with self.assertRaisesRegex(guard.AdmissionRefused,"SEALED_LEDGER_FIELD_REFUSED"):
            a.verify(forged)

    def test_unexpected_envelope_fields_refused(self):
        key,a,blob,issued,now=fresh()
        forged=deepcopy(blob);forged["extra"]=None
        with self.assertRaisesRegex(guard.AdmissionRefused,"SEALED_LEDGER_SCHEMA_REFUSED"):
            a.verify(forged)

    def test_wrong_hmac_domain_refused(self):
        key,a,blob,issued,now=fresh()
        fields={k:v for k,v in blob.items() if k!="mac"}
        forged=deepcopy(blob)
        forged["mac"]=hmac.new(key,b"WRONG-DOMAIN"+guard.canonical(fields),hashlib.sha256).hexdigest()
        with self.assertRaisesRegex(guard.AdmissionRefused,"SNAPSHOT_HMAC_REFUSED"):
            a.verify(forged)

    def test_duplicate_keys_refused_on_raw_parse(self):
        with self.assertRaisesRegex(guard.AdmissionRefused,"DUPLICATE_JSON_KEY"):
            guard.raw_snapshot(b'{"schema":1,"schema":1}')

    def test_invalid_nonfinite_refused_on_raw_parse(self):
        with self.assertRaisesRegex(guard.AdmissionRefused,"INVALID_JSON_CONSTANT"):
            guard.raw_snapshot(b'{"schema":NaN}')

    def test_oversize_raw_input_refused(self):
        with self.assertRaisesRegex(guard.AdmissionRefused,"SNAPSHOT_LENGTH_REFUSED"):
            guard.raw_snapshot(b"A"*(guard.MAX_BYTES+1))

    def test_invalid_session_data_refused_before_hmac(self):
        key,a,blob,issued,now=fresh()
        forged=deepcopy(blob)
        forged["payload"]["sessions"][issued["session_id"]]["expires_at_ms"]=True
        with self.assertRaisesRegex(guard.AdmissionRefused,"ORIGINAL_LEDGER_VALIDATION_REFUSED"):
            a.verify(forged)

    def test_wrong_bearer_never_grants_actions(self):
        key,a,blob,issued,now=fresh()
        out=a.status(blob,issued["session_id"],"0"*64,now)
        self.assertEqual(out,{"status":"AUTH_REFUSED","actions_allowed":False})

    def test_rejected_status_request_does_not_mutate_trusted_anchor(self):
        key,a,blob,issued,now=fresh(ttl="short")
        original=a.anchor
        out=a.status(blob,issued["session_id"],"0"*64,now+60_000)
        self.assertEqual(out,{"status":"AUTH_REFUSED","actions_allowed":False})
        self.assertEqual(a.anchor,original)

    def test_active_session_still_deny_only(self):
        key,a,blob,issued,now=fresh()
        out=a.status(blob,issued["session_id"],issued["token"],now)
        self.assertEqual(out,{"status":"ACTIVE_DENY_ALL_ACTIONS","actions_allowed":False})

    def test_forward_observation_latches_expiry(self):
        key,a,blob,issued,now=fresh()
        expiry=blob["payload"]["sessions"][issued["session_id"]]["expires_at_ms"]
        out=a.status(blob,issued["session_id"],issued["token"],expiry+1)
        self.assertEqual(out["status"],"SESSION_EXPIRED")
        self.assertFalse(out["actions_allowed"])
        self.assertIn(issued["session_id"],a.anchor.expired_ids)

    def test_expiry_cannot_be_undone_by_backwards_time(self):
        key,a,blob,issued,now=fresh()
        expiry=blob["payload"]["sessions"][issued["session_id"]]["expires_at_ms"]
        a.status(blob,issued["session_id"],issued["token"],expiry+1)
        saved=a.anchor
        other=guard.DenyOnlyAuthority.restore(key,saved)
        with self.assertRaisesRegex(guard.AdmissionRefused,"CLOCK_ROLLBACK_REFUSED"):
            other.status(blob,issued["session_id"],issued["token"],expiry-1)
        out=other.status(blob,issued["session_id"],issued["token"],expiry+10)
        self.assertEqual(out["status"],"SESSION_EXPIRED")
        self.assertEqual(other.anchor.expired_ids,saved.expired_ids)

    def test_backwards_time_refused_even_before_expiry(self):
        key,a,blob,issued,now=fresh()
        with self.assertRaisesRegex(guard.AdmissionRefused,"CLOCK_ROLLBACK_REFUSED"):
            a.status(blob,issued["session_id"],issued["token"],now-1)

    def test_invalid_boolean_time_refused(self):
        key,a,blob,issued,now=fresh()
        with self.assertRaisesRegex(guard.AdmissionRefused,"TIME_OBSERVATION_INVALID"):
            a.status(blob,issued["session_id"],issued["token"],True)

    def test_forward_jump_can_expire_early_limit(self):
        key,a,blob,issued,now=fresh()
        expiry=blob["payload"]["sessions"][issued["session_id"]]["expires_at_ms"]
        out=a.status(blob,issued["session_id"],issued["token"],expiry+1000000)
        self.assertEqual(out["status"],"SESSION_EXPIRED")
        self.assertFalse(out["actions_allowed"])

    def test_revocation_survives_authority_object_restore(self):
        key,a,blob,issued,now=fresh(ttl="long")
        new,revoked=a.revoke(blob,issued["session_id"],issued["token"],now+1)
        self.assertEqual(revoked["status"],"SESSION_REVOKED")
        b=guard.DenyOnlyAuthority.restore(key,a.anchor)
        self.assertEqual(b.status(new,issued["session_id"],issued["token"],now+2)["status"],
                         "SESSION_REVOKED")
        self.assertIn(issued["session_id"],b.anchor.revoked_ids)

    def test_old_signed_snapshot_cannot_replay_against_new_anchor(self):
        key,a,blob,issued,now=fresh(ttl="long")
        new,_=a.revoke(blob,issued["session_id"],issued["token"],now+1)
        self.assertEqual(new["generation"],2)
        with self.assertRaisesRegex(guard.AdmissionRefused,"TRUSTED_ANCHOR_REPLAY_OR_REPLACEMENT_REFUSED"):
            a.verify(blob)
        a.verify(new)

    def test_unauthenticated_revocation_refused_without_new_generation(self):
        key,a,blob,issued,now=fresh(ttl="long")
        original=a.anchor
        with self.assertRaisesRegex(guard.AdmissionRefused,"REVOCATION_AUTH_REFUSED"):
            a.revoke(blob,issued["session_id"],"0"*64,now+1)
        self.assertEqual(a.anchor,original)
        self.assertEqual(blob["generation"],1)

    def test_replay_without_future_observation_remains_limit(self):
        key,a,blob,issued,now=fresh()
        expiry=blob["payload"]["sessions"][issued["session_id"]]["expires_at_ms"]
        out=a.status(blob,issued["session_id"],issued["token"],expiry-1)
        self.assertEqual(out["status"],"ACTIVE_DENY_ALL_ACTIONS")
        self.assertFalse(out["actions_allowed"])

    def test_fresh_enrollment_rejects_existing_history(self):
        key,a,blob,issued,now=fresh()
        state=deepcopy(blob["payload"])
        state["boot_count"]+=1
        legacy._audit(state,"BOOT")
        legacy.validate(state)
        with self.assertRaisesRegex(guard.AdmissionRefused,"NOT_FRESH_SYNTHETIC_ENROLLMENT"):
            guard.DenyOnlyAuthority.fresh(key,state,now+1)

    def test_anchor_duplicate_expired_ids_refused(self):
        key,a,blob,issued,now=fresh()
        from dataclasses import replace
        bad=replace(a.anchor,expired_ids=(issued["session_id"],)*2)
        with self.assertRaisesRegex(guard.AdmissionRefused,"TRUSTED_ANCHOR_FORMAT_REFUSED"):
            guard.DenyOnlyAuthority.restore(key,bad)

    def test_restore_wrong_revocation_generation_does_not_change_original(self):
        key,a,blob,issued,now=fresh(ttl="long")
        anchor=a.anchor
        b=guard.DenyOnlyAuthority.restore(key,anchor)
        self.assertEqual(b.verify(blob),blob["payload"])
        self.assertEqual(a.anchor,anchor)

if __name__=="__main__":
    unittest.main()
