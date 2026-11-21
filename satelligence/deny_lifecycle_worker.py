"""SAT-B01m2f-f-i — actual idle terminal plus durable DENY-ONLY lifecycle.

Fixed, synthetic same-host POSIX roles:
  backend-a UID10002: initializes real idle TerminalExecutor, durable boot #1
  controller-a UID10001: real TerminalTool injected deny-only executor, HELLO
  backend-b UID10002: real idle TerminalExecutor, durable boot #2
  controller-b UID10001: replay refusal, revocation, expiry
  outsider UID10003: kernel peer denial and private ledger denial
  backend-stop/backend-audit: exact owner-only test fixture commands

Only protocol metadata, never TerminalAction, user shell commands, models,
SDK tool execution, public TCP, remote action routing or cloud fallback.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import stat
import struct
import sys
import time
import traceback
from types import SimpleNamespace

MILESTONE="SAT-B01m2f-f-i"
PROTO="SAT-B01m2f-f-i/1"
HEAD="18ff6e34a033be955494750a1975ab503d4e6ea3"
IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
S=Path("/opt/pilot")
SELF=S/"deny_lifecycle_worker.py"
STORE_SOURCE=S/"deny_only_session_store.py"
CONTRACT=S/"deny-session-lifecycle-source-contract-20261120.json"
IPC=Path("/tmp/sat-b01m2f-i-socket")
SOCK=IPC/"control.sock"
CONTROLLER=Path("/tmp/sat-b01m2f-i-controller")
CREDENTIAL=CONTROLLER/"synthetic-session-secret.json"
PRIVATE=Path("/work")
UID_CONTROLLER=10001
UID_BACKEND=10002
UID_OUTSIDER=10003
GID_IPC=10003
MAX_REQ=256
MAX_RESPONSE=360
ROLES={
 "backend-a":UID_BACKEND,"backend-b":UID_BACKEND,
 "backend-stop":UID_BACKEND,"backend-audit":UID_BACKEND,
 "controller-a":UID_CONTROLLER,"controller-b":UID_CONTROLLER,
 "outsider":UID_OUTSIDER,
}
PHASE_CONNECTIONS={"backend-a":1,"backend-b":6}
AUDIT_EXPECTED=["BOOT","ISSUED","BOOT","REPLAY_REFUSED",
                "REVOKED","SESSION_REVOKED","ISSUED_SHORT",
                "SESSION_EXPIRED","PEER_UID_REFUSED"]

def digest(raw:bytes)->str:
    return hashlib.sha256(raw).hexdigest()

def require(ok:bool,code:str)->None:
    if not ok:raise RuntimeError(code)

def publish(role:str,status:str,checks:dict)->None:
    print(json.dumps({
       "schema_version":1,"milestone":MILESTONE,
       "role":role,"status":status,"checks":checks,
       "real_SDK_tool_actions":0,"TerminalAction_calls":0,
       "user_shell_commands":0,"model_requests":0,"agent_runs":0,
       "live_deployment_changed":False,
       "remote_action_transport_implemented":False,
       "two_real_AgentServerApp_instances_qualified":False,
       "application_admission":"BLOCKED",
       "ready_for_unattended_coding":False,
    },sort_keys=True,separators=(",",":")),flush=True)

def peer(s:socket.socket)->tuple[int,int,int]:
    require(hasattr(socket,"SO_PEERCRED") and os.name=="posix",
            "KERNEL_PEER_CREDENTIAL_UNAVAILABLE")
    return struct.unpack("3i",s.getsockopt(
        socket.SOL_SOCKET,socket.SO_PEERCRED,struct.calcsize("3i")))

def source_preflight(role:str)->None:
    require(role in ROLES and sys.argv==[str(SELF),"--"+role],
            "UNSUPPORTED_SOURCE_ENTRYPOINT")
    require(os.name=="posix" and os.getuid()==os.geteuid()==ROLES[role]
            and os.getgid()==os.getegid()==GID_IPC,
            "FIXED_NONROOT_UID_GID_REQUIRED")
    require(not Path("/var/run/docker.sock").exists()
            and not Path("/controller-private").exists(),
            "UNEXPECTED_HOST_CONTROL_RESOURCE")
    m=json.loads(CONTRACT.read_bytes())
    require(m["parent_commit"]==HEAD and m["image_id"]==IMAGE
            and m["worker_sha256"]==digest(SELF.read_bytes())
            and m["session_store_sha256"]==digest(STORE_SOURCE.read_bytes())
            and m["controller_uid"]==UID_CONTROLLER
            and m["backend_uid"]==UID_BACKEND
            and m["outsider_uid"]==UID_OUTSIDER
            and m["ipc_group_gid"]==GID_IPC
            and m["SDK_terminal_actions_allowed"] is False
            and m["model_requests_allowed"] is False
            and m["application_admission"]=="BLOCKED",
            "PINNED_SOURCE_OR_NO_ACTION_POLICY_INVALID")
    for item in m["installed_source_files"]:
        path=Path(item["path"])
        require(str(path).startswith("/usr/local/lib/python3.13/site-packages/openhands/")
                and path.is_file() and path.stat().st_size==item["bytes"]
                and digest(path.read_bytes())==item["sha256"],
                "INSTALLED_OPENHANDS_TERMINAL_SOURCE_CHANGED")
    tmp=Path("/tmp").lstat()
    require(stat.S_ISDIR(tmp.st_mode) and tmp.st_uid==0
            and stat.S_IMODE(tmp.st_mode)==0o1777,
            "NEW_SHARED_VOLUME_NOT_ROOT_OWNED_STICKY")
    require(PRIVATE.is_dir() and not PRIVATE.is_symlink(),
            "SEPARATE_PRIVATE_WORK_TMPFS_NOT_PRESENT")

def private_path(role:str)->Path:
    require(role in ("backend-a","backend-b","controller-a","controller-b"),
            "WORK_ROLE_UNQUALIFIED")
    name="backend" if role.startswith("backend") else "controller"
    out=PRIVATE/name
    require(not out.exists() and not out.is_symlink(),
            "OWNED_PRIVATE_WORK_DIR_COLLISION")
    out.mkdir(mode=0o700)
    info=out.lstat()
    require(info.st_uid==os.geteuid() and info.st_gid==GID_IPC
            and stat.S_IMODE(info.st_mode)==0o700,
            "PRIVATE_WORK_DIR_IDENTITY_CHANGED")
    return out

def socket_identity()->None:
    p=IPC.lstat()
    require(stat.S_ISDIR(p.st_mode) and
            (p.st_uid,p.st_gid)==(UID_BACKEND,GID_IPC)
            and stat.S_IMODE(p.st_mode)==0o710,
            "IPC_SOCKET_DIR_IDENTITY_CHANGED")
    f=SOCK.lstat()
    require(stat.S_ISSOCK(f.st_mode)
            and (f.st_uid,f.st_gid)==(UID_BACKEND,GID_IPC)
            and stat.S_IMODE(f.st_mode)==0o660,
            "IPC_SOCKET_OWNER_OR_MODE_CHANGED")

def transact(req:dict,expected:str,*,return_session:bool=False)->dict:
    require(type(req) is dict and type(expected) is str,
            "FIXED_REQUEST_TYPE_CHANGED")
    data=(json.dumps(req,sort_keys=True,separators=(",",":"),
                     ensure_ascii=True)+"\n").encode("ascii")
    require(5<=len(data)<=MAX_REQ,"CLIENT_CONTROL_REQUEST_OVER_BUDGET")
    socket_identity()
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(6.0)
        conn.connect(str(SOCK))
        _,uid,gid=peer(conn)
        require(uid==UID_BACKEND and gid==GID_IPC,
                "CLIENT_DID_NOT_AUTHENTICATE_BACKEND_PEER")
        conn.sendall(data)
        raw=conn.recv(MAX_RESPONSE)
        require(0<len(raw)<=MAX_RESPONSE and raw.endswith(b"\n"),
                "BACKEND_RESPONSE_INCOMPLETE")
    obj=json.loads(raw)
    require(type(obj) is dict and obj.get("protocol")==PROTO
            and obj.get("status")==expected
            and obj.get("actions_allowed") is False,
            "BACKEND_DENY_ONLY_STATUS_CHANGED")
    if return_session:
        require(type(obj.get("session_id")) is str
                and len(obj["session_id"])==32
                and type(obj.get("token")) is str
                and len(obj["token"])==64
                and obj.get("nonce")==req["nonce"],
                "SESSION_ISSUE_TOKEN_OR_NONCE_MISMATCH")
    return obj

def stored_controller_secret(*,fresh:bool)->dict|None:
    if fresh:
        require(not CONTROLLER.exists() and not CONTROLLER.is_symlink(),
                "CONTROLLER_SECRET_ALREADY_EXISTS")
        CONTROLLER.mkdir(mode=0o700)
        return None
    info=CONTROLLER.lstat()
    require(stat.S_ISDIR(info.st_mode)
            and (info.st_uid,info.st_gid)==(UID_CONTROLLER,GID_IPC)
            and stat.S_IMODE(info.st_mode)==0o700,
            "CONTROLLER_SECRET_DIR_NOT_OWNED")
    file=CREDENTIAL.lstat()
    require(stat.S_ISREG(file.st_mode) and file.st_nlink==1
            and (file.st_uid,file.st_gid)==(UID_CONTROLLER,GID_IPC)
            and stat.S_IMODE(file.st_mode)==0o600,
            "CONTROLLER_SECRET_FILE_INVALID")
    fd=os.open(CREDENTIAL,os.O_RDONLY|os.O_NOFOLLOW)
    try:raw=os.read(fd,600)
    finally:os.close(fd)
    data=json.loads(raw)
    require(type(data) is dict
            and set(data)=={"nonce","session_id","token"}
            and all(type(x) is str for x in data.values())
            and len(data["nonce"])==32
            and len(data["session_id"])==32
            and len(data["token"])==64,
            "SYNTHETIC_CONTROLLER_SECRET_SCHEMA_INVALID")
    return data

def save_controller_secret(data:dict)->None:
    require(not CREDENTIAL.exists() and not CREDENTIAL.is_symlink(),
            "SECRET_WRITE_COLLISION")
    encoded=json.dumps(data,sort_keys=True,separators=(",",":")).encode()
    fd=os.open(CREDENTIAL,os.O_WRONLY|os.O_CREAT|os.O_EXCL|
               os.O_NOFOLLOW,0o600)
    try:
        os.write(fd,encoded)
        os.fsync(fd)
    finally:os.close(fd)

def create_real_tool(work:Path):
    from openhands.sdk.tool import ToolExecutor
    from openhands.tools.terminal.definition import TerminalTool
    class DenyOnlyExecutor(ToolExecutor):
        calls=0
        def __call__(self,action,conversation=None):
            self.calls+=1
            raise PermissionError("NO_TOOL_ACTIONS_ALLOWED")
    deny=DenyOnlyExecutor()
    conv=SimpleNamespace(
        workspace=SimpleNamespace(working_dir=str(work)),
        env_observation_persistence_dir=str(work),
    )
    tools=TerminalTool.create(conv,username=None,terminal_type="tmux",
                              executor=deny,env={})
    require(len(tools)==1 and type(tools[0]) is TerminalTool
            and tools[0].executor is deny
            and deny.calls==0,
            "REAL_TERMINAL_TOOL_INJECTION_FAILED")
    return deny

def controller_a()->None:
    source_preflight("controller-a")
    work=private_path("controller-a")
    stored_controller_secret(fresh=True)
    deny=create_real_tool(work)
    nonce=secrets.token_hex(16)
    issued=transact({"op":"HELLO","nonce":nonce,"ttl_class":"long"},
                    "DENY_ALL_ACTIONS",return_session=True)
    save_controller_secret({
        "nonce":nonce,"session_id":issued["session_id"],
        "token":issued["token"],
    })
    require(deny.calls==0,"CONTROLLER_A_TOOL_EXECUTOR_INVOKED")
    publish("controller-a","durable-deny-only-session-issued",{
        "real_TerminalTool_injected_deny_only_executor":True,
        "long_lived_session_created":True,
        "controller_session_secret_stored_owned_0600":True,
        "issued_nonce_not_written_in_public_log":True,
        "no_terminal_actions":True,
    })

def controller_b()->None:
    source_preflight("controller-b")
    work=private_path("controller-b")
    old=stored_controller_secret(fresh=False)
    deny=create_real_tool(work)
    replay=transact({"op":"HELLO","nonce":old["nonce"],"ttl_class":"long"},
                    "REPLAY_REFUSED")
    revoked=transact({"op":"REVOKE","session_id":old["session_id"],
                      "token":old["token"]},"SESSION_REVOKED")
    status=transact({"op":"STATUS","session_id":old["session_id"],
                     "token":old["token"]},"SESSION_REVOKED")
    newnonce=secrets.token_hex(16)
    new=transact({"op":"HELLO","nonce":newnonce,"ttl_class":"short"},
                 "DENY_ALL_ACTIONS",return_session=True)
    time.sleep(2.65)
    expired=transact({"op":"STATUS","session_id":new["session_id"],
                      "token":new["token"]},"SESSION_EXPIRED")
    CREDENTIAL.unlink()
    require(not CREDENTIAL.exists() and deny.calls==0,
            "CONTROLLER_B_SECRET_OR_TOOL_ACTION_REMAINED")
    publish("controller-b","restart-replay-revocation-expiry-verified",{
       "real_TerminalTool_injected_deny_only_executor":True,
       "old_client_nonce_replayed_after_backend_restart_refused":True,
       "valid_owner_token_revoked_session":revoked["status"]=="SESSION_REVOKED",
       "revoked_session_remains_denied":status["status"]=="SESSION_REVOKED",
       "new_short_lived_session_issued":new["status"]=="DENY_ALL_ACTIONS",
       "short_session_expired_after_real_wall_clock":expired["status"]=="SESSION_EXPIRED",
       "controller_synthetic_token_file_deleted":True,
       "no_terminal_actions":True,
    })

def accept_unix_listener()->socket.socket:
    if IPC.exists():
        p=IPC.lstat()
        require(stat.S_ISDIR(p.st_mode)
                and (p.st_uid,p.st_gid)==(UID_BACKEND,GID_IPC)
                and stat.S_IMODE(p.st_mode)==0o710
                and not SOCK.exists() and not SOCK.is_symlink(),
                "RESTARTED_BACKEND_SOCKET_PATH_NOT_CLEAN")
    else:
        IPC.mkdir(mode=0o710)
    listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    listener.settimeout(35.0)
    listener.bind(str(SOCK))
    SOCK.chmod(0o660)
    listener.listen(4)
    socket_identity()
    return listener

def backend(phase:int)->None:
    role=f"backend-{'a' if phase==1 else 'b'}"
    source_preflight(role)
    work=private_path(role)
    os.environ["TMUX_TMPDIR"]=str(work)
    os.environ["HOME"]=str(work)
    os.environ.pop("TMUX",None)
    sys.path.insert(0,str(S))
    import deny_only_session_store as store
    # The durable ledger must remain backend-owned, without client access.
    state=store.boot(phase)
    from openhands.tools.terminal.impl import TerminalExecutor
    from openhands.tools.terminal.terminal.tmux_pane_pool import TmuxPanePool
    executor=None;server=None;listener=None
    handled=[]
    try:
        executor=TerminalExecutor(working_dir=str(work),
            username=None,terminal_type="tmux",env={},
            full_output_save_dir=str(work))
        pool=executor._pool
        require(type(pool) is TmuxPanePool and pool._initialized
                and pool._server is not None and len(pool._all_panes)==0,
                "ACTUAL_IDLE_TERMINAL_POOL_UNQUALIFIED")
        server=pool._server
        listener=accept_unix_listener()
        publish(role,"backend-ready",{
          "actual_installed_TerminalExecutor_idle":True,
          "actual_TmuxPanePool_zero_command_panes":True,
          "backend_UID":UID_BACKEND,"backend_GID":GID_IPC,
          "boot_phase":phase,
          "durable_ledger_loaded_from_prior_process":phase==2,
          "private_backend_ledger_UID_owned_0700":True,
          "local_AF_UNIX_only_no_TCP":True,
        })
        for i in range(PHASE_CONNECTIONS[role]):
            conn,_=listener.accept()
            with conn:
                conn.settimeout(6.0)
                _,uid,gid=peer(conn)
                raw=b""
                while len(raw)<=MAX_REQ:
                    part=conn.recv(MAX_REQ+1-len(raw))
                    if not part:break
                    raw+=part
                    if b"\n" in raw:break
                if len(raw)>MAX_REQ or b"\n" not in raw:
                    raise RuntimeError("UNEXPECTED_OVERSIZED_PROTOCOL_TEST_INPUT")
                doc=json.loads(raw)
                require(type(doc) is dict and gid==GID_IPC,
                        "IPC_SCHEMA_OR_GROUP_NOT_EXPECTED")
                response=store.handle(state,doc,uid)
                handled.append(response["status"])
                encoded=(json.dumps(response,sort_keys=True,separators=(",",":"))+"\n").encode()
                require(len(encoded)<=MAX_RESPONSE,
                        "DENY_ONLY_RESPONSE_SIZE_EXCEEDED")
                conn.sendall(encoded)
        listener.close();listener=None
        SOCK.unlink()
        if phase==1:
            require(handled==["DENY_ALL_ACTIONS"],"PHASE_A_UNEXPECTED_HANDSHAKE")
        else:
            require(handled==["REPLAY_REFUSED","SESSION_REVOKED",
                "SESSION_REVOKED","DENY_ALL_ACTIONS","SESSION_EXPIRED",
                "PEER_UID_REFUSED"],"PHASE_B_DENIAL_SEQUENCE_NOT_QUALIFIED")
        publish(role,"phase-control-cases-persisted",{
            "boot_phase":phase,"requests_processed":len(handled),
            "all_actions_denied_or_refused":True,
            "persistent_ledger_writes_committed":True,
            "expected_response_sequence_verified":True,
        })
        stop=work/".stop-idle-backend"
        begin=time.monotonic()
        while not stop.exists():
            require(time.monotonic()-begin<40,
                    "BACKEND_EXACT_STOP_MARKER_TIMEOUT")
            time.sleep(0.07)
        require(stop.lstat().st_uid==UID_BACKEND,
                "BACKEND_STOP_MARKER_NOT_OWNED")
        stop.unlink()
        executor.close()
        publish(role,"backend-released",{
            "actual_TerminalExecutor_close_returned":True,
            "no_terminal_actions":True,
        })
    finally:
        if listener is not None:
            try:listener.close()
            except OSError:pass
        if server is not None:
            try:server.cmd("kill-server")
            except Exception:pass

def outsider()->None:
    source_preflight("outsider")
    require(IPC.is_dir(),"IPC_SOCKET_NOT_READY_FOR_OUTSIDER")
    response=transact({"op":"HELLO","nonce":secrets.token_hex(16),
                       "ttl_class":"long"},"PEER_UID_REFUSED")
    # Backend private 0700 directory is on the shared named volume,
    # but other UIDs cannot traverse it.
    sys.path.insert(0,str(S))
    from deny_only_session_store import ROOT as LEDGER_ROOT
    try:LEDGER_ROOT.iterdir().__next__()
    except PermissionError:
        denied=True
    else:
        raise RuntimeError("OUTSIDER_READ_PRIVATE_LEDGER")
    publish("outsider","unauthorized-peer-and-ledger-access-refused",{
        "unauthorized_UID":UID_OUTSIDER,
        "kernel_backend_peer_verified":True,
        "outsider_handshake_refused":response["status"]=="PEER_UID_REFUSED",
        "outsider_private_ledger_traversal_refused":denied,
    })

def backend_audit()->None:
    source_preflight("backend-audit")
    sys.path.insert(0,str(S))
    import deny_only_session_store as store
    state=store._read_disk()
    require(state is not None,"DURABLE_LEDGER_NOT_FOUND")
    summary=store.summary(state)
    if state["boot_count"]==2:
        require(summary["audit_event_codes"]==AUDIT_EXPECTED
                and summary["durable_nonce_hashes"]==2
                and summary["durable_session_count"]==2
                and summary["revoked_sessions"]==1,
                "FINAL_CROSS_RESTART_AUDIT_NOT_QUALIFIED")
    else:
        require(summary["audit_event_codes"]==["BOOT","ISSUED"]
                and state["boot_count"]==1,
                "FIRST_BACKEND_AUDIT_NOT_QUALIFIED")
    publish("backend-audit","durable-private-ledger-audit-verified",summary)

def backend_stop()->None:
    source_preflight("backend-stop")
    work=PRIVATE/"backend"
    require(work.is_dir() and work.lstat().st_uid==UID_BACKEND
            and stat.S_IMODE(work.lstat().st_mode)==0o700,
            "BACKEND_PRIVATE_WORKSPACE_NOT_READY")
    marker=work/".stop-idle-backend"
    require(not marker.exists(),"BACKEND_STOP_ALREADY_REQUESTED")
    with marker.open("x",encoding="ascii") as f:
        f.write("SAT-B01m2f-f-i close idle backend\n")
    marker.chmod(0o600)
    publish("backend-stop","owned-stop-marker-created",{
        "backend_UID":UID_BACKEND,"test_only_marker":True,
    })

if __name__=="__main__":
    try:
        require(len(sys.argv)==2,"FIXED_ENTRYPOINT_ARGS_ONLY")
        role=sys.argv[1].removeprefix("--")
        if role=="backend-a":backend(1)
        elif role=="backend-b":backend(2)
        elif role=="controller-a":controller_a()
        elif role=="controller-b":controller_b()
        elif role=="outsider":outsider()
        elif role=="backend-audit":backend_audit()
        elif role=="backend-stop":backend_stop()
        else:raise RuntimeError("UNSUPPORTED_ROLE")
    except Exception as exc:
        frames=[f"{Path(x.filename).name}:{x.lineno}:{x.name}"
                for x in traceback.extract_tb(exc.__traceback__)[-12:]]
        print(json.dumps({
          "schema_version":1,"milestone":MILESTONE,
          "role":sys.argv[1].removeprefix("--") if len(sys.argv)==2 else "invalid",
          "status":"REFUSED","error_type":type(exc).__name__,
          "reason":str(exc)[:95] if type(exc) is RuntimeError else "NOT_DISCLOSED",
          "source_frames":frames,
          "application_admission":"BLOCKED",
          "ready_for_unattended_coding":False,
        },sort_keys=True),flush=True)
        sys.exit(4)
