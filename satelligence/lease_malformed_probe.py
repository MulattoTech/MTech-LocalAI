"""Native, disposable malformed-lease security trial for SAT-B01m2f-f.

Both original installed and opt-in candidate classes are exercised only on
fresh synthetic /tmp files. The original bug is *observed*, never enabled in
a user application. No actual AgentServerApp, inference, tool or network.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

IMAGE = "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
INSTALLED = Path("/usr/local/lib/python3.13/site-packages/openhands/agent_server/conversation_lease.py")
SHA_INSTALLED = "df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43"
SOURCE = Path("/opt/pilot/fail_closed_lease.py")
CONTRACT = Path("/opt/pilot/lease-integrity-source-contract-20261120.json")
ROOT = Path("/tmp/sat-b01m2f-f-malformed")

def sha(value: bytes):
    return hashlib.sha256(value).hexdigest()

def require(ok, code):
    if not ok:
        raise RuntimeError(code)

def preflight():
    require(sys.argv == ["/opt/pilot/lease_malformed_probe.py", "--native"],
            "ENTRYPOINT_CHANGED")
    require(os.getuid() == os.geteuid() == 10001
            and os.getgid() == os.getegid() == 10001,
            "RUNNER_NOT_OWNED_NONROOT")
    require(not ROOT.exists() and not Path("/var/run/docker.sock").exists(),
            "NOT_PRIVATE_SYNTHETIC_STATE")
    require(INSTALLED.is_file() and INSTALLED.stat().st_size < 20000
            and sha(INSTALLED.read_bytes()) == SHA_INSTALLED,
            "INSTALLED_LEASE_SOURCE_CHANGED")
    require(SOURCE.is_file() and not SOURCE.is_symlink()
            and SOURCE.stat().st_size < 20000
            and CONTRACT.is_file() and not CONTRACT.is_symlink(),
            "FIXTURE_INPUT_CHANGED")
    manifest = json.loads(CONTRACT.read_bytes())
    require(manifest["parent_commit"] ==
            "b7c3b4bf5f41fd67f6c30725c51cb2fa19eaffdd"
            and manifest["image_id"] == IMAGE
            and manifest["installed_lease_sha256"] == SHA_INSTALLED
            and manifest["candidate_source_sha256"] == sha(SOURCE.read_bytes())
            and manifest["candidate_source_bytes"] == SOURCE.stat().st_size
            and manifest["model_requests_allowed"] is False
            and manifest["application_admission"] == "BLOCKED",
            "SOURCE_CONTRACT_CHANGED")
    ROOT.mkdir(mode=0o700)
    require(ROOT.stat().st_uid == 10001
            and stat.S_IMODE(ROOT.stat().st_mode) == 0o700,
            "OWNED_STATE_MODE_INVALID")
    return manifest

def fresh(name):
    require(type(name) is str and len(name) < 55
            and name.replace("_", "").isalnum(), "UNEXPECTED_CASE_NAME")
    dest = ROOT / name
    require(not dest.exists(), "CASE_DIR_COLLISION")
    dest.mkdir(mode=0o700)
    require(dest.parent == ROOT and dest.stat().st_uid == 10001, "OWNED_CASE_PATH_CHANGED")
    return dest

def main():
    manifest = preflight()
    sys.path.insert(0, "/opt/pilot")
    from fail_closed_lease import FailClosedConversationLease, UnsafeLeaseRecordError
    from openhands.agent_server.conversation_lease import (
        ConversationLease, ConversationLeaseHeldError, ConversationOwnershipLostError,
    )

    # Compare *actual* original installed behavior on a synthetic active lease.
    testdir = fresh("installed_malformed")
    a = ConversationLease(conversation_dir=testdir, owner_instance_id="original-owner", ttl_seconds=60)
    b = ConversationLease(conversation_dir=testdir, owner_instance_id="unauthorized-contender", ttl_seconds=60)
    first = a.claim()
    require(first.generation == 1 and not first.takeover, "ORIGINAL_CLAIM_INVALID")
    try:
        b.claim()
    except ConversationLeaseHeldError:
        pass
    else:
        raise RuntimeError("ORIGINAL_HELD_LEASE_NOT_ENFORCED")
    path = a._lease_path
    original_json = path.read_bytes()
    require(len(original_json) < 1024, "ORIGINAL_LEASE_NOT_BOUNDED")
    path.write_bytes(b"{invalid-json")
    second = b.claim()
    # This SHOULD fail closed in production; the actual installed source
    # currently permits it. Demonstrate only with synthetic files.
    require(second.generation == 1 and not second.takeover,
            "EXPECTED_INSTALLED_FAIL_OPEN_NOT_OBSERVED")
    require(json.loads(path.read_bytes())["owner_instance_id"] ==
            "unauthorized-contender", "SYNTHETIC_FAIL_OPEN_TAKEOVER_NOT_OBSERVED")

    cases = {
        "truncated_json": b"{incomplete-json",
        "empty_file": b"",
        "wrong_root_type": b"[]",
        "generation_true": b'{"owner_instance_id":"safe-owner","generation":true,"expires_at":10000000000}',
        "generation_zero": b'{"owner_instance_id":"safe-owner","generation":0,"expires_at":10000000000}',
        "expiry_nan": b'{"owner_instance_id":"safe-owner","generation":1,"expires_at":NaN}',
        "expiry_string": b'{"owner_instance_id":"safe-owner","generation":1,"expires_at":"never"}',
        "owner_blank": b'{"owner_instance_id":"","generation":1,"expires_at":10000000000}',
        "owner_list": b'{"owner_instance_id":[],"generation":1,"expires_at":10000000000}',
        "unknown_fields": b'{"owner_instance_id":"safe-owner","generation":1,"expires_at":10000000000,"extra":42}',
        "invalid_owner_pid": b'{"owner_instance_id":"safe-owner","generation":1,"expires_at":10000000000,"owner_pid":-5}',
        "duplicate_owner_keys": b'{"owner_instance_id":"safe-owner","owner_instance_id":"other-owner","generation":1,"expires_at":10000000000}',
        "negative_expiry": b'{"owner_instance_id":"safe-owner","generation":1,"expires_at":-1}',
        "oversized_record": b"x" * 4200,
    }
    rejected = []
    for name, injected in cases.items():
        location = fresh(name)
        owner = FailClosedConversationLease(
            conversation_dir=location, owner_instance_id="safe-owner", ttl_seconds=60
        )
        contender = FailClosedConversationLease(
            conversation_dir=location, owner_instance_id="other-owner", ttl_seconds=60
        )
        started = owner.claim()
        require(started.generation == 1, "CANDIDATE_INITIAL_CLAIM_FAILED")
        lease_path = owner._lease_path
        lease_path.write_bytes(injected)
        try:
            contender.claim()
        except UnsafeLeaseRecordError:
            pass
        else:
            raise RuntimeError("MALFORMED_RECORD_ACCEPTED")
        require(lease_path.read_bytes() == injected, "MALFORMED_RECORD_MUTATED")
        try:
            with owner.guarded_write(1):
                pass
        except UnsafeLeaseRecordError:
            pass
        else:
            raise RuntimeError("CURRENT_OWNER_INVALID_RECORD_WRITE_ALLOWED")
        require(lease_path.read_bytes() == injected, "MALFORMED_RECORD_WRITE_SIDE_EFFECT")
        rejected.append(name)

    # Symlink substitution should refuse without altering its synthetic target.
    folder = fresh("symlink")
    x = FailClosedConversationLease(conversation_dir=folder,
                                    owner_instance_id="link-owner", ttl_seconds=60)
    x.claim()
    target = ROOT / "symlink_target.json"
    target.write_bytes(b'{"owner_instance_id":"link-owner","generation":1,"expires_at":10000000000}')
    lease = x._lease_path
    lease.unlink()
    lease.symlink_to(target)
    challenger = FailClosedConversationLease(conversation_dir=folder,
                                             owner_instance_id="other-owner", ttl_seconds=60)
    try:
        challenger.claim()
    except UnsafeLeaseRecordError:
        pass
    else:
        raise RuntimeError("SYMLINK_LEASE_ACCEPTED")
    require(lease.is_symlink() and target.read_bytes() ==
            b'{"owner_instance_id":"link-owner","generation":1,"expires_at":10000000000}',
            "SYMLINK_CASE_CHANGED_TARGET")
    rejected.append("symlink")

    # Positive compatibility with the installed claim/renew/guard/release logic.
    location = fresh("valid_roundtrip")
    owner = FailClosedConversationLease(conversation_dir=location,
                                        owner_instance_id="valid-a", ttl_seconds=60)
    contender = FailClosedConversationLease(conversation_dir=location,
                                            owner_instance_id="valid-b", ttl_seconds=60)
    orig = owner.claim()
    require(orig.generation == 1, "VALID_CLAIM_FAILED")
    with owner.guarded_write(1):
        pass
    try:
        contender.claim()
    except ConversationLeaseHeldError:
        pass
    else:
        raise RuntimeError("VALID_COMPETITOR_NOT_REFUSED")
    owner.renew(1)
    owner.release(1)
    require(not owner._lease_path.exists(), "VALID_OWNER_RELEASE_FAILED")
    next_claim = contender.claim()
    require(next_claim.generation == 1 and next_claim.takeover is False,
            "VALID_NEW_OWNER_CLAIM_FAILED")
    contender.release(next_claim.generation)
    require(not contender._lease_path.exists(), "VALID_FINAL_LEASE_LEFT")

    report = {
        "schema_version":1,"milestone":"SAT-B01m2f-f",
        "result":"INSTALLED_MALFORMED_LEASE_FAIL_OPEN_REPRODUCED_AND_OPT_IN_GUARD_REFUSED",
        "scope":"owned_synthetic_files_single_process_real_installed_lease",
        "original_installed_parser_fail_open_reproduced":True,
        "original_leased_owner_still_alive_during_corruption":True,
        "candidate_rejected_case_names":sorted(rejected),
        "candidate_rejected_count":len(rejected),
        "candidate_preserved_corrupt_bytes":True,
        "candidate_valid_claim_renew_guard_release":True,
        "candidate_deployed_to_live_runtime":False,
        "cross_process_full_app_qualified":False,
        "corrupted_record_production_fail_closed_qualified":False,
        "model_requests":0,"agent_runs":0,"sdk_tool_actions":0,
        "application_admission":"BLOCKED",
        "ready_for_unattended_coding":False,
    }
    print(json.dumps(report,sort_keys=True,separators=(",",":")),flush=True)

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"schema_version":1,"milestone":"SAT-B01m2f-f",
                          "result":"REFUSED","exception_type":type(exc).__name__,
                          "application_admission":"BLOCKED",
                          "ready_for_unattended_coding":False},
                          sort_keys=True),flush=True)
        sys.exit(4)
