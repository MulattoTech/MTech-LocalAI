"""SAT-B01m2f-f-f: real installed TerminalTool.create() UID/mount test.

Run only in a disposable, nonroot, network-none, read-only Linux image.
Calling TerminalTool.create initializes an idle tmux session; this probe
NEVER calls an SDK terminal execute method, passes a user shell command,
requests a model, starts HTTP, or mounts user data. Cleanup is exact-owned.
"""
from __future__ import annotations
import ast
import faulthandler
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import signal
from types import SimpleNamespace

ROOT=Path("/tmp/sat-b01m2f-f-f")
SOURCE=Path("/opt/pilot/terminal_uid_probe.py")
CONTRACT=Path("/opt/pilot/terminal-uid-source-contract-20261120.json")
IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
PARENT="23ee53107d2f52c1288ae1071c6d2ea4bc857c66"
REL="/usr/local/lib/python3.13/site-packages/"
EXPECTED_UID=10001

def sha(raw):return hashlib.sha256(raw).hexdigest()
def require(ok,code):
    if not ok:raise RuntimeError(code)
def process_info(pid: int):
    directory=Path("/proc")/str(pid)
    status=(directory/"status").read_text("utf-8")
    lines=status.splitlines()
    uid=next((v for v in lines if v.startswith("Uid:")),None)
    gid=next((v for v in lines if v.startswith("Gid:")),None)
    require(uid is not None and gid is not None,"PROCESS_STAT_FIELDS_MISSING")
    return {"uid":[int(x) for x in uid.split()[1:]],
            "gid":[int(x) for x in gid.split()[1:]],
            "mount_namespace":os.readlink(directory/"ns/mnt"),
            "name":(directory/"comm").read_text("utf-8").strip()}
def owned_pids():
    result={}
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():continue
        pid=int(p.name)
        try:
            result[pid]=process_info(pid)
        except (OSError,StopIteration,RuntimeError):
            continue
    return result

def preflight():
    require(sys.argv==[str(SOURCE),"--native"],"NATIVE_FIXED_ENTRY_REQUIRED")
    require(os.name=="posix" and os.getuid()==os.geteuid()==EXPECTED_UID
            and os.getgid()==os.getegid()==EXPECTED_UID,
            "NATIVE_NONROOT_UID_MISMATCH")
    require(not ROOT.exists() and not ROOT.is_symlink()
            and not Path("/var/run/docker.sock").exists(),
            "PRIVATE_ROOT_COLLISION_OR_DOCKER_SOCKET")
    m=json.loads(CONTRACT.read_bytes())
    require(m["parent_commit"]==PARENT and m["image_id"]==IMAGE
            and m["probe_sha256"]==sha(SOURCE.read_bytes())
            and m["tool_UID_separation_qualified"] is False
            and m["SDK_tool_execution_allowed"] is False
            and m["model_requests_allowed"] is False
            and m["application_admission"]=="BLOCKED",
            "NATIVE_SOURCE_OR_SECURITY_MANIFEST_CHANGED")
    for f in m["files"]:
        path=Path(f["path"])
        require(str(path).startswith(REL) and path.is_file()
                and path.stat().st_size==f["bytes"]
                and sha(path.read_bytes())==f["sha256"],
                "INSTALLED_TERMINAL_SOURCE_MISMATCH")
        ast.parse(path.read_bytes())
    for d in (ROOT,ROOT/"work",ROOT/"t",ROOT/"h",ROOT/"observations"):
        d.mkdir(mode=0o700)
        require(stat.S_IMODE(d.lstat().st_mode)==0o700
                and d.lstat().st_uid==EXPECTED_UID,
                "OWNED_TEST_WORKSPACE_UNQUALIFIED")
    # A source-controlled, owned tmux socket directory only inside the
    # private tmpfs, never shared with any preexisting tmux session.
    os.environ["TMUX_TMPDIR"]=str(ROOT/"t")
    os.environ["HOME"]=str(ROOT/"h")
    os.environ.pop("TMUX",None)

def main():
    faulthandler.enable()
    faulthandler.dump_traceback_later(30,repeat=False)
    def _timeout(_signal,_frame):
        raise RuntimeError("NATIVE_PROBE_BOUNDED_INITIALIZATION_TIMEOUT")
    signal.signal(signal.SIGALRM,_timeout)
    signal.alarm(55)
    print("STAGE:preflight",flush=True)
    preflight()
    print("STAGE:imports",flush=True)
    before=owned_pids()
    self_pid=os.getpid()
    self_process=process_info(self_pid)
    require(self_process["uid"][:2]==[EXPECTED_UID,EXPECTED_UID],
            "TEST_CONTROLLER_PROCESS_UID_CHANGED")
    from openhands.tools.terminal.definition import TerminalTool
    from openhands.tools.terminal.impl import TerminalExecutor
    from openhands.tools.terminal.terminal.tmux_pane_pool import TmuxPanePool
    # Synthetic state INTERFACE only, not a real full ConversationState.
    # This exercises actual installed TerminalTool.create and its executor.
    conv=SimpleNamespace(
        workspace=SimpleNamespace(working_dir=str(ROOT/"work")),
        env_observation_persistence_dir=str(ROOT/"observations"),
    )
    print("STAGE:actual_module_imported",flush=True)
    tool=None
    server=None
    detected=None
    cleanup={}
    try:
        print("STAGE:TerminalTool.create",flush=True)
        created=TerminalTool.create(
            conv,username=None,terminal_type="tmux",env={}
        )
        print("STAGE:created",flush=True)
        require(len(created)==1 and type(created[0]) is TerminalTool,
                "ACTUAL_TERMINAL_TOOL_NOT_CONSTRUCTED")
        tool=created[0]
        executor=tool.executor
        require(type(executor) is TerminalExecutor and executor.is_pooled is True,
                "INSTALLED_TERMINAL_EXECUTOR_NOT_INITIALIZED")
        pool=executor._pool
        require(type(pool) is TmuxPanePool and pool._initialized is True
                and pool._server is not None and pool._session is not None
                and len(pool._all_panes)==0,
                "ACTUAL_TMUX_POOL_INITIALIZATION_CHANGED")
        server=pool._server
        print("STAGE:process_scan",flush=True)
        after=owned_pids()
        candidates=[]
        for pid,data in after.items():
            if pid in before or pid==self_pid:continue
            if "tmux" not in data["name"].lower():continue
            if data["uid"][:2]==[EXPECTED_UID,EXPECTED_UID]:
                candidates.append((pid,data))
        require(len(candidates)==1,"OWNED_TMUX_SERVER_PROCESS_NOT_UNIQUE")
        server_pid,detected=candidates[0]
        require(detected["gid"][:2]==[EXPECTED_UID,EXPECTED_UID]
                and detected["mount_namespace"]==self_process["mount_namespace"],
                "BACKEND_UID_OR_MOUNT_NAMESPACE_DIFFERENT_THAN_CONTROLLER")
        # Additional actual runtime absence of a delegated tool container
        # during initialization; this exact test has only local tmux server.
        require(all(data["uid"][0]==EXPECTED_UID for pid,data in candidates),
                "UNEXPECTED_CHILD_IDENTITY")
        # No TerminalAction, TerminalExecutor.execute, ToolDefinition.execute,
        # command, user prompt, socket listener or model request has occurred.
        result={
            "schema_version":1,
            "milestone":"SAT-B01m2f-f-f",
            "result":"REAL_TERMINAL_TOOL_INITIALIZATION_SHARES_CONTROLLER_UID_AND_MOUNT_NAMESPACE",
            "real_installed_TerminalTool_create_called":True,
            "synthetic_conversation_state_interface_only":True,
            "real_installed_TerminalExecutor_created":True,
            "real_installed_TmuxPanePool_initialized":True,
            "tmux_pool_no_command_panes_created":True,
            "observed_tmux_server_processes":len(candidates),
            "controller_uid":self_process["uid"][0],
            "terminal_backend_uid":detected["uid"][0],
            "controller_mount_namespace_equals_tmux_server":True,
            "terminal_backend_distinct_UID":False,
            "terminal_backend_distinct_mount_namespace":False,
            "sdk_terminal_action_execute_calls":0,
            "user_shell_commands":0,
            "model_requests":0,"agent_runs":0,"sdk_tool_actions":0,
            "two_real_AgentServerApp_processes_qualified":False,
            "live_tool_UID_isolation_qualified":False,
            "application_admission":"BLOCKED",
            "ready_for_unattended_coding":False,
        }
        # Explicit fixture-only cleanup, which does not establish the
        # SDK-only tmux shutdown contract for a shared production runtime.
        print("STAGE:explicit_cleanup",flush=True)
        executor.close()
        cleanup["real_executor_close_invoked"]=True
        # This fixture has one tmux session and no command panes.
        # Require its owned server process to vanish after SDK close.
        for _ in range(18):
            if server_pid not in owned_pids():
                break
            time.sleep(0.1)
        require(server_pid not in owned_pids(),
                "OWNED_TMUX_SERVER_REMAINS_AFTER_SDK_CLOSE")
        cleanup["owned_tmux_server_absent_after_close"]=True
        # No raw PID, mount namespace, socket path or user identity is
        # written into the sanitized public result.
        result["cleanup"]=cleanup
        print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)
    finally:
        signal.alarm(0)
        faulthandler.cancel_dump_traceback_later()
        # If SDK close failed or the server survived, attempt only the
        # exact private tmux server owned by this fixture. No PID kill and
        # no global/shared tmux path is ever targeted.
        if server is not None:
            try: server.cmd("kill-server")
            except Exception:pass

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print(json.dumps({"schema_version":1,"milestone":"SAT-B01m2f-f-f",
              "result":"REFUSED","error_type":type(exc).__name__,
              "reason":str(exc)[:80] if type(exc) is RuntimeError else "NOT_DISCLOSED",
              "application_admission":"BLOCKED",
              "ready_for_unattended_coding":False},
              sort_keys=True),flush=True)
        sys.exit(4)
