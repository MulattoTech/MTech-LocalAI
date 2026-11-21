"""SAT-B01m2f-f-j — disposable, non-executing durable-ledger fault probe.

Runs as UID10002/GID10003 in a disposable, network-disabled Linux container.
Mutates ONLY fresh synthetic case directories below its private /tmp mount.
It does not initialize agents, issue TerminalActions, run user shell commands,
use a model, access production session data, or start a public listener.

A passed process-crash test does NOT establish physical power-loss safety.
An unkeyed SHA-256 audit chain does NOT establish hostile-writer authenticity.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import stat
import sys
from unittest.mock import patch

import deny_only_session_store as ledger

MILESTONE = "SAT-B01m2f-f-j"
EXPECTED_STORE_SHA256 = "d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96"
BASE = Path("/tmp") / ("sat-b01m2f-j-owned-" + secrets.token_hex(8))
CASES = {}

def require(ok: bool, code: str) -> None:
    if not ok:
        raise AssertionError(code)

def seed(name: str, *, ttl: str = "long"):
    require(name.isidentifier(), "CASE_NAME_INVALID")
    ledger.ROOT = BASE / name
    ledger.LEDGER = ledger.ROOT / "deny-sessions.json"
    state = ledger.boot(1)
    issued = ledger.handle(
        state,
        {"op": "HELLO", "nonce": secrets.token_hex(16), "ttl_class": ttl},
        10001,
    )
    require(issued["status"] == "DENY_ALL_ACTIONS", "SEED_NOT_DENY_ONLY")
    require(len(ledger._read_disk()["audit"]) == 2, "SEED_NOT_DURABLE")
    return state, issued

def write_mutation(raw: bytes) -> None:
    # Only the dedicated, newly seeded synthetic 0600 ledger file is touched.
    require(ledger.LEDGER.parent.parent == BASE, "OUTSIDE_OWNED_CASE_ROOT")
    require(ledger.LEDGER.is_file() and not ledger.LEDGER.is_symlink(),
            "MUTATION_TARGET_UNSAFE")
    with ledger.LEDGER.open("wb") as dest:
        dest.write(raw)
        dest.flush()
        os.fsync(dest.fileno())

def replace_json(changer) -> None:
    state = json.loads(ledger.LEDGER.read_bytes())
    changer(state)
    write_mutation(ledger.canonical(state))

def refused(name: str, mutator) -> None:
    seed(name)
    mutator()
    try:
        ledger._read_disk()
    except ledger.UnsafeSessionLedger as exc:
        CASES[name] = {"observation": "FAIL_CLOSED", "error_code": str(exc)}
        return
    raise AssertionError("CORRUPTED_LEDGER_ACCEPTED_" + name)

def session_rewrite_accepted() -> None:
    seed("unauthenticated_rewrite")
    # An equal-UID writer can change semantic session state while preserving
    # the older unkeyed audit entries: acceptance is a security LIMITATION.
    replace_json(
        lambda state: state["sessions"][next(iter(state["sessions"]))].update(
            {"revoked": True}
        )
    )
    restored = ledger._read_disk()
    require(all(s["revoked"] for s in restored["sessions"].values()),
            "TAMPERING_EXAMPLE_NOT_REPRODUCED")
    CASES["unauthenticated_rewrite"] = {
        "observation": "UNKEYED_AUTHENTICITY_GAP_CONFIRMED",
        "actions_allowed": False,
    }

def clock_rollback() -> None:
    _, issued = seed("clock_rollback", ttl="short")
    state = ledger._read_disk()
    expiry = state["sessions"][issued["session_id"]]["expires_at_ms"]
    query = {"op": "STATUS", "session_id": issued["session_id"],
             "token": issued["token"]}
    with patch.object(ledger, "now_ms", return_value=expiry + 1):
        expired = ledger.handle(state, query, 10001)
    with patch.object(ledger, "now_ms", return_value=expiry - 1):
        rolled_back = ledger.handle(state, query, 10001)
    require(expired["status"] == "SESSION_EXPIRED", "EXPIRY_NOT_RECOGNIZED")
    require(rolled_back["status"] == "ACTIVE_DENY_ALL_ACTIONS",
            "ROLLBACK_HAZARD_NOT_REPRODUCED")
    require(not expired["actions_allowed"] and not rolled_back["actions_allowed"],
            "ROLLBACK_MUST_NEVER_ENABLE_ACTIONS")
    CASES["clock_rollback"] = {
        "observation": "WALL_CLOCK_ROLLBACK_REVIVES_ACTIVE_STATUS",
        "actions_allowed": False,
    }

def child_crash(name: str, fault_point: str, expected_exit: int,
                expected_events: int, stranded_temp: bool) -> None:
    # Fork, don't launch a shell or start an agent. The child exits without
    # running finally blocks to emulate an abrupt userspace process death.
    state, _ = seed(name)
    before = ledger.LEDGER.read_bytes()
    pid = os.fork()
    if pid == 0:
        try:
            if fault_point == "before_replace":
                ledger.os.replace = lambda *_args: os._exit(expected_exit)
            elif fault_point == "after_replace_before_dir_fsync":
                original_fsync = ledger.os.fsync
                def injected_fsync(fd):
                    if stat.S_ISDIR(os.fstat(fd).st_mode):
                        os._exit(expected_exit)
                    return original_fsync(fd)
                ledger.os.fsync = injected_fsync
            ledger.handle(
                state,
                {"op": "HELLO", "nonce": secrets.token_hex(16),
                 "ttl_class": "short"},
                10001,
            )
            os._exit(expected_exit if fault_point == "post_commit" else 97)
        except BaseException:
            os._exit(98)
    _, result = os.waitpid(pid, 0)
    require(os.WIFEXITED(result) and os.WEXITSTATUS(result) == expected_exit,
            "CHILD_CRASH_WINDOW_NOT_REACHED_" + name)
    reloaded = ledger._read_disk()
    require(len(reloaded["audit"]) == expected_events,
            "CRASH_RELOAD_AUDIT_EVENT_COUNT_WRONG_" + name)
    if fault_point == "before_replace":
        require(ledger.LEDGER.read_bytes() == before,
                "PRE_REPLACE_CRASH_MODIFIED_COMMITTED_LEDGER")
    else:
        require(ledger.LEDGER.read_bytes() != before,
                "POST_REPLACE_CRASH_DID_NOT_COMMIT_LEDGER")
    abandoned = list(ledger.ROOT.glob(".deny-sessions.*.tmp"))
    require(bool(abandoned) == stranded_temp,
            "UNEXPECTED_STRANDED_TEMP_FILE_" + name)
    CASES[name] = {
        "observation": "PROCESS_CRASH_RELOAD_VALID",
        "fault_point": fault_point,
        "audit_events_after_restart": len(reloaded["audit"]),
        "stranded_temp_found": bool(abandoned),
        "physical_power_loss_qualified": False,
    }

def main() -> None:
    require(sys.argv == [str(Path(__file__).resolve()), "--native"],
            "UNEXPECTED_FIXTURE_ARGUMENTS")
    require(os.name == "posix" and hasattr(os, "fork") and
            os.getuid() == os.geteuid() == 10002 and
            os.getgid() == os.getegid() == 10003,
            "FIXED_TEST_UID_REQUIRED")
    require(not Path("/var/run/docker.sock").exists(),
            "HOST_DOCKER_SOCKET_PRESENT")
    raw = Path(ledger.__file__).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == EXPECTED_STORE_SHA256,
            "ORIGINAL_DURABLE_STORE_SOURCE_DRIFT")
    require(not BASE.exists() and not BASE.is_symlink(),
            "OWNED_BASE_ALREADY_EXISTS")
    os.umask(0o077)
    BASE.mkdir(mode=0o700)
    try:
        refused("truncated_json", lambda: write_mutation(b'{"schema":'))
        refused("invalid_utf8", lambda: write_mutation(b"\xff\xff\xff"))
        refused("duplicate_json_key", lambda: write_mutation(
            b'{"schema":1,"schema":1}'))
        refused("nonfinite_json", lambda: write_mutation(b'{"schema":NaN}'))
        refused("bad_audit_hash", lambda: replace_json(
            lambda state: state["audit"][0].update({"hash": "f" * 64})))
        refused("bad_audit_sequence", lambda: replace_json(
            lambda state: state["audit"][1].update({"seq": 77})))
        refused("bad_session_expiry_type", lambda: replace_json(
            lambda state: state["sessions"][next(iter(state["sessions"]))].update(
                {"expires_at_ms": "never"})))
        def mode_change():
            ledger.LEDGER.chmod(0o644)
        refused("world_readable_mode", mode_change)
        def replace_with_symlink():
            target = ledger.ROOT / "synthetic-other-target"
            target.write_bytes(b"synthetic-only")
            target.chmod(0o600)
            ledger.LEDGER.unlink()
            ledger.LEDGER.symlink_to(target)
        refused("symlink_ledger", replace_with_symlink)
        def make_hardlink():
            os.link(ledger.LEDGER, ledger.ROOT / "synthetic-hardlink")
        refused("multi_link_inode", make_hardlink)
        refused("oversized_record", lambda: write_mutation(b"A" * 65537))
        session_rewrite_accepted()
        clock_rollback()
        child_crash("crash_before_replace", "before_replace", 71, 2, True)
        child_crash("crash_after_replace", "after_replace_before_dir_fsync",
                    72, 3, False)
        child_crash("crash_post_commit", "post_commit", 73, 3, False)
        require(len(CASES) == 16, "MISSING_EXPECTED_CASE")
        result = {
            "milestone": MILESTONE,
            "result": "DURABLE_LEDGER_FAULTS_AND_LIMITATIONS_OBSERVED",
            "test_case_count": len(CASES),
            "cases": CASES,
            "source_sha256": EXPECTED_STORE_SHA256,
            "execution": {
                "agent_runs": 0, "model_requests": 0,
                "sdk_tool_actions": 0, "user_shell_commands": 0,
                "terminal_actions": 0, "public_listeners": 0
            },
            "production_state_modified": False,
            "application_admission": "BLOCKED",
            "ready_for_unattended_coding": False,
            "unclean_process_restart_only": True,
            "physical_power_loss_qualified": False,
            "clock_rollback_resistance_qualified": False,
            "hostile_same_uid_authenticity_qualified": False,
        }
        print(json.dumps(result, sort_keys=True, separators=(",", ":")), flush=True)
    finally:
        require(BASE.parent == Path("/tmp") and
                BASE.name.startswith("sat-b01m2f-j-owned-") and
                BASE.is_dir() and not BASE.is_symlink(),
                "REFUSE_UNOWNED_CLEANUP")
        shutil.rmtree(BASE)

if __name__ == "__main__":
    main()
