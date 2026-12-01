"""SAT-B01m2f-b: installed HTTP event router and competing lease owner.

Runs only in a fresh, owned, read-only/network-none/nonroot container.
Uses source-pinned tmux audit and cleanup modules; no user message, tool action,
agent run, LLM request, public listener or existing project is permitted.
"""
from __future__ import annotations
import asyncio, hashlib, importlib.util, json, os, re, signal, socket, sys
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
 "started-event-service-source-contract-20261120.json":"e7e0120e3171a4feecf6b699f1d310dbfb6016658759fe1f06fb3528c1bba1b3",
 "http-route-source-contract-20261120.json":"23c233d7429c28bb30aca367b3659e4b07212c7a8a3f7618e6363559ddb4d57f",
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
service_started=False
lease_claimed=False
lease_released=False
competing_owner_refused=False
competing_lease_reclaim_after_release=False
http_statuses=[]
http_lookup_calls=0
http_app_routes_loaded=False
http_route_summary=[]
http_source_line_readback={}
git_process_calls=0
git_spawn_calls=0
git_rejection_shape=None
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

def _bounded_caller_names():
    frame=sys._getframe(2)
    names=[]
    for _ in range(11):
        if frame is None:break
        names.append(frame.f_code.co_name)
        frame=frame.f_back
    return names

def _audited_self_pipe_or_previous(event,args,gate):
    global eventloop_socket_count,git_process_calls,git_spawn_calls,git_rejection_shape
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
    if event=="subprocess.Popen" and len(args)==4:
        ok=(args[0]=="git"
            and type(args[1]) is list and args[1]==["git","rev-parse","--git-dir"]
            and isinstance(args[2],Path) and str(args[2])==str(WORKSPACE)
            and args[3] is None
            and git_process_calls==0)
        if ok:
            frame=sys._getframe(1)
            verified=False
            for _ in range(17):
                if frame is None:break
                if (frame.f_globals.get("__name__")=="openhands.sdk.git.utils"
                    and frame.f_code.co_filename==
                       "/usr/local/lib/python3.13/site-packages/openhands/sdk/git/utils.py"
                    and frame.f_code.co_name=="validate_git_repository"
                    and frame.f_code.co_firstlineno==501):
                    verified=True
                    break
                frame=frame.f_back
            if verified:
                git_process_calls+=1
                return
    if event=="subprocess.Popen" and len(args)==4 and str(args[0]).endswith("git"):
        git_rejection_shape={
         "executable_basename":Path(args[0]).name if isinstance(args[0],str) else "other",
         "argv_matches_readonly_git":type(args[1]) is list and args[1]==["git","rev-parse","--git-dir"],
         "cwd_type":type(args[2]).__name__,
         "cwd_matches_owned_workspace":str(args[2])==str(WORKSPACE),
         "env_none":args[3] is None,
         "caller_functions":_bounded_caller_names(),
        }
    if event=="os.posix_spawn":
        valid=(len(args)==3 and args[0]=="/usr/bin/git"
            and type(args[1]) is list and args[1]==["git","rev-parse","--git-dir"]
            and args[2] is None and git_process_calls==1 and git_spawn_calls==0)
        if valid:
            git_spawn_calls+=1
            return
        if len(args)>0 and isinstance(args[0],str) and Path(args[0]).name=="git":
            git_rejection_shape={"event":event,"basename":"git",
             "argv_count":len(args[1]) if len(args)>1 and type(args[1]) is list else -1}
    return gate.audit(event,args)

async def _one_asgi_exchange(app,path,*,headers=(),body=b""):
    # Pure in-process ASGI; no listener, TLS handshake or browser.
    require(type(path) is str and path.startswith("/api/conversations/")
            and path.endswith("/events") and len(path)<180
            and type(body) is bytes and len(body)<1024
            and len(headers)<=3,"ASGI_SCOPE_INVALID")
    delivered=False
    disconnected=asyncio.Event()
    result={"status":None,"body":bytearray(),"done":False}
    request_headers=[(b"host",b"qualification.invalid"),
                     (b"content-type",b"application/json"),*headers]
    scope={"type":"http","asgi":{"version":"3.0","spec_version":"2.4"},
           "http_version":"1.1","method":"POST","scheme":"https",
           "path":path,"raw_path":path.encode("ascii"),
           "root_path":"","query_string":b"","headers":request_headers,
           "client":("127.0.0.1",0),"server":("qualification.invalid",443),
           "state":{},"extensions":{}}
    async def receive():
        nonlocal delivered
        if not delivered:
            delivered=True
            return {"type":"http.request","body":body,"more_body":False}
        await disconnected.wait()
        return {"type":"http.disconnect"}
    async def send(message):
        kind=message.get("type")
        if kind=="http.response.start":
            require(result["status"] is None and type(message.get("status")) is int,
                    "HTTP_RESPONSE_START_INVALID")
            result["status"]=message["status"]
        elif kind=="http.response.body":
            raw=message.get("body",b"")
            require(type(raw) is bytes and len(result["body"])+len(raw)<8192,
                    "HTTP_RESPONSE_BODY_INVALID")
            result["body"].extend(raw)
            if not message.get("more_body",False):
                result["done"]=True
                disconnected.set()
        else:raise Refused("HTTP_RESPONSE_PROTOCOL_INVALID")
    await asyncio.wait_for(app(scope,receive,send),timeout=5)
    require(result["done"] and result["status"] is not None,
            "HTTP_RESPONSE_INCOMPLETE")
    return result["status"],bytes(result["body"])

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
    started_contract=json.loads((INPUT/"started-event-service-source-contract-20261120.json").read_bytes())
    require(started_contract["parent_commit"]==
            "f6d0137ed561ff7c0c164b3c0c29ed1100f4f5c2"
            and len(started_contract["files"])==5
            and started_contract["agent_runs_allowed"] is False
            and started_contract["model_requests_allowed"] is False
            and started_contract["lease_ttl_seconds"]==60
            and started_contract["application_admission"]=="BLOCKED",
            "STARTED_SERVICE_SOURCE_CONTRACT_INVALID")
    http_contract=json.loads((INPUT/"http-route-source-contract-20261120.json").read_bytes())
    require(http_contract["parent"]=="326458a8b4ef0f1dbf6c716b8c33d494f2c408f5"
            and len(http_contract["files"])==7
            and http_contract["synthetic_header_auth_only"] is True
            and http_contract["workspace_cookie_must_be_rejected"] is True
            and http_contract["application_admission"]=="BLOCKED",
            "HTTP_SOURCE_CONTRACT_INVALID")
    for data,size_key in ((first,"bytes"),(backend,"length"),
                          (server_contract,"bytes"),(started_contract,"bytes"),
                          (http_contract,"bytes")):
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
    git_info=started_contract["git_binary"]
    path=Path(git_info["path"])
    require(path==Path("/usr/bin/git") and path.is_file()
            and not path.is_symlink() and path.stat().st_size==git_info["bytes"]
            and sha(path.read_bytes())==git_info["sha256"],
            "PINNED_GIT_EXECUTABLE_CHANGED")
    return json.loads((INPUT/"offline-pilot-candidate-20261120.json").read_bytes())

def perform():
    global stage,ambient_calls,ambient_errors,file_agent_calls,tmux_sessions,map_names,cleanup_done
    global run_branch_calls,user_event_count,cold_event_readback,service_closed
    global service_started,lease_claimed,lease_released
    global competing_owner_refused,competing_lease_reclaim_after_release
    global http_lookup_calls,http_app_routes_loaded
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
    for relative in (".git",".git/objects",".git/refs",".git/refs/heads"):
        (WORKSPACE/relative).mkdir(mode=0o700,exist_ok=False)
    metadata={
        ".git/HEAD":b"ref: refs/heads/pilot\n",
        ".git/config":b"[core]\n\trepositoryformatversion = 0\n\tbare = false\n",
    }
    for relative,raw in metadata.items():
        with (WORKSPACE/relative).open("xb") as handle:handle.write(raw)
    require(set(p.relative_to(WORKSPACE).as_posix() for p in WORKSPACE.rglob("*")
                if p.is_file())==set(metadata),"SYNTHETIC_GIT_METADATA_INVALID")
    gate=load("owned_tmux_cleanup_native_probe","owned_tmux_cleanup_native_probe.py")
    policy=load("owned_tmux_cleanup","owned_tmux_cleanup.py")
    require(policy.OWNED_ROOT==OWNED and policy.TMUX_ROOT==OWNED/"tmux",
            "CLEANUP_MODULE_CHANGED")
    sys.addaudithook(lambda event,args:_audited_self_pipe_or_previous(event,args,gate))
    stage="installed_imports"
    from openhands.agent_server.models import StartConversationRequest,StoredConversation
    from openhands.agent_server.event_service import EventService
    from openhands.agent_server.conversation_lease import (
        ConversationLease,ConversationLeaseHeldError
    )
    from fastapi import FastAPI,Depends
    from openhands.agent_server.dependencies import check_session_api_key
    from openhands.agent_server.event_router import event_router
    from openhands.sdk.conversation.message_request import SendMessageRequest
    from types import SimpleNamespace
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
    require(EventService.send_message.__code__.co_filename ==
            "/usr/local/lib/python3.13/site-packages/openhands/agent_server/event_service.py"
            and EventService.send_message.__code__.co_firstlineno==909
            and EventService.run.__code__.co_filename ==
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
    original_start=EventService.start
    require(original_start.__code__.co_filename==
            "/usr/local/lib/python3.13/site-packages/openhands/agent_server/event_service.py"
            and original_start.__code__.co_firstlineno==1267
            and EventService._ensure_workspace_is_git_repo.__code__.co_firstlineno==1239,
            "STARTED_SERVICE_SOURCE_METHOD_CHANGED")
    metadata=StoredConversation.model_validate({
        "id":str(request.conversation_id),"workspace":payload["workspace"],
        "confirmation_policy":{"kind":"AlwaysConfirm"},
        "max_iterations":8,"stuck_detection":True,
        "plugins":[],"hook_config":None,"secrets":{},"tags":{},
    })
    service=EventService(stored=metadata,conversations_dir=PERSISTENCE,agent=agent,
                         owner_instance_id="sat-b01m2f-synthetic-owner",
                         lease_ttl_seconds=60)
    require(service._conversation is None and service._lease is None
            and service._run_task is None and service._goal_loop_task is None,
            "SERVICE_ALREADY_STARTED")
    async def refuse_run(self,*args,**kwargs):
        global run_branch_calls
        run_branch_calls+=1
        raise Refused("SERVER_RUN_BRANCH_DENIED")
    original_run=EventService.run
    EventService.run=refuse_run
    try:
        async def exercise():
            global stage,service_started,lease_claimed,lease_released
            global user_event_count,cold_event_readback,map_names,cleanup_done,service_closed
            global competing_owner_refused,competing_lease_reclaim_after_release
            global http_lookup_calls,http_app_routes_loaded,http_statuses
            stage="service_start"
            await service.start()
            service_started=True
            require(service._conversation is not None
                    and service._lease is not None
                    and service._lease_generation==1
                    and service._lease_task is not None
                    and not service._lease_task.done()
                    and service._run_task is None
                    and service._run_session_slot is None
                    and service._main_loop is asyncio.get_running_loop(),
                    "STARTED_SERVICE_STATE_CHANGED")
            conversation=service.get_conversation()
            lease_file=service._lease._lease_path
            require(lease_file.parent==PERSISTENCE/request.conversation_id.hex
                    and lease_file.is_file() and not lease_file.is_symlink()
                    and service._lease._owner_instance_id=="sat-b01m2f-synthetic-owner"
                    and conversation.agent.include_default_tools==["FinishTool"]
                    and conversation._agent_ready is False
                    and conversation._plugins_loaded is False,
                    "STARTED_SERVICE_OWNERSHIP_INVALID")
            lease_claimed=True
            stage="competing_lease_rejection"
            competitor=ConversationLease(
                conversation_dir=service.conversation_dir,
                owner_instance_id="sat-b01m2f-competing-owner",
                ttl_seconds=60,
            )
            original_lease_bytes=lease_file.read_bytes()
            try:
                competitor.claim()
            except ConversationLeaseHeldError as held:
                require(held.owner_instance_id=="sat-b01m2f-synthetic-owner"
                        and held.conversation_dir==service.conversation_dir
                        and held.expires_at>0,
                        "COMPETING_OWNER_EXCEPTION_UNQUALIFIED")
                competing_owner_refused=True
            else:
                raise Refused("COMPETING_OWNER_UNEXPECTEDLY_CLAIMED")
            require(lease_file.read_bytes()==original_lease_bytes
                    and service._lease_generation==1,
                    "COMPETING_LEASE_ATTEMPT_MUTATED_OWNER")
            stage="http_route"
            from openhands.agent_server.dependencies import (
                check_session_api_key as current_auth,
                get_event_service as current_dependency,
            )
            from openhands.agent_server.event_router import (
                send_message as actual_http_handler,
            )
            global http_source_line_readback
            http_source_line_readback={
                "handler_line":actual_http_handler.__code__.co_firstlineno,
                "auth_line":current_auth.__code__.co_firstlineno,
                "lookup_line":current_dependency.__code__.co_firstlineno,
                "handler_basename":Path(actual_http_handler.__code__.co_filename).name,
            }
            require(actual_http_handler.__code__.co_firstlineno==224
                    and actual_http_handler.__code__.co_filename==
                      "/usr/local/lib/python3.13/site-packages/openhands/agent_server/event_router.py"
                    and current_auth.__code__.co_firstlineno==27
                    and current_dependency.__code__.co_firstlineno==115,
                    "HTTP_ROUTE_OR_AUTH_SOURCE_CHANGED")
            class OwnedEventLookup:
                def __init__(self,actual):
                    self.actual=actual
                    self.calls=0
                async def get_event_service(self,identifier):
                    self.calls+=1
                    require(identifier==request.conversation_id
                            and self.calls==1,
                            "HTTP_EVENT_LOOKUP_CHANGED")
                    return self.actual
            lookup=OwnedEventLookup(service)
            app=FastAPI()
            synthetic_key="sat-b01m2f-public-synthetic-header-key"
            app.state.config=SimpleNamespace(session_api_keys=[synthetic_key])
            app.state.conversation_service=lookup
            app.state.conversation_registry=None
            app.include_router(event_router,prefix="/api",
                               dependencies=[Depends(check_session_api_key)])
            global http_route_summary
            http_route_summary=[
                {"path":getattr(route,"path",""),
                 "methods":sorted(getattr(route,"methods",set()) or set()),
                 "type":type(route).__name__,
                 "nested_routes":len(getattr(getattr(route,"app",None),"routes",[])),
                 "endpoint":getattr(getattr(route,"endpoint",None),"__name__","")}
                for route in app.routes
            ][:35]
            http_route_summary.append({
                "event_router_type":type(event_router).__name__,
                "event_router_routes":len(getattr(event_router,"routes",[])),
                "event_router_children":[
                    {"path":getattr(route,"path",""),
                     "methods":sorted(getattr(route,"methods",set()) or set()),
                     "type":type(route).__name__}
                    for route in list(getattr(event_router,"routes",[]))[:14]
                ]})
            # FastAPI's installed _IncludedRouter entries are deferred rather
            # than flat APIRoute records. Authorize ONLY the actual ASGI
            # response matrix, not an incorrect flattened route-table guess.
            require(app.dependency_overrides=={}
                    and type(event_router).__name__=="APIRouter"
                    and len(event_router.routes)==2
                    and all(type(route).__name__=="_IncludedRouter"
                            for route in event_router.routes)
                    and len(app.routes)==5
                    and type(app.routes[-1]).__name__=="_IncludedRouter",
                    "ROUTER_INCLUSION_STRUCTURE_CHANGED")
            http_app_routes_loaded=True
            target="/api/conversations/"+str(request.conversation_id)+"/events"
            payload_http=SendMessageRequest(
                role="user",run=False,content=[
                    TextContent(text="SAT-B01m2f synthetic ASGI header no-run message")
                ])
            raw=payload_http.model_dump_json().encode("utf-8")
            correct=(b"x-session-api-key",synthetic_key.encode("ascii"))
            wrong=(b"x-session-api-key",b"qualification-not-the-key")
            cookie=(b"cookie",b"oh_workspace_session_key="+synthetic_key.encode("ascii"))
            for case,headers in (
                ("missing",()),
                ("wrong",(wrong,)),
                ("cookie_only",(cookie,)),
                ("wrong_with_cookie",(wrong,cookie)),
            ):
                code,response=await _one_asgi_exchange(
                    app,target,headers=headers,body=raw)
                http_statuses.append((case,code))
                require(code==401 and lookup.calls==0
                        and not any(isinstance(e,MessageEvent) and e.source=="user"
                                    for e in conversation._state.events),
                        "HTTP_UNAUTHORIZED_REQUEST_ACCEPTED")
            code,response=await _one_asgi_exchange(
                app,target,headers=(correct,),body=raw)
            http_statuses.append(("header_valid",code))
            require(code==200 and lookup.calls==1
                    and type(json.loads(response)) is dict,
                    "AUTHENTICATED_EVENT_ROUTE_FAILED")
            http_lookup_calls=lookup.calls
            stage="server_no_run"
            require(http_statuses[-1]==("header_valid",200)
                    and http_lookup_calls==1,
                    "HTTP_MESSAGE_HANDOFF_INCOMPLETE")
            require(run_branch_calls==0 and service._run_task is None
                    and service._run_session_slot is None
                    and service._goal_loop_task is None
                    and service._rerun_requested is False
                    and service._lease_generation==1,
                    "SERVER_RUN_OR_LEASE_STATE_CHANGED")
            require(conversation._agent_ready is True
                    and conversation._plugins_loaded is True
                    and conversation.agent._initialized is True
                    and ambient_calls==file_agent_calls==tmux_sessions==1
                    and ambient_errors==0,
                    "STARTED_AGENT_INITIALIZATION_CHANGED")
            tools=conversation.agent.tools_map
            map_names=sorted(tools)
            require(map_names==["finish","terminal"]
                    and type(tools["finish"]).__name__=="FinishTool"
                    and type(tools["terminal"]).__name__=="TerminalTool"
                    and type(tools["terminal"].executor).__name__=="TerminalExecutor"
                    and tools["terminal"].executor._pool is gate.captured_pool,
                    "STARTED_TOOL_MAP_INVALID")
            stage="event_log"
            user=[e for e in conversation._state.events
                  if isinstance(e,MessageEvent) and e.source=="user"]
            user_event_count=len(user)
            require(user_event_count==1 and user[0].llm_message.role=="user",
                    "USER_MESSAGE_EVENT_INVALID")
            disk=Path(conversation._state.persistence_dir)
            require(disk==PERSISTENCE/request.conversation_id.hex
                    and disk.is_dir() and (disk/"base_state.json").is_file(),
                    "PERSISTENCE_BOUNDARY_INVALID")
            fresh=EventLog(LocalFileStore(str(disk)),dir_path="events")
            cold=[e for e in fresh if isinstance(e,MessageEvent) and e.source=="user"]
            require(len(cold)==1 and cold[0].id==user[0].id
                    and cold[0].llm_message.role=="user",
                    "DURABLE_MESSAGE_READBACK_INVALID")
            cold_event_readback=True
            stage="lease_guard"
            with service._write_guard():
                require(service._lease_generation==1 and lease_file.is_file(),
                        "OWNED_LEASE_GUARD_LOST")
            stage="terminal_cleanup"
            handle=policy.capture_owned_pool(tools["terminal"].executor)
            gate.owned_handle=handle
            result=policy.close_owned_pool(handle)
            cleanup_done=result["owned_recovery_qualified"]
            require(cleanup_done and result["remaining_processes"]==0
                    and result["remaining_sockets"]==0,"TERMINAL_CLEANUP_FAILED")
            stage="service_close"
            await service.close()
            service_closed=(service._conversation is None
                            and conversation._cleanup_complete is True
                            and service._lease is None
                            and service._lease_generation is None
                            and service._lease_task is None)
            lease_released=service_closed and not lease_file.exists()
            require(service_closed and lease_released,"LEASE_OR_SERVICE_CLOSE_INVALID")
            stage="competitor_reclaim_after_release"
            claim=competitor.claim()
            require(claim.generation==1 and claim.takeover is False
                    and lease_file.is_file(),
                    "COMPETING_OWNER_RECLAIM_INVALID")
            competitor.release(claim.generation)
            require(not lease_file.exists(),"COMPETING_LEASE_FILE_LEFTOVER")
            competing_lease_reclaim_after_release=True
        asyncio.run(exercise())
    finally:
        EventService.run=original_run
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
            and git_process_calls==1 and git_spawn_calls==0
            and service_started and lease_claimed and lease_released
            and competing_owner_refused and competing_lease_reclaim_after_release
            and http_app_routes_loaded and http_lookup_calls==1
            and http_statuses==[
                ("missing",401),("wrong",401),("cookie_only",401),
                ("wrong_with_cookie",401),("header_valid",200)]
            and eventloop_socket_count==2
            and len(eventloop_sockets)==2
            and all(sock.fileno()==-1 for sock in eventloop_sockets),
            "AUDITED_EFFECTS_CHANGED")
    return {
        "schema_version":1,"milestone":"SAT-B01m2f-b",
        "result":"REAL_EVENT_ROUTER_AUTH_AND_COMPETING_LEASE_IN_OWNED_ASGI_FIXTURE_QUALIFIED",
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
        "real_event_service_start_observed":service_started,
        "owned_lease_claimed":lease_claimed,
        "owned_lease_released":lease_released,
        "git_validation_subprocess_calls":git_process_calls,
        "git_validation_posix_spawn_calls":git_spawn_calls,
        "synthetic_in_process_http_route_qualified":True,
        "full_AgentServerApp_http_lifespan_qualified":False,
        "http_status_matrix":http_statuses,
        "actual_http_event_router_loaded":http_app_routes_loaded,
        "actual_http_route_lookup_calls":http_lookup_calls,
        "competing_owner_lease_refused":competing_owner_refused,
        "competing_owner_reclaimed_after_release":competing_lease_reclaim_after_release,
        "http_request_qualified":True,
        "server_run_branch_calls":run_branch_calls,
        "bounded_asyncio_self_pipe_sockets_created_and_closed":eventloop_socket_count,
        "compiled_canvas_qualified":False,
        "normal_interpreter_shutdown_qualified":False,
        "runtime_admission":"BLOCKED","ready_for_unattended_coding":False,
    }

def _exception_frames(exc):
    frames=[]
    tb=exc.__traceback__
    while tb is not None and len(frames)<15:
        frame=tb.tb_frame
        path=Path(frame.f_code.co_filename)
        frames.append(f"{path.name}:{tb.tb_lineno}:{frame.f_code.co_name}")
        tb=tb.tb_next
    return frames

def main():
    global stage
    signal.signal(signal.SIGALRM,lambda sig,frame: (_ for _ in ()).throw(Refused("PROBE_DEADLINE")))
    signal.setitimer(signal.ITIMER_REAL,60)
    try:
        result=perform()
        exit_code=0
    except BaseException as exc:
        exit_code=3
        result={"schema_version":1,"milestone":"SAT-B01m2f-b",
                "result":"BLOCKED","stage":stage,
                 "error_code":(
                  str(exc.args[0]) if type(exc).__name__ in ("Refused","CleanupRefused")
                  and exc.args and isinstance(exc.args[0],str)
                  and re.fullmatch(r"[A-Z_0-9]{3,80}",exc.args[0])
                  else "PROBE_REFUSED"),
                "exception_type":type(exc).__name__[:45],
                "exception_frames":_exception_frames(exc),
                "error_fields":([str(e.get("loc",[]))[:120] for e in exc.errors()[:4]]
                                 if type(exc).__name__=="ValidationError" else []),
                "seen_tool_names":map_names[:5],
                "ambient_calls":ambient_calls,"file_agent_calls":file_agent_calls,
                "tmux_sessions":tmux_sessions,"cleanup_done":cleanup_done,
                "model_requests":0,"sdk_tool_actions":0,"user_messages":user_event_count,
                "cold_event_readback":cold_event_readback,"server_run_branch_calls":run_branch_calls,
                "self_pipe_created_count":eventloop_socket_count,
                "git_validation_popen_count":git_process_calls,
                "git_validation_posix_spawn_count":git_spawn_calls,
                "service_started":service_started,
                "lease_claimed":lease_claimed,
                "lease_released":lease_released,
                "service_closed":service_closed,
                "competing_owner_refused":competing_owner_refused,
                "competitor_reclaimed_after_release":competing_lease_reclaim_after_release,
                "http_status_matrix":http_statuses[:6],
                "http_lookup_calls":http_lookup_calls,
                "http_source_line_readback":http_source_line_readback,
                "http_route_summary":http_route_summary,
                "git_rejection_shape":git_rejection_shape,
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
