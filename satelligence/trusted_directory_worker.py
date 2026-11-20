"""SAT-B01m2f-f-d — fixed synthetic UID directory-boundary worker.

Modes run in separately owned Docker containers sharing one new named volume.
The worker cannot access host homes, Docker socket, cloud services or models.
It never executes an SDK tool or an agent run.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

POLICY=Path("/opt/pilot/trusted_lease_boundary.py")
WORKER=Path("/opt/pilot/trusted_directory_worker.py")
STRICT=Path("/opt/pilot/strict_native_lease_lock.py")
ATOMIC=Path("/opt/pilot/fail_closed_atomic_lease.py")
MANIFEST=Path("/opt/pilot/trusted-directory-source-contract-20261120.json")
ROOT=Path("/tmp/sat-b01m2f-f-d")
PRIVATE=ROOT/"controller"
CONVERSATION=PRIVATE/"owned-conversation"
LEASE=CONVERSATION/"owner_lease.json"
LOCK=CONVERSATION/".owner_lease.lock"

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def require(condition:bool, code:str):
    if not condition:
        raise RuntimeError(code)

def report(value:dict):
    print(json.dumps(value,sort_keys=True,separators=(",",":")),flush=True)

def preflight():
    require(len(sys.argv)==2 and sys.argv[1] in
            ("--controller","--outside-uid","--same-uid"),
            "FIXED_WORKER_ROLE_INVALID")
    role=sys.argv[1]
    expected=10002 if role=="--outside-uid" else 10001
    require(os.name=="posix"
            and os.getuid()==os.geteuid()==expected
            and os.getgid()==os.getegid()==expected,
            "NONROOT_UID_ROLE_CHANGED")
    require(not Path("/var/run/docker.sock").exists(),
            "DOCKER_SOCKET_MOUNTED")
    manifest=json.loads(MANIFEST.read_bytes())
    pins=[
      ("policy_sha256",POLICY),
      ("worker_sha256",WORKER),
      ("strict_candidate_sha256",STRICT),
      ("atomic_candidate_sha256",ATOMIC),
    ]
    require(all(sha(path.read_bytes())==manifest[key] for key,path in pins)
            and manifest["parent_commit"]=="f47c7f3bcbb2bbca91f902428f6c04aee6a2a989"
            and manifest["controller_uid"]==10001
            and manifest["untrusted_uid"]==10002
            and manifest["application_admission"]=="BLOCKED"
            and manifest["model_requests_allowed"] is False
            and manifest["sdk_tool_actions_allowed"] is False,
            "SOURCE_OR_SECURITY_CONTRACT_CHANGED")
    require(ROOT.parent==Path("/tmp")
            and not ROOT.is_symlink(),
            "ROOT_PATH_CHANGED")
    return role

def controller():
    require(not ROOT.exists() and not ROOT.is_symlink(),"PRIVATE_ROOT_COLLISION")
    for directory in (ROOT,PRIVATE,CONVERSATION):
        directory.mkdir(mode=0o700)
        directory.chmod(0o700)
        require(directory.lstat().st_uid==10001 and
                stat.S_IMODE(directory.lstat().st_mode)==0o700,
                "PRIVATE_DIR_CREATED_UNSAFE")
    sys.path.insert(0,"/opt/pilot")
    from trusted_lease_boundary import verify_private_boundary
    fresh=verify_private_boundary(require_lock=False)
    from strict_native_lease_lock import StrictNativeLockConversationLease
    lease=StrictNativeLockConversationLease(
        conversation_dir=CONVERSATION,
        owner_instance_id="sat-b01m2f-f-d-synthetic-controller",
        ttl_seconds=60.0,
    )
    claim=lease.claim()
    require(claim.generation==1 and claim.takeover is False,
            "REAL_LEASE_CLAIM_FAILED")
    with lease.guarded_write(1):
        pass
    persisted=verify_private_boundary(require_lock=True)
    require(LOCK.is_file() and LEASE.is_file()
            and LOCK.lstat().st_uid==10001
            and LEASE.lstat().st_uid==10001,
            "OWNED_LEASE_FILE_INVALID")
    return {
        "controller_owned_private_root_mode_0700":True,
        "trusted_ancestor_root_sticky":fresh["trusted_ancestor_is_root_owned_sticky_tmp"],
        "three_real_owned_private_dir_inodes":persisted["root_inodes_verified"],
        "strict_native_lease_claim_generation_one":True,
        "strict_native_lease_guard_succeeded":True,
        "lock_regular_owned_nofollow_checked":persisted["lock_regular_nofollow_if_present"],
        "controller_uid":10001,
        "model_requests":0,"sdk_tool_actions":0,"agent_runs":0,
    }

def reject_permission(operation, code):
    try:
        operation()
    except PermissionError as exc:
        require(exc.errno in (errno.EACCES,errno.EPERM),
                code+"_WRONG_ERROR")
        return True
    else:
        raise RuntimeError(code+"_UNEXPECTED_SUCCESS")

def outsider():
    require(ROOT.lstat().st_uid==10001
            and stat.S_IMODE(ROOT.lstat().st_mode)==0o700
            and ROOT.parent==Path("/tmp"),
            "OWNER_DIRECTORY_NOT_PRIVATE")
    # Separate UID, no filesystem privileges. All writes are synthetic
    # attempts against the newly owned named-volume fixture only.
    test={
      "untrusted_uid_cannot_open_controller_dir":
        reject_permission(lambda:os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY),
                          "UNTRUSTED_OPEN_DIR"),
      "untrusted_uid_cannot_read_lease":
        reject_permission(lambda:LEASE.read_bytes(),"UNTRUSTED_READ_LEASE"),
      "untrusted_uid_cannot_write_lock":
        reject_permission(lambda:LOCK.write_bytes(b"unauthorized"),
                          "UNTRUSTED_WRITE_LOCK"),
      "untrusted_uid_cannot_create_inside_controller":
        reject_permission(lambda:(ROOT/"untrusted-new").mkdir(),
                          "UNTRUSTED_CREATE_CHILD"),
    }
    # Sticky-bit root /tmp must also block other-UID rename/removal of
    # a root entry owned by controller UID.
    test["untrusted_uid_cannot_rename_owned_root"]=reject_permission(
       lambda:os.replace(ROOT,ROOT.parent/"sat-b01m2f-f-d-untrusted-renamed"),
       "UNTRUSTED_RENAME_ROOT")
    test["untrusted_uid_cannot_stat_private_lease"]=reject_permission(
       lambda:LEASE.stat(),"UNTRUSTED_STAT_LEASE")
    # A process lacking traverse permission cannot verify file existence
    # inside the protected directory. The following controller-UID step
    # independently verifies the protected record and lock still exist.
    require(not (ROOT.parent/"sat-b01m2f-f-d-untrusted-renamed").exists(),
            "DENIAL_TEST_RENAMED_OWNED_ROOT")
    return {**test,"different_UID":10002,
            "no_permissions_added":True,
            "model_requests":0,"sdk_tool_actions":0,"agent_runs":0}

def same_uid():
    sys.path.insert(0,"/opt/pilot")
    from trusted_lease_boundary import verify_private_boundary
    verified=verify_private_boundary(require_lock=True)
    previous=LOCK.lstat()
    require(previous.st_uid==10001 and stat.S_ISREG(previous.st_mode),
            "CONTROLLER_LOCK_NOT_FOUND")
    replace=CONVERSATION/".owner_lease.lock.synthetic-replacement"
    require(not replace.exists(), "OWNED_REPLACEMENT_COLLISION")
    replace.write_bytes(b"")
    replace.chmod(0o600)
    os.replace(replace,LOCK)
    after=LOCK.lstat()
    require(after.st_ino!=previous.st_ino
            and after.st_uid==previous.st_uid
            and stat.S_IMODE(after.st_mode)==0o600
            and LEASE.is_file()
            and not replace.exists(),
            "SAME_UID_REPLACEMENT_NOT_REPRODUCED")
    # A later static directory verification would pass again, despite
    # replacement, proving why a one-time preflight is not fencing.
    verify_private_boundary(require_lock=True)
    return {
      "controller_uid":10001,
      "separate_same_UID_process_can_replace_lock_inode":True,
      "one_time_directory_preflight_did_not_prevent_replacement":True,
      "verified_lease_record_persisted":True,
      "same_uid_exclusion_qualified":False,
      "model_requests":0,"sdk_tool_actions":0,"agent_runs":0}

def main():
    role=preflight()
    if role=="--controller":result=controller()
    elif role=="--outside-uid":result=outsider()
    else:result=same_uid()
    report({
        "schema_version":1,"milestone":"SAT-B01m2f-f-d",
        "role":role.lstrip("-"),"result":"QUALIFIED_SYNTHETIC_UID_BOUNDARY",
        "checks":result,
        "two_full_AgentServerApp_processes_qualified":False,
        "trusted_same_UID_writers_required":True,
        "cross_host_filesystem_fencing_qualified":False,
        "application_admission":"BLOCKED",
        "ready_for_unattended_coding":False,
    })

if __name__=="__main__":
    try:main()
    except Exception as exc:
        report({"schema_version":1,"milestone":"SAT-B01m2f-f-d",
                "result":"REFUSED","error_type":type(exc).__name__,
                "reason":str(exc)[:70] if type(exc) is RuntimeError else "NOT_DISCLOSED",
                "application_admission":"BLOCKED",
                "ready_for_unattended_coding":False})
        sys.exit(4)
