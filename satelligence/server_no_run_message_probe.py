"""SAT-B01m2e: real EventService.send_message(run=False) persistence trial.

Runs only in a fresh, owned, read-only/network-none/nonroot container.
Uses source-pinned tmux audit and cleanup modules; no user message, tool action,
agent run, LLM request, public listener or existing project is permitted.
"""
from __future__ import annotations
import asyncio, hashlib, importlib.util, json, os, signal, socket, sys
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
 "server-message-source-contract-20261120.json":"fb9aebed2ce6cdebce4e75a60c7ff8b0de7f79029d4b88b07bffcda004738e61",
}
stage="start"
ambient_calls=0
ambient_errors=0
file_agent_calls=0
tmux_sessions=0
map_names=[]
cleanup_done=False
run_branch_calls=0
user_event_count=0
cold_event_readback=False
service_closed=False
eventloop_socket_count=0
eventloop_sockets=[]
STD_LIB_PINS={
 "/usr/local/lib/python3.13/asyncio/selector_events.py":
    "1938ac8e095741b3c1237c6d7b72ede732b9dcbbe7452d81c171e2e9e48bb259",
 "/usr/local/lib/python3.13/socket.py":
    "382289c864b6a74abf0f411ec254a1dea596a45463746b05a590f9547db19d03",
}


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

def _eventloop_self_pipe_caller():
    frame=sys._getframe(2)
    socket_source=False
    selector_source=False
    for _ in range(13):
        if frame is None:
            break
        if (frame.f_globals.get("__name__")=="socket"
                and frame.f_code.co_filename=="/usr/local/lib/python3.13/socket.py"
                and frame.f_code.co_name=="socketpair"
                and frame.f_code.co_firstlineno==657):
            socket_source=True
        if (frame.f_globals.get("__name__")=="asyncio.selector_events"
                and frame.f_code.co_filename==
                    "/usr/local/lib/python3.13/asyncio/selector_events.py"
                and frame.f_code.co_name=="_make_self_pipe"
                and frame.f_code.co_firstlineno==118):
            selector_source=True
        frame=frame.f_back
    return socket_source and selector_source

def _audited_self_pipe_or_previous(event,args,gate):
    global eventloop_socket_count
    if event=="socket.__new__":
        valid=(len(args)==4
               and eventloop_socket_count<4
               and args[1]==socket.AF_UNIX
               and args[2]==socket.SOCK_STREAM
               and args[3]==0
               and _eventloop_self_pipe_caller())
        if valid:
            eventloop_socket_count+=1
            eventloop_sockets.append(args[0])
            return
    return gate.audit(event,args)

def verify_inputs():
    for filename,expected in PINS.items():
        p=INPUT/filename
        require(p.is_file() and not p.is_symlink()
                and p.stat().st_size <= 30000
                and sha(p.read_bytes())==expected,"PINNED_INPUT_CHANGED")
    first=json.loads((INPUT/"first-message-source-contract-20261120.json").read_bytes())
    backend=json.loads((INPUT/"terminal-backend-source-contract-20261120.json").read_bytes())
    server_contract=json.loads((INPUT/"server-message-source-contract-20261120.json").read_bytes())
    require(server_contract["parent_commit"]=="ea5429931e8a33388bbeb426ae012e043566bd2d"
            and server_contract["no_run_only"] is True
            and server_contract["agent_tool_actions_allowed"] is False
            and server_contract["model_requests_allowed"] is False
            and server_contract["live_application_admission"] is False
            and len(server_contract["files"])==6,
            "SERVER_SOURCE_CONTRACT_INVALID")
    require(len(first["files"])==8 and len(backend["files"])==10
            and first["runtime_admission"]=="BLOCKED"
            and first["execution_authorized"] is False
            and backend["model_requests_authorized"] is False
            and backend["tool_execution_authorized"] is False,
            "SOURCE_CONTRACT_INVALID")
    for data,size_key in ((first,"bytes"),(backend,"length"),(server_contract,"bytes")):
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
    global run_branch_calls,user_event_count,cold_event_readback,service_closed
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
    for name,digest in STD_LIB_PINS.items():
        p=Path(name)
        require(p.is_file() and not p.is_symlink()
                and sha(p.read_bytes())==digest,
                "EVENT_LOOP_STD_LIB_SOURCE_CHANGED")
    for p in (OWNED,WORKSPACE,PERSISTENCE,OWNED/"home",OWNED/"tmux"):
        p.mkdir(mode=0o700,exist_ok=True)
    gate=load("owned_tmux_cleanup_native_probe","owned_tmux_cleanup_native_probe.py")
    policy=load("owned_tmux_cleanup","owned_tmux_cleanup.py")
    require(policy.OWNED_ROOT==OWNED and policy.TMUX_ROOT==OWNED/"tmux",
            "CLEANUP_MODULE_CHANGED")
    sys.addaudithook(lambda event,args:_audited_self_pipe_or_previous(event,args,gate))
    stage="installed_imports"
    from openhands.agent_server.models import StartConversationRequest,StoredConversation
    from openhands.agent_server.event_service import EventService
    from openhands.sdk import Message, TextContent
    from openhands.sdk.event import MessageEvent
    from openhands.sdk.conversation.event_store import EventLog
    from openhands.sdk.io import LocalFileStore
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
    original_run=EventService.run
    require(EventService.send_message.__code__.co_filename ==
            "/usr/local/lib/python3.13/site-packages/openhands/agent_server/event_service.py"
            and EventService.send_message.__code__.co_firstlineno==909
            and original_run.__code__.co_filename ==
            "/usr/local/lib/python3.13/site-packages/openhands/agent_server/event_service.py",
            "SERVER_MESSAGE_SOURCE_CHANGED")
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
        # Genuine, source-verified EventService method. This synthetic service
        # has a real dataclass and real LocalConversation attached, but its
        # full .start(), HTTP dependency injection and leases are NOT qualified.
        stage="server_dispatch"
        require(not any(isinstance(e,MessageEvent) and e.source=="user"
                        for e in conversation._state.events),"USER_EVENT_PREEXISTS")
        metadata=StoredConversation.model_validate({
            "id":str(request.conversation_id),
            "workspace":payload["workspace"],
        })
        service=EventService(stored=metadata,conversations_dir=PERSISTENCE)
        service._conversation=conversation
        require(service._goal_loop_task is None and service._run_task is None
                and service._rerun_requested is False
                and service._run_session_slot is None,
                "SERVER_SERVICE_NOT_QUIESCENT")
        async def refuse_run(self,*args,**kwargs):
            global run_branch_calls
            run_branch_calls+=1
            raise Refused("SERVER_RUN_BRANCH_DENIED")
        EventService.run=refuse_run
        try:
            synthetic=Message(role="user",
                              content=[TextContent(text="SAT-B01m2e synthetic no-run persistence check")])
            asyncio.run(service.send_message(synthetic,run=False))
        finally:
            EventService.run=original_run
        require(run_branch_calls==0
                and service._run_task is None
                and service._run_session_slot is None
                and service._goal_loop_task is None
                and service._rerun_requested is False,
                "UNEXPECTED_SERVER_RUN_OR_GOAL_STATE")
        user=[e for e in conversation._state.events
              if isinstance(e,MessageEvent) and e.source=="user"]
        user_event_count=len(user)
        require(user_event_count==1 and user[0].llm_message.role=="user",
                "USER_MESSAGE_EVENT_MISMATCH")
        stage="independent_disk_readback"
        # Force a new EventLog backed by a new LocalFileStore. This scans
        # actual files, not the live EventLog's in-memory event cache.
        file_root=Path(conversation._state.persistence_dir)
        require(file_root.is_dir() and file_root.is_relative_to(PERSISTENCE)
                and (file_root/"base_state.json").is_file(),
                "OWNED_DURABLE_STATE_NOT_FOUND")
        rebuilt=EventLog(LocalFileStore(str(file_root)),dir_path="events")
        cold=[e for e in rebuilt if isinstance(e,MessageEvent) and e.source=="user"]
        require(len(cold)==1 and cold[0].id==user[0].id
                and cold[0].llm_message.role=="user"
                and len(list(rebuilt))>=len(user),
                "INDEPENDENT_MESSAGE_EVENT_READBACK_FAILED")
        cold_event_readback=True
        stage="cleanup"
        handle=policy.capture_owned_pool(t.executor)
        gate.owned_handle=handle
        outcome=policy.close_owned_pool(handle)
        cleanup_done=outcome["owned_recovery_qualified"]
        require(cleanup_done and outcome["remaining_processes"]==0
                and outcome["remaining_sockets"]==0,
                "TOOLMAP_CLEANUP_FAILED")
        asyncio.run(service.close())
        service_closed=(service._conversation is None and
                        conversation._cleanup_complete is True)
        require(service_closed,"SERVER_SERVICE_CLOSE_NOT_QUALIFIED")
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
            and gate.process_calls[-1]=="kill-server"
            and eventloop_socket_count==4
            and len(eventloop_sockets)==4
            and all(s.fileno()==-1 for s in eventloop_sockets),
            "AUDITED_EFFECTS_CHANGED")
    return {
        "schema_version":1,"milestone":"SAT-B01m2e",
        "result":"REAL_SERVER_NO_RUN_USER_EVENT_DURABLY_PERSISTED",
        "effective_tool_names":map_names,"tool_count":len(map_names),
        "real_ambient_discovery_calls":ambient_calls,
        "real_file_agent_discovery_calls":file_agent_calls,
        "actual_tmux_session_created":True,
        "reusable_cleanup_qualified":cleanup_done,
        "tmux_processes_and_sockets_remaining":0,
        "user_messages":user_event_count,"agent_runs":0,"sdk_tool_actions":0,"model_requests":0,
        "server_message_run_false_qualified":True,
        "event_log_independent_disk_readback":cold_event_readback,
        "server_service_closed":service_closed,
        "server_run_branch_calls":run_branch_calls,
        "bounded_asyncio_self_pipe_sockets_created_and_closed":eventloop_socket_count,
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
        result={"schema_version":1,"milestone":"SAT-B01m2e",
                "result":"BLOCKED","stage":stage,
                 "error_code":(exc.code if isinstance(getattr(exc,"code",None),str)
                               and exc.code.isupper() else "PROBE_REFUSED"),
                "exception_type":type(exc).__name__[:45],
                "error_fields":([str(e.get("loc",[]))[:120] for e in exc.errors()[:4]]
                                 if type(exc).__name__=="ValidationError" else []),
                "seen_tool_names":map_names[:5],
                "ambient_calls":ambient_calls,"file_agent_calls":file_agent_calls,
                "tmux_sessions":tmux_sessions,"cleanup_done":cleanup_done,
                "model_requests":0,"sdk_tool_actions":0,"user_messages":user_event_count,
                "cold_event_readback":cold_event_readback,"server_run_branch_calls":run_branch_calls,
                "self_pipe_created_count":eventloop_socket_count,
                "self_pipe_closed_count":sum(x.fileno()==-1 for x in eventloop_sockets),
                "runtime_admission":"BLOCKED","ready_for_unattended_coding":False}
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
    sys.stdout.write(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
    sys.stdout.flush()
    # Consistent with previous native probes: interpreter shutdown not qualified.
    os._exit(exit_code)

if __name__=="__main__":
    main()
