"""SAT-B01m2f-f-k — disposable, deny-only authenticated-snapshot native probe.

Source-pinned genuine legacy durable ledger from previous milestone, PLUS an
opt-in in-memory candidate. Both simulated attacker and authority run in one
test UID here; this is expressly NOT trusted key/anchor UID separation.
No OpenHands agent, TerminalAction, model call, public network or action router.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import sys
import time

import deny_only_session_store as legacy
import deny_session_integrity_candidate as candidate

MILESTONE = "SAT-B01m2f-f-k"
SOURCE = Path("/opt/pilot")
BASE = Path("/tmp") / ("sat-b01m2f-f-k-owned-" + secrets.token_hex(8))
EXPECTED_PARENT = "9d03917b9c6f49a276c3c9db4d3730e4989b3ad5"
EXPECTED_LEGACY = "d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96"
PIN = SOURCE / "deny-session-authority-source-contract-20261120.json"
CASES: dict[str, str] = {}


def demand(condition: bool, code: str) -> None:
    if not condition:
        raise AssertionError(code)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def seed(name: str, *, short: bool = False):
    demand(name.isidentifier() and name not in CASES, "CASE_NOT_UNIQUE")
    legacy.ROOT = BASE / name
    legacy.LEDGER = legacy.ROOT / "deny-sessions.json"
    state = legacy.boot(1)
    result = legacy.handle(
        state,
        {"op": "HELLO", "nonce": secrets.token_hex(16),
         "ttl_class": "short" if short else "long"},
        10001,
    )
    demand(result["status"] == "DENY_ALL_ACTIONS",
           "REAL_DURABLE_SEED_NOT_DENY_ONLY")
    state = legacy._read_disk()
    demand(state is not None and len(state["audit"]) == 2,
           "SYNTHETIC_DURABLE_READBACK_FAILED")
    now = min(item["expires_at_ms"] for item in state["sessions"].values()) - 1
    key = secrets.token_bytes(32)
    authority, sealed = candidate.DenyOnlyAuthority.fresh(key, state, now)
    return key, authority, sealed, result, now


def passed(name: str, check: bool, observation: str) -> None:
    demand(check, "NATIVE_CASE_FAILED_" + name)
    CASES[name] = observation


def refused(name: str, op, *, expected: str) -> None:
    try:
        op()
    except candidate.AdmissionRefused as exc:
        passed(name, str(exc) == expected, expected)
        return
    raise AssertionError("UNSAFE_INPUT_ACCEPTED_" + name)


def test_all():
    key, a, sealed, creds, now = seed("valid_authenticated_snapshot")
    passed("valid_authenticated_snapshot",
           a.verify(sealed) == legacy._read_disk(), "VALID_MAC_AND_ANCHOR_ACCEPTED")

    key, a, sealed, creds, now = seed("changed_session_state")
    bad = deepcopy(sealed)
    bad["payload"]["sessions"][creds["session_id"]]["revoked"] = True
    refused("changed_session_state", lambda: a.verify(bad),
            expected="SNAPSHOT_HMAC_REFUSED")

    key, a, sealed, creds, now = seed("unkeyed_audit_rehash")
    bad = deepcopy(sealed)
    bad["payload"]["audit"][-1]["event"] = "BAD_TOKEN_REFUSED"
    entry = bad["payload"]["audit"][-1]
    entry["hash"] = hashlib.sha256(legacy.canonical({
        "seq":entry["seq"], "event":entry["event"],
        "time_ms":entry["time_ms"],"prev":entry["prev"]
    })).hexdigest()
    legacy.validate(bad["payload"])
    refused("unkeyed_audit_rehash", lambda: a.verify(bad),
            expected="SNAPSHOT_HMAC_REFUSED")

    key, a, sealed, creds, now = seed("altered_mac")
    bad = deepcopy(sealed)
    bad["mac"] = "0" * 64 if sealed["mac"] != "0" * 64 else "1" * 64
    refused("altered_mac", lambda: a.verify(bad),
            expected="SNAPSHOT_HMAC_REFUSED")

    key, a, sealed, creds, now = seed("wrong_key_restore")
    mismatch = candidate.DenyOnlyAuthority.restore(
        secrets.token_bytes(32), a.anchor)
    refused("wrong_key_restore", lambda: mismatch.verify(sealed),
            expected="SNAPSHOT_HMAC_REFUSED")

    key, a, sealed, creds, now = seed("missing_anchor")
    refused("missing_anchor",
            lambda: candidate.DenyOnlyAuthority.restore(key, None),
            expected="MISSING_TRUSTED_ANCHOR_REFUSED")

    key, a, sealed, creds, now = seed("changed_source_hash")
    bad = deepcopy(sealed)
    bad["source_sha256"] = "f" * 64
    refused("changed_source_hash", lambda: a.verify(bad),
            expected="SEALED_LEDGER_FIELD_REFUSED")

    key, a, sealed, creds, now = seed("unexpected_snapshot_key")
    bad = deepcopy(sealed)
    bad["unknown"] = True
    refused("unexpected_snapshot_key", lambda: a.verify(bad),
            expected="SEALED_LEDGER_SCHEMA_REFUSED")

    key, a, sealed, creds, now = seed("duplicate_json_key")
    refused("duplicate_json_key",
            lambda: candidate.raw_snapshot(b'{"schema":1,"schema":1}'),
            expected="DUPLICATE_JSON_KEY")

    key, a, sealed, creds, now = seed("nonfinite_json")
    refused("nonfinite_json",
            lambda: candidate.raw_snapshot(b'{"schema":NaN}'),
            expected="INVALID_JSON_CONSTANT")

    key, a, sealed, creds, now = seed("bad_session_expiry")
    bad = deepcopy(sealed)
    bad["payload"]["sessions"][creds["session_id"]]["expires_at_ms"] = True
    refused("bad_session_expiry", lambda: a.verify(bad),
            expected="ORIGINAL_LEDGER_VALIDATION_REFUSED")

    key, a, sealed, creds, now = seed("auth_refused")
    result = a.status(sealed, creds["session_id"], "0" * 64, now)
    passed("auth_refused",
           result == {"status":"AUTH_REFUSED","actions_allowed":False},
           "BAD_BEARER_REFUSED")

    key, a, sealed, creds, now = seed("revocation_irreversible")
    latest, revoke = a.revoke(
        sealed, creds["session_id"], creds["token"], now)
    restored = candidate.DenyOnlyAuthority.restore(key, a.anchor)
    status = restored.status(latest,creds["session_id"],creds["token"],now+100)
    passed("revocation_irreversible",
           revoke["status"] == status["status"] == "SESSION_REVOKED"
           and not revoke["actions_allowed"] and not status["actions_allowed"],
           "REVOKED_DENY_ONLY_AFTER_RESTORE")

    refused("old_signed_replay",
            lambda: restored.verify(sealed),
            expected="TRUSTED_ANCHOR_REPLAY_OR_REPLACEMENT_REFUSED")

    key, a, sealed, creds, now = seed("clock_rollback_after_expiry",short=True)
    expiry = sealed["payload"]["sessions"][creds["session_id"]]["expires_at_ms"]
    out = a.status(sealed,creds["session_id"],creds["token"],expiry+1)
    demand(out["status"]=="SESSION_EXPIRED", "EXPIRED_NOT_LATCHED")
    resumed = candidate.DenyOnlyAuthority.restore(key,a.anchor)
    refused("clock_rollback_after_expiry",
            lambda: resumed.status(sealed,creds["session_id"],creds["token"],expiry-1),
            expected="CLOCK_ROLLBACK_REFUSED")
    out = resumed.status(sealed,creds["session_id"],creds["token"],expiry+500)
    passed("expiry_latched_forward_after_rollback_refusal",
           out["status"]=="SESSION_EXPIRED" and not out["actions_allowed"],
           "IRREVERSIBLE_EXPIRED_STATUS")

    key, a, sealed, creds, now = seed("backwards_observation_before_expiry")
    a.status(sealed,creds["session_id"],creds["token"],now)
    refused("backwards_observation_before_expiry",
            lambda:a.status(sealed,creds["session_id"],creds["token"],now-1),
            expected="CLOCK_ROLLBACK_REFUSED")

    key, a, sealed, creds, now = seed("invalid_observed_bool")
    refused("invalid_observed_bool",
            lambda:a.status(sealed,creds["session_id"],creds["token"],True),
            expected="TIME_OBSERVATION_INVALID")

    key, a, sealed, creds, now = seed("forward_clock_jump_hazard",short=True)
    expiry = sealed["payload"]["sessions"][creds["session_id"]]["expires_at_ms"]
    out = a.status(sealed,creds["session_id"],creds["token"],expiry+20000000)
    passed("forward_clock_jump_hazard",
           out["status"]=="SESSION_EXPIRED" and not out["actions_allowed"],
           "FORWARD_CLOCK_JUMP_CAN_EXPIRE_EARLY")

    key, a, sealed, creds, now = seed("no_observed_expiry_limitation",short=True)
    expiry = sealed["payload"]["sessions"][creds["session_id"]]["expires_at_ms"]
    # There was no trusted future observation. Software cannot infer that
    # the physical clock *should* already have passed expiry.
    result = a.status(sealed,creds["session_id"],creds["token"],expiry-1)
    passed("no_observed_expiry_limitation",
           result["status"]=="ACTIVE_DENY_ALL_ACTIONS"
           and not result["actions_allowed"],
           "NO_INDEPENDENT_CLOCK_ATTESTATION")

    demand(len(CASES)==20,"NATIVE_CASE_COUNT_INCOMPLETE")


def main():
    demand(
        sys.argv == [str(Path(__file__).resolve()),"--native"]
        and os.name=="posix"
        and os.getuid()==os.geteuid()==10002
        and os.getgid()==os.getegid()==10003,
        "FIXED_UNTRUSTED_TEST_IDENTITY_REQUIRED",
    )
    demand(not Path("/var/run/docker.sock").exists(), "DOCKER_SOCKET_PRESENT")
    contract = json.loads(PIN.read_bytes())
    demand(contract["parent_commit"]==EXPECTED_PARENT
           and contract["previous_store_sha256"]==EXPECTED_LEGACY
           and sha(Path(legacy.__file__))==EXPECTED_LEGACY
           and contract["candidate_sha256"]==sha(Path(candidate.__file__))
           and contract["native_worker_sha256"]==sha(Path(__file__))
           and contract["actions_allowed"] is False
           and contract["application_admission"]=="BLOCKED",
           "SOURCE_PIN_OR_NO_ACTION_CONTRACT_REFUSED")
    demand(not BASE.exists() and not BASE.is_symlink(), "UNOWNED_BASE_COLLISION")
    os.umask(0o077)
    BASE.mkdir(mode=0o700)
    try:
        test_all()
        result = {
            "milestone":MILESTONE,"result":"DENY_ONLY_AUTHENTICITY_AND_TIME_CANDIDATE_TESTED",
            "source_pinned_native_cases":len(CASES),"cases":CASES,
            "same_UID_backend_and_authority_in_fixture":True,
            "protected_external_anchor_store_implemented":False,
            "cross_reboot_or_cross_host_key_management_qualified":False,
            "genuine_legacy_durable_synthetic_seed":True,
            "production_ledger_modified":False,
            "real_agent_initialized":False,
            "clock_attestation_qualified":False,
            "application_admission":"BLOCKED",
            "ready_for_unattended_coding":False,
            "execution":{"model_requests":0,"agent_runs":0,"SDK_tool_actions":0,
                         "TerminalAction":0,"user_shell_commands":0,"public_listeners":0},
        }
        print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
    finally:
        demand(BASE.parent==Path("/tmp") and
               BASE.name.startswith("sat-b01m2f-f-k-owned-")
               and BASE.is_dir() and not BASE.is_symlink(),
               "REFUSE_UNOWNED_CLEANUP")
        shutil.rmtree(BASE)


if __name__=="__main__":
    main()
