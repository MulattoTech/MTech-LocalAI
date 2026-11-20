"""SAT-B01m2f-f-e — fixed synthetic controller / tool-role worker.

Only controller UID10001 creates or holds a real, source-pinned lease
in a private owned volume. Tool-role UID10002 receives its own volume,
not the controller volume; it performs no actual OpenHands SDK action.
The outsider role tests different-UID denial even under a read-only
shared controller volume. No model, shell, listener or cloud fallback.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT=Path("/tmp/sat-b01m2f-f-e")
STATE=ROOT/"controller"/"lease"
TOOL_DIR=Path("/tmp/sat-b01m2f-f-e-tool")
SOURCE_ROOT=Path("/opt/pilot")
MANIFEST=SOURCE_ROOT/"uid-isolation-source-contract-20261120.json"
ROLES=frozenset({"--controller","--health","--stop","--tool","--outsider"})
UID_CONTROLLER=10001
UID_UNTRUSTED=10002

def require(ok:bool,code:str):
    if not ok:raise RuntimeError(code)

def report(status:str,checks:dict):
    print(json.dumps({
        "schema_version":1,"milestone":"SAT-B01m2f-f-e",
        "role":sys.argv[1].removeprefix("--"),
        "status":status,"checks":checks,
        "two_full_AgentServerApp_processes_qualified":False,
        "actual_SDK_terminal_tool_invoked":False,
        "model_requests":0,"agent_runs":0,"sdk_tool_actions":0,
        "application_admission":"BLOCKED",
        "ready_for_unattended_coding":False,
    },sort_keys=True,separators=(",",":")),flush=True)

def preflight():
    require(len(sys.argv)==2 and sys.argv[1] in ROLES,"ROLE_NOT_ALLOWED")
    role=sys.argv[1]
    uid=UID_UNTRUSTED if role in ("--tool","--outsider") else UID_CONTROLLER
    require(os.name=="posix" and
            os.getuid()==os.geteuid()==uid and
            os.getgid()==os.getegid()==uid,"ROLE_UID_MISMATCH")
    require(not Path("/var/run/docker.sock").exists(),
            "HOST_DOCKER_SOCKET_VISIBLE")
    import hashlib
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    m=json.loads(MANIFEST.read_bytes())
    pins={
      "worker_sha256":SOURCE_ROOT/"uid_role_worker.py",
      "policy_sha256":SOURCE_ROOT/"controller_tool_uid_policy.py",
      "strict_lock_sha256":SOURCE_ROOT/"strict_native_lease_lock.py",
      "atomic_lease_sha256":SOURCE_ROOT/"fail_closed_atomic_lease.py",
    }
    require(m["parent_commit"]=="0379653b42802b9fc8371f0d9841e2d70ed185a4"
            and m["image_id"]==
               "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
            and all(m[k]==sha(p) for k,p in pins.items())
            and m["controller_uid"]==UID_CONTROLLER
            and m["tool_uid"]==UID_UNTRUSTED
            and m["application_admission"]=="BLOCKED"
            and m["model_requests_allowed"] is False
            and m["sdk_tool_actions_allowed"] is False,
            "SOURCE_CONTRACT_FAILED")
    tmp=Path("/tmp").lstat()
    require(stat.S_ISDIR(tmp.st_mode) and tmp.st_uid==0
            and stat.S_IMODE(tmp.st_mode)==0o1777,
            "TMP_MOUNT_NOT_STICKY")
    return m

def create_owned_dir(path:Path):
    require(not path.exists() and not path.is_symlink(),
            "OWNED_DIR_COLLISION")
    path.mkdir(mode=0o700)
    info=path.lstat()
    require(info.st_uid==UID_CONTROLLER
            and stat.S_IMODE(info.st_mode)==0o700,
            "OWNED_DIR_CREATION_UNSAFE")

def _controller():
    require(not ROOT.exists(),"CONTROLLER_PRIVATE_STATE_COLLISION")
    create_owned_dir(ROOT)
    create_owned_dir(ROOT/"controller")
    create_owned_dir(STATE)
    sys.path.insert(0,str(SOURCE_ROOT))
    from strict_native_lease_lock import StrictNativeLockConversationLease
    from controller_tool_uid_policy import CONTROLLER_UID
    require(CONTROLLER_UID==UID_CONTROLLER,"CONTROLLER_POLICY_UID_CHANGED")
    lease=StrictNativeLockConversationLease(
         conversation_dir=STATE,
         owner_instance_id="sat-b01m2f-f-e-lease-controller",
         ttl_seconds=55.0,
    )
    claimed=lease.claim()
    require(claimed.generation==1 and claimed.takeover is False,
            "CONTROLLER_ACTUAL_CLAIM_FAILED")
    lock=STATE/".owner_lease.lock"
    record=STATE/"owner_lease.json"
    require(lock.is_file() and record.is_file()
            and lock.stat().st_uid==UID_CONTROLLER
            and record.stat().st_uid==UID_CONTROLLER
            and stat.S_IMODE(lock.stat().st_mode)==0o600,
            "CONTROLLER_LEASE_NOT_PROTECTED")
    done=STATE/".controller-stop"
    report("controller-ready",{"controller_uid":UID_CONTROLLER,
      "actual_strict_native_lease_claimed":True,
      "generation_one":True,
      "owned_private_0700_tree":True,
      "lock_regular_0600":True,
      "private_controller_volume_mounted":True})
    start=time.monotonic()
    with lease.guarded_write(1):
        while not done.exists():
            require(time.monotonic()-start < 55.0,
                    "CONTROLLER_STOP_DEADLINE_EXCEEDED")
            time.sleep(0.065)
    require(done.is_file() and done.lstat().st_uid==UID_CONTROLLER,
            "STOP_MARKER_UNOWNED")
    done.unlink()
    lease.release(1)
    require(not record.exists() and lock.is_file()
            and lock.stat().st_uid==UID_CONTROLLER,
            "CONTROLLER_LEASE_NOT_RELEASED")
    report("controller-released",{
      "lease_release_and_stable_lock":True,
      "no_user_SDK_terminal_called":True,
      "owning_uid":UID_CONTROLLER,
    })

def _health():
    require(ROOT.is_dir() and STATE.is_dir()
            and STATE.lstat().st_uid==UID_CONTROLLER
            and stat.S_IMODE(STATE.lstat().st_mode)==0o700,
            "HEALTH_OWNED_TREE_NOT_READY")
    lock=STATE/".owner_lease.lock"
    record=STATE/"owner_lease.json"
    require(lock.is_file() and record.is_file()
            and lock.lstat().st_uid==UID_CONTROLLER
            and record.lstat().st_uid==UID_CONTROLLER
            and not (STATE/".controller-stop").exists(),
            "HEALTH_OWNED_LEASE_NOT_READY")
    report("controller-health-ready",{
        "actual_strict_native_lease_record_persisted":True,
        "controller_lease_private_and_owned":True,
        "controller_alive_not_guaranteed_by_this_health_readback":True})

def _stop():
    _health_checks=STATE/"owner_lease.json"
    require(_health_checks.is_file() and
            not (STATE/".controller-stop").exists(),"STOP_NOT_READY")
    stop=STATE/".controller-stop"
    with stop.open("x",encoding="ascii") as f:
        f.write("SAT-B01m2f-f-e stop controller\n")
    stop.chmod(0o600)
    report("controller-stop-authorized",{"owned_stop_marker_created":True})

def _tool():
    require(not ROOT.exists() and not ROOT.is_symlink()
            and not Path("/controller-private").exists(),
            "TOOL_SEES_CONTROLLER_PRIVATE_ROOT")
    require(not TOOL_DIR.exists(),"TOOL_STATE_ALREADY_EXISTS")
    TOOL_DIR.mkdir(mode=0o700)
    info=TOOL_DIR.lstat()
    require(info.st_uid==UID_UNTRUSTED
            and stat.S_IMODE(info.st_mode)==0o700,
            "TOOL_SCRATCH_NOT_OWNED")
    (TOOL_DIR/"synthetic-marker").write_bytes(b"tool-role-no-SDK-actions\n")
    require((TOOL_DIR/"synthetic-marker").is_file(),
            "TOOL_SCRATCH_WRITE_FAILED")
    report("untrusted-role-isolated",{
       "tool_uid":UID_UNTRUSTED,
       "tool_only_has_its_own_named_volume":True,
       "controller_private_state_absent":True,
       "tool_synthetic_scratch_write_passed":True,
       "executed_actual_OpenHands_terminal_tool":False,
    })

def _outsider():
    require(ROOT.lstat().st_uid==UID_CONTROLLER
            and stat.S_IMODE(ROOT.lstat().st_mode)==0o700,
            "OUTSIDER_CONTROLLER_ROOT_NOT_PRESENT")
    def denied(call,code):
        try:call()
        except PermissionError:return True
        else:raise RuntimeError(code)
    checks={
      "cannot_open_controller_directory":
         denied(lambda:os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY),"CAN_OPEN_CONTROLLER_DIR"),
      "cannot_read_lease":
         denied(lambda:(STATE/"owner_lease.json").read_bytes(),"CAN_READ_LEASE"),
      "cannot_write_controller_lock":
         denied(lambda:(STATE/".owner_lease.lock").write_bytes(b"x"),"CAN_WRITE_CONTROLLER_LOCK"),
      "cannot_create_controller_child":
         denied(lambda:(ROOT/"outsider").mkdir(),"CAN_CREATE_CONTROLLER_CHILD"),
    }
    # The controller volume is explicitly read-only in this negative test;
    # UID DAC remains a separate denial that also works when it is mounted.
    report("outsider-readonly-controller-volume-denied",checks)

def main():
    preflight()
    role=sys.argv[1]
    if role=="--controller":_controller()
    elif role=="--health":_health()
    elif role=="--stop":_stop()
    elif role=="--tool":_tool()
    else:_outsider()

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print(json.dumps({
          "schema_version":1,"milestone":"SAT-B01m2f-f-e",
          "role":sys.argv[1].removeprefix("--") if len(sys.argv)==2 else "invalid",
          "status":"REFUSED","error_type":type(exc).__name__,
          "error_code":str(exc)[:90] if type(exc) is RuntimeError else "NOT_DISCLOSED",
          "application_admission":"BLOCKED",
          "ready_for_unattended_coding":False,
        },sort_keys=True),flush=True)
        sys.exit(4)
