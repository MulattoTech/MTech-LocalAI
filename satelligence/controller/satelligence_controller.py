#!/usr/bin/env python3
"""One-worker, fail-closed host supervisor for the isolated Satelligence Canvas.

Only the dedicated worker is addressable. Model output is never a host command.
State, the task queue and signed attestations must live outside worker mounts.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import ntpath
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from progress import ProgressError, ProgressGuard, progress_prompt, validate_progress
from progress_actions import unmatched_actions
import gate3_env_contract as gate3

# Host-owned isolation code is separately reviewed and outside model mounts.
_GATE_LIBRARY = Path(__file__).resolve().parent.parent / "isolation"
if str(_GATE_LIBRARY) not in sys.path:
    sys.path.insert(0, str(_GATE_LIBRARY))
from checkpoint_gate import publish_grant, GateRefusal, sha as checkpoint_sha

WORKER = "satelligence-worker"
WORKSPACE = "/projects/MTerm-CLI"
ENDPOINT = "http://127.0.0.1:18331"
RELAY_BASE_URL = "http://10.254.250.2:8080/v1"
LOCAL_LLM_MODEL = "openai/mtech-local"
LOCAL_LLM_API_KEY = "local-llm"  # Non-secret sentinel required by the OpenAI-compatible client.
MAX_ITERATIONS = 8
MAX_IDENTICAL_FAILURES = 2
MAX_ATTEMPTS = 3
MAX_OUTPUT = 4096
MAX_INPUT = 24576
MIN_FREE_BYTES = 8 * 1024 ** 3
MAX_WORKSPACE_BYTES = 2 * 1024 ** 3
EXPECTED_TMPFS = {"/projects", "/tmp", "/home/openhands/.cache", "/home/openhands/.config"}
CAPTURE_BYTES_PER_STREAM = 1024 * 1024
REQUIRED_CHECKS = {
    "workspace_scope", "no_docker_socket", "unprivileged", "no_host_secrets",
    "production_unreachable", "network_restricted", "resource_limits",
    "model_command_isolation", "relay_allowlist", "state_outside_worker",
}
# Immutable program-owned validators. Add a validator through code review, never
# by interpreting a task's proposed shell command. All execute inside the worker.
VALIDATORS = {
    "diff_check": ["git", "diff", "--cached", "--check"],
    "build": ["npm", "run", "build"],
    "typecheck": ["npm", "run", "typecheck"],
    "orchestration": ["node", "--test", "--test-concurrency=1", "tests/orchestration.test.mjs", "tests/npm-runtime.test.mjs"],
    "roadmap_check": ["node", "scripts/roadmap.mjs", "--check"],
    # Fixed host-reviewed pure Node regression, not model-supplied test text.
    "gate3_env_contract": list(gate3.FIXED_ARGV),
    "npm_metadata_contract": ["node", "--input-type=module", "-e", r'''
import assert from 'node:assert/strict';
import { npmMajorFromMetadata as parse } from './scripts/orchestration/npm-entry.mjs';
for (const [version, major] of [['11.19.0',11],['12.2.2',12],['0.0.0',0],['9007199254740991.0.0',9007199254740991]]) {
  assert.equal(parse({name:'npm',version}), major);
}
const invalid=[undefined,null,[],true,12,'npm',{}, {name:'other',version:'12.2.2'},
 {version:'12.2.2'}, {name:'npm',version:12}, Object.create({name:'npm',version:'12.2.2'}),
 ...['12','12.2','12.2.2.1','01.2.3','12.02.3','12.2.03',' 12.2.2','12.2.2 ',
 '12.2.2\n','12.2.2-junk','12.2.2+build','12.2.2junk','12.-1.0','1e2.0.0',
 '9007199254740992.0.0','12.9007199254740992.0','12.0.9007199254740992']
 .map(version=>({name:'npm',version}))];
for (const value of invalid) assert.throws(()=>parse(value), e=>e instanceof Error && e.message.length<=200 && !e.message.includes('9007199254740992'));
console.log(JSON.stringify({oracle:'npm_metadata_contract',valid:4,invalid:invalid.length,passed:true}));
'''],
}
VALIDATOR_TIMEOUTS = {"diff_check": 30, "build": 360, "typecheck": 180,
                      "orchestration": 90, "roadmap_check": 60,
                      "gate3_env_contract": 60, "npm_metadata_contract": 30}
VERIFIER_LABEL = "com.mtechlabs.satelligence.verifier-owner"
VERIFIER_SLEEP = "import sys,time; time.sleep(int(sys.argv[1]))"
GIT_CONFIGURATION_AUDIT = r'''
import pathlib, subprocess, sys
root = pathlib.Path('/projects/MTerm-CLI')
gitdir = root / '.git'
if not gitdir.is_dir() or gitdir.is_symlink():
    raise SystemExit('Expected an independent clone with a local .git directory')
hooks = gitdir / 'hooks'
if hooks.exists() and any(p.is_file() and not p.name.endswith('.sample') for p in hooks.iterdir()):
    raise SystemExit('Unexpected Git hooks require review')
result = subprocess.run(['git','config','--null','--list'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
for item in result.stdout.decode('utf-8').split('\0'):
    key = item.split('\n',1)[0].lower()
    if key.startswith(('filter.','credential.','include.','includeif.')) or key in ('core.hookspath','core.fsmonitor','core.sshcommand','diff.external') or (key.startswith('diff.') and key.endswith(('.command','.textconv'))):
        raise SystemExit('Unexpected executable/credential Git configuration requires review: ' + key)
print('Git hooks/filter/credential configuration verified')
'''
TERMINAL_FAILURES = {"error", "stuck"}
STRATEGY_FAILURES = {"agent_error", "agent_stuck", "empty_response",
                     "malformed_tool", "repeated_action", "validation_failed"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


class Stop(RuntimeError):
    def __init__(self, code, detail):
        super().__init__(detail)
        self.code, self.detail = code, detail


def safe_error_text(value, limit=512):
    """Keep useful error causes without copying credentials or unbounded text."""
    text = value[:16384] if isinstance(value, str) else "unrecognized error detail"
    text = re.sub(r"https?://[^\s<>]+", "[url]", text, flags=re.I)
    text = re.sub(
        r"(?i)((?:api[_-]?key|authorization|x-session-api-key|access[_-]?token|password|secret|request_id|response_id|conversation_id)[\"']?\s*[=:]\s*)(?:Bearer\s+)?(?:\[redacted\]|\"[^\"]*\"|'[^']*'|[^\s,;}\]]+)",
        r"\1[redacted]", text,
    )
    text = re.sub(r"(?i)\bBearer\s+(?:\[redacted\]|[^\s,;}\]]+)", "Bearer [redacted]", text)
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9_]+)\b", "[redacted]", text)
    text = re.sub(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b", "[uuid]", text)
    text = " ".join("".join(c if c.isprintable() or c.isspace() else " " for c in text).split())
    return text[:limit]


def terminal_error(status, events):
    for event in reversed(events):
        if event.get("kind") == "ConversationErrorEvent":
            code = safe_error_text(event.get("code", "ConversationErrorEvent"), 80)
            detail = safe_error_text(event.get("detail", ""))
            return Stop("agent_" + status, code + (": " + detail if detail else ""))
    return Stop("agent_" + status, "Canvas terminated with " + status + " without a ConversationErrorEvent")


def validate_task(raw):
    if not isinstance(raw, dict):
        raise ValueError("Task must be a JSON object")
    required = {"id", "objective", "allowed_paths", "validators", "strategies"}
    optional = {"max_seconds", "max_requests", "max_tokens", "max_iterations", "relay_run_id", "progress"}
    if set(raw) - required - optional or not required <= set(raw):
        raise ValueError("Unknown or missing task fields")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,39}", str(raw["id"])):
        raise ValueError("Invalid task id")
    if not isinstance(raw["objective"], str) or not 10 <= len(raw["objective"]) <= 6000:
        raise ValueError("Objective must be 10..6000 characters")
    paths = raw["allowed_paths"]
    min_paths = 0 if isinstance(raw.get("progress"), dict) and raw["progress"].get("kind") == "inspection_probe" else 1
    if not isinstance(paths, list) or not min_paths <= len(paths) <= 12 or len(set(paths)) != len(paths):
        raise ValueError("Declare 1..12 exact, unique file paths")
    for path in paths:
        if not isinstance(path, str) or not path or "\\" in path or any(c in path for c in "\0\n\r*?["):
            raise ValueError("Paths must be exact POSIX relative paths")
        p = PurePosixPath(path)
        if p.is_absolute() or ".." in p.parts or str(p) != path or ".git" in p.parts:
            raise ValueError("Unsafe path")
        if p.name.upper() == "AGENTS.MD" or p.name.startswith(".env"):
            raise ValueError("Agent instructions and secret files are outside this foundation's scope")
    if not isinstance(raw["validators"], list) or not raw["validators"]:
        raise ValueError("At least one deterministic validator is required")
    if any(v not in VALIDATORS for v in raw["validators"]):
        raise ValueError("Unknown validator; shell command strings are not accepted")
    strategies = raw["strategies"]
    if not isinstance(strategies, list) or not 1 <= len(strategies) <= MAX_ATTEMPTS:
        raise ValueError("Declare one to three host-reviewed, materially different strategies")
    for s in strategies:
        if not isinstance(s, dict) or set(s) != {"name", "approach"}:
            raise ValueError("Each strategy needs name and approach")
        if not re.fullmatch(r"[a-z0-9_-]{1,40}", str(s["name"])):
            raise ValueError("Invalid strategy name")
        if not isinstance(s["approach"], str) or not 10 <= len(s["approach"]) <= 2000:
            raise ValueError("Strategy approach must be 10..2000 characters")
    if len({s["name"] for s in strategies}) != len(strategies) or len({s["approach"].strip().lower() for s in strategies}) != len(strategies):
        raise ValueError("Duplicate strategies are not distinct repair attempts")
    task = dict(raw)
    for key, default, low, high in [
        ("max_seconds", 900, 10, 3600), ("max_requests", 16, 1, 64),
        ("max_tokens", 262144, 1, 4194304), ("max_iterations", 8, 1, 8),
    ]:
        value = task.get(key, default)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key} must be {low}..{high}")
        task[key] = value
    if "relay_run_id" in task and not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", task["relay_run_id"]):
        raise ValueError("Invalid relay run id")
    if "progress" in task:
        validate_progress(task["progress"], task)
    return task


def read_status(directory):
    """Read one committed task snapshot without creating or migrating state."""
    unavailable = ("Cannot read the existing task database or its tasks schema. "
                   "Check --state, database access and integrity; status does not initialize or repair state.")
    try:
        database = Path(directory).resolve() / "tasks.sqlite3"
        if not database.is_file():
            raise Stop("status_missing", "Status requires an existing tasks.sqlite3 in --state; no state was created.")
        uri = database.as_uri() + "?mode=ro"
    except (OSError, ValueError):
        raise Stop("status_database", unavailable) from None
    # Normal SQLite locking is essential: immutable/nolock can omit committed
    # WAL records or break snapshot isolation while the controller is running.
    try:
        with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
            db.execute("PRAGMA query_only=ON")
            result = []
            for task_id, value in db.execute("SELECT id, value FROM tasks ORDER BY rowid"):
                try:
                    task = json.loads(value)
                    if (not isinstance(task, dict) or not isinstance(task.get("spec"), dict)
                            or not isinstance(task["spec"].get("id"), str) or not task["spec"]["id"]
                            or task["spec"]["id"] != task_id or not isinstance(task.get("attempts"), list)):
                        raise ValueError("Invalid task structure")
                    result.append({k: task.get(k) for k in
                                   ("status", "branch", "head", "commit", "conversation_id", "usage_total", "last_error")}
                                  | {"id": task_id, "attempts": len(task["attempts"])})
                except (ValueError, TypeError, KeyError, RecursionError):
                    raise Stop("status_record", "Stored task record is invalid; status did not change it. "
                               "Inspect the saved database using the recovery procedure.") from None
            return result
    except sqlite3.Error:
        # SQLite/schema errors can contain private identifiers or stored data.
        raise Stop("status_database", unavailable) from None


class Store:
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.directory / "tasks.sqlite3", timeout=5)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS events (conversation TEXT, id TEXT, value TEXT NOT NULL, PRIMARY KEY(conversation,id))")
        self.db.execute("CREATE TABLE IF NOT EXISTS journal (seq INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT, at TEXT, kind TEXT, value TEXT)")
        self.db.commit()

    def close(self):
        self.db.close()

    def add(self, spec):
        spec = validate_task(spec)
        task = {"spec": spec, "status": "queued", "created_at": utc_now(),
                "attempts": [], "failures": {}, "metrics": {}, "checkpoints": []}
        with self.db:
            self.db.execute("INSERT INTO tasks VALUES (?,?)", (spec["id"], canonical(task)))
        return task

    def save(self, task):
        task["updated_at"] = utc_now()
        with self.db:
            self.db.execute("UPDATE tasks SET value=? WHERE id=?", (canonical(task), task["spec"]["id"]))

    def get(self, task_id):
        row = self.db.execute("SELECT value FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            raise ValueError("Unknown task")
        return json.loads(row[0])

    def all(self):
        return [json.loads(r[0]) for r in self.db.execute("SELECT value FROM tasks ORDER BY rowid")]

    def record(self, task_id, kind, value):
        with self.db:
            self.db.execute("INSERT INTO journal(task,at,kind,value) VALUES (?,?,?,?)", (task_id, utc_now(), kind, canonical(value)))

    def events(self, conversation, batch):
        with self.db:
            for event in batch:
                key = event.get("id")
                if not isinstance(key, str) or not key:
                    raise Stop("protocol", "An event has no stable id")
                safe = json.loads(json.dumps(event))
                message = safe.get("llm_message") or {}
                reasoning = message.pop("reasoning_content", None)
                if reasoning:
                    message["reasoning_summary"] = {"characters": len(reasoning), "sha256": sha(reasoning)}
                if safe.get("kind") == "ConversationErrorEvent":
                    detail = safe.get("detail", "")
                    safe["code"] = safe_error_text(safe.get("code", "ConversationErrorEvent"), 80)
                    safe["detail"] = safe_error_text(detail)
                    safe["detail_summary"] = {"characters": len(detail) if isinstance(detail, str) else None,
                                              "sha256": sha(detail)}
                self.db.execute("INSERT OR IGNORE INTO events VALUES (?,?,?)", (conversation, key, canonical(safe)))
        return [json.loads(r[0]) for r in self.db.execute("SELECT value FROM events WHERE conversation=? ORDER BY rowid", (conversation,))]

    def progress_events(self, task, batch, guard):
        # Events can be re-fetched after a crash. Receipt advancement and its
        # durable action/observation linkage commit together, and are idempotent.
        events = self.events(task["conversation_id"], batch)
        before = json.loads(canonical(task.get("progress_state")))
        try:
            with self.db:
                guard.reconcile(events)
                task["updated_at"] = utc_now()
                self.db.execute("UPDATE tasks SET value=? WHERE id=?", (canonical(task), task["spec"]["id"]))
                self.db.execute("INSERT INTO journal(task,at,kind,value) VALUES (?,?,?,?)",
                    (task["spec"]["id"], utc_now(), "progress_observed", canonical({
                        "conversation": task["conversation_id"], "receipt_count": len(task["progress_state"]["receipts"]),
                        "phase": task["progress_state"]["phase"], "next": task["progress_state"]["next"]})))
        except Exception:
            task["progress_state"] = before
            raise
        return events

    def review_test_proposal(self, task, guard):
        """Commit host review separately from receipt of quarantined test bytes.

        Rejections are durable before the controller stops. A crash cannot turn
        a received proposal into an accepted suite, and no worker approval is an
        input to this operation.
        """
        before = json.loads(canonical(task["progress_state"]))
        try:
            with self.db:
                review = guard.review_proposal()
                task["updated_at"] = utc_now()
                self.db.execute("UPDATE tasks SET value=? WHERE id=?", (canonical(task), task["spec"]["id"]))
                self.db.execute("INSERT INTO journal(task,at,kind,value) VALUES (?,?,?,?)",
                    (task["spec"]["id"], utc_now(), "independent_test_contract_review", canonical(review)))
        except Exception:
            task["progress_state"] = before
            raise
        if review["status"] != "accepted":
            raise ProgressError("progress_contract_rejected", "Independent host rejected quarantined tests: " + review["reason"])
        return review


@contextlib.contextmanager
def single_worker(directory):
    path = Path(directory) / "controller.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    handle.seek(0)
    if not handle.read(1):
        handle.write(b"0")
        handle.flush()
    handle.seek(0)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        handle.close()
        raise Stop("controller_busy", "Another supervisor owns this state directory") from exc
    try:
        yield
    finally:
        if os.name == "nt":
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


def worker_fingerprint(info):
    """Stable security-relevant Docker inspect digest; never includes credentials."""
    hc = info.get("HostConfig", {})
    return sha({
        "Id": info.get("Id"), "Image": info.get("Image"),
        "User": info.get("Config", {}).get("User"),
        "HostConfig": {k: hc.get(k) for k in (
            "Privileged", "CapAdd", "CapDrop", "SecurityOpt", "NetworkMode",
            "PidMode", "IpcMode", "Devices", "DeviceRequests", "Memory",
            "MemorySwap", "NanoCpus", "PidsLimit", "ReadonlyRootfs", "Dns",
            "ExtraHosts", "Sysctls", "PortBindings", "Tmpfs", "Mounts")},
        "Mounts": info.get("Mounts", []),
        "Networks": info.get("NetworkSettings", {}).get("Networks", {}),
    })


def host_mount_path(value):
    """Translate only Docker Desktop's documented drive mount form."""
    text = str(value).replace("\\", "/")
    match = re.fullmatch(r"/run/desktop/mnt/host/([a-zA-Z])(?:/(.*))?", text)
    if match:
        return match.group(1).upper() + ":/" + (match.group(2) or "")
    return text


def comparable_host_path(value):
    text = host_mount_path(value)
    if re.match(r"^[a-zA-Z]:/", text):
        return ntpath.normpath(text).replace("\\", "/").lower().rstrip("/")
    return str(Path(text).resolve()).replace("\\", "/").lower().rstrip("/")


def verify_attestation(document, key, info, now, first_use=True):
    if not isinstance(document, dict) or not isinstance(document.get("signature"), str):
        raise Stop("isolation", "A signed external sandbox attestation is required")
    payload = {k: v for k, v in document.items() if k != "signature"}
    expected = hmac.new(key, canonical(payload).encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(document["signature"], expected):
        raise Stop("isolation", "Sandbox attestation signature is invalid")
    try:
        observed = dt.datetime.fromisoformat(payload["observed_at"]).timestamp()
        expires = dt.datetime.fromisoformat(payload["expires_at"]).timestamp()
    except (KeyError, TypeError, ValueError) as exc:
        raise Stop("isolation", "Sandbox attestation timestamps are invalid") from exc
    if payload.get("version") != 1 or observed > now + 10 or now >= expires or expires - observed > 3600:
        raise Stop("isolation", "Sandbox attestation is expired or invalid")
    if first_use and now - observed > 300:
        raise Stop("isolation", "A fresh attestation observed within five minutes is required")
    if payload.get("worker_id") != info.get("Id") or payload.get("worker_fingerprint") != worker_fingerprint(info):
        raise Stop("isolation", "Worker changed since external sandbox verification")
    checks = payload.get("checks", {})
    if not all(checks.get(k) is True for k in REQUIRED_CHECKS):
        raise Stop("isolation", "Sandbox negative probes are incomplete")
    return payload


class Docker:
    def __init__(self, store):
        self.store = store
        self.target = WORKER

    def invoke(self, argv, task_id=None, timeout=120, record=True):
        # argv is always a program-owned vector. It is never shell-parsed.
        streams = {"stdout": bytearray(), "stderr": bytearray()}
        exceeded = threading.Event()
        failure = None
        try:
            process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, shell=False)
        except OSError as exc:
            raise Stop("command_unavailable", "Fixed host executable could not be started") from exc

        def drain(pipe, name):
            try:
                while True:
                    chunk = pipe.read1(65536)
                    if not chunk:
                        break
                    remaining = CAPTURE_BYTES_PER_STREAM - len(streams[name])
                    streams[name].extend(chunk[:remaining])
                    if len(chunk) > remaining:
                        exceeded.set()
            except (OSError, ValueError):
                # The parent closes pipes after killing its own process handle.
                pass

        readers = [threading.Thread(target=drain, args=(getattr(process, name), name), daemon=True)
                   for name in streams]
        for reader in readers:
            reader.start()
        deadline = time.monotonic() + max(0.1, float(timeout))
        try:
            while process.poll() is None:
                if exceeded.wait(0.02):
                    failure = "Fixed worker command exceeded bounded output capture; in-container execution may continue"
                    break
                if time.monotonic() >= deadline:
                    failure = "Fixed worker command timed out; its in-container outcome needs reconciliation"
                    break
            if failure:
                # Terminating docker.exe does not prove its exec child stopped.
                # Controller.fail must stop the exact owned worker separately.
                process.terminate()
                try:
                    process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=1)
            else:
                process.wait(timeout=1)
            for reader in readers:
                reader.join(timeout=1)
            if exceeded.is_set() and failure is None:
                failure = "Fixed worker command exceeded bounded output capture; in-container execution may continue"
        finally:
            for name in streams:
                getattr(process, name).close()
        result = subprocess.CompletedProcess(argv, process.returncode,
            streams["stdout"].decode("utf-8", errors="replace"), streams["stderr"].decode("utf-8", errors="replace"))
        if record and task_id:
            self.store.record(task_id, "command", {"argv": argv, "exit_code": result.returncode,
                "stdout": result.stdout, "stderr": result.stderr, "output_truncated": exceeded.is_set(),
                "uncertain": failure is not None})
        if failure:
            raise Stop("command_uncertain", failure)
        return result

    def inspect(self):
        return self.container_info(WORKER)

    def container_info(self, reference, missing_ok=False):
        if reference != WORKER and not re.fullmatch(r"(?:[0-9a-f]{64}|satelligence-verifier-[a-z0-9_-]{1,40})", reference):
            raise Stop("isolation", "Refusing an unowned Docker reference")
        r = self.invoke(["docker", "inspect", reference], record=False, timeout=15)
        if r.returncode:
            # Docker Desktop versions vary error capitalization. A not-yet-
            # created verifier is expected, but *only* when the response names
            # precisely this owned verifier and contains no other error. Never
            # turn daemon failures, permission problems, missing workers, or a
            # different container name into permission to create anything.
            owned_verifier = re.fullmatch(r"satelligence-verifier-[a-z0-9_-]{1,40}", reference)
            missing = re.fullmatch(
                r"(?:error|error response from daemon): no such (?:object|container): "
                + re.escape(reference), r.stderr.strip(), flags=re.IGNORECASE,
            )
            if missing_ok and owned_verifier and missing and r.stdout.strip() in ("", "[]"):
                return None
            raise Stop("isolation", "Dedicated worker cannot be inspected")
        try:
            items = json.loads(r.stdout)
            if len(items) != 1 or (reference == WORKER and items[0].get("Name") != "/" + WORKER):
                raise ValueError()
            return items[0]
        except (ValueError, TypeError) as exc:
            raise Stop("isolation", "Invalid Docker worker identity") from exc

    def key(self):
        r = self.invoke(["docker", "exec", "--user", "openhands", WORKER,
                         "cat", "/home/openhands/.openhands/agent-canvas/api-key.txt"], record=False, timeout=15)
        if r.returncode or not r.stdout.strip():
            raise Stop("authentication", "Cannot read the isolated worker API key")
        return r.stdout.strip()

    def stop(self, task_id):
        r = self.invoke(["docker", "stop", "--time", "10", WORKER], task_id, timeout=20)
        if r.returncode:
            raise Stop("stop_uncertain", "Dedicated worker stop could not be confirmed")

    def create_verifier(self, task, worker, timeout):
        verifier = task["verifier"]
        if self.container_info(verifier["name"], missing_ok=True) is not None:
            raise Stop("verifier_collision", "Verifier name already exists; no container was replaced")
        source = next((m.get("Source") for m in worker.get("Mounts", [])
                       if m.get("Destination") == WORKSPACE and m.get("Type") == "bind"), None)
        image = worker.get("Image", "")
        if not isinstance(source, str) or any(c in source for c in ",\0\n\r") or not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise Stop("isolation", "Verifier source mount/image identity is invalid")
        seconds = max(1, min(3600, int(timeout)))
        args = ["docker", "create", "--name", verifier["name"], "--label", VERIFIER_LABEL + "=" + verifier["owner"],
            "--network", "none", "--user", "openhands", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
            "--read-only", "--memory", "4g", "--memory-swap", "4g", "--cpus", "2", "--pids-limit", "256",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=512m,uid=10001,gid=10001,mode=1777",
            "--mount", "type=tmpfs,dst=/projects,tmpfs-size=16777216,tmpfs-mode=0755",
            "--mount", "type=tmpfs,dst=/home/openhands/.openhands,tmpfs-size=16777216,tmpfs-mode=0700",
            "--mount", f"type=bind,src={source},dst={WORKSPACE}", "--workdir", WORKSPACE,
            "--env", "GIT_CONFIG_COUNT=1", "--env", "GIT_CONFIG_KEY_0=safe.directory",
            "--env", "GIT_CONFIG_VALUE_0=" + WORKSPACE, "--entrypoint", "python", image,
            "-I", "-c", VERIFIER_SLEEP, str(seconds)]
        result = self.invoke(args, task["spec"]["id"], min(30, timeout))
        ident = result.stdout.strip()
        if result.returncode or not re.fullmatch(r"[0-9a-f]{64}", ident):
            raise Stop("verifier_uncertain", "Verifier creation did not return a verified container id")
        return ident

    def inspect_verifier(self, task, missing_ok=False):
        verifier = task["verifier"]
        info = self.container_info(verifier.get("id") or verifier["name"], missing_ok=missing_ok)
        if info is None:
            return None
        if info.get("Name") != "/" + verifier["name"] or info.get("Config", {}).get("Labels", {}).get(VERIFIER_LABEL) != verifier["owner"]:
            raise Stop("verifier_ownership", "Verifier identity/ownership label does not match; no action taken")
        if verifier.get("id") and info.get("Id") != verifier["id"]:
            raise Stop("verifier_ownership", "Verifier was replaced; no action taken")
        return info

    def start_verifier(self, task, timeout):
        info = self.inspect_verifier(task)
        result = self.invoke(["docker", "start", info["Id"]], task["spec"]["id"], min(30, timeout))
        ready = self.inspect_verifier(task)
        if result.returncode or not ready.get("State", {}).get("Running"):
            raise Stop("verifier_uncertain", "Verifier did not reach running state")
        hc, config = ready.get("HostConfig", {}), ready.get("Config", {})
        if (ready.get("Image") != task["verifier"]["image"] or config.get("User") != "openhands"
                or config.get("Entrypoint") != ["python"] or hc.get("NetworkMode") != "none"
                or hc.get("Privileged") or hc.get("CapAdd") or "ALL" not in (hc.get("CapDrop") or [])
                or not hc.get("ReadonlyRootfs") or hc.get("Memory") != 4 * 1024**3
                or hc.get("NanoCpus") != 2000000000 or hc.get("PidsLimit") != 256
                or not any(x in {"no-new-privileges", "no-new-privileges:true"} for x in hc.get("SecurityOpt") or [])):
            raise Stop("isolation", "Verifier runtime does not match fixed isolation controls")
        bindings = [m for m in ready.get("Mounts", []) if m.get("Type") != "tmpfs"]
        if len(bindings) != 1 or bindings[0].get("Type") != "bind" or bindings[0].get("Destination") != WORKSPACE or comparable_host_path(bindings[0].get("Source", "")) != comparable_host_path(task["verifier"]["source"]):
            raise Stop("isolation", "Verifier has an unexpected persistent mount")
        self.target = ready["Id"]

    def cleanup_verifier(self, task):
        self.target = WORKER
        info = self.inspect_verifier(task, missing_ok=True)
        if info is not None:
            if info.get("State", {}).get("Running"):
                stopped = self.invoke(["docker", "stop", "--time", "10", info["Id"]], task["spec"]["id"], 20)
                if stopped.returncode:
                    raise Stop("verifier_uncertain", "Owned verifier stop failed")
            current = self.inspect_verifier(task)
            if current.get("State", {}).get("Running"):
                raise Stop("verifier_uncertain", "Owned verifier is still running")
            removed = self.invoke(["docker", "rm", "--volumes", current["Id"]], task["spec"]["id"], 20)
            if removed.returncode:
                raise Stop("verifier_uncertain", "Owned verifier removal failed")
        task["verifier"]["removed"] = True

    def run(self, args, task_id, timeout=120):
        return self.invoke(["docker", "exec", "--user", "openhands", "-w", WORKSPACE,
                            self.target, *args], task_id, timeout)

    def git(self, args, task_id, timeout=30):
        r = self.run(["git", *args], task_id, timeout)
        if r.returncode:
            raise Stop("git", f"Fixed git operation failed: {args[0]}")
        return r.stdout.strip()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Stop("protocol", "Canvas redirects are not allowed")


class Canvas:
    def __init__(self, api_key=None, key_loader=None):
        self.key = api_key
        self.key_loader = key_loader
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, method, path, body=None, missing_ok=False):
        if not path.startswith("/api/") or ".." in path:
            raise ValueError("Invalid Canvas path")
        if self.key is None:
            if self.key_loader is None:
                raise Stop("authentication", "No isolated Canvas API key provider is available")
            self.key = self.key_loader()
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(ENDPOINT + path, data=data, method=method,
            headers={"X-Session-API-Key": self.key, "Content-Type": "application/json"})
        try:
            with self.opener.open(req, timeout=15) as response:
                blob = response.read(8388609)
                if len(blob) > 8388608:
                    raise Stop("protocol", "Canvas response exceeds bounded payload limit")
                return json.loads(blob) if blob else {}
        except urllib.error.HTTPError as exc:
            if missing_ok and exc.code == 404:
                return None
            detail = ""
            try:
                document = json.loads(exc.read(16384))
                errors = document.get("detail")
                if isinstance(errors, list):
                    # Pydantic errors can contain full input objects, including
                    # credentials. Preserve only bounded location/type/message.
                    detail = "; ".join(safe_error_text({"location": e.get("loc"), "type": e.get("type"), "message": e.get("msg") }.__str__(), 350)
                                       for e in errors[:3] if isinstance(e, dict))
            except (ValueError, OSError, TypeError, AttributeError):
                pass
            raise Stop("api", f"Canvas {method} returned HTTP {exc.code}" + (": " + detail if detail else "")) from exc
        except (urllib.error.URLError, OSError, TimeoutError, ValueError) as exc:
            raise Stop("api_uncertain" if method == "POST" else "api", f"Canvas {method} failed; no side-effecting retry was made") from exc

    def settings(self):
        return self.request("GET", "/api/settings")

    def get(self, cid):
        return self.request("GET", f"/api/conversations/{uuid.UUID(cid)}", missing_ok=True)

    def create(self, payload):
        return self.request("POST", "/api/conversations", payload)

    def run(self, cid):
        return self.request("POST", f"/api/conversations/{uuid.UUID(cid)}/run", {})

    def pause(self, cid):
        return self.request("POST", f"/api/conversations/{uuid.UUID(cid)}/pause", {})

    def message(self, cid, text):
        return self.request("POST", f"/api/conversations/{uuid.UUID(cid)}/events",
            {"role": "user", "content": [{"type": "text", "text": text}], "run": False})

    def confirm(self, cid, accept, reason):
        return self.request("POST", f"/api/conversations/{uuid.UUID(cid)}/events/respond_to_confirmation",
            {"accept": accept, "reason": reason})

    def events(self, cid):
        items, page, pages = [], None, set()
        for _ in range(50):
            query = "?limit=100" + ("&page_id=" + urllib.parse.quote(page, safe="") if page else "")
            result = self.request("GET", f"/api/conversations/{uuid.UUID(cid)}/events/search" + query)
            if not isinstance(result, dict) or not isinstance(result.get("items"), list):
                raise Stop("protocol", "Invalid event page")
            items.extend(result["items"])
            page = result.get("next_page_id")
            if page is None:
                return items
            if not isinstance(page, str) or page in pages:
                raise Stop("protocol", "Repeated or invalid event cursor")
            pages.add(page)
        raise Stop("budget", "Event pagination exceeded 5000 events")


def text_content(content):
    return "\n".join(str(x.get("text", "")) for x in content or [] if isinstance(x, dict))


def analyze_events(events):
    empty = malformed = 0
    actions, pairs = {}, []
    final, observations = False, 0
    last_error_signature, identical_errors = None, 0
    for event in events:
        kind = event.get("kind")
        if kind == "ActionEvent":
            action = event.get("action") or {}
            actions[event["id"]] = event
            if event.get("tool_name") == "finish" and str(action.get("message", "")).strip():
                final = True
            else:
                final = False
                empty = 0
        elif kind == "MessageEvent" and event.get("source") == "agent":
            msg = event.get("llm_message") or {}
            if text_content(msg.get("content")).strip():
                final = True
                empty = 0
            elif not msg.get("tool_calls"):
                empty += 1
                if empty >= MAX_IDENTICAL_FAILURES:
                    raise Stop("empty_response", "Two consecutive agent responses contained no visible text or tool call")
        elif kind == "ObservationEvent":
            obs = event.get("observation") or {}
            if event.get("tool_name") == "finish":
                continue
            final = False
            observations += 1
            linked = actions.get(event.get("action_id"))
            if linked:
                result = {"exit_code": obs.get("exit_code"), "is_error": obs.get("is_error"), "content": text_content(obs.get("content"))}
                pair = sha({"tool": linked.get("tool_name"), "action": linked.get("action"), "observation": result})
                pairs.append(pair)
                if len(pairs) >= 3 and pairs[-1] == pairs[-2] == pairs[-3]:
                    raise Stop("repeated_action", "The same action and observation repeated three times")
            if obs.get("is_error") or (type(obs.get("exit_code")) is int and obs["exit_code"] != 0):
                signature = sha({"tool": event.get("tool_name"), "exit_code": obs.get("exit_code"), "content": text_content(obs.get("content"))})
                identical_errors = identical_errors + 1 if signature == last_error_signature else 1
                last_error_signature = signature
                if identical_errors >= MAX_IDENTICAL_FAILURES:
                    raise Stop("repeated_action", "Two identical failing tool outcomes occurred; stop repeating the failure")
            else:
                last_error_signature, identical_errors = None, 0
            if obs.get("kind") == "ToolValidationError" or (obs.get("is_error") and re.search(r"tool|argument|schema|validation", canonical(obs), re.I)):
                malformed += 1
                if malformed >= MAX_IDENTICAL_FAILURES:
                    raise Stop("malformed_tool", "Repeated tool schema/validation errors")
        elif kind == "AgentErrorEvent":
            if re.search(r"tool|argument|schema|validation", canonical(event), re.I):
                malformed += 1
                if malformed >= MAX_IDENTICAL_FAILURES:
                    raise Stop("malformed_tool", "Repeated invalid tool calls")
    return {"has_final": final, "observations": observations}


def usage(info):
    metrics = (info.get("stats") or {}).get("usage_to_metrics")
    if not isinstance(metrics, dict):
        return None
    prompt = completion = 0
    requests = set()
    unidentified = 0
    for label, value in metrics.items():
        accumulated = value.get("accumulated_token_usage") or {}
        for key in ("prompt_tokens", "completion_tokens"):
            val = accumulated.get(key, 0)
            if type(val) is not int or val < 0:
                raise Stop("protocol", "Invalid usage counter")
        prompt += accumulated.get("prompt_tokens", 0)
        completion += accumulated.get("completion_tokens", 0)
        # reasoning_tokens are a subset of completion_tokens, not an extra charge.
        for item in value.get("token_usages") or []:
            rid = item.get("response_id")
            if rid:
                requests.add((label, rid))
            else:
                unidentified += 1
    return {"requests": len(requests) + unidentified, "prompt_tokens": prompt,
            "completion_tokens": completion, "tokens": prompt + completion}


class DiskWatchdog:
    """Host-side observation, not a hard filesystem quota.

    Free-space checks occur every poll; full workspace scans occur at startup
    and at most once per minute. Symlinks are not followed outside the bind.
    """
    def __init__(self):
        self.source = None
        self.scanned_at = None
        self.workspace_bytes = None

    def check(self, source, now):
        path = Path(source)
        if not path.is_dir():
            raise Stop("resource", "Dedicated workspace bind is unavailable on the controller host")
        try:
            free = shutil.disk_usage(path).free
        except OSError as exc:
            raise Stop("resource", "Cannot measure workspace disk headroom") from exc
        if free < MIN_FREE_BYTES:
            raise Stop("resource", "Host free disk space is below the 8 GiB watchdog floor")
        if self.source != str(path) or self.scanned_at is None or now - self.scanned_at >= 60:
            total, count, pending = 0, 0, [path]
            scan_deadline = time.monotonic() + 15
            try:
                while pending:
                    with os.scandir(pending.pop()) as entries:
                        for entry in entries:
                            count += 1
                            if count > 500000 or time.monotonic() > scan_deadline:
                                raise Stop("resource", "Workspace scan exceeded its bounded inspection budget")
                            if entry.is_symlink() or (hasattr(entry, "is_junction") and entry.is_junction()):
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                pending.append(Path(entry.path))
                            else:
                                total += entry.stat(follow_symlinks=False).st_size
                                if total > MAX_WORKSPACE_BYTES:
                                    raise Stop("resource", "Workspace exceeds the 2 GiB watchdog ceiling")
            except OSError as exc:
                raise Stop("resource", "Workspace size could not be verified") from exc
            self.source, self.scanned_at, self.workspace_bytes = str(path), now, total
        return {"free_bytes": free, "workspace_bytes": self.workspace_bytes,
                "workspace_scanned_at": self.scanned_at, "hard_quota": False}


class Controller:
    def __init__(self, store, docker, api, *, unattended=False, attestation=None,
                 attestation_key=None, relay_state=None, clock=time.time, sleeper=time.sleep,
                 disk_watchdog=None, checkpoint_gate_root=None, checkpoint_relay_config=None):
        self.store, self.docker, self.api = store, docker, api
        self.unattended, self.attestation, self.attestation_key = unattended, attestation, attestation_key
        self.relay_state = relay_state
        self.checkpoint_gate_root = checkpoint_gate_root
        self.checkpoint_relay_config = checkpoint_relay_config
        self.clock, self.sleeper = clock, sleeper
        self.attested = False
        self.disk_watchdog = disk_watchdog or DiskWatchdog()
        self.resource_snapshot = None
        self.workspace_source = None

    def boundary(self):
        info = self.docker.inspect()
        if not info.get("State", {}).get("Running"):
            raise Stop("isolation", "Dedicated worker is not running")
        mounts = info.get("Mounts", [])
        workspace_source = None
        for mount in mounts:
            destination, kind = mount.get("Destination"), mount.get("Type")
            if kind == "tmpfs":
                if destination not in EXPECTED_TMPFS or mount.get("Source") not in (None, ""):
                    raise Stop("isolation", "Worker has an unexpected tmpfs mount or host source")
                continue
            if destination == WORKSPACE and kind == "bind" and workspace_source is None:
                workspace_source = mount.get("Source")
            elif destination == "/home/openhands/.openhands" and kind == "volume":
                pass
            else:
                raise Stop("isolation", "Worker has an unexpected bind or volume mount")
            source = comparable_host_path(mount.get("Source", ""))
            for private in (self.store.directory, self.attestation, self.attestation_key, self.relay_state,
                            self.checkpoint_gate_root, self.checkpoint_relay_config):
                if not private:
                    continue
                state = comparable_host_path(private)
                if source and (state == source or state.startswith(source + "/")):
                    raise Stop("isolation", "Authoritative controller state or proof key is visible to worker")
        if not isinstance(workspace_source, str) or not workspace_source:
            raise Stop("isolation", "Dedicated workspace bind is missing")
        self.workspace_source = host_mount_path(workspace_source)
        self.resource_snapshot = self.disk_watchdog.check(self.workspace_source, self.clock())
        if self.unattended:
            if not self.attestation or not self.attestation_key or not self.relay_state:
                raise Stop("isolation", "Unattended operation requires signed sandbox evidence, host-only key, and independent relay hard budget")
            if self.checkpoint_gate_root:
                if (not self.checkpoint_relay_config or not self.relay_state
                        or Path(self.checkpoint_gate_root).resolve() != Path(self.relay_state).resolve().parent):
                    raise Stop("isolation", "Checkpoint authority must be exactly the separate host-only relay state directory")
                cfg = json.loads(Path(self.checkpoint_relay_config).read_text(encoding="utf-8-sig"))
                if (cfg.get("checkpoint_mode") != "host_file"
                        or cfg.get("run_id") != Path(self.relay_state).stem
                        or cfg.get("model") != "mtech-local"):
                    raise Stop("isolation", "Active relay is not configured for the verified host checkpoint barrier")
            key = Path(self.attestation_key).read_bytes()
            if len(key) < 32:
                raise Stop("isolation", "Attestation key is too short")
            proof = json.loads(Path(self.attestation).read_text(encoding="utf-8"))
            verify_attestation(proof, key, info, self.clock(), not self.attested)
            self.attested = True
        return info

    def publish_verified_checkpoint(self, task, guard):
        """Release exactly one new primary generation only for durable host progress.

        Store the grant intent before publishing it to the isolated relay. If
        publication is interrupted, the same immutable grant is reconciled
        without bumping revision, retries, budgets or receipts.
        """
        if not self.checkpoint_gate_root:
            return
        spec = task["spec"]
        if not spec.get("progress") or not task.get("conversation_id") or "progress_state" not in task:
            raise Stop("checkpoint", "Cannot issue a generation grant without a verified plan and durable conversation")
        s = guard.state
        self.budget(task)
        receipts = [r["receipt_digest"] for r in s["receipts"]]
        completed = {"receipts": receipts, "duplicate_denials": s.get("duplicate_denials", 0),
                     "finish_denials": s.get("finish_denials", 0), "base_head": task["head"],
                     "plan": s["plan_digest"]}
        revision = 1 + len(receipts) + completed["duplicate_denials"] + completed["finish_denials"]
        checkpoint = guard.checkpoint_text()
        if len(checkpoint) > 2000:
            raise Stop("checkpoint", "Verified checkpoint exceeds fixed inference budget")
        expiry = task["deadline"]
        if not self.clock() < expiry <= self.clock() + 3600:
            raise Stop("checkpoint", "Checkpoint deadline is invalid or expired")
        grant = {"version": 1, "run_id": spec["relay_run_id"],
                 "conversation_id": task["conversation_id"], "task_id": spec["id"],
                 "head": task["head"], "revision": revision,
                 "receipt_digest": checkpoint_sha(completed), "checkpoint": checkpoint,
                 "expires_at": expiry}
        record = {"revision": revision, "sha256": checkpoint_sha(grant)}
        prior = task.get("checkpoint_gate")
        if prior is not None:
            if prior["revision"] > revision:
                raise Stop("checkpoint", "Verified checkpoint revision went backwards")
            if prior["revision"] == revision and prior["sha256"] != record["sha256"]:
                raise Stop("checkpoint", "Unverified checkpoint rewrite was refused")
            if prior["revision"] + 1 < revision:
                raise Stop("checkpoint", "Unverified checkpoint revision gap")
        if prior != record:
            task["checkpoint_gate"] = record
            self.store.save(task)
        try:
            result = publish_grant(self.checkpoint_gate_root, spec["relay_run_id"], grant)
        except (ValueError, OSError, RuntimeError, GateRefusal) as exc:
            raise Stop("checkpoint", "Host checkpoint file publication refused") from exc
        if result != record["sha256"]:
            raise Stop("checkpoint", "Relay checkpoint digest mismatch")

    def checkpoint(self, task, name, details=None):
        task["checkpoints"].append({"at": utc_now(), "name": name, "details": details or {}})
        self.store.save(task)

    def remaining(self, task, limit):
        self.budget(task)
        remaining = task["deadline"] - self.clock()
        if remaining <= 0:
            raise Stop("budget", "Persistent wall-clock deadline reached before a worker operation")
        return min(limit, remaining)

    def git_for(self, task, args, limit=30):
        result = self.docker.git(args, task["spec"]["id"], self.remaining(task, limit))
        self.budget(task)
        return result

    def local_refs(self, task, bounded=True):
        args = ["for-each-ref", "--format=%(refname) %(objectname)", "refs/heads"]
        raw = self.git_for(task, args) if bounded else self.docker.git(args, task["spec"]["id"])
        refs = {}
        for line in raw.splitlines():
            parts = line.split()
            if len(parts) != 2 or not parts[0].startswith("refs/heads/") or not re.fullmatch(r"[0-9a-f]{40}", parts[1]):
                raise Stop("git", "Cannot establish protected local branch refs")
            refs[parts[0]] = parts[1]
        return refs

    def check_protected_refs(self, task, bounded=True):
        current = self.local_refs(task, bounded=bounded)
        protected = task.get("protected_refs")
        if not isinstance(protected, dict):
            raise Stop("git_drift", "Protected branch checkpoint is missing")
        if any(current.get(name) != target for name, target in protected.items()):
            raise Stop("git_drift", "An existing local branch, including main, changed outside the owned task branch")
        if set(current) - set(protected) - {"refs/heads/" + task["branch"]}:
            raise Stop("git_drift", "Unexpected local branches were created")

    def changed(self, task):
        tid = task["spec"]["id"]
        names = set()
        for args in (["diff", "--name-only", "-z"], ["diff", "--cached", "--name-only", "-z"], ["ls-files", "--others", "--exclude-standard", "-z"]):
            r = self.docker.run(["git", *args], tid, self.remaining(task, 30))
            self.budget(task)
            if r.returncode:
                raise Stop("git", "Cannot enumerate workspace changes")
            names.update(p for p in r.stdout.split("\0") if p)
        if not names <= set(task["spec"]["allowed_paths"]):
            raise Stop("scope", "Changes outside exact task allowlist: " + ", ".join(sorted(names - set(task["spec"]["allowed_paths"]))))
        return sorted(names)

    def check_head(self, task):
        self.check_protected_refs(task)
        if self.git_for(task, ["branch", "--show-current"]) != task["branch"]:
            raise Stop("git_drift", "Worker left the owned task branch")
        if self.git_for(task, ["rev-parse", "HEAD"]) != task["head"]:
            raise Stop("git_drift", "HEAD changed outside the controller's verified commit step")

    def begin(self, task):
        tid = task["spec"]["id"]
        if self.docker.git(["status", "--porcelain=v1"], tid):
            raise Stop("dirty_start", "Initial workspace must be clean; no changes were discarded")
        head = self.docker.git(["rev-parse", "HEAD"], tid)
        if not re.fullmatch(r"[0-9a-f]{40}", head):
            raise Stop("git", "Invalid Git revision")
        branch = "satelligence/" + tid
        protected = self.local_refs(task, bounded=False)
        task.update(branch=branch, head=head, base_head=head, started=self.clock(),
                    deadline=self.clock() + task["spec"]["max_seconds"], status="branch_creating", protected_refs=protected)
        self.store.save(task)
        self.git_for(task, ["switch", "-c", branch])
        task["status"] = "ready"
        self.checkpoint(task, "owned_branch_created", {"branch": branch, "head": head})
        if task["spec"].get("progress"):
            ProgressGuard(self, task).initialize()

    def budget(self, task, info=None):
        if self.workspace_source:
            self.resource_snapshot = self.disk_watchdog.check(self.workspace_source, self.clock())
        task["resource_snapshot"] = self.resource_snapshot
        if self.clock() >= task["deadline"]:
            raise Stop("budget", "Persistent wall-clock deadline reached")
        if info is not None:
            measured = usage(info)
            if measured:
                cid = task["conversation_id"]
                prior = task["metrics"].get(cid, {})
                task["metrics"][cid] = {k: max(v, prior.get(k, 0)) for k, v in measured.items()}
        totals = {k: sum(x.get(k, 0) for x in task["metrics"].values()) for k in ("requests", "tokens")}
        task["usage_total"] = totals
        if totals["requests"] > task["spec"]["max_requests"] or totals["tokens"] > task["spec"]["max_tokens"]:
            raise Stop("budget", "Observed LLM usage exceeded task budget; stopping further execution")
        # Exact pre-admission request enforcement belongs to the separately
        # isolated relay. Polling metrics alone cannot bound an in-flight call.
        if self.relay_state:
            self.check_relay_budget(task)

    def check_relay_budget(self, task):
        data = json.loads(Path(self.relay_state).read_text(encoding="utf-8"))
        if data.get("run_id") != task["spec"].get("relay_run_id"):
            raise Stop("budget", "Relay budget run id differs from the queued task")
        if type(data.get("reserved")) is not int or type(data.get("max_requests")) is not int:
            raise Stop("budget", "Unrecognized relay budget schema")
        if data["max_requests"] > task["spec"]["max_requests"]:
            raise Stop("budget", "Relay hard request cap exceeds task limit")
        if type(data.get("max_seconds")) is not int or data["max_seconds"] > task["spec"]["max_seconds"]:
            raise Stop("budget", "Relay hard time cap exceeds task limit")
        if data.get("max_output_tokens") != MAX_OUTPUT or data.get("version") != 1:
            raise Stop("budget", "Relay response limit is not the verified limit")
        if task.get("relay_fingerprint") and task["relay_fingerprint"] != data.get("fingerprint"):
            raise Stop("budget", "Relay configuration changed during the task")
        task["relay_fingerprint"] = data.get("fingerprint")
        task["relay_reserved"] = max(task.get("relay_reserved", 0), data["reserved"])
        if data["reserved"] < task["relay_reserved"]:
            raise Stop("budget", "Relay budget counter went backwards")

    def create_attempt(self, task):
        if self.unattended and not task["spec"].get("progress"):
            raise Stop("progress_plan", "Unattended execution requires an explicit reviewed progress plan")
        self.check_head(task)
        self.changed(task)
        index = len(task["attempts"])
        if index >= len(task["spec"]["strategies"]) or index >= MAX_ATTEMPTS:
            raise Stop("attempts", "No untried host-reviewed repair strategy remains")
        settings = self.api.settings().get("agent_settings")
        if not isinstance(settings, dict):
            raise Stop("protocol", "Canvas has no configured agent_settings")
        settings = json.loads(json.dumps(settings))
        llm = settings.get("llm") or {}
        if llm.get("max_input_tokens") != MAX_INPUT or llm.get("max_output_tokens") != MAX_OUTPUT or llm.get("api_mode") != "chat":
            raise Stop("configuration", "Worker LLM limits/API mode differ from the verified profile")
        if llm.get("base_url") != RELAY_BASE_URL:
            raise Stop("configuration", "Inference is not routed through the isolated local relay")
        # GET /api/settings redacts API keys. The local relay has no upstream
        # account credential, but LiteLLM's OpenAI-compatible client requires a
        # nonempty key. Restore only the fixed public sentinel, after checking
        # each explicitly configured LLM's local model and destination.
        local_llms = [("primary", llm)]
        condenser = settings.get("condenser")
        if isinstance(condenser, dict) and condenser.get("llm") is not None:
            local_llms.append(("condenser", condenser["llm"]))
        for role, configured_llm in local_llms:
            if (not isinstance(configured_llm, dict)
                    or configured_llm.get("base_url") != RELAY_BASE_URL
                    or configured_llm.get("model") != LOCAL_LLM_MODEL):
                raise Stop("configuration", role + " LLM is not the verified local relay model")
        for _, configured_llm in local_llms:
            configured_llm["api_key"] = LOCAL_LLM_API_KEY
        progress = task["spec"].get("progress")
        # The qualification never needs shell access: its host-reviewed
        # inspection milestones use file_editor view only. Do not expose a
        # terminal tool that invites exploratory git/pwd/ls chains following
        # condensation. Retain the existing coding tool set and all host
        # action-grammar/AlwaysConfirm checks unchanged.
        settings["tools"] = ([{"name": "file_editor"}]
                             if progress and progress["kind"] in {"inspection_probe", "gate3_env_pilot"}
                             else [{"name": "terminal"}, {"name": "file_editor"}])
        settings["tool_concurrency_limit"] = 1
        settings["enable_classify_and_switch_llm_tool"] = False
        if progress and progress["kind"] == "inspection_probe":
            # Supported per-conversation threshold; no global profile mutation
            # or unsafe manual /condense call while actions await confirmation.
            require_condenser = settings.get("condenser")
            if not isinstance(require_condenser, dict):
                raise Stop("configuration", "Qualification requires the installed summarizing condenser")
            # Canvas CondenserSettings imposes ge=20 even though the lower-level
            # SDK condenser itself accepts eight. Trigger the controlled test
            # through its supported token threshold instead of invalid JSON.
            settings["condenser"].update(max_size=20, keep_first=2, max_tokens=7000)
        strategy = task["spec"]["strategies"][index]
        prompt = ("Satelligence bounded task. Work only in /projects/MTerm-CLI on the existing owned branch. "
            "Read repository instructions before edits. Do not switch branch, commit, push, install dependencies, "
            "change credentials, or contact external services. The host verifier owns tests and commits. "
            "Use genuine tools, implement the task, and finish with a concise evidence-based handoff. "
            "If blocked, explain and finish; do not repeat failures.\n"
            f"Exact editable files: {json.dumps(task['spec']['allowed_paths'])}\n"
            f"Objective: {task['spec']['objective']}\n"
            f"Host-reviewed approach ({strategy['name']}): {strategy['approach']}\n"
            f"Previous failure: {task.get('last_error', 'none')}\n")
        if progress:
            prompt = prompt.replace("Read repository instructions before edits. ", "Use the host-reviewed repository instructions below. ")
            prompt += progress_prompt(progress, task.get("progress_state"))
        cid = str(uuid.uuid4())
        payload = {"conversation_id": cid, "workspace": {"kind": "LocalWorkspace", "working_dir": WORKSPACE},
            "agent_settings": settings, "max_iterations": task["spec"]["max_iterations"],
            "stuck_detection": True, "autotitle": False,
            "confirmation_policy": {"kind": "AlwaysConfirm"},
            "initial_message": {"role": "user", "content": [{"type": "text", "text": prompt}], "run": True},
            "tags": {"project": "satelligence", "task": task["spec"]["id"]}}
        task.update(conversation_id=cid, status="creating")
        task["attempts"].append({"conversation_id": cid, "strategy": strategy["name"], "started_at": utc_now()})
        self.store.save(task)  # UUID is durable before the network mutation.
        if self.checkpoint_gate_root:
            self.publish_verified_checkpoint(task, ProgressGuard(self, task))
        try:
            response = self.api.create(payload)
        except Stop as creation_error:
            self.store.record(task["spec"]["id"], "conversation_create_error", {"code": creation_error.code, "detail": creation_error.detail, "conversation_id": cid})
            # Only read back the id; never repeat an ambiguous POST.
            response = self.api.get(cid)
            if response is None:
                raise Stop("creation_uncertain", "Conversation creation outcome is unknown; saved UUID will be reconciled on resume")
        if str(response.get("id")) != cid:
            raise Stop("protocol", "Server did not honor the durable conversation UUID")
        task["status"] = "running"
        self.checkpoint(task, "conversation_created", {"id": cid, "strategy": strategy["name"]})

    def pause_known(self, task):
        cid = task.get("conversation_id")
        if cid:
            try:
                self.api.pause(cid)
                self.store.record(task["spec"]["id"], "pause_requested", {"conversation_id": cid})
                info = self.api.get(cid)
                if info is None or info.get("execution_status") not in {"paused", "finished", "stuck", "error", "waiting_for_confirmation"}:
                    raise Stop("pause_pending", "Pause has not reached a safe terminal state")
            except Stop as exc:
                self.store.record(task["spec"]["id"], "pause_uncertain", {"code": exc.code})
                task["pause_unconfirmed"] = True
                # A pause request is not proof of cessation. A fixed stop of the
                # same dedicated worker is the only host mutation allowed here.
                self.stop_owned_worker(task, "pause_unconfirmed")

    def stop_owned_worker(self, task, reason):
        if not task.get("worker_id"):
            return
        try:
            info = self.docker.inspect()
            if info.get("Id") != task["worker_id"]:
                raise Stop("worker_changed", "Refusing to stop a replacement worker")
            if info.get("State", {}).get("Running"):
                self.docker.stop(task["spec"]["id"])
            stopped = self.docker.inspect()
            if stopped.get("Id") != task["worker_id"] or stopped.get("State", {}).get("Running"):
                raise Stop("stop_uncertain", "Dedicated worker cessation was not observed")
            task["worker_stopped"] = True
            self.store.record(task["spec"]["id"], "worker_stopped", {"worker_id": task["worker_id"], "reason": reason})
        except Stop as stop_error:
            task["stop_unconfirmed"] = True
            self.store.record(task["spec"]["id"], "stop_unconfirmed", {"code": stop_error.code, "reason": reason})

    def prepare_verifier(self, task):
        # Kill model-owned terminals, subprocesses and background writers before
        # testing or staging a candidate. The verifier never starts Canvas.
        self.stop_owned_worker(task, "quiesce_model_before_verification")
        worker = self.docker.inspect()
        if worker.get("Id") != task.get("worker_id") or worker.get("State", {}).get("Running"):
            raise Stop("quiescence", "Model worker cessation could not be verified")
        verifier = {"name": "satelligence-verifier-" + task["spec"]["id"],
                    "owner": str(uuid.uuid4()), "removed": False, "image": worker["Image"],
                    "source": next(m["Source"] for m in worker["Mounts"] if m.get("Destination") == WORKSPACE and m.get("Type") == "bind")}
        task.update(status="verifier_creating", verifier=verifier)
        self.store.save(task)  # Record intent before docker create.
        verifier["id"] = self.docker.create_verifier(task, worker, self.remaining(task, 3600))
        self.store.save(task)  # Record exact ID before docker start.
        self.docker.start_verifier(task, self.remaining(task, 30))
        task["status"] = "verifying"
        self.checkpoint(task, "model_quiesced_verifier_started", {"worker_id": worker["Id"], "verifier_id": verifier["id"], "image": worker["Image"]})
        audit = self.docker.run(["python", "-I", "-c", GIT_CONFIGURATION_AUDIT], task["spec"]["id"], self.remaining(task, 30))
        if audit.returncode:
            raise Stop("git_configuration", "Unexpected Git hooks, filters, includes or credentials require review")

    def candidate_unchanged(self, task):
        self.check_head(task)
        self.changed(task)
        if self.git_for(task, ["write-tree"]) != task["candidate_tree"]:
            raise Stop("validation_drift", "Index tree changed after the candidate was frozen")
        result = self.docker.run(["git", "diff", "--exit-code", "--quiet"], task["spec"]["id"], self.remaining(task, 30))
        if result.returncode:
            raise Stop("validation_drift", "Working-tree contents changed after the candidate was frozen")
        untracked = self.docker.run(["git", "ls-files", "--others", "--exclude-standard", "-z"], task["spec"]["id"], self.remaining(task, 30))
        if untracked.returncode or untracked.stdout:
            raise Stop("validation_drift", "Untracked files appeared outside the frozen candidate tree")
        self.budget(task)

    def cleanup_verifier(self, task):
        if task.get("verifier") and not task["verifier"].get("removed"):
            self.docker.cleanup_verifier(task)
            self.checkpoint(task, "verifier_removed", {"id": task["verifier"].get("id")})

    def finish(self, task, events, info):
        evidence = analyze_events(events)
        if not evidence["has_final"] or not evidence["observations"]:
            raise Stop("acceptance", "FINISHED lacked actual tool observations or a normal final handoff")
        if usage(info) is None:
            raise Stop("acceptance", "Finished conversation lacks auditable usage metrics")
        if task["spec"].get("progress"):
            guard = ProgressGuard(self, task)
            guard.verify_complete(events)
            if task["spec"]["progress"]["kind"] == "inspection_probe":
                self.check_head(task)
                if self.changed(task):
                    raise Stop("scope", "Read-only qualification changed the workspace")
                self.stop_owned_worker(task, "completed_progress_qualification")
                if not task.get("worker_stopped") or task.get("stop_unconfirmed"):
                    raise Stop("stop_uncertain", "Qualification worker stop was not observed")
                task.update(status="complete", qualification_only=True, commit=None)
                self.checkpoint(task, "progress_qualification_finished", {"conversation_id": task["conversation_id"], "observations": evidence["observations"], "receipts": len(guard.state["receipts"]), "condensations": len(guard.state["condensations"])})
                return
        try:
            self.prepare_verifier(task)
            if task["spec"].get("progress"):
                # Bind RED/GREEN to the quiesced bytes as well as to the earlier
                # API observations. Background children cannot race this gate.
                ProgressGuard(self, task).verify_complete(events)
            self.check_head(task)
            files = self.changed(task)
            if not files:
                raise Stop("acceptance", "Coding task finished without a reviewable file change")
            self.git_for(task, ["add", "--", *files])
            task["candidate_tree"] = self.git_for(task, ["write-tree"])
            self.checkpoint(task, "candidate_tree_frozen", {"tree": task["candidate_tree"], "files": files})
            self.candidate_unchanged(task)
            for name in dict.fromkeys(["diff_check", *task["spec"]["validators"]]):
                result = self.docker.run(VALIDATORS[name], task["spec"]["id"], self.remaining(task, VALIDATOR_TIMEOUTS[name]))
                self.checkpoint(task, "validator", {"name": name, "exit_code": result.returncode, "candidate_tree": task["candidate_tree"]})
                self.budget(task)
                if result.returncode:
                    raise Stop("validation_failed", "Deterministic validator failed: " + name)
                if name == "gate3_env_contract":
                    try:
                        green_sha=gate3.assess_test("green", result.returncode,
                                                    result.stdout + result.stderr)
                    except ValueError as exc:
                        raise Stop("validation_failed", "Gate 3 external GREEN marker was not independently verified") from exc
                    self.checkpoint(task, "gate3_independent_green_verified",
                                    {"contract": gate3.identity(), "output_sha256": green_sha})
                self.candidate_unchanged(task)
            self.candidate_unchanged(task)
            tid = task["spec"]["id"]
            task.update(status="committing", commit_tree=task["candidate_tree"], commit_parent=task["head"],
                        commit_message="Satelligence: " + tid)
            self.store.save(task)
            self.git_for(task, ["-c", "user.name=Satelligence", "-c", "user.email=satelligence@localhost",
                             "commit", "-m", task["commit_message"]], limit=120)
            self.reconcile_commit(task)
        finally:
            self.cleanup_verifier(task)

    def reconcile_commit(self, task):
        tid = task["spec"]["id"]
        self.check_protected_refs(task, bounded=False)
        if self.docker.git(["branch", "--show-current"], tid) != task["branch"]:
            raise Stop("git_drift", "Owned branch changed during commit")
        head = self.docker.git(["rev-parse", "HEAD"], tid)
        if head == task["commit_parent"]:
            raise Stop("commit_uncertain", "Commit was not observed; do not replay a possibly interrupted hook")
        parent = self.docker.git(["rev-parse", "HEAD^"], tid)
        tree = self.docker.git(["rev-parse", "HEAD^{tree}"], tid)
        message = self.docker.git(["log", "-1", "--format=%s"], tid)
        if (parent, tree, message) != (task["commit_parent"], task["commit_tree"], task["commit_message"]):
            raise Stop("git_drift", "Observed commit does not match the verified tree and parent")
        if self.docker.git(["status", "--porcelain=v1"], tid):
            raise Stop("git_drift", "Workspace changed after verified commit")
        task.update(status="complete", head=head, commit=head, completed_at=utc_now())
        self.checkpoint(task, "verified_local_commit", {"commit": head, "tree": tree})

    def fail(self, task, error):
        self.pause_known(task)
        if error.code in {"command_uncertain", "resource", "budget"} or error.code.startswith("progress_") or task["spec"].get("progress"):
            # A FINISHED/paused conversation can still have independent docker
            # exec validators or child processes. Stop the owned container too.
            self.stop_owned_worker(task, error.code)
        signature = sha({"code": error.code, "detail": error.detail})
        task["failures"][signature] = task["failures"].get(signature, 0) + 1
        task.update(status="blocked_" + error.code, last_error={"code": error.code, "detail": error.detail})
        if task["attempts"]:
            task["attempts"][-1]["failure"] = task["last_error"]
        self.store.record(task["spec"]["id"], "blocked", task["last_error"])
        self.store.save(task)
        return (error.code in STRATEGY_FAILURES and not task.get("pause_unconfirmed") and not task.get("worker_stopped")
                and task["failures"][signature] < MAX_IDENTICAL_FAILURES
                and len(task["attempts"]) < min(MAX_ATTEMPTS, len(task["spec"]["strategies"])))

    def run(self, task_id):
        task = self.store.get(task_id)
        if task.get("verifier") and not task["verifier"].get("removed"):
            # A process died in a privileged supervisor phase. Clean only the
            # exact labelled verifier and preserve the candidate/commit journal.
            # Do not blindly start another verifier or repeat a mutation.
            previous = task["status"]
            try:
                self.cleanup_verifier(task)
                if previous != "complete":
                    task["status"] = "blocked_commit_uncertain" if previous == "committing" else "blocked_verification_interrupted"
                    task["last_error"] = {"code": "verification_interrupted", "detail": "Owned verifier cleaned; inspect the frozen tree/commit journal before continuing"}
                    self.store.save(task)
            except Stop as exc:
                task["status"] = "blocked_" + exc.code
                task["last_error"] = {"code": exc.code, "detail": exc.detail}
                self.store.save(task)
            return task
        if task["status"] == "complete":
            return task  # Completed milestones never re-enter the worker.
        if task["status"].startswith("blocked_") and task["status"] not in {"blocked_approval", "blocked_api", "blocked_creation_uncertain", "blocked_paused"}:
            return task  # Preserve exhausted/uncertain tasks even if the worker is stopped.
        try:
            worker = self.boundary()
            if task.get("worker_id") and task["worker_id"] != worker.get("Id"):
                raise Stop("isolation", "Worker identity changed; reconcile and re-attest before resuming")
            task["worker_id"] = worker["Id"]
            self.store.save(task)
            if self.unattended and not task["spec"].get("progress"):
                raise Stop("progress_plan", "Unattended execution requires an explicit reviewed progress plan")
            if task["status"] == "committing":
                self.reconcile_commit(task)
                return task
            if task["status"] == "branch_creating":
                self.check_head(task)
                task["status"] = "ready"
            if task["status"] == "queued":
                self.begin(task)
            progress = ProgressGuard(self, task) if task["spec"].get("progress") else None
            if progress:
                progress.initialize()
                task.setdefault("controller_sessions", []).append({"id": str(uuid.uuid4()), "pid": os.getpid(), "started_at": utc_now(), "conversation_id": task.get("conversation_id"), "receipts_at_start": len(progress.state["receipts"]), "deadline": task["deadline"], "attempts": len(task["attempts"])})
                self.store.save(task)
            # Persistent, exhausted or uncertain states require explicit human
            # reconciliation; rerunning the executable is not a budget reset.
            if task["status"].startswith("blocked_") and task["status"] not in {"blocked_approval", "blocked_api", "blocked_creation_uncertain", "blocked_paused"}:
                return task
            self.budget(task)
            self.check_head(task)
            if task["status"] == "retry_ready":
                self.create_attempt(task)
            if not task.get("conversation_id"):
                self.create_attempt(task)
            info = self.api.get(task["conversation_id"])
            if info is None:
                raise Stop("creation_uncertain", "Saved conversation UUID does not exist; no duplicate was created")
            if not progress and info.get("execution_status") in {"paused", "idle"}:
                self.api.run(task["conversation_id"])
            while True:
                try:
                    self.boundary()
                    info = self.api.get(task["conversation_id"])
                    if info is None:
                        raise Stop("protocol", "Active conversation disappeared")
                    batch = self.api.events(task["conversation_id"])
                    events = self.store.progress_events(task, batch, progress) if progress else self.store.events(task["conversation_id"], batch)
                    if progress and self.checkpoint_gate_root:
                        # Store.progress_events commits the real action/observation
                        # receipt before this grant unblocks the pending LLM call.
                        self.publish_verified_checkpoint(task, progress)
                    self.budget(task, info)
                    if progress and progress.phase()[0] == "contract_review":
                        self.check_head(task)
                        self.changed(task)
                        self.store.review_test_proposal(task, progress)
                    analyze_events(events)
                    status = info.get("execution_status")
                    task["observed_execution_status"] = status
                    self.store.save(task)
                    if status == "finished":
                        self.finish(task, events, info)
                        return task
                    if progress and self.unattended:
                        pending = unmatched_actions(events)
                        if pending or progress.state["active_decision"]:
                            if status in {"waiting_for_confirmation", "paused", "idle", "running"}:
                                if status != "running" or progress.state["active_decision"]:
                                    progress.handle_pending(pending, events, status)
                                self.sleeper(0.5)
                                continue
                        elif status in {"idle", "paused"}:
                            # Generic /run also approves unmatched actions. Read
                            # the full history first; never use it to bypass the gate.
                            fresh = self.api.events(task["conversation_id"])
                            if unmatched_actions(fresh):
                                raise ProgressError("progress_approval_uncertain", "Pending action appeared before resume")
                            if progress.generation_count() >= task["spec"]["max_iterations"]:
                                raise ProgressError("progress_budget", "Durable model-generation cap prevents another run")
                            self.budget(task)
                            self.api.run(task["conversation_id"])
                            self.sleeper(0.5)
                            continue
                    if status == "waiting_for_confirmation":
                        task["status"] = "blocked_approval"
                        task["last_error"] = {"code": "approval", "detail": "Review the exact pending action in Canvas; supervisor does not approve it"}
                        self.store.save(task)
                        return task
                    if status in TERMINAL_FAILURES:
                        raise terminal_error(status, events)
                    if status not in {"running", "idle", "paused"}:
                        raise Stop("protocol", "Unknown execution status: " + str(status))
                    if status == "paused":
                        raise Stop("paused", "Conversation was paused externally; preserve state for review")
                    self.sleeper(min(2, max(0.1, task["deadline"] - self.clock())))
                except (Stop, ProgressError) as exc:
                    if isinstance(exc, ProgressError):
                        exc = Stop(exc.code, exc.detail)
                    if not self.fail(task, exc):
                        return task
                    task["status"] = "retry_ready"
                    self.store.save(task)
                    self.budget(task)
                    self.create_attempt(task)
        except (Stop, ProgressError) as exc:
            if isinstance(exc, ProgressError):
                exc = Stop(exc.code, exc.detail)
            self.fail(task, exc)
            return task
        except (OSError, ValueError, KeyError, TypeError) as exc:
            # Unexpected parsing/storage states cannot silently enable work.
            self.fail(task, Stop("uncertain", type(exc).__name__ + ": " + str(exc)[:300]))
            return task


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, help="Host-only authoritative state directory")
    sub = parser.add_subparsers(dest="command", required=True)
    add = sub.add_parser("queue")
    add.add_argument("task_json")
    sub.add_parser("status", help="Read the existing task database without initializing state or acquiring the controller lock")
    run = sub.add_parser("run")
    run.add_argument("task_id")
    run.add_argument("--unattended", action="store_true")
    run.add_argument("--attestation")
    run.add_argument("--attestation-key")
    run.add_argument("--relay-state")
    run.add_argument("--checkpoint-gate-root", help="Host-only relay-state directory with immutable inference authorization")
    run.add_argument("--checkpoint-relay-config", help="Active attested relay configuration; must enable host_file mode")
    sub.add_parser("fingerprint", help="Print current worker digest for a separate trusted attestor")
    args = parser.parse_args(argv)
    if args.command == "status":
        print(json.dumps(read_status(args.state), indent=2))
        return 0
    with single_worker(args.state):
        store = Store(args.state)
        try:
            if args.command == "queue":
                result = store.add(json.loads(Path(args.task_json).read_text(encoding="utf-8")))
            else:
                docker = Docker(store)
                if args.command == "fingerprint":
                    info = docker.inspect()
                    result = {"worker_id": info["Id"], "worker_fingerprint": worker_fingerprint(info)}
                else:
                    controller = Controller(store, docker, Canvas(key_loader=docker.key), unattended=args.unattended,
                        attestation=args.attestation, attestation_key=args.attestation_key, relay_state=args.relay_state,
                        checkpoint_gate_root=args.checkpoint_gate_root, checkpoint_relay_config=args.checkpoint_relay_config)
                    result = controller.run(args.task_id)
            print(json.dumps(result, indent=2))
            return 0 if args.command != "run" or result["status"] == "complete" else 2
        finally:
            store.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Stop, ValueError, sqlite3.IntegrityError) as exc:
        print(json.dumps({"error": str(exc), "code": getattr(exc, "code", "input")}), file=sys.stderr)
        raise SystemExit(2)
