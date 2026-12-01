"""SAT-B01m2f-f-g — actual OpenHands terminal initializer across isolated UIDs.

Fixture only. Not a production tool proxy or deployable IPC service.
No TerminalAction, user command, model request or SDK tool action is ever
submitted. Controller injects a deny-only ToolExecutor in actual
TerminalTool.create; separate, fixed UID10002 backend initializes real
TerminalExecutor/TmuxPanePool but executes NO user action. All processes
and tmpfs are uniquely owned by an isolated network-none Docker fixture.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time
from types import SimpleNamespace

IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
PARENT="e968e516659f6dfc05df65699ac917cec0e6beaf"
ROOT=Path("/tmp/sat-b01m2f-f-g")
BACKEND=ROOT/"backend"
CTRL=ROOT/"controller"
HERE=Path("/opt/pilot")
SELF=HERE/"isolated_terminal_initializer.py"
MANIFEST=HERE/"isolated-terminal-source-contract-20261120.json"
TEMPLATE_UID={"controller":10001,"backend":10002,"backend-stop":10002}
APP_CODE="SAT-B01m2f-f-g"

def sha(raw:bytes)->str:
    return hashlib.sha256(raw).hexdigest()

def require(condition:bool,reason:str)->None:
    if not condition:
        raise RuntimeError(reason)

def publish(role:str,status:str,checks:dict)->None:
    print(json.dumps({
      "schema_version":1,"milestone":APP_CODE,"role":role,
      "status":status,"checks":checks,
      "TerminalAction_executions":0,
      "user_shell_commands":0,
      "sdk_tool_actions":0,
      "model_requests":0,"agent_runs":0,
      "two_full_AgentServerApp_instances_qualified":False,
      "live_tool_UID_isolation_deployed":False,
      "application_admission":"BLOCKED",
      "ready_for_unattended_coding":False,
    },sort_keys=True,separators=(",",":")),flush=True)

def process_info(pid:int)->dict:
    p=Path("/proc")/str(pid)
    status=(p/"status").read_text("utf-8")
    uid=next(line for line in status.splitlines() if line.startswith("Uid:"))
    gid=next(line for line in status.splitlines() if line.startswith("Gid:"))
    return {
       "uid":[int(v) for v in uid.split()[1:]],
       "gid":[int(v) for v in gid.split()[1:]],
       "mount_ns":os.readlink(p/"ns/mnt"),
       "name":(p/"comm").read_text("utf-8").strip(),
    }

def tmux_processes()->dict[int,dict]:
    out={}
    for p in Path("/proc").iterdir():
        if not p.name.isdecimal():continue
        try:
            info=process_info(int(p.name))
            if "tmux" in info["name"].lower():
                out[int(p.name)]=info
        except (OSError,ValueError,StopIteration):
            pass
    return out

def preflight(role:str)->dict:
    require(role in TEMPLATE_UID and sys.argv==[str(SELF),"--"+role],
            "FIXED_ROLE_ENTRYPOINT_REQUIRED")
    expect=TEMPLATE_UID[role]
    require(os.name=="posix" and os.getuid()==os.geteuid()==expect
            and os.getgid()==os.getegid()==expect,"NONROOT_ROLE_UID_INVALID")
    require(not Path("/var/run/docker.sock").exists()
            and not Path("/controller-private").exists(),
            "HOST_DOCKER_SOCKET_OR_CONTROLLER_MOUNT")
    m=json.loads(MANIFEST.read_bytes())
    require(m["image_id"]==IMAGE and m["parent_commit"]==PARENT
            and m["worker_sha256"]==sha(SELF.read_bytes())
            and m["controller_uid"]==10001
            and m["backend_uid"]==10002
            and m["user_actions_allowed"] is False
            and m["model_requests_allowed"] is False
            and m["live_isolation_deployed"] is False
            and m["application_admission"]=="BLOCKED",
            "PINNED_WORKER_SOURCE_CONTRACT_INVALID")
    for f in m["installed_source_files"]:
        path=Path(f["path"])
        require(str(path).startswith("/usr/local/lib/python3.13/site-packages/openhands/")
                and path.is_file() and
                path.stat().st_size==f["bytes"]
                and sha(path.read_bytes())==f["sha256"],
                "ACTUAL_INSTALLED_SOURCE_DRIFT")
    return m

def owned_tree(path:Path)->None:
    require(path.parent==ROOT
            and path.name in ("backend","controller")
            and not path.exists() and not path.is_symlink()
            and not ROOT.is_symlink(),
            "OWNED_PRIVATE_DIR_PREEXISTING")
    if not ROOT.exists():ROOT.mkdir(mode=0o700)
    require(ROOT.lstat().st_uid==os.geteuid() and
            stat.S_IMODE(ROOT.lstat().st_mode)==0o700,
            "PRIVATE_ROOT_UNSAFE")
    path.mkdir(mode=0o700)
    require(path.lstat().st_uid==os.geteuid() and
            stat.S_IMODE(path.lstat().st_mode)==0o700,
            "PRIVATE_SUBDIR_UNSAFE")

def controller()->None:
    preflight("controller")
    owned_tree(CTRL)
    me=process_info(os.getpid())
    before=tmux_processes()
    require(not before,"CONTROLLER_HAS_UNEXPECTED_TMUX_PROCESS")
    from openhands.sdk.tool import ToolExecutor
    from openhands.tools.terminal.definition import TerminalTool
    from openhands.tools.terminal.impl import TerminalExecutor
    class DenyOnlyExecutor(ToolExecutor):
        """No transport, credentials, side effects or ToolAction pathway."""
        calls=0
        is_pooled=False
        def __call__(self,action,conversation=None):
            self.calls+=1
            raise PermissionError("TOOL_ACTIONS_NOT_AUTHORIZED")
    deny=DenyOnlyExecutor()
    fake=SimpleNamespace(
        workspace=SimpleNamespace(working_dir=str(CTRL)),
        env_observation_persistence_dir=str(CTRL),
    )
    created=TerminalTool.create(
        fake, username=None,terminal_type="tmux",
        executor=deny,env={},
    )
    require(len(created)==1 and type(created[0]) is TerminalTool
            and created[0].executor is deny
            and isinstance(deny,ToolExecutor)
            and not isinstance(deny,TerminalExecutor)
            and deny.calls==0,
            "ACTUAL_TERMINAL_TOOL_INJECTION_REJECTED")
    after=tmux_processes()
    require(not after and deny.calls==0,
            "CONTROLLER_INITIALIZED_LOCAL_TERMINAL_OR_ACTION")
    publish("controller","real-tool-with-deny-only-injected-executor",{
      "real_TerminalTool_create_called":True,
      "real_TerminalTool_definition_created":True,
      "injected_real_ToolExecutor_subclass":True,
      "injected_TerminalExecutor":False,
      "controller_pid_uid":me["uid"][0],
      "controller_mount_namespace":me["mount_ns"],
      "controller_tmux_processes_before":len(before),
      "controller_tmux_processes_after":len(after),
      "injected_executor_action_calls":deny.calls,
      "backend_transport_connected":False,
      "controller_created_no_terminal_process":True,
    })

def backend()->None:
    preflight("backend")
    owned_tree(BACKEND)
    me=process_info(os.getpid())
    before=tmux_processes()
    require(not before,"BACKEND_PREEXISTING_TMUX_UNQUALIFIED")
    os.environ["TMUX_TMPDIR"]=str(BACKEND)
    os.environ["HOME"]=str(BACKEND)
    os.environ.pop("TMUX",None)
    # 70 seconds is a hard in-process deadline. Exact fixture cleanup and
    # Docker runner deadline are additional independent bounds.
    def alarm(_signum,_frame):
        raise RuntimeError("OWNED_TERMINAL_BACKEND_DEADLINE")
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(70)
    from openhands.tools.terminal.impl import TerminalExecutor
    from openhands.tools.terminal.terminal.tmux_pane_pool import TmuxPanePool
    executor=None
    server=None
    tmuxpid=None
    try:
        executor=TerminalExecutor(
          working_dir=str(BACKEND),
          username=None,terminal_type="tmux",env={},
          full_output_save_dir=str(BACKEND),
        )
        require(type(executor) is TerminalExecutor and executor.is_pooled,
                "GENUINE_TERMINAL_BACKEND_NOT_INITIALIZED")
        pool=executor._pool
        require(type(pool) is TmuxPanePool and pool._initialized
                and pool._server is not None and pool._session is not None
                and len(pool._all_panes)==0,
                "GENUINE_TMUX_PANE_POOL_UNQUALIFIED")
        server=pool._server
        pids=tmux_processes()
        fresh=[(pid,info) for pid,info in pids.items() if pid not in before]
        require(len(fresh)==1,"IDLE_BACKEND_TMUX_SERVER_NOT_UNIQUE")
        tmuxpid,child=fresh[0]
        require(child["uid"][:2]==[10002,10002]
                and child["gid"][:2]==[10002,10002]
                and child["mount_ns"]==me["mount_ns"],
                "BACKEND_CONTAINER_UID_OR_NAMESPACE_WRONG")
        publish("backend","actual-idle-TerminalExecutor-ready",{
           "real_installed_TerminalExecutor_created":True,
           "real_installed_TmuxPanePool_initialized":True,
           "backend_process_uid":me["uid"][0],
           "real_tmux_server_uid":child["uid"][0],
           "backend_mount_namespace":me["mount_ns"],
           "tmux_server_mount_namespace":child["mount_ns"],
           "no_terminal_command_panes_checked_out":True,
           "no_SDK_tool_action_called":True,
           "real_backend_initialized_in_separate_container":True,
        })
        done=BACKEND/".stop-owned-backend"
        start=time.monotonic()
        while not done.exists():
            require(time.monotonic()-start<45,
                    "BACKEND_STOP_MARKER_DEADLINE")
            time.sleep(0.08)
        require(done.is_file() and done.lstat().st_uid==10002,
                "STOP_MARKER_NOT_PRIVATELY_OWNED")
        done.unlink()
        executor.close()
        for _ in range(30):
            if tmuxpid not in tmux_processes():break
            time.sleep(0.1)
        require(tmuxpid not in tmux_processes(),
                "IDLE_BACKEND_SDK_CLOSE_LEFT_TMUX_PROCESS")
        publish("backend","real-backend-released",{
           "real_TerminalExecutor_close_called":True,
           "owned_tmux_server_absent_after_close":True,
           "terminal_actions_executed":0,
        })
    finally:
        signal.alarm(0)
        # If normal close fails, only the exact server created by this
        # disposable backend may be cleaned up. No PID/group signal.
        if server is not None:
            try:server.cmd("kill-server")
            except Exception:pass

def backend_stop()->None:
    preflight("backend-stop")
    require(BACKEND.is_dir()
            and BACKEND.lstat().st_uid==10002
            and stat.S_IMODE(BACKEND.lstat().st_mode)==0o700,
            "BACKEND_NOT_INITIALIZED")
    marker=BACKEND/".stop-owned-backend"
    require(not marker.exists(),"STOP_MARKER_COLLISION")
    with marker.open("x",encoding="ascii") as f:
        f.write("SAT-B01m2f-f-g exact backend stop\n")
    marker.chmod(0o600)
    publish("backend-stop","exact-owned-stop-marker-created",{
      "backend_uid":10002,"fixed_stop_marker":True,
    })

if __name__=="__main__":
    try:
        if len(sys.argv)!=2:raise RuntimeError("INVALID_ENTRY_ARGS")
        arg=sys.argv[1]
        if arg=="--controller":controller()
        elif arg=="--backend":backend()
        elif arg=="--backend-stop":backend_stop()
        else:raise RuntimeError("UNSUPPORTED_ROLE")
    except Exception as exc:
        print(json.dumps({
          "schema_version":1,"milestone":APP_CODE,
          "role":sys.argv[1].removeprefix("--") if len(sys.argv)==2 else "invalid",
          "status":"REFUSED","error_type":type(exc).__name__,
          "reason":str(exc)[:90] if type(exc) is RuntimeError else "NOT_DISCLOSED",
          "application_admission":"BLOCKED",
          "ready_for_unattended_coding":False,
        },sort_keys=True),flush=True)
        sys.exit(4)
