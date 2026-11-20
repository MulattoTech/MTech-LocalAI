"""SAT-B01m2a: real LocalConversation first-message entry, stopped before discovery.

This is deliberately a *refusal-boundary* probe, not a successful initialized
tool-map or ambient/plugin qualification. It must run only in a disposable,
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
ALLOWED_MESSAGE = "SAT-B01m no-run first-message entry boundary (inert)."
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
ipv6_socket = None
ipv6_creation_count = 0
ipv6_bind_count = 0
IPV6_SOURCE = Path("/usr/local/lib/python3.13/site-packages/urllib3/util/connection.py")
IPV6_SOURCE_SHA256 = "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74"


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

    OWNED.mkdir(mode=0o700)
    WORKSPACE.mkdir(mode=0o700)
    PERSISTENCE.mkdir(mode=0o700)
    (OWNED / "home").mkdir(mode=0o700)
    sys.addaudithook(audit)

    from openhands.agent_server.models import StartConversationRequest
    from openhands.agent_server.launch import launch_source
    from openhands.sdk.launch.finalize import finalize, LaunchRuntime
    from openhands.sdk.conversation.impl.local_conversation import LocalConversation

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
    original = LocalConversation._ensure_plugins_loaded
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

        def deny_before_ambient(self):
            global trap_called
            require(self is conversation, "UNEXPECTED_CONVERSATION")
            trap_called += 1
            raise BoundaryTrap()

        LocalConversation._ensure_plugins_loaded = deny_before_ambient
        try:
            conversation.send_message(ALLOWED_MESSAGE)
        except BoundaryTrap:
            pass
        else:
            raise Refused("FIRST_MESSAGE_DID_NOT_TRAP")
        finally:
            LocalConversation._ensure_plugins_loaded = original
        require(trap_called == 1
                and not conversation._agent_ready
                and not conversation._plugins_loaded
                and not conversation.agent._initialized
                and conversation._hook_processor is None
                and len(conversation._state.events) == 0,
                "FIRST_MESSAGE_PREINIT_BOUNDARY_CHANGED")
    finally:
        LocalConversation._ensure_plugins_loaded = original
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
        "result": "FIRST_MESSAGE_PRE_AMBIENT_TRAP_OBSERVED",
        "scope": "real_installed_send_message_entry_stopped_before_ambient",
        "installed_sdk_path": True,
        "one_real_send_message_call": True,
        "pre_ambient_trap_calls": trap_called,
        "ambient_plugin_loading_executed": False,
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
            "pre_ambient_trap_calls": trap_called,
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
