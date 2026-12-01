"""SAT-B01m2f-f-h — local, authenticated, DENY-ONLY terminal control handshake.

Fixture-only protocol over a private *filesystem Unix socket*, not TCP.
Linux SO_PEERCRED verifies peer UIDs; a fresh 128-bit client nonce and a
one-shot replay cache bind replies to each request. The only successful
operation is HELLO => DENY_ALL_ACTIONS. NO TerminalAction, user command,
tool execution, model, transport of command data, or agent loop exists.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import stat
import struct
import sys
import time
from types import SimpleNamespace

MILESTONE="SAT-B01m2f-f-h"
HEAD="141e2e9f6219b2264a9d15cd6fbc505da16d8712"
IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
PROTO="SAT-B01m2f-f-h/1"
S=Path("/opt/pilot")
SELF=S/"deny_only_ipc_worker.py"
CONTRACT=S/"deny-only-ipc-source-contract-20261120.json"
IPC=Path("/tmp/sat-b01m2f-f-h")
SOCK=IPC/"control.sock"
PRIVATE=Path("/work")
OWNER_UID=10001
BACKEND_UID=10002
OUTSIDER_UID=10003
IPC_GID=10003
ROLES={"controller":OWNER_UID,"backend":BACKEND_UID,
       "backend-stop":BACKEND_UID,"outsider":OUTSIDER_UID}
NONCE=re.compile(r"[0-9a-f]{32}")
MAX_REQUEST=192
DENY="DENY_ALL_ACTIONS"
EXPECTED_CONNECTIONS=5

def sha(raw:bytes)->str:
    return hashlib.sha256(raw).hexdigest()

def check(value:bool,code:str)->None:
    if not value:raise RuntimeError(code)

def publish(role:str,status:str,checks:dict)->None:
    print(json.dumps({
       "schema_version":1,"milestone":MILESTONE,"role":role,
       "status":status,"checks":checks,
       "authenticated_control_only":True,
       "actions_allowed":False,
       "TerminalAction_calls":0,"user_shell_commands":0,
       "sdk_tool_actions":0,"model_requests":0,"agent_runs":0,
       "live_transport_deployed":False,
       "full_AgentServerApp_two_processes_qualified":False,
       "application_admission":"BLOCKED",
       "ready_for_unattended_coding":False,
    },sort_keys=True,separators=(",",":")),flush=True)

def own_process():
    p=Path("/proc")/str(os.getpid())
    return {"uid":os.geteuid(),"gid":os.getegid(),
            "mount_namespace":os.readlink(p/"ns/mnt")}

def peer(sock:socket.socket)->tuple[int,int,int]:
    check(hasattr(socket,"SO_PEERCRED") and os.name=="posix",
          "KERNEL_PEER_CREDENTIAL_REQUIRED")
    raw=sock.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,struct.calcsize("3i"))
    return struct.unpack("3i",raw)

def preflight(role:str)->None:
    check(role in ROLES and sys.argv==[str(SELF),"--"+role],
          "UNSUPPORTED_ROLE_OR_ARGS")
    check(os.getuid()==os.geteuid()==ROLES[role]
          and os.getgid()==os.getegid()==IPC_GID,
          "FIXED_NONROOT_ROLE_UID_GID_REQUIRED")
    check(not Path("/var/run/docker.sock").exists()
          and not Path("/controller-private").exists(),
          "HOST_CONTROL_RESOURCE_PRESENT")
    m=json.loads(CONTRACT.read_bytes())
    check(m["parent_commit"]==HEAD and m["image_id"]==IMAGE
          and m["worker_sha256"]==sha(SELF.read_bytes())
          and m["controller_uid"]==OWNER_UID
          and m["backend_uid"]==BACKEND_UID
          and m["outsider_uid"]==OUTSIDER_UID
          and m["ipc_group_gid"]==IPC_GID
          and m["expected_socket_connections"]==EXPECTED_CONNECTIONS
          and m["SDK_terminal_actions_allowed"] is False
          and m["model_requests_allowed"] is False
          and m["application_admission"]=="BLOCKED",
          "SOURCE_CONTRACT_OR_DENIAL_POLICY_CHANGED")
    for item in m["installed_source_files"]:
        f=Path(item["path"])
        check(str(f).startswith("/usr/local/lib/python3.13/site-packages/openhands/")
              and f.is_file() and f.stat().st_size==item["bytes"]
              and sha(f.read_bytes())==item["sha256"],
              "INSTALLED_OPENHANDS_SOURCE_CHANGED")
    tmp=Path("/tmp").lstat()
    check(stat.S_ISDIR(tmp.st_mode) and tmp.st_uid==0
          and stat.S_IMODE(tmp.st_mode)==0o1777,
          "SHARED_IPC_VOLUME_NOT_STICKY_ROOT_OWNED")
    check(not PRIVATE.is_symlink() and PRIVATE.is_dir(),
          "PRIVATE_TMPFS_MISSING")

def private_workspace(name:str)->Path:
    check(name in ("controller","backend"),"WORKSPACE_ROLE_INVALID")
    root=PRIVATE/name
    check(not root.exists() and not root.is_symlink(),"PRIVATE_WORKSPACE_COLLISION")
    root.mkdir(mode=0o700)
    v=root.lstat()
    check(v.st_uid==os.geteuid() and v.st_gid==IPC_GID
          and stat.S_IMODE(v.st_mode)==0o700,"PRIVATE_WORKSPACE_UNSAFE")
    return root

def socket_dir()->None:
    info=IPC.lstat()
    check(stat.S_ISDIR(info.st_mode) and info.st_uid==BACKEND_UID
          and info.st_gid==IPC_GID
          and stat.S_IMODE(info.st_mode)==0o710,
          "BACKEND_SOCKET_DIR_UID_MODE_UNSAFE")
    f=SOCK.lstat()
    check(stat.S_ISSOCK(f.st_mode) and f.st_uid==BACKEND_UID
          and f.st_gid==IPC_GID
          and stat.S_IMODE(f.st_mode)==0o660,
          "BACKEND_SOCKET_UID_MODE_UNSAFE")

def transact(payload:bytes,expected_status:str,
             *,nonce:str|None=None)->dict:
    check(type(payload) is bytes and len(payload)<=512,
          "FIXTURE_REQUEST_SIZE_OUT_OF_BOUNDS")
    socket_dir()
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as client:
        client.settimeout(4.0)
        client.connect(str(SOCK))
        _,uid,gid=peer(client)
        check(uid==BACKEND_UID and gid==IPC_GID,
              "BACKEND_PEER_UID_AUTH_FAILED")
        client.sendall(payload+b"\n")
        raw=client.recv(400)
        check(raw.endswith(b"\n") and len(raw)<=320,
              "BACKEND_RESPONSE_NOT_BOUNDED")
    response=json.loads(raw)
    check(type(response) is dict
          and response.get("protocol")==PROTO
          and response.get("status")==expected_status
          and response.get("actions_allowed") is False,
          "CONTROL_HANDSHAKE_STATUS_CHANGED")
    if nonce is not None:
        check(response.get("client_nonce")==nonce
              and type(response.get("server_nonce")) is str
              and NONCE.fullmatch(response["server_nonce"]) is not None,
              "FRESH_SERVER_NONCE_OR_REQUEST_BINDING_INVALID")
    return response

def hello(nonce:str)->bytes:
    check(type(nonce) is str and NONCE.fullmatch(nonce) is not None,
          "FIXTURE_NONCE_INVALID")
    return json.dumps({"protocol":PROTO,"op":"HELLO","nonce":nonce},
                      sort_keys=True,separators=(",",":")).encode()

def controller()->None:
    preflight("controller")
    work=private_workspace("controller")
    me=own_process()
    from openhands.sdk.tool import ToolExecutor
    from openhands.tools.terminal.definition import TerminalTool
    from openhands.tools.terminal.impl import TerminalExecutor
    class DenyOnlyHandshakeExecutor(ToolExecutor):
        calls=0
        def __call__(self,action,conversation=None):
            self.calls+=1
            raise PermissionError("ACTION_EXECUTION_BLOCKED")
        def authenticate_no_action(self)->dict:
            n=secrets.token_hex(16)
            good=transact(hello(n),DENY,nonce=n)
            again=transact(hello(n),"REPLAY_REFUSED")
            # This payload contains no command text, only a forbidden
            # operation/type identifier that must be rejected on schema.
            altered=json.dumps({
               "protocol":PROTO,"op":"ACTION","nonce":secrets.token_hex(16),
               "payload_type":"forbidden"
            },sort_keys=True,separators=(",",":")).encode()
            bad=transact(altered,"SCHEMA_REFUSED")
            too_big=transact(b"A"*260,"SIZE_REFUSED")
            return {"kernel_authenticated_backend":True,
                    "fresh_request_nonce_echo_verified":good["client_nonce"]==n,
                    "single_use_nonce_replay_refused":again["status"]=="REPLAY_REFUSED",
                    "action_bearing_schema_refused":bad["status"]=="SCHEMA_REFUSED",
                    "oversized_request_refused":too_big["status"]=="SIZE_REFUSED",
                    "no_action_transport_present":True}
    deny=DenyOnlyHandshakeExecutor()
    conv=SimpleNamespace(workspace=SimpleNamespace(working_dir=str(work)),
                         env_observation_persistence_dir=str(work))
    tools=TerminalTool.create(
       conv,executor=deny,username=None,terminal_type="tmux",env={}
    )
    check(len(tools)==1 and type(tools[0]) is TerminalTool
          and tools[0].executor is deny
          and not isinstance(deny,TerminalExecutor),
          "ACTUAL_TERMINAL_TOOL_EXECUTOR_INJECTION_FAILED")
    result=deny.authenticate_no_action()
    check(deny.calls==0,"SDK_TOOL_ACTION_INVOKED")
    publish("controller","authenticated-deny-only-handshake-verified",{
       "controller_uid":me["uid"],"controller_gid":me["gid"],
       "controller_mount_namespace":me["mount_namespace"],
       "real_TerminalTool_injected_executor":True,
       "injected_DenyOnly_ToolExecutor_no_action_calls":True,
       **result
    })

def serve_socket():
    check(not IPC.exists() and not IPC.is_symlink(),
          "SHARED_IPC_SOCKET_DIR_ALREADY_EXISTS")
    IPC.mkdir(mode=0o710)
    IPC.chmod(0o710)
    check(not SOCK.exists() and not SOCK.is_symlink(),
          "SOCKET_PATH_COLLISION")
    listener=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
    listener.settimeout(18.0)
    listener.bind(str(SOCK))
    SOCK.chmod(0o660)
    listener.listen(4)
    socket_dir()
    return listener

def backend()->None:
    preflight("backend")
    work=private_workspace("backend")
    me=own_process()
    os.environ["TMUX_TMPDIR"]=str(work)
    os.environ["HOME"]=str(work)
    os.environ.pop("TMUX",None)
    from openhands.tools.terminal.impl import TerminalExecutor
    from openhands.tools.terminal.terminal.tmux_pane_pool import TmuxPanePool
    executor=None;server=None;listener=None
    # Only peer control metadata may enter this process.
    seen=set()
    counts={"DENY_ALL_ACTIONS":0,"REPLAY_REFUSED":0,
            "SCHEMA_REFUSED":0,"SIZE_REFUSED":0,"PEER_UID_REFUSED":0}
    try:
        executor=TerminalExecutor(working_dir=str(work),
           username=None,terminal_type="tmux",env={},
           full_output_save_dir=str(work))
        pool=executor._pool
        check(type(pool) is TmuxPanePool and pool._initialized
              and pool._server is not None and len(pool._all_panes)==0,
              "REAL_IDLE_TERMINAL_BACKEND_CHANGED")
        server=pool._server
        listener=serve_socket()
        publish("backend","idle-backend-unix-control-ready",{
          "backend_uid":me["uid"],"backend_gid":me["gid"],
          "backend_mount_namespace":me["mount_namespace"],
          "real_installed_TerminalExecutor_initialized":True,
          "real_TmuxPanePool_zero_command_panes":True,
          "private_socket_dir_0710":True,
          "socket_mode_0660":True,
          "AF_UNIX_only_no_TCP_listener":True,
        })
        for _ in range(EXPECTED_CONNECTIONS):
            conn,_=listener.accept()
            with conn:
                conn.settimeout(4.0)
                _,uid,gid=peer(conn)
                raw=b""
                while len(raw)<=MAX_REQUEST:
                    fragment=conn.recv(MAX_REQUEST+1-len(raw))
                    if not fragment:break
                    raw+=fragment
                    if b"\n" in raw:break
                status=None
                req_nonce=None
                if uid!=OWNER_UID or gid!=IPC_GID:
                    status="PEER_UID_REFUSED"
                elif len(raw)>MAX_REQUEST or b"\n" not in raw:
                    status="SIZE_REFUSED"
                else:
                    try:
                        doc=json.loads(raw)
                        check(type(doc) is dict
                              and set(doc)=={"protocol","op","nonce"}
                              and doc["protocol"]==PROTO
                              and doc["op"]=="HELLO"
                              and type(doc["nonce"]) is str
                              and NONCE.fullmatch(doc["nonce"]) is not None,
                              "DENY_SCHEMA_INVALID")
                        req_nonce=doc["nonce"]
                        if req_nonce in seen:
                            status="REPLAY_REFUSED"
                        else:
                            seen.add(req_nonce)
                            status=DENY
                    except (ValueError,TypeError,KeyError,RuntimeError):
                        status="SCHEMA_REFUSED"
                check(status in counts,"UNKNOWN_CONTROL_RESPONSE")
                counts[status]+=1
                resp={"protocol":PROTO,"status":status,
                      "actions_allowed":False}
                if status==DENY:
                    resp["client_nonce"]=req_nonce
                    resp["server_nonce"]=secrets.token_hex(16)
                out=(json.dumps(resp,sort_keys=True,separators=(",",":"))+"\n").encode()
                check(len(out)<=320,"SOCKET_RESPONSE_TOO_LARGE")
                conn.sendall(out)
        check(all(value==1 for value in counts.values()),
              "ALL_FIVE_DENY_ONLY_CONTROL_CASES_NOT_SEEN")
        publish("backend","all-five-control-cases-refused-or-denied",{
           "kernel_peer_UID_auth_enforced":True,
           "unique_fresh_client_nonce_accepted_only_once":True,
           "replay_request_refused":True,
           "action_bearing_request_refused":True,
           "oversized_request_refused":True,
           "unauthorized_UID_refused":True,
           "total_connections":sum(counts.values()),
           "terminal_action_count":0,
        })
        listener.close();listener=None
        # After control-plane tests, no further controller operations exist.
        # Exact backend stop is a separate fixed Docker exec, never an SDK action.
        done=work/".stop-idle-backend"
        start=time.monotonic()
        while not done.exists():
            check(time.monotonic()-start<30,"FIXED_IDLE_BACKEND_STOP_TIMEOUT")
            time.sleep(0.075)
        check(done.lstat().st_uid==BACKEND_UID,"STOP_MARKER_NOT_BACKEND_OWNED")
        done.unlink()
        executor.close()
        publish("backend","real-idle-terminal-backend-closed",{
          "real_executor_close_completed":True,
          "zero_terminal_actions":True,
        })
    finally:
        if listener is not None:
            try:listener.close()
            except OSError:pass
        if server is not None:
            try:server.cmd("kill-server")
            except Exception:pass

def outsider()->None:
    preflight("outsider")
    me=own_process()
    n=secrets.token_hex(16)
    reply=transact(hello(n),"PEER_UID_REFUSED")
    # Group permits connecting to the socket, but not modifying its
    # backend-owned parent directory (mode 0710) or socket path.
    try:
        SOCK.unlink()
    except PermissionError:
        refused_unlink=True
    else:
        raise RuntimeError("OUTSIDER_REPLACED_SOCKET_PATH")
    publish("outsider","peer-UID-refused-and-path-protected",{
       "outsider_uid":me["uid"],"backend_peer_UID_authenticated":True,
       "unauthorized_peer_handshake_refused":reply["status"]=="PEER_UID_REFUSED",
       "outsider_cannot_unlink_backend_owned_socket":refused_unlink,
    })

def backend_stop()->None:
    preflight("backend-stop")
    work=PRIVATE/"backend"
    check(work.is_dir() and work.lstat().st_uid==BACKEND_UID
          and stat.S_IMODE(work.lstat().st_mode)==0o700,
          "BACKEND_NOT_OWNED_READY")
    marker=work/".stop-idle-backend"
    check(not marker.exists(),"STOP_ALREADY_SENT")
    with marker.open("x",encoding="ascii") as f:
        f.write("SAT-B01m2f-f-h stop idle backend\n")
    marker.chmod(0o600)
    publish("backend-stop","fixed-owned-stop-sent",{
      "backend_uid":BACKEND_UID,"single_fixed_test_marker":True,
    })

if __name__=="__main__":
    try:
        check(len(sys.argv)==2,"INVALID_FIXED_ENTRYPOINT")
        role=sys.argv[1].removeprefix("--")
        if role=="backend":backend()
        elif role=="controller":controller()
        elif role=="outsider":outsider()
        elif role=="backend-stop":backend_stop()
        else:raise RuntimeError("UNKNOWN_ROLE")
    except Exception as exc:
        print(json.dumps({
          "schema_version":1,"milestone":MILESTONE,
          "role":sys.argv[1].removeprefix("--") if len(sys.argv)==2 else "invalid",
          "status":"REFUSED","error_type":type(exc).__name__,
          "reason":str(exc)[:92] if type(exc) is RuntimeError else "NOT_DISCLOSED",
          "application_admission":"BLOCKED",
          "ready_for_unattended_coding":False,
        },sort_keys=True),flush=True)
        sys.exit(4)
