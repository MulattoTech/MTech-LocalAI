"""SAT-B01m2f-f-c native strict FileLock/inode audit.

Owns a single /tmp fixture inside a network-disabled read-only nonroot
container. The only spawned process is the same fixed public source file in
--child mode. Never modifies installed OpenHands, user files or live runtime.

Observed noncooperating replacement means this candidate is NOT complete
distributed or hostile-filesystem fencing.
"""
from __future__ import annotations
import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
import traceback
from unittest.mock import patch

IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
SOURCE=Path("/opt/pilot/strict_native_lease_lock.py")
PREVIOUS=Path("/opt/pilot/fail_closed_atomic_lease.py")
MANIFEST=Path("/opt/pilot/strict-lock-source-contract-20261120.json")
LEASE_SOURCE=Path("/usr/local/lib/python3.13/site-packages/openhands/agent_server/conversation_lease.py")
UNIX_SOURCE=Path("/usr/local/lib/python3.13/site-packages/filelock/_unix.py")
API_SOURCE=Path("/usr/local/lib/python3.13/site-packages/filelock/_api.py")
ROOT=Path("/tmp/sat-b01m2f-f-c")
FIXED_SOURCE=Path("/opt/pilot/strict_lock_native_probe.py")

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def require(ok: bool, code: str):
    if not ok:raise RuntimeError(code)

def fixture(name: str) -> Path:
    require(type(name) is str and name.replace("_","").isalnum()
            and 3<len(name)<45,"UNEXPECTED_CASE_NAME")
    path=ROOT/name
    require(not path.exists(),"OWNED_CASE_COLLISION")
    path.mkdir(mode=0o700)
    require(path.stat().st_uid==10001 and stat.S_IMODE(path.stat().st_mode)==0o700,
            "OWNED_CASE_IDENTITY_CHANGED")
    return path

def preflight():
    require(os.name=="posix" and os.getuid()==os.geteuid()==10001
            and os.getgid()==os.getegid()==10001,
            "NONROOT_POSIX_REQUIRED")
    require(not Path("/var/run/docker.sock").exists(),"HOST_DOCKER_SOCKET_PRESENT")
    require(not ROOT.exists(),"FIXTURE_ROOT_ALREADY_EXISTS")
    m=json.loads(MANIFEST.read_bytes())
    expected={
        "strict_candidate_sha256":sha(SOURCE.read_bytes()),
        "atomic_candidate_sha256":sha(PREVIOUS.read_bytes()),
        "native_probe_sha256":sha(FIXED_SOURCE.read_bytes()),
        "installed_lease_sha256":sha(LEASE_SOURCE.read_bytes()),
        "filelock_unix_sha256":sha(UNIX_SOURCE.read_bytes()),
        "filelock_api_sha256":sha(API_SOURCE.read_bytes()),
    }
    require(m["image_id"]==IMAGE
            and m["parent_commit"]=="e94676f5813ef919e6a1a6721b8f2e185d8c0ada"
            and m["application_admission"]=="BLOCKED"
            and m["model_requests_allowed"] is False
            and m["sdk_tool_actions_allowed"] is False
            and m["agent_runs_allowed"] is False,
            "MANIFEST_BOUNDARY_CHANGED")
    require(all(m.get(k)==v for k,v in expected.items()),
            "EXACT_SOURCE_PIN_MISMATCH")
    require(m["maximum_native_child_processes"]==1
            and m["cross_host_fencing_qualified"] is False
            and m["candidate_installed_into_full_app"] is False,
            "SECURITY_SCOPE_CHANGED")
    ROOT.mkdir(mode=0o700)
    require(ROOT.stat().st_uid==10001,"OWNED_ROOT_CHANGED")
    return m

def child_entry():
    require(sys.argv==[str(FIXED_SOURCE),"--child","split"],
            "CHILD_ARGUMENTS_INVALID")
    path=ROOT/"split_inode"/".owner_lease.lock"
    require(path.is_file() and path.stat().st_uid==10001
            and not path.is_symlink(), "CHILD_LOCK_UNQUALIFIED")
    from filelock import UnixFileLock
    with UnixFileLock(str(path),timeout=0.5,mode=0o600,
                      fallback_to_soft=False,preserve_lock_file=True):
        print(json.dumps({"status":"acquired_new_path_inode",
                          "pid":os.getpid(),"lock_path_remained":True},
                         sort_keys=True),flush=True)
    return 0

def main():
    require(sys.argv==[str(FIXED_SOURCE),"--native"],"ENTRY_ARGS_INVALID")
    preflight()
    sys.path.insert(0,"/opt/pilot")
    from strict_native_lease_lock import (
        StrictNativeLockConversationLease, UnsafeLeaseLockError,
    )
    from fail_closed_atomic_lease import UnsafeLeaseRecordError
    from openhands.agent_server.conversation_lease import (
        ConversationLeaseHeldError, ConversationOwnershipLostError,
    )
    from filelock import UnixFileLock
    import filelock._unix as unix

    # Native valid roundtrip and cooperative competing owner.
    folder=fixture("valid_native")
    owner=StrictNativeLockConversationLease(
        conversation_dir=folder,owner_instance_id="owner-A",ttl_seconds=6.0)
    rival=StrictNativeLockConversationLease(
        conversation_dir=folder,owner_instance_id="owner-B",ttl_seconds=6.0)
    claim=owner.claim()
    require(claim.generation==1 and claim.takeover is False,
            "NATIVE_CLAIM_INVALID")
    lock=owner._lock_path
    info=lock.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink==1
            and info.st_uid==10001 and stat.S_IMODE(info.st_mode)==0o600,
            "STRICT_LOCK_FILE_INVALID")
    try:rival.claim()
    except ConversationLeaseHeldError:pass
    else:raise RuntimeError("COMPETITOR_NOT_FENCED")
    with owner.guarded_write(1):pass
    owner.renew(1)
    owner.release(1)
    require(not owner._lease_path.exists() and lock.exists()
            and lock.lstat().st_ino==info.st_ino,
            "ORIGINAL_OWNER_RELEASE_OR_LOCK_STABILITY_FAILED")
    successor=rival.claim()
    require(successor.generation==1 and not successor.takeover,
            "NEW_OWNER_AFTER_RELEASE_INVALID")
    rival.release(1)
    require(not rival._lease_path.exists() and lock.lstat().st_ino==info.st_ino,
            "NATIVE_LOCK_INODE_NOT_RETAINED")

    # Original FileLock already refuses a planted lock-path symlink on Linux.
    folder=fixture("planted_symlink")
    sentinel=folder/"sentinel"
    sentinel.write_bytes(b"synthetic-lock-sentinel")
    link=folder/".owner_lease.lock"
    link.symlink_to(sentinel)
    symlink_owner=StrictNativeLockConversationLease(
        conversation_dir=folder,owner_instance_id="foo",ttl_seconds=5.0)
    try:symlink_owner.claim()
    except UnsafeLeaseLockError:pass
    else:raise RuntimeError("STRICT_LOCK_ACCEPTED_PREPLANTED_SYMLINK")
    require(link.is_symlink()
            and sentinel.read_bytes()==b"synthetic-lock-sentinel",
            "SYMLINK_TARGET_MUTATED")

    # Filelock can downgrade to a soft lock on ENOSYS unless explicitly
    # configured to fail closed. Force just that call in a bounded test.
    folder=fixture("unsupported_flock")
    not_supported=StrictNativeLockConversationLease(
        conversation_dir=folder,owner_instance_id="no-soft",ttl_seconds=6.0)
    with patch.object(unix,"_lock_fd_nonblocking",
                      side_effect=OSError(errno.ENOSYS,"synthetic unsupported flock")):
        try:not_supported.claim()
        except OSError as ex:
            require(ex.errno==errno.ENOSYS,"FLOCK_ERROR_CHANGED")
        else:raise RuntimeError("SILENT_SOFT_FALLBACK_ACCEPTED")
    require(not not_supported._lease_path.exists(),
            "FLOCK_FAILURE_WROTE_LEASE")

    # An invalid current payload must remain fail closed.
    folder=fixture("malformed_record")
    corrupted=StrictNativeLockConversationLease(
        conversation_dir=folder,owner_instance_id="original",ttl_seconds=6.0)
    corrupted.claim()
    corrupted._lease_path.write_bytes(b"{synthetic-invalid")
    denied=StrictNativeLockConversationLease(
        conversation_dir=folder,owner_instance_id="other",ttl_seconds=6.0)
    try:denied.claim()
    except UnsafeLeaseRecordError:pass
    else:raise RuntimeError("MALFORMED_RECORD_BYPASSED_STRICT_LOCK")
    require(corrupted._lease_path.read_bytes()==b"{synthetic-invalid",
            "CORRUPT_RECORD_MUTATED")

    # Noncooperating replacement defeats POSIX flock at the pathname level.
    # The strict candidate DETECTS it at scope exit but cannot claim to
    # prevent a new lock holder from acquiring the replacement inode.
    folder=fixture("split_inode")
    a=StrictNativeLockConversationLease(
        conversation_dir=folder,owner_instance_id="old-inode",ttl_seconds=6.0)
    oldinode=None
    saw_replacement=False
    other_acquired=False
    withhold=folder/".owner_lease.lock"
    try:
        with a._strict_lock():
            original=withhold.stat()
            oldinode=original.st_ino
            replacement=folder/"replacement_lock"
            replacement.write_bytes(b"")
            replacement.chmod(0o600)
            os.replace(replacement,withhold)
            require(withhold.stat().st_ino!=oldinode,
                    "NONCOOPERATING_LOCK_PATH_REPLACEMENT_FAILED")
            # Only a child of THIS disposable container may contend.
            run=subprocess.run(
                ["/usr/local/bin/python3.13","-I","-B",
                 str(FIXED_SOURCE),"--child","split"],
                cwd="/",capture_output=True,stdin=subprocess.DEVNULL,
                timeout=10,check=False,
            )
            require(run.returncode==0,"NONCOOPERATING_SPLIT_CHILD_FAILED")
            report=json.loads(run.stdout)
            require(report["status"]=="acquired_new_path_inode"
                    and report["pid"]!=os.getpid()
                    and report["lock_path_remained"] is True,
                    "KERNEL_LOCK_NOT_SEPARATED")
            other_acquired=True
    except UnsafeLeaseLockError as err:
        require(str(err)=="LOCK_INODE_REPLACED_WHILE_HELD",
                "UNEXPECTED_STRICT_LOCK_REFUSAL")
        saw_replacement=True
    require(saw_replacement and other_acquired,
            "PATH_SWAP_UNDETECTED")
    require(not a._lease_path.exists(),"REPLACEMENT_TEST_WRITTEN_LEASE")

    out={
        "schema_version":1,
        "milestone":"SAT-B01m2f-f-c",
        "result":"STRICT_FILELOCK_CANDIDATE_TESTED_NONCOOPERATING_PATH_REPLACEMENT_REMAINS_UNSAFE",
        "native_cooperative_claim_renew_guard_release":True,
        "strict_lock_inode_stable_on_cooperative_release":True,
        "live_competitor_denied_during_unexpired_lease":True,
        "preplanted_lock_symlink_refused":True,
        "forced_ENOSYS_flock_without_soft_fallback_refused":True,
        "malformed_record_still_refused":True,
        "noncooperating_lock_path_swap_detected":True,
        "different_child_PID_could_lock_replacement_inode":other_acquired,
        "cooperative_filelock_only_not_uncooperative_fencing":True,
        "original_FileLock_globally_monkeypatched":False,
        "full_AgentServerApp_two_processes_qualified":False,
        "candidate_deployed_to_live_runtime":False,
        "cross_host_fencing_qualified":False,
        "model_requests":0,"sdk_tool_actions":0,"agent_runs":0,
        "application_admission":"BLOCKED","ready_for_unattended_coding":False,
    }
    print(json.dumps(out,sort_keys=True,separators=(",",":")),flush=True)

if __name__=="__main__":
    try:
        if len(sys.argv)>=2 and sys.argv[1]=="--child":
            sys.exit(child_entry())
        main()
    except Exception as exc:
        frames=[f"{Path(f.filename).name}:{f.lineno}:{f.name}"
                for f in traceback.extract_tb(exc.__traceback__)[-12:]]
        key=(str(exc.args[0]) if type(exc) is KeyError and exc.args
             and isinstance(exc.args[0],str)
             and str(exc.args[0]).replace("_","").isalnum()
             and len(str(exc.args[0]))<65 else "NOT_DISCLOSED")
        print(json.dumps({"schema_version":1,"milestone":"SAT-B01m2f-f-c",
                          "result":"REFUSED","exception_type":type(exc).__name__,
                          "reason":str(exc)[:70] if type(exc) is RuntimeError else "NO_DETAILS",
                          "exception_key":key,
                          "source_frames":frames,
                          "application_admission":"BLOCKED",
                          "ready_for_unattended_coding":False},
                         sort_keys=True),flush=True)
        sys.exit(4)
