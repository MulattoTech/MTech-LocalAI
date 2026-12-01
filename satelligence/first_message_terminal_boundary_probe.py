"""SAT-B01m2b: real ambient and file-agent discovery, terminal executor trap.

This is an owned ambient-discovery qualification probe, not a successful
initialized tool-map or complete first-message qualification. It must run only in a disposable,
network-none, nonroot container with an input-only bind mount and no Docker
socket. It does not execute any agent tool or submit an LLM request.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import sys
import time

INPUT = Path("/opt/b01m-input")
CANDIDATE = INPUT / "offline-pilot-candidate-20261120.json"
MANIFEST = INPUT / "first-message-source-contract-20261120.json"
CANDIDATE_SHA = "0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26"
MANIFEST_SHA = "f61efc62c4643c4e778b7f950afbecfd30219301e0855a882362cd4f8cfda584"
ALLOWED_MESSAGE = "SAT-B01m no-run ambient-discovery boundary (inert)."
OWNED = Path("/tmp/b01m-owned")
WORKSPACE = OWNED / "workspace"
PERSISTENCE = OWNED / "persistence"
MAX_SECONDS = 50
DENIED_EVENTS = {
    "subprocess.Popen", "os.system", "os.fork", "os.forkpty",
    "os.exec", "os.posix_spawn", "os.posix_spawnp", "os.spawn",
    "socket.connect", "socket.connect_ex", "socket.bind", "socket.listen",
}
events_denied = []
trap_called = 0
ambient_calls = 0
ambient_empty = False
ambient_errors = 0
file_agent_calls = 0
file_agent_empty = False
terminal_init_calls = 0
ipv6_socket = None
ipv6_creation_count = 0
ipv6_bind_count = 0
IPV6_SOURCE = Path("/usr/local/lib/python3.13/site-packages/urllib3/util/connection.py")
IPV6_SOURCE_SHA256 = "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74"
PLUGIN_SOURCE = Path("/usr/local/lib/python3.13/site-packages/openhands/sdk/plugin/discovery.py")
PLUGIN_SHA256 = "7b47f338cd62e744b1eba8d7f2155eb4ba251762a50c303e7b673af7ffb75790"
PLUGIN_INSTALLED_SOURCE = Path("/usr/local/lib/python3.13/site-packages/openhands/sdk/plugin/installed.py")
PLUGIN_INSTALLED_SHA256 = "979109c849e3c4cc01f49f5831890b39b9e4977aff2f09f865350d5b033ff8e0"
SKILL_SOURCE = Path("/usr/local/lib/python3.13/site-packages/openhands/sdk/skills/skill.py")
SKILL_SHA256 = "362d38917cf77ea45c3ae6173008dd501871b458c44bf6733e85cd8ae356b411"
SUBAGENT_REGISTRY = Path("/usr/local/lib/python3.13/site-packages/openhands/sdk/subagent/registry.py")
SUBAGENT_REGISTRY_SHA256 = "c83d46eb715d6f13e50ecd539ba4360f049fffb322ca43ebeea5b7fa867a6915"
SUBAGENT_LOAD = Path("/usr/local/lib/python3.13/site-packages/openhands/sdk/subagent/load.py")
SUBAGENT_LOAD_SHA256 = "f0c36042b281074aabd60c83b985a025ac89a938acb6a4b44b8ae63f2c5ba73c"
TERMINAL_DEF = Path("/usr/local/lib/python3.13/site-packages/openhands/tools/terminal/definition.py")
TERMINAL_DEF_SHA = "a978161b8512762607288fe1e3459dfd9b9d3ed79f46b6495cda9d5d2da6e3a3"
TERMINAL_IMPL = Path("/usr/local/lib/python3.13/site-packages/openhands/tools/terminal/impl.py")
TERMINAL_IMPL_SHA = "e2a9aa8414e2f604bf9b6f06d463df7233ed68e7225d1958920badb885dec599"


class BoundaryTrap(BaseException):
    """The expected, explicit stop before any discovery or tool initialization."""


class Refused(Exception):
    pass


def require(ok, code):
    if not ok:
        raise Refused(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_exact(path, maximum, digest):
    require(path.is_file() and not path.is_symlink(), "INPUT_NOT_REGULAR")
    raw = path.read_bytes()
    require(0 < len(raw) <= maximum and sha(raw) == digest, "INPUT_HASH_MISMATCH")
    return raw


def _ipv6_source_caller():
    frame = sys._getframe(2)
    for _ in range(7):
        if frame is None:
            break
        if (frame.f_code.co_name == "_has_ipv6"
                and frame.f_code.co_firstlineno == 114
                and frame.f_globals.get("__name__") == "urllib3.util.connection"
                and frame.f_code.co_filename == str(IPV6_SOURCE)
                and frame.f_locals.get("host") == "::1"):
            return True
        frame = frame.f_back
    return False


def audit(event, args):
    global ipv6_socket, ipv6_creation_count, ipv6_bind_count
    if event == "socket.__new__":
        ok = (len(args) == 4 and ipv6_creation_count == 0 and _ipv6_source_caller()
              and args[1] == socket.AF_INET6 and args[2] == socket.SOCK_STREAM
              and args[3] == 0)
        if ok:
            ipv6_creation_count = 1
            ipv6_socket = args[0]
            return
    if event == "socket.bind":
        ok = (len(args) == 2 and ipv6_creation_count == 1 and ipv6_bind_count == 0
              and args[0] is ipv6_socket and _ipv6_source_caller()
              and type(args[1]) is tuple and args[1] == ("::1", 0))
        if ok:
            ipv6_bind_count = 1
            return
    if event in DENIED_EVENTS or event == "socket.__new__":
        events_denied.append(event)
        raise Refused("FORBIDDEN_PROCESS_OR_NETWORK_EFFECT")


def deadline(signum, frame):
    raise Refused("PROBE_DEADLINE")


def perform():
    global trap_called
    require(os.geteuid() == 10001 and os.getegid() == 10001, "USER_MISMATCH")
    require(os.environ.get("HOME") == str(OWNED / "home"), "HOME_MISMATCH")
    require(os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP") == "true"
            and os.environ.get("HF_HUB_OFFLINE") == "1"
            and os.environ.get("TRANSFORMERS_OFFLINE") == "1", "OFFLINE_IMPORT_POLICY_MISSING")
    require(not OWNED.exists(), "OWNED_ROOT_PREEXISTS")
    require(not Path("/var/run/docker.sock").exists(), "DOCKER_SOCKET_VISIBLE")
    require(not Path("/projects/MTerm-CLI").exists(), "HOST_PROJECTS_VISIBLE")
    candidate_raw = read_exact(CANDIDATE, 16384, CANDIDATE_SHA)
    manifest_raw = read_exact(MANIFEST, 16384, MANIFEST_SHA)
    manifest = json.loads(manifest_raw)
    require(manifest["runtime_admission"] == "BLOCKED"
            and manifest["execution_authorized"] is False
            and manifest["model_requests_authorized"] is False
            and len(manifest["files"]) == 8, "SOURCE_MANIFEST_INVALID")
    for item in manifest["files"]:
        path = Path(item["path"])
        require(path.is_file() and not path.is_symlink()
                and path.stat().st_size == item["bytes"]
                and sha(path.read_bytes()) == item["sha256"], "INSTALLED_SOURCE_CHANGED")
    # The earlier B01j source manifest also pins this exact urllib3 helper.
    require(IPV6_SOURCE.is_file() and IPV6_SOURCE.stat().st_size == 4444
            and sha(IPV6_SOURCE.read_bytes()) == IPV6_SOURCE_SHA256,
            "IPV6_HELPER_SOURCE_CHANGED")
    for path, expected in ((PLUGIN_SOURCE, PLUGIN_SHA256),
                           (PLUGIN_INSTALLED_SOURCE, PLUGIN_INSTALLED_SHA256),
                           (SKILL_SOURCE, SKILL_SHA256),
                           (SUBAGENT_REGISTRY, SUBAGENT_REGISTRY_SHA256),
                           (SUBAGENT_LOAD, SUBAGENT_LOAD_SHA256),
                           (TERMINAL_DEF, TERMINAL_DEF_SHA),
                           (TERMINAL_IMPL, TERMINAL_IMPL_SHA)):
        require(path.is_file() and not path.is_symlink()
                and sha(path.read_bytes()) == expected, "AMBIENT_SOURCE_CHANGED")

    OWNED.mkdir(mode=0o700)
    WORKSPACE.mkdir(mode=0o700)
    PERSISTENCE.mkdir(mode=0o700)
    (OWNED / "home").mkdir(mode=0o700)
    sys.addaudithook(audit)

    from openhands.agent_server.models import StartConversationRequest
    from openhands.agent_server.launch import launch_source
    from openhands.sdk.launch.finalize import finalize, LaunchRuntime
    import openhands.sdk.conversation.impl.local_conversation as local_module
    from openhands.sdk.conversation.impl.local_conversation import LocalConversation
    from openhands.tools.terminal.definition import TerminalTool
    from openhands.tools.terminal.impl import TerminalExecutor

    candidate = json.loads(candidate_raw)
    request_payload = candidate["request"]
    require(request_payload["initial_message"] is None
            and request_payload["agent"] is None
            and request_payload["agent_profile_id"] is None
            and request_payload["plugins"] == []
            and request_payload["hook_config"] is None
            and request_payload["client_tools"] == []
            and request_payload["autotitle"] is False
            and request_payload["max_iterations"] == 8
            and request_payload["confirmation_policy"] == {"kind": "AlwaysConfirm"},
            "REQUEST_POLICY_UNQUALIFIED")
    request_payload["workspace"]["working_dir"] = str(WORKSPACE)
    request = StartConversationRequest.model_validate(request_payload)
    require(request.initial_message is None
            and request.agent_profile_id is None
            and request.workspace.working_dir == str(WORKSPACE),
            "VALIDATED_REQUEST_MISMATCH")

    def denied_saved_stores():
        raise Refused("SAVED_PROFILE_STORE_REQUESTED")

    source = launch_source(request, denied_saved_stores, None)
    require(source.profile is None, "PROFILE_INDIRECTION_REQUESTED")
    launched = finalize(
        source,
        LaunchRuntime(browser_available=False, acp_skill_sourcing="native"),
        load_memory=False,
    )
    agent = launched.agent
    require(type(agent).__name__ == "Agent"
            and agent.include_default_tools == ["FinishTool"]
            and agent.mcp_config == {}
            and len(agent.tools) == 1
            and agent.tools[0].name in ("terminal", "TerminalTool")
            and agent._initialized is False
            and all(getattr(agent.agent_context, key) is False for key in (
                "load_user_skills", "load_public_skills", "load_project_skills", "load_memory")),
            "AGENT_POLICY_UNQUALIFIED")
    conversation = None
    cleanup_confirmed = False
    original_terminal = TerminalExecutor.__init__
    original_agents = local_module.register_file_agents
    original_discovery = local_module.load_available_plugins
    require(original_discovery.__code__.co_filename == str(PLUGIN_SOURCE)
            and original_discovery.__code__.co_firstlineno == 162
            and original_agents.__code__.co_filename == str(SUBAGENT_REGISTRY)
            and original_agents.__code__.co_firstlineno == 292
            and original_terminal.__code__.co_filename == str(TERMINAL_IMPL)
            and original_terminal.__code__.co_firstlineno == 66
            and TerminalTool.create.__func__.__code__.co_filename == str(TERMINAL_DEF),
            "QUALIFIED_INIT_SOURCE_CHANGED")
    try:
        conversation = LocalConversation(
            agent=agent, workspace=request.workspace, plugins=[],
            persistence_dir=str(PERSISTENCE), conversation_id=request.conversation_id,
            callbacks=[], token_callbacks=[], stream_callbacks=[], hook_config=None,
            max_iteration_per_run=8, stuck_detection=True, visualizer=None, secrets={},
            delete_on_close=False, cipher=None, tags={}, user_id=None, client_tools=[],
            observability_metadata={}, observability_tags=[],
            max_budget_per_run=None, observability_span_name="conversation",
            observability_parent_span_context=None,
            profile_store_dir=str(OWNED / "profiles"),
        )
        conversation.set_confirmation_policy(request.confirmation_policy)
        conversation.set_security_analyzer(None)
        require(not conversation._agent_ready and not conversation._plugins_loaded
                and not conversation.agent._initialized and conversation._hook_processor is None
                and len(conversation._state.events) == 0, "CONVERSATION_ALREADY_INITIALIZED")

        def observe_real_ambient(*, work_dir=None, include_user=False, include_project=False):
            global ambient_calls, ambient_empty, ambient_errors
            ambient_calls += 1
            try:
                require(ambient_calls == 1
                        and isinstance(work_dir, (str, Path))
                        and str(work_dir) == str(WORKSPACE)
                        and include_user is True and include_project is True,
                        "AMBIENT_DISCOVERY_ARGUMENTS_CHANGED")
                # Original hash-pinned discovery executes. Do not fake a
                # successful empty result.
                actual = original_discovery(work_dir=work_dir,
                                            include_user=include_user,
                                            include_project=include_project)
                require(type(actual) is dict and not actual,
                        "AMBIENT_PLUGIN_SET_NOT_EMPTY")
                ambient_empty = True
                return actual
            except BaseException:
                # Best-effort SDK discovery catches Exception; latch failures
                # so a swallowed denial cannot qualify this observation.
                ambient_errors += 1
                raise

        def observe_file_agents(work_dir, *, cipher=None):
            global file_agent_calls, file_agent_empty
            file_agent_calls += 1
            require(file_agent_calls == 1
                    and isinstance(work_dir, (str, Path))
                    and str(work_dir) == str(WORKSPACE) and cipher is None,
                    "FILE_AGENT_DISCOVERY_ARGUMENTS_CHANGED")
            # Execute the original SDK registry code, not a substitute.
            actual = original_agents(work_dir, cipher=cipher)
            require(type(actual) is list and not actual,
                    "FILE_AGENT_RESULT_NOT_EMPTY")
            file_agent_empty = True
            return actual

        def deny_before_terminal_backend(self, *args, **kwargs):
            global trap_called, terminal_init_calls
            terminal_init_calls += 1
            caller = sys._getframe(1)
            require(terminal_init_calls == 1
                    and caller.f_code is TerminalTool.create.__func__.__code__
                    and isinstance(self, TerminalExecutor)
                    and not args
                    and kwargs.get("working_dir") == str(WORKSPACE)
                    and kwargs.get("terminal_type") is None
                    and kwargs.get("shell_path") is None
                    and kwargs.get("env") is None,
                    "TERMINAL_INIT_SCOPE_CHANGED")
            require(ambient_calls == 1 and ambient_empty and ambient_errors == 0
                    and file_agent_calls == 1 and file_agent_empty,
                    "DISCOVERY_PREREQUISITES_CHANGED")
            trap_called += 1
            raise BoundaryTrap()

        local_module.load_available_plugins = observe_real_ambient
        local_module.register_file_agents = observe_file_agents
        TerminalExecutor.__init__ = deny_before_terminal_backend
        try:
            conversation.send_message(ALLOWED_MESSAGE)
        except BoundaryTrap:
            pass
        else:
            raise Refused("FIRST_MESSAGE_DID_NOT_TRAP")
        finally:
            local_module.load_available_plugins = original_discovery
            local_module.register_file_agents = original_agents
            TerminalExecutor.__init__ = original_terminal
        require(trap_called == 1 and terminal_init_calls == 1
                and ambient_calls == 1 and ambient_empty and ambient_errors == 0
                and file_agent_calls == 1 and file_agent_empty
                and not conversation._agent_ready
                and conversation._plugins_loaded
                and not conversation.agent._initialized
                and conversation._hook_processor is None
                and conversation.agent.mcp_config == {}
                and conversation.agent.agent_context.skills == []
                and len(conversation._state.events) == 0,
                "REAL_DISCOVERY_PRE_TOOL_BOUNDARY_CHANGED")
    finally:
        local_module.load_available_plugins = original_discovery
        local_module.register_file_agents = original_agents
        TerminalExecutor.__init__ = original_terminal
        if conversation is not None:
            conversation.close()
            cleanup_confirmed = conversation._cleanup_complete is True
    require(cleanup_confirmed, "CONVERSATION_CLEANUP_UNQUALIFIED")
    require(not events_denied, "NETWORK_OR_PROCESS_ATTEMPT_DENIED")
    require(ipv6_creation_count == ipv6_bind_count == 1
            and ipv6_socket is not None and ipv6_socket.fileno() == -1,
            "IPV6_CAPABILITY_CLEANUP_UNCONFIRMED")

    return {
        "schema_version": 1,
        "milestone": "SAT-B01m",
         "result": "FIRST_MESSAGE_TERMINAL_BACKEND_TRAP_OBSERVED",
         "scope": "real_installed_tool_resolution_stopped_before_terminal_backend",
        "installed_sdk_path": True,
        "one_real_send_message_call": True,
         "pre_terminal_backend_trap_calls": trap_called,
        "real_ambient_discovery_calls": ambient_calls,
        "real_ambient_discovery_errors": ambient_errors,
        "real_ambient_plugin_result_empty": ambient_empty,
        "ambient_plugin_loading_executed": True,
         "file_agent_registration_executed": True,
        "real_file_agent_discovery_calls": file_agent_calls,
        "file_agent_discovery_result_empty": file_agent_empty,
        "terminal_constructor_trap_calls": terminal_init_calls,
        "effective_tool_resolution_executed": True,
        "terminal_backend_initialized": False,
        "agent_tool_initialization_executed": False,
        "user_message_persisted": False,
        "model_requests": 0,
        "sdk_tool_execution": 0,
        "network_or_process_effects_denied": len(events_denied),
        "pinned_ipv6_loopback_bind_observed": ipv6_bind_count == 1,
        "pinned_ipv6_socket_closed": ipv6_socket.fileno() == -1,
        "cleanup_confirmed": cleanup_confirmed,
        "normal_interpreter_shutdown_qualified": False,
        "actual_tool_map_qualified": False,
        "first_message_end_to_end_qualified": False,
        "run_true_authorized": False,
        "runtime_admission": "BLOCKED",
        "ready_for_unattended_coding": False,
        "source_contract_sha256": MANIFEST_SHA,
        "candidate_sha256": CANDIDATE_SHA,
    }


def main():
    signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, MAX_SECONDS)
    try:
        result = perform()
        code = 0
    except BaseException as exc:
        code = 3
        result = {
            "schema_version": 1, "milestone": "SAT-B01m",
            "result": "BLOCKED",
            "error_code": exc.args[0] if type(exc) is Refused
                          and exc.args and isinstance(exc.args[0], str)
                          and exc.args[0].isupper() else "PROBE_REFUSED",
            "model_requests": 0, "sdk_tool_execution": 0,
            "runtime_admission": "BLOCKED", "ready_for_unattended_coding": False,
            "pre_terminal_backend_trap_calls": trap_called,
            "real_ambient_discovery_calls": ambient_calls,
            "real_ambient_discovery_errors": ambient_errors,
            "real_file_agent_discovery_calls": file_agent_calls,
            "terminal_constructor_trap_calls": terminal_init_calls,
            "denied_event_names": sorted(set(events_denied))[:8],
        }
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n")
    sys.stdout.flush()
    # As in prior guarded probes, ordinary SDK/interpreter shutdown is not qualified.
    os._exit(code)


if __name__ == "__main__":
    main()
