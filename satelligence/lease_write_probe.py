"""SAT-B01m2f-f-b: fixed synthetic native temporary-file lease safety tests.

Original installed lease writing is compared to an undeployed hardened
candidate only inside private /tmp in a network-none disposable container.
No user workspace, model, listener or AgentServerApp is touched.
"""
from __future__ import annotations
import hashlib,json,os
from pathlib import Path
import stat
import sys

IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
SOURCE=Path("/opt/pilot/fail_closed_atomic_lease.py")
MANIFEST=Path("/opt/pilot/lease-write-source-contract-20261120.json")
INSTALLED=Path("/usr/local/lib/python3.13/site-packages/openhands/agent_server/conversation_lease.py")
ROOT=Path("/tmp/sat-b01m2f-f-b")

def digest(data):return hashlib.sha256(data).hexdigest()
def require(ok,code):
    if not ok:raise RuntimeError(code)
def fixture(name):
    require(type(name) is str and name.replace("_","").isalnum()
            and 3<len(name)<50,"FIXTURE_NAME_INVALID")
    p=ROOT/name
    require(not p.exists(),"FIXTURE_COLLISION")
    p.mkdir(mode=0o700)
    return p
def require_regular(file):
    st=file.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_uid==10001
            and st.st_nlink==1 and not file.is_symlink()
            and st.st_size<4096,"LEASE_FILE_NOT_OWNED_REGULAR")

def main():
    require(sys.argv==["/opt/pilot/lease_write_probe.py","--native"],"PROBE_ARGS_INVALID")
    require(os.getuid()==os.geteuid()==os.getgid()==os.getegid()==10001,
            "NONROOT_IDENTITY_INVALID")
    require(not ROOT.exists() and not Path("/var/run/docker.sock").exists(),
            "OWNED_ROOT_UNSAFE")
    m=json.loads(MANIFEST.read_bytes())
    require(m["image_id"]==IMAGE and m["parent_commit"]==
            "30302d28dcdd01354a5ce1e5726b820f0cf093e5"
            and m["installed_lease_sha256"]==digest(INSTALLED.read_bytes())
            and m["candidate_source_sha256"]==digest(SOURCE.read_bytes())
            and m["candidate_deployed_to_live_runtime"] is False,
            "SOURCE_MANIFEST_MISMATCH")
    ROOT.mkdir(mode=0o700)
    require(ROOT.stat().st_uid==10001,"OWNED_ROOT_IDENTITY_INVALID")
    sys.path.insert(0,"/opt/pilot")
    from openhands.agent_server.conversation_lease import ConversationLease
    from fail_closed_atomic_lease import FailClosedConversationLease,UnsafeLeaseRecordError

    # A planted symlink at the original predictable temporary-file name
    # redirects the original installed code's Path.write_text(). Synthetic!
    folder=fixture("original_tmp_symlink")
    sentinel=folder/"sentinel"
    initial=b"synthetic-sentinel-unchanged"
    sentinel.write_bytes(initial)
    temp=folder/"owner_lease.tmp"
    temp.symlink_to(sentinel)
    original=ConversationLease(conversation_dir=folder,
                               owner_instance_id="original-synthetic",ttl_seconds=45)
    original.claim()
    require(sentinel.read_bytes()!=initial
            and original._lease_path.is_symlink()
            and original._lease_path.resolve()==sentinel,
            "INSTALLED_PREDICTABLE_TMP_FOLLOW_NOT_REPRODUCED")
    original_tmp_symlink_follow=True

    # The hardened candidate must ignore that fixed attacker-planted name,
    # never overwrite the sentinel, and write a regular owned record.
    folder=fixture("candidate_tmp_symlink")
    sentinel=folder/"sentinel"
    sentinel.write_bytes(initial)
    temp=folder/"owner_lease.tmp"
    temp.symlink_to(sentinel)
    safe=FailClosedConversationLease(conversation_dir=folder,
                                     owner_instance_id="candidate-synthetic",
                                     ttl_seconds=45)
    own=safe.claim()
    require(own.generation==1 and not own.takeover
            and sentinel.read_bytes()==initial
            and temp.is_symlink() and temp.resolve()==sentinel,
            "CANDIDATE_TMP_SYMLINK_WAS_FOLLOWED")
    require_regular(safe._lease_path)
    require(safe._lease_path.read_bytes()!=initial,
            "CANDIDATE_LEASE_NOT_COMMITTED")
    before=json.loads(safe._lease_path.read_bytes())
    safe.renew(own.generation)
    after=json.loads(safe._lease_path.read_bytes())
    require(after["expires_at"]>=before["expires_at"]
            and sentinel.read_bytes()==initial
            and temp.is_symlink(),
            "CANDIDATE_RENEW_FOLLOWED_SYMLINK")
    with safe.guarded_write(own.generation):
        pass
    require(not list(folder.glob(".owner_lease.json.*.tmp")),
            "CANDIDATE_RANDOM_TMP_NOT_CLEANED")
    safe.release(own.generation)
    require(not safe._lease_path.exists() and sentinel.read_bytes()==initial
            and temp.is_symlink(),
            "CANDIDATE_RELEASE_MUTATED_SENTINEL")

    # An unsafe existing lease-record symlink must be rejected, not taken.
    folder=fixture("candidate_target_symlink")
    sentinel=folder/"sentinel"
    sentinel.write_bytes(initial)
    link=folder/"owner_lease.json"
    link.symlink_to(sentinel)
    owner=FailClosedConversationLease(conversation_dir=folder,
                                      owner_instance_id="not-an-owner",ttl_seconds=45)
    try:
        owner.claim()
    except UnsafeLeaseRecordError:
        pass
    else:
        raise RuntimeError("UNSAFE_LEASE_TARGET_CLAIMED")
    require(sentinel.read_bytes()==initial and link.is_symlink(),
            "UNSAFE_TARGET_SYMLINK_MUTATED")

    # A group/world-writable lease dir should not be trusted for atomic
    # file replacement even if the file itself is owned by this process.
    folder=fixture("writable_parent")
    folder.chmod(0o777)
    owner=FailClosedConversationLease(conversation_dir=folder,
                                      owner_instance_id="unsafe-parent",ttl_seconds=45)
    try:
        owner.claim()
    except UnsafeLeaseRecordError:
        pass
    else:
        raise RuntimeError("UNSAFE_PARENT_DIRECTORY_ACCEPTED")
    require(not owner._lease_path.exists(),"UNSAFE_PARENT_WRITE_OCCURRED")

    # Valid ownership competition must still be correct for a safe parent.
    folder=fixture("candidate_valid_competition")
    a=FailClosedConversationLease(conversation_dir=folder,
                                  owner_instance_id="owner-a",ttl_seconds=45)
    b=FailClosedConversationLease(conversation_dir=folder,
                                  owner_instance_id="owner-b",ttl_seconds=45)
    claim=a.claim()
    from openhands.agent_server.conversation_lease import ConversationLeaseHeldError
    try:
        b.claim()
    except ConversationLeaseHeldError:
        pass
    else:
        raise RuntimeError("VALID_ACTIVE_OWNER_NOT_FENCED")
    a.renew(claim.generation)
    with a.guarded_write(claim.generation):
        pass
    a.release(claim.generation)
    successor=b.claim()
    require(successor.generation==1,"NEW_OWNER_AFTER_RELEASE_FAILED")
    b.release(successor.generation)
    require(not a._lease_path.exists()
            and not list(folder.glob(".owner_lease.json.*.tmp")),
            "VALID_FINAL_CLEANUP_FAILED")

    print(json.dumps({
      "schema_version":1,"milestone":"SAT-B01m2f-f-b",
      "result":"ORIGINAL_PREDICTABLE_TMP_SYMLINK_UNSAFE_CANDIDATE_ATOMIC_WRITE_REFUSED",
      "original_installed_tmp_symlink_follow_reproduced":original_tmp_symlink_follow,
      "candidate_no_follow_tmp_symlink":True,
      "candidate_regular_atomic_lease_written":True,
      "candidate_renewal_preserved_synthetic_sentinel":True,
      "candidate_rejected_existing_target_symlink":True,
      "candidate_rejected_unsafe_parent_permissions":True,
      "candidate_preserved_valid_claim_renew_guard_release":True,
      "temporary_files_left":0,
      "candidate_deployed_to_live_runtime":False,
      "full_AgentServerApp_two_processes_qualified":False,
      "hostile_noncooperating_writer_races_qualified":False,
      "model_requests":0,"sdk_tool_actions":0,"agent_runs":0,
      "application_admission":"BLOCKED","ready_for_unattended_coding":False,
    },sort_keys=True,separators=(",",":")),flush=True)

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print(json.dumps({
          "schema_version":1,"milestone":"SAT-B01m2f-f-b",
          "result":"REFUSED","exception_type":type(exc).__name__,
          "application_admission":"BLOCKED",
          "ready_for_unattended_coding":False
        },sort_keys=True),flush=True)
        sys.exit(4)
