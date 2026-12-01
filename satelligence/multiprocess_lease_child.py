"""Fixture-owned subprocess for the installed OpenHands conversation lease.

No agent, SDK tool, model request, network listener, generic shell or host
project is permitted. Called only by the paired owner-checked native probe.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
import sys
import time

SCENARIOS = frozenset(("renew-crash", "live-expiry"))
OWNERS = frozenset(("owner-a", "owner-b", "owner-stale", "owner-live", "owner-expire"))
TTL_VALUES = frozenset((2.8, 1.3))

def require(condition: bool, reason: str) -> None:
    if not condition:
        raise RuntimeError(reason)

def emit(value: dict) -> None:
    print(json.dumps(value, sort_keys=True, separators=(",", ":")), flush=True)

def main() -> int:
    require(len(sys.argv) == 4, "ARGV_COUNT_INVALID")
    scenario, owner, ttl_raw = sys.argv[1:]
    require(scenario in SCENARIOS and owner in OWNERS, "FIXTURE_IDENTITY_INVALID")
    require(ttl_raw in ("2.8", "1.3"), "TTL_INVALID")
    ttl = float(ttl_raw)
    require(ttl in TTL_VALUES and os.getuid() == os.geteuid() == 10001,
            "NONROOT_IDENTITY_INVALID")
    root = Path("/tmp/sat-b01m2f-e") / scenario
    require(root.parent == Path("/tmp/sat-b01m2f-e")
            and root.parent.is_dir() and not root.parent.is_symlink(),
            "OWNED_ROOT_INVALID")
    root.mkdir(mode=0o700, exist_ok=True)
    require(root.is_dir() and not root.is_symlink()
            and root.stat().st_uid == 10001, "OWNED_WORKSPACE_INVALID")

    from openhands.agent_server.conversation_lease import (
        ConversationLease, ConversationLeaseHeldError, ConversationOwnershipLostError,
    )
    obj = ConversationLease(conversation_dir=root, owner_instance_id=owner,
                            ttl_seconds=ttl)
    require(type(obj).__name__ == "ConversationLease"
            and obj._lease_path.parent == root, "LEASE_TYPE_CHANGED")

    emit({"state": "ready", "pid": os.getpid(), "owner": owner})
    for index in range(12):
        line = sys.stdin.readline(1025)
        if not line:
            return 0
        require(len(line) < 1025, "COMMAND_TOO_LONG")
        command = json.loads(line)
        require(type(command) is dict
                and set(command) <= {"op", "generation"}
                and type(command.get("op")) is str,
                "COMMAND_SHAPE_INVALID")
        op = command["op"]
        gen = command.get("generation")
        require(op in {"claim", "renew", "guard", "release", "stop"},
                "COMMAND_NOT_ALLOWED")
        if op not in ("claim", "stop"):
            require(type(gen) is int and gen in (1, 2),
                    "GENERATION_UNQUALIFIED")
        if op == "claim":
            try:
                claim = obj.claim()
                require(claim.generation in (1, 2), "UNEXPECTED_GENERATION")
                raw = json.loads(obj._lease_path.read_bytes())
                emit({"status": "claimed", "generation": claim.generation,
                      "takeover": claim.takeover, "expires_at": raw["expires_at"],
                      "recorded_pid": raw["owner_pid"], "owner": owner})
            except ConversationLeaseHeldError as err:
                emit({"status": "held", "owner": err.owner_instance_id,
                      "expires_at": err.expires_at})
        elif op == "renew":
            try:
                obj.renew(gen)
                record = json.loads(obj._lease_path.read_bytes())
                emit({"status": "renewed", "generation": gen,
                      "expires_at": record["expires_at"]})
            except ConversationOwnershipLostError:
                emit({"status": "lost"})
        elif op == "guard":
            try:
                with obj.guarded_write(gen):
                    pass  # No actual application write or command.
                emit({"status": "guarded", "generation": gen})
            except ConversationOwnershipLostError:
                emit({"status": "lost"})
        elif op == "release":
            obj.release(gen)
            emit({"status": "released", "lease_exists": obj._lease_path.exists()})
        else:
            emit({"status": "stopped"})
            return 0
    raise RuntimeError("COMMAND_BUDGET_EXCEEDED")

if __name__ == "__main__":
    try:
        exit_code = main()
    except Exception as exc:
        # Never emit tracebacks or path contents through the public evidence.
        emit({"state": "refused", "exception_type": type(exc).__name__})
        sys.exit(3)
    else:
        sys.exit(exit_code)
