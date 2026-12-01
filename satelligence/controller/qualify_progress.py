#!/usr/bin/env python3
"""Qualify one new read-only progress probe with an actual controller interruption.

This host harness never queues tasks, edits the task database, resets budgets, or
addresses a container. It launches the reviewed sibling controller, kills only
its own Popen child once after a durable receipt, and resumes the same argv once.
All detailed output stays in a newly created private evidence directory.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time


ORIGINAL_TASK = "npm12-bootstrap-v1"
ORIGINAL_RELAY = "satelligence-npm12-bootstrap-v1.json"
POLL_SECONDS = 0.15
MAX_LOG_BYTES = 16 * 1024 * 1024


class QualificationError(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise QualificationError(message)


def timestamp():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def file_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_task(state, task_id):
    """Each read gets a fresh SQLite snapshot; no stale long-lived transaction."""
    database = Path(state).resolve() / "tasks.sqlite3"
    uri = database.as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=1)) as connection:
        connection.execute("PRAGMA query_only=ON")
        row = connection.execute("SELECT value FROM tasks WHERE id=?", (task_id,)).fetchone()
    require(row is not None and isinstance(row[0], str), "Required task is absent")
    raw = row[0]
    value = json.loads(raw)
    require(isinstance(value, dict), "Task state is not an object")
    return value, hashlib.sha256(raw.encode("utf-8")).hexdigest()


def protected_snapshot(state, relay_state):
    original, task_hash = read_task(state, ORIGINAL_TASK)
    require(original.get("status", "").startswith("blocked_"), "Original task is no longer blocked")
    require(len(original.get("attempts", [])) == 3, "Original attempt count is not three")
    return {
        "task_id": ORIGINAL_TASK,
        "task_value_sha256": task_hash,
        "relay_state_sha256": file_digest(Path(relay_state).parent / ORIGINAL_RELAY),
        "attempts": len(original["attempts"]),
        "deadline": original.get("deadline"),
        "status": original["status"],
    }


def relay_counter(path):
    value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    counter = value.get("reserved")
    require(type(counter) is int and counter >= 0, "Invalid relay reservation counter")
    return {"run_id": value.get("run_id"), "reserved": counter,
            "fingerprint": value.get("fingerprint"), "started_at": value.get("started_at")}


def receipt_digests(task):
    receipts = task.get("progress_state", {}).get("receipts", [])
    require(isinstance(receipts, list), "Progress receipts are not a list")
    values = []
    for receipt in receipts:
        require(isinstance(receipt, dict), "Malformed progress receipt")
        expected = receipt.get("receipt_digest")
        actual = digest({k: v for k, v in receipt.items() if k != "receipt_digest"})
        require(expected == actual, "Progress receipt content does not match its digest")
        values.append(actual)
    require(len(set(values)) == len(values), "Duplicate receipt digest")
    return values


def snapshot(task, relay_state):
    progress = task.get("progress_state", {})
    return {
        "at": timestamp(), "status": task.get("status"),
        "conversation_id": task.get("conversation_id"),
        "attempts": len(task.get("attempts", [])), "deadline": task.get("deadline"),
        "receipt_digests": receipt_digests(task),
        "phase": progress.get("phase"), "next": progress.get("next"),
        "generation_count": len(progress.get("generation_ids", [])),
        "condensation_count": len(progress.get("condensations", [])),
        "duplicate_denials": progress.get("duplicate_denials", 0),
        "controller_session_count": len(task.get("controller_sessions", [])),
        "relay": relay_counter(relay_state),
    }


def verify_resume(checkpoint, resumed, child_pid):
    require(resumed.get("conversation_id") == checkpoint["conversation_id"], "Resume changed the conversation UUID")
    require(len(resumed.get("attempts", [])) == checkpoint["attempts"], "Resume consumed another attempt")
    require(resumed.get("deadline") == checkpoint["deadline"], "Resume changed the original deadline")
    current = receipt_digests(resumed)
    prefix = checkpoint["receipt_digests"]
    require(current[:len(prefix)] == prefix, "Completed receipt prefix was lost or changed")
    sessions = resumed.get("controller_sessions", [])
    new_sessions = sessions[checkpoint["controller_session_count"]:]
    matching = [s for s in new_sessions if s.get("pid") == child_pid]
    require(len(matching) == 1, "A unique restarted-controller session was not observed")
    session = matching[0]
    require(session.get("conversation_id") == checkpoint["conversation_id"], "Restart session has a different UUID")
    require(session.get("attempts") == checkpoint["attempts"], "Restart session has a different attempt count")
    require(session.get("deadline") == checkpoint["deadline"], "Restart session has a different deadline")
    require(type(session.get("receipts_at_start")) is int and session["receipts_at_start"] >= len(prefix),
            "Restart session did not retain completed progress")
    return session


def write_json(directory, name, value):
    with (directory / name).open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=True, indent=2)
        handle.write("\n")
        handle.flush()


def controller_argv(args):
    argv = [sys.executable, str(Path(__file__).resolve().with_name("satelligence_controller.py")),
            "--state", str(Path(args.state).resolve()), "run", args.task, "--unattended",
            "--attestation", str(Path(args.attestation).resolve()),
            "--attestation-key", str(Path(args.attestation_key).resolve()),
            "--relay-state", str(Path(args.relay_state).resolve())]
    gate_root = getattr(args, "checkpoint_gate_root", None)
    relay_config = getattr(args, "checkpoint_relay_config", None)
    if bool(gate_root) != bool(relay_config):
        raise QualificationError("Checkpoint gate needs both host authority root and active relay config")
    if gate_root:
        argv.extend(["--checkpoint-gate-root", str(Path(gate_root).resolve()),
                     "--checkpoint-relay-config", str(Path(relay_config).resolve())])
    return argv


def launch(argv, directory, label):
    # Opening exclusively prevents a mistaken repeat from replacing evidence.
    with (directory / (label + ".stdout.log")).open("xb") as stdout:
        with (directory / (label + ".stderr.log")).open("xb") as stderr:
            return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                    shell=False, cwd=Path(__file__).resolve().parent)


def stop_child(child):
    if child is None:
        return None
    if child.poll() is None:
        child.kill()  # Exact owned Popen handle, never a separately looked-up PID.
    try:
        return child.wait(timeout=10)
    except subprocess.TimeoutExpired as exc:
        raise QualificationError("Owned controller child cessation is unconfirmed") from exc


def check_limits(started, timeout, output):
    require(time.monotonic() - started < timeout, "External qualification timeout reached")
    for path in output.glob("*.log"):
        require(path.stat().st_size <= MAX_LOG_BYTES, "Private controller log exceeded 16 MiB")


def qualify(args):
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", args.task) and args.task != ORIGINAL_TASK,
            "Only a new inspection-probe task may be qualified")
    require(10 <= args.timeout_seconds <= 1200, "External timeout must be 10..1200 seconds")
    task, initial_hash = read_task(args.state, args.task)
    require(task.get("spec", {}).get("id") == args.task, "Task identity mismatch")
    require(task.get("spec", {}).get("progress", {}).get("kind") == "inspection_probe",
            "Target is not an inspection_probe")
    require(task["spec"].get("allowed_paths") == [], "Probe must be read-only")
    fresh = task.get("status") == "queued" and not task.get("attempts") and not task.get("conversation_id")
    repaired = (task.get("status") == "retry_ready" and 1 <= len(task.get("attempts", [])) < 3
                and not task.get("progress_state", {}).get("receipts")
                and task.get("usage_total", {}).get("requests", 0) == 0
                and task.get("infrastructure_reconciliation", {}).get("known_create_rejection") is True
                and task.get("deadline", 0) > time.time())
    require(fresh or repaired,
            "Qualification requires a fresh probe or explicitly reconciled pre-inference create rejection; budgets are never reset")
    require(task["spec"].get("progress", {}).get("require_condensation") is True,
            "Probe must require actual condensation")
    initial_spec = digest(task["spec"])
    protected_before = protected_snapshot(args.state, args.relay_state)
    initial_relay = relay_counter(args.relay_state)
    require(initial_relay["run_id"] == task["spec"].get("relay_run_id"), "Task and relay run IDs differ")
    output = Path(args.output_dir).resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    argv = controller_argv(args)
    controller_hash = file_digest(argv[1])
    started = time.monotonic()
    summary = {"version": 1, "task_id": args.task, "started_at": timestamp(),
               "status": "FAIL", "interrupted": False, "resumed": False,
               "original_preserved": False, "worker_cessation_attempted_by_harness": False}
    child = None
    checkpoint = None
    try:
        write_json(output, "before.json", {"target_task_value_sha256": initial_hash,
                   "target_spec_sha256": initial_spec, "original": protected_before,
                   "relay": initial_relay})
        child = launch(argv, output, "initial-controller")
        summary["first_pid"] = child.pid
        write_json(output, "initial-process.json", {"pid": child.pid, "started_at": timestamp(),
                   "argv_sha256": digest(argv), "controller_sha256": controller_hash})
        while True:
            check_limits(started, args.timeout_seconds, output)
            task, _ = read_task(args.state, args.task)
            require(digest(task["spec"]) == initial_spec, "Target task specification changed")
            if (task.get("status") == "running" and len(task.get("attempts", [])) >= 1
                    and task.get("conversation_id") and receipt_digests(task)):
                require(child.poll() is None, "Controller exited before the planned interruption")
                checkpoint = snapshot(task, args.relay_state)
                checkpoint["child_pid"] = child.pid
                write_json(output, "interruption-checkpoint.json", checkpoint)
                # Evidence is written before sending the one intentional kill.
                require(child.poll() is None, "Controller completed before the intentional kill")
                child.kill()
                try:
                    exit_code = child.wait(timeout=10)
                except subprocess.TimeoutExpired as exc:
                    raise QualificationError("Intentional controller kill did not settle") from exc
                summary["interrupted"] = True
                summary["interrupted_returncode"] = exit_code
                write_json(output, "interrupted-process.json", {"pid": child.pid,
                           "returncode": exit_code, "observed_at": timestamp()})
                require(protected_snapshot(args.state, args.relay_state) == protected_before,
                        "Original blocked task or relay changed during interruption")
                break
            require(task.get("status") != "complete" and not task.get("status", "").startswith("blocked_"),
                    "Probe terminated before an interruption checkpoint")
            require(child.poll() is None, "Initial controller exited before durable progress")
            time.sleep(POLL_SECONDS)

        # The exact same argv is restarted once, without queue/spec/budget edits.
        check_limits(started, args.timeout_seconds, output)
        require(file_digest(argv[1]) == controller_hash, "Controller code changed before resumption")
        child = launch(argv, output, "resumed-controller")
        summary["resumed_pid"] = child.pid
        write_json(output, "resumed-process.json", {"pid": child.pid, "started_at": timestamp(),
                   "argv_sha256": digest(argv), "controller_sha256": controller_hash})
        resumed_session = None
        while True:
            check_limits(started, args.timeout_seconds, output)
            task, _ = read_task(args.state, args.task)
            require(digest(task["spec"]) == initial_spec, "Target task specification changed")
            if len(task.get("controller_sessions", [])) > checkpoint["controller_session_count"]:
                current_session = verify_resume(checkpoint, task, child.pid)
                if resumed_session is None:
                    resumed_session = current_session
                    write_json(output, "resumption-observed.json", {"session": resumed_session,
                               "snapshot": snapshot(task, args.relay_state)})
                    summary["resumed"] = True
            if task.get("status") == "complete" or task.get("status", "").startswith("blocked_"):
                break
            require(child.poll() is None, "Resumed controller exited without a final task state")
            time.sleep(POLL_SECONDS)

        final = snapshot(task, args.relay_state)
        write_json(output, "final-task-observation.json", final)
        summary.update(final_status=task.get("status"), conversation_id=task.get("conversation_id"),
                       attempts=len(task.get("attempts", [])), receipt_count=len(final["receipt_digests"]),
                       condensation_count=final["condensation_count"], duplicate_denials=final["duplicate_denials"])
        require(task.get("status") == "complete", "Probe ended in a blocked state")
        require(summary["interrupted"] and summary["resumed"], "Live interruption/resumption proof is incomplete")
        verify_resume(checkpoint, task, child.pid)
        require(len(final["receipt_digests"]) > len(checkpoint["receipt_digests"]),
                "No additional verified milestone followed interruption")
        require(final["condensation_count"] >= 1, "No actual condensation was retained")
        require(final["duplicate_denials"] == 1, "Expected one rejected duplicate proposal")
        require(final["relay"]["run_id"] == checkpoint["relay"]["run_id"]
                and final["relay"]["fingerprint"] == checkpoint["relay"]["fingerprint"]
                and final["relay"]["reserved"] >= checkpoint["relay"]["reserved"],
                "Relay identity or reservation history changed")
        require(task.get("qualification_only") is True and not task.get("commit"),
                "Read-only probe produced an unexpected coding outcome")
        try:
            returncode = child.wait(timeout=10)
        except subprocess.TimeoutExpired as exc:
            raise QualificationError("Completed controller did not exit") from exc
        summary["resumed_returncode"] = returncode
        require(returncode == 0, "Completed probe controller returned nonzero")
        summary["status"] = "PASS"
    except (QualificationError, OSError, ValueError, KeyError, sqlite3.Error) as exc:
        # Error text is program-owned or exception class only; never dump tasks,
        # raw settings, an API response, command output, or key material here.
        summary["error"] = str(exc) if isinstance(exc, QualificationError) else type(exc).__name__
    finally:
        try:
            summary["last_child_returncode"] = stop_child(child)
        except (QualificationError, OSError) as exc:
            summary["status"] = "FAIL"
            summary["cleanup_error"] = str(exc) if isinstance(exc, QualificationError) else type(exc).__name__
        try:
            protected_after = protected_snapshot(args.state, args.relay_state)
            write_json(output, "original-after.json", protected_after)
            summary["original_preserved"] = protected_after == protected_before
        except (QualificationError, OSError, ValueError, sqlite3.Error) as exc:
            summary["preservation_error"] = str(exc) if isinstance(exc, QualificationError) else type(exc).__name__
        if not summary["original_preserved"]:
            summary["status"] = "FAIL"
        summary["finished_at"] = timestamp()
        summary["elapsed_seconds"] = round(time.monotonic() - started, 3)
        write_json(output, "summary.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("state", "task", "attestation", "attestation-key", "relay-state", "output-dir"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--checkpoint-gate-root", help="Host-only relay checkpoint authority root (opt-in)")
    parser.add_argument("--checkpoint-relay-config", help="Attested host_file-enabled relay configuration (opt-in)")
    parser.add_argument("--timeout-seconds", type=float, default=1050,
                        help="Independent harness limit, 10..1200 seconds (default: 1050)")
    args = parser.parse_args(argv)
    try:
        summary = qualify(args)
    except (QualificationError, OSError, ValueError, sqlite3.Error) as exc:
        summary = {"status": "FAIL", "task_id": args.task,
                   "error": str(exc) if isinstance(exc, QualificationError) else type(exc).__name__}
    print(json.dumps(summary, ensure_ascii=True, indent=2))
    return 0 if summary["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
