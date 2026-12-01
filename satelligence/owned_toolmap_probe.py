"""SAT-B01m2d: real SDK initialization and no-message tool-map readback.

Runs only in a fresh, owned, read-only/network-none/nonroot container.
Uses source-pinned tmux audit and cleanup modules; no user message, tool action,
agent run, LLM request, public listener or existing project is permitted.
"""
from __future__ import annotations
import hashlib, importlib.util, json, os, signal, sys
from pathlib import Path

INPUT=Path("/opt/b01d-input")
OWNED=Path("/tmp/b01d-owned")
WORKSPACE=OWNED/"workspace"
PERSISTENCE=OWNED/"persistence"
PINS={
 "offline-pilot-candidate-20261120.json":"0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26",
 "first-message-source-contract-20261120.json":"f61efc62c4643c4e778b7f950afbecfd30219301e0855a882362cd4f8cfda584",
 "terminal-backend-source-contract-20261120.json":"1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9",
 "owned_tmux_cleanup.py":"1bdc70f7725d2054d90283b390e11dcd50bddce5e69c7ee4a06f9435cb6cacd4",
 "owned_tmux_cleanup_native_probe.py":"0c11b15f3a415ff3d66bf8a79a69e19c96afffd29c086587c5820241b8353566",
}
stage="start"
ambient_calls=0
ambient_errors=0
file_agent_calls=0
tmux_sessions=0
map_names=[]
cleanup_done=False

class Refused(Exception):
    def __init__(self,code):
        self.code=code
        super().__init__(code)

def require(ok,code):
    if not ok:raise Refused(code)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def load(name,filename):
    spec=importlib.util.spec_from_file_location(name,INPUT/filename)
    require(spec is not None and spec.loader is not None,"SOURCE_MODULE_INVALID")
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod

def alarm(signum,frame):raise Refused("PROBE_DEADLINE")

def verify_inputs():
    for filename,expected in PINS.items():
        p=INPUT/filename
        require(p.is_file() and not p.is_symlink()
                and p.stat().st_size <= 30000
                and sha(p.read_bytes())==expected,"PINNED_INPUT_CHANGED")
    first=json.loads((INPUT/"first-message-source-contract-20261120.json").read_bytes())
    backend=json.loads((INPUT/"terminal-backend-source-contract-20261120.json").read_bytes())
    require(len(first["files"])==8 and len(backend["files"])==10
            and first["runtime_admission"]=="BLOCKED"
            and first["execution_authorized"] is False
            and backend["model_requests_authorized"] is False
            and backend["tool_execution_authorized"] is False,
            "SOURCE_CONTRACT_INVALID")
    for data,size_key in ((first,"bytes"),(backend,"length")):
        for item in data["files"]:
            p=Path(item["path"])
            require(p.is_file() and not p.is_symlink()
                    and p.stat().st_size==item[size_key]
                    and sha(p.read_bytes())==item["sha256"],
                    "INSTALLED_SOURCE_CHANGED")
    p=Path(backend["tmux_binary"]["path"])
    require(p.is_file() and p.stat().st_size==backend["tmux_binary"]["length"]
            and sha(p.read_bytes())==backend["tmux_binary"]["sha256"],
            "TMUX_BINARY_CHANGED")
    return json.loads((INPUT/"offline-pilot-candidate-20261120.json").read_bytes())

def perform():
    global stage,ambient_calls,ambient_errors,file_agent_calls,tmux_sessions,map_names,cleanup_done
    stage="ownership"
    require(os.name=="posix" and os.getuid()==os.geteuid()==10001
            and os.getgid()==os.getegid()==10001
            and os.environ.get("HOME")==str(OWNED/"home")
            and os.environ.get("TMUX_TMPDIR")==str(OWNED/"tmux")
            and os.environ.get("SAT_B01D_OWNED_FIXTURE")=="sat-b01d-synthetic-only"
            and os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP")=="true"
            and os.environ.get("HF_HUB_OFFLINE")=="1"
            and not OWNED.exists()
            and not Path("/var/run/docker.sock").exists(),
            "OWNERSHIP_INVALID")
    stage="source"
    candidate=verify_inputs()
    for p in (OWNED,WORKSPACE,PERSISTENCE,OWNED/"home",OWNED/"tmux"):
        p.mkdir(mode=0o700,exist_ok=True)
    gate=load("owned_tmux_cleanup_native_probe","owned_tmux_cleanup_native_probe.py")
    policy=load("owned_tmux_cleanup","owned_tmux_cleanup.py")
    require(policy.OWNED_ROOT==OWNED and policy.TMUX_ROOT==OWNED/"tmux",
            "CLEANUP_MODULE_CHANGED")
    sys.addaudithook(gate.audit)
    stage="installed_imports"
    from openhands.agent_server.models import StartConversationRequest
    from openhands.agent_server.launch import launch_source
    from openhands.sdk.launch.finalize import finalize,LaunchRuntime
    import openhands.sdk.conversation.impl.local_conversation as lc
    from openhands.sdk.conversation.impl.local_conversation import LocalConversation
    import openhands.tools.terminal.impl as terminal_impl
    import openhands.tools.terminal.terminal.tmux_pane_pool as tmux_pool

    payload=candidate["request"]
    require(payload["initial_message"] is None
            and payload["agent"] is None and payload["agent_profile_id"] is None
            and payload["plugins"]==[] and payload["client_tools"]==[]
            and payload["hook_config"] is None and payload["autotitle"] is False
            and payload["confirmation_policy"]=={"kind":"AlwaysConfirm"},
            "LAUNCH_POLICY_CHANGED")
    payload["workspace"]["working_dir"]=str(WORKSPACE)
    request=StartConversationRequest.model_validate(payload)
    def deny_saved_stores():raise Refused("SAVED_PROFILE_DENIED")
    source=launch_source(request,deny_saved_stores,None)
    require(source.profile is None,"PROFILE_INDIRECTION_DENIED")
    launched=finalize(source,LaunchRuntime(browser_available=False,acp_skill_sourcing="native"),
                      load_memory=False)
    agent=launched.agent
    require(type(agent).__name__=="Agent"
            and agent.include_default_tools==["FinishTool"]
            and agent.mcp_config=={} and len(agent.tools)==1
            and agent.tools[0].name in ("terminal","TerminalTool")
            and agent._initialized is False
            and not agent.agent_context.skills
            and all(getattr(agent.agent_context,k) is False for k in
                    ("load_user_skills","load_public_skills","load_project_skills","load_memory")),
            "AGENT_POLICY_CHANGED")
    orig_ambient=lc.load_available_plugins
    orig_agents=lc.register_file_agents
    orig_avail=terminal_impl._is_tmux_available
    orig_session=tmux_pool._new_owned_session
    require(orig_ambient.__code__.co_firstlineno==162
            and orig_agents.__code__.co_firstlineno==292
            and orig_avail.__code__.co_firstlineno==17
            and orig_session.__code__.co_firstlineno==119,
            "SDK_ENTRY_SOURCES_CHANGED")
    def observe_ambient(*,work_dir=None,include_user=False,include_project=False):
        global ambient_calls,ambient_errors
        ambient_calls+=1
        try:
            require(ambient_calls==1 and str(work_dir)==str(WORKSPACE)
                    and include_user is True and include_project is True,
                    "AMBIENT_ARGS_CHANGED")
            found=orig_ambient(work_dir=work_dir,include_user=include_user,
                               include_project=include_project)
            require(type(found) is dict and not found,"NONEMPTY_AMBIENT_DENIED")
            return found
        except BaseException:
            ambient_errors+=1
            raise
    def observe_agents(work_dir,*,cipher=None):
        global file_agent_calls
        file_agent_calls+=1
        require(file_agent_calls==1 and str(work_dir)==str(WORKSPACE) and cipher is None,
                "AGENT_DISCOVERY_ARGS_CHANGED")
        found=orig_agents(work_dir,cipher=cipher)
        require(type(found) is list and not found,"NONEMPTY_FILE_AGENT_DENIED")
        return found
    def observe_avail():
        gate.availability_calls+=1
        require(gate.availability_calls==1 and orig_avail() is True,
                "TMUX_AVAILABILITY_DENIED")
        return True
    def observe_session(env,*,session_name,start_directory,x,y):
        global tmux_sessions
        tmux_sessions+=1
        parent=sys._getframe(1).f_locals.get("self")
        require(tmux_sessions==1 and isinstance(parent,tmux_pool.TmuxPanePool)
                and session_name.startswith("openhands-pool-None-")
                and start_directory==str(WORKSPACE)
                and parent._session is None and not parent._initialized,
                "TMUX_SESSION_SCOPE_CHANGED")
        made=orig_session(env,session_name=session_name,start_directory=start_directory,x=x,y=y)
        require(type(made) is tuple and len(made)==2
                and made[0] is not None and made[1] is not None,
                "TMUX_SESSION_RESULT_INVALID")
        gate.captured_pool=parent
        gate.session_created=1
        return made
    lc.load_available_plugins=observe_ambient
    lc.register_file_agents=observe_agents
    terminal_impl._is_tmux_available=observe_avail
    tmux_pool._new_owned_session=observe_session
    conversation=None
    try:
        stage="conversation"
        conversation=LocalConversation(
            agent=agent,workspace=request.workspace,plugins=[],
            persistence_dir=str(PERSISTENCE),conversation_id=request.conversation_id,
            callbacks=[],token_callbacks=[],stream_callbacks=[],hook_config=None,
            max_iteration_per_run=8,stuck_detection=True,visualizer=None,secrets={},
            delete_on_close=False,cipher=None,tags={},user_id=None,client_tools=[],
            observability_metadata={},observability_tags=[],
            max_budget_per_run=None,observability_span_name="conversation",
            observability_parent_span_context=None,
            profile_store_dir=str(OWNED/"profiles"),
        )
        conversation.set_confirmation_policy(request.confirmation_policy)
        conversation.set_security_analyzer(None)
        require(not conversation._agent_ready and not conversation._plugins_loaded
                and not conversation.agent._initialized and not conversation._state.events,
                "CONVERSATION_NOT_FRESH")
        stage="initializing_real_tools"
        # No user message or agent.run. Only the installed lazy initializer.
        conversation._ensure_agent_ready()
        stage="tool_map"
        require(conversation._agent_ready is True
                and conversation._plugins_loaded is True
                and conversation.agent._initialized is True
                and conversation._hook_processor is None
                and conversation.agent.mcp_config=={}
                and conversation.agent.agent_context.skills==[]
                and ambient_calls==file_agent_calls==tmux_sessions==1
                and ambient_errors==0,"INITIALIZED_STATE_INVALID")
        # Never materialize schemas, invoke executors or expose prompt bodies.
        mapped=conversation.agent.tools_map
        require(type(mapped) is dict,"TOOL_MAP_NOT_DICTIONARY")
        map_names=sorted(mapped)
        require(map_names==["finish","terminal"],"EFFECTIVE_TOOL_NAMES_CHANGED")
        t=mapped["terminal"]
        f=mapped["finish"]
        require(type(t).__name__=="TerminalTool"
                and type(f).__name__=="FinishTool"
                and type(t.executor).__name__=="TerminalExecutor"
                and t.executor._pool is gate.captured_pool
                and gate.captured_pool._initialized is True
                and gate.captured_pool._session is not None
                and not gate.captured_pool._all_panes,
                "TOOL_DEFINITION_IDENTITIES_CHANGED")
        # The initializer may emit SystemPromptEvent; no user MessageEvent.
        require(not any(type(e).__name__=="MessageEvent"
                        and getattr(e,"source",None)=="user"
                        for e in conversation._state.events),
                "USER_MESSAGE_WAS_EMITTED")
        stage="cleanup"
        handle=policy.capture_owned_pool(t.executor)
        gate.owned_handle=handle
        outcome=policy.close_owned_pool(handle)
        cleanup_done=outcome["owned_recovery_qualified"]
        require(cleanup_done and outcome["remaining_processes"]==0
                and outcome["remaining_sockets"]==0,
                "TOOLMAP_CLEANUP_FAILED")
        conversation.close()
        require(conversation._cleanup_complete is True,
                "CONVERSATION_CLOSE_NOT_QUALIFIED")
    finally:
        lc.load_available_plugins=orig_ambient
        lc.register_file_agents=orig_agents
        terminal_impl._is_tmux_available=orig_avail
        tmux_pool._new_owned_session=orig_session
    stage="final"
    require(not gate.forbidden_effects
            and gate.ipv6_created==gate.ipv6_bind==1
            and gate.ipv6_socket is not None and gate.ipv6_socket.fileno()==-1
            and gate.process_calls.count("new-session")==1
            and gate.process_calls.count("kill-session")==1
            and gate.process_calls.count("kill-server")==1
            and gate.process_calls[-1]=="kill-server",
            "AUDITED_EFFECTS_CHANGED")
    return {
        "schema_version":1,"milestone":"SAT-B01m2d",
        "result":"REAL_AGENT_TOOLMAP_IN_OWNED_FIXTURE_QUALIFIED",
        "effective_tool_names":map_names,"tool_count":len(map_names),
        "real_ambient_discovery_calls":ambient_calls,
        "real_file_agent_discovery_calls":file_agent_calls,
        "actual_tmux_session_created":True,
        "reusable_cleanup_qualified":cleanup_done,
        "tmux_processes_and_sockets_remaining":0,
        "user_messages":0,"agent_runs":0,"sdk_tool_actions":0,"model_requests":0,
        "server_message_run_false_qualified":False,
        "compiled_canvas_qualified":False,
        "normal_interpreter_shutdown_qualified":False,
        "runtime_admission":"BLOCKED","ready_for_unattended_coding":False,
    }

def main():
    global stage
    signal.signal(signal.SIGALRM,lambda sig,frame: (_ for _ in ()).throw(Refused("PROBE_DEADLINE")))
    signal.setitimer(signal.ITIMER_REAL,60)
    try:
        result=perform()
        exit_code=0
    except BaseException as exc:
        exit_code=3
        result={"schema_version":1,"milestone":"SAT-B01m2d",
                "result":"BLOCKED","stage":stage,
                "error_code":exc.code if type(exc) is Refused else "PROBE_REFUSED",
                "seen_tool_names":map_names[:5],
                "ambient_calls":ambient_calls,"file_agent_calls":file_agent_calls,
                "tmux_sessions":tmux_sessions,"cleanup_done":cleanup_done,
                "model_requests":0,"sdk_tool_actions":0,"user_messages":0,
                "runtime_admission":"BLOCKED","ready_for_unattended_coding":False}
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
    sys.stdout.write(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
    sys.stdout.flush()
    # Consistent with previous native probes: interpreter shutdown not qualified.
    os._exit(exit_code)

if __name__=="__main__":
    main()
