"""SAT-B01m2f-e: genuine installed lease across separate local OS processes.

This is a bounded synthetic, same-host, one-container test, NOT a full
AgentServerApp multi-process test, distributed fencing, or production release.
No model, tool, network access, shell command or user file is permitted.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time

IMAGE="sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1"
LEASE_SOURCE=Path("/usr/local/lib/python3.13/site-packages/openhands/agent_server/conversation_lease.py")
LEASE_SHA="df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43"
CHILD=Path("/opt/pilot/multiprocess_lease_child.py")
MANIFEST=Path("/opt/pilot/multiprocess-lease-source-contract-20261120.json")
BASE=Path("/tmp/sat-b01m2f-e")

class Refused(RuntimeError):
    pass

def require(ok: bool, code: str):
    if not ok:
        raise Refused(code)

def sha(data: bytes):
    return hashlib.sha256(data).hexdigest()

def _safe_json(path: Path, limit: int):
    require(path.is_file() and not path.is_symlink()
            and path.stat().st_size <= limit, "FIXED_INPUT_NOT_REGULAR")
    return json.loads(path.read_bytes())

def _pins():
    require(sys.argv == ["/opt/pilot/multiprocess_lease_probe.py", "--native"],
            "PROBE_ENTRY_ARGS_INVALID")
    require(os.getuid()==os.geteuid()==10001 and os.getgid()==os.getegid()==10001,
            "PROBE_NONROOT_IDENTITY_MISMATCH")
    require(not Path("/var/run/docker.sock").exists(), "HOST_DOCKER_SOCKET_PRESENT")
    require(LEASE_SOURCE.is_file() and not LEASE_SOURCE.is_symlink()
            and sha(LEASE_SOURCE.read_bytes()) == LEASE_SHA, "INSTALLED_LEASE_SOURCE_CHANGED")
    contract=_safe_json(MANIFEST,131072)
    require(contract["image_id"]==IMAGE and contract["lease_source_sha256"]==LEASE_SHA
            and contract["parent_commit"]=="59e9d23f6df0ce128323e683115a4ecbdc197e8d"
            and contract["application_admission"]=="BLOCKED"
            and contract["agent_tool_actions_allowed"] is False
            and contract["model_requests_allowed"] is False,
            "MULTIPROCESS_SOURCE_CONTRACT_INVALID")
    child=CHILD.read_bytes()
    require(len(child)==contract["child_source_bytes"] and
            sha(child)==contract["child_source_sha256"],"PINNED_CHILD_SOURCE_CHANGED")
    require(BASE.parent==Path("/tmp") and not BASE.exists(),"OWNED_BASE_COLLISION")
    BASE.mkdir(mode=0o700)
    require(BASE.stat().st_uid==10001 and (BASE.stat().st_mode & 0o777)==0o700,
            "OWNED_BASE_MODE_INVALID")
    return contract

class Child:
    launches=0
    all_children=[]
    def __init__(self,scenario: str,owner: str,ttl: str):
        require(scenario in ("renew-crash","live-expiry"),"SCENARIO_INVALID")
        require(owner in ("owner-a","owner-b","owner-stale","owner-live","owner-expire"),
                "CHILD_OWNER_INVALID")
        require(ttl in ("2.8","1.3"),"TTL_INVALID")
        require(Child.launches<6,"CHILD_COUNT_EXCEEDED")
        Child.launches+=1
        cmd=["/usr/local/bin/python3.13","-I","-B",str(CHILD),scenario,owner,ttl]
        env=dict(os.environ)
        env.update({"HOME":"/tmp","PYTHONUNBUFFERED":"1",
                    "LITELLM_LOCAL_MODEL_COST_MAP":"true",
                    "HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1",
                    "OPENHANDS_SUPPRESS_BANNER":"1",
                    "DO_NOT_TRACK":"1","LOG_LEVEL":"CRITICAL",
                    "OTEL_SDK_DISABLED":"true"})
        self.process=subprocess.Popen(cmd,stdin=subprocess.PIPE,
                 stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0,
                 cwd="/",shell=False,env=env,close_fds=True)
        self.scenario=scenario
        self.owner=owner
        self.buffer=b""
        self.pid=self.process.pid
        Child.all_children.append(self)
        ready=self._read(15.0)
        require(ready=={"state":"ready","owner":owner,"pid":self.pid},
                "CHILD_NOT_READY")

    def _read(self,timeout: float):
        deadline=time.monotonic()+timeout
        fd=self.process.stdout.fileno()
        while b"\n" not in self.buffer:
            remaining=deadline-time.monotonic()
            require(remaining>0, "CHILD_RESPONSE_TIMEOUT")
            readable,_,_=select.select([fd],[],[],remaining)
            require(bool(readable),"CHILD_PIPE_TIMEOUT")
            raw=os.read(fd,2048)
            require(raw and len(self.buffer)+len(raw)<=8192,"CHILD_PIPE_INVALID")
            self.buffer+=raw
        line,self.buffer=self.buffer.split(b"\n",1)
        item=json.loads(line)
        require(type(item) is dict and
                item.get("state")!="refused" and
                len(json.dumps(item))<1024,"CHILD_RESPONSE_REFUSED")
        return item

    def command(self,op: str,generation: int|None=None):
        require(self.process.poll() is None
                and op in ("claim","renew","guard","release","stop"),
                "CHILD_COMMAND_PRECONDITION_FAILED")
        request={"op":op}
        if generation is not None:
            require(type(generation) is int and generation in (1,2),
                    "GENERATION_NOT_ALLOWED")
            request["generation"]=generation
        packet=(json.dumps(request,sort_keys=True,separators=(",",":"))+"\n").encode()
        self.process.stdin.write(packet)
        self.process.stdin.flush()
        return self._read(8.0)

    def stop(self):
        if self.process.poll() is None:
            status=self.command("stop")
            require(status=={"status":"stopped"},"CHILD_STOP_NOT_ACKNOWLEDGED")
        exit_code=self.process.wait(timeout=6)
        require(exit_code==0,"CHILD_EXIT_UNQUALIFIED")
        return exit_code

    def crash(self):
        require(self.process.poll() is None and self.pid>=2,
                "CRASH_TARGET_NOT_OWNED_AND_ALIVE")
        # Exact Popen object in this disposable container only. Never signal
        # an arbitrary PID or a pre-existing host/system process.
        self.process.kill()
        code=self.process.wait(timeout=5)
        require(code in (-9,137),"OWNED_PROCESS_KILL_NOT_OBSERVED")
        try:
            os.kill(self.pid,0)
        except ProcessLookupError:
            pass
        else:
            raise Refused("KILLED_PROCESS_STILL_ALIVE")
        return True

def _lease_payload(scenario):
    root=BASE/scenario
    file=root/"owner_lease.json"
    require(file.is_file() and not file.is_symlink()
            and file.stat().st_uid==10001 and file.stat().st_size<4096,
            "LEASE_FILE_MISSING_OR_UNOWNED")
    result=json.loads(file.read_bytes())
    require(set(result)=={"owner_instance_id","generation","expires_at",
                          "owner_host","owner_pid"}, "LEASE_RECORD_SCHEMA_CHANGED")
    return file,result

def _wait_until_expired(timestamp: float,limit: float):
    deadline=time.monotonic()+limit
    while time.time() < timestamp+0.12:
        require(time.monotonic()<deadline, "OWNED_EXPIRY_DEADLINE")
        time.sleep(0.06)

def _renew_crash():
    a=Child("renew-crash","owner-a","2.8")
    b=Child("renew-crash","owner-b","2.8")
    claim=a.command("claim")
    require(claim["status"]=="claimed" and claim["generation"]==1
            and claim["takeover"] is False and claim["recorded_pid"]==a.pid,
            "FIRST_OWNER_CLAIM_INVALID")
    initial_expiry=claim["expires_at"]
    file,first=_lease_payload("renew-crash")
    require(first["owner_pid"]==a.pid and first["generation"]==1,
            "FIRST_OWNER_FILE_INVALID")
    held=b.command("claim")
    require(held["status"]=="held" and held["owner"]=="owner-a",
            "LIVE_COMPETITOR_NOT_REJECTED")
    time.sleep(0.93)
    renewal1=a.command("renew",1)
    require(renewal1["status"]=="renewed"
            and renewal1["expires_at"]>initial_expiry,
            "FIRST_RENEWAL_INVALID")
    time.sleep(0.94)
    renewal2=a.command("renew",1)
    require(renewal2["status"]=="renewed"
            and renewal2["expires_at"]>renewal1["expires_at"],
            "SECOND_RENEWAL_INVALID")
    _wait_until_expired(initial_expiry,2.2)
    require(time.time()<renewal2["expires_at"]-0.4,
            "RENEWAL_NOT_CURRENT_AFTER_ORIGINAL_TTL")
    denied=b.command("claim")
    require(denied["status"]=="held" and denied["owner"]=="owner-a",
            "RENEWED_LIVE_OWNER_NOT_FENCED")
    require(a.command("guard",1)=={"status":"guarded","generation":1},
            "RENEWED_CURRENT_OWNER_GUARD_INVALID")
    renewed_file,renewed_payload=_lease_payload("renew-crash")
    require(renewed_file==file and renewed_payload["generation"]==1
            and renewed_payload["owner_pid"]==a.pid
            and renewed_payload["expires_at"]>=renewal2["expires_at"]-0.01,
            "RENEWED_LEASE_RECORD_CHANGED")
    killed=a.crash()
    require(time.time()<renewed_payload["expires_at"],
            "CRASH_TOO_LATE_TO_QUALIFY_DEAD_OWNER")
    takeover=b.command("claim")
    require(takeover["status"]=="claimed" and takeover["generation"]==2
            and takeover["takeover"] is True
            and takeover["recorded_pid"]==b.pid,
            "DEAD_OWNER_TAKEOVER_NOT_QUALIFIED")
    stale=Child("renew-crash","owner-a","2.8")
    require(stale.command("guard",1)=={"status":"lost"}
            and stale.command("renew",1)=={"status":"lost"},
            "STALE_GENERATION_WRITE_OR_RENEW_WAS_ALLOWED")
    record_before=file.read_bytes()
    release=stale.command("release",1)
    require(release=={"status":"released","lease_exists":True}
            and file.read_bytes()==record_before,
            "STALE_GENERATION_RELEASE_MUTATED_SUCCESSOR")
    require(b.command("guard",2)=={"status":"guarded","generation":2},
            "NEW_OWNER_GUARD_NOT_VALID")
    require(b.command("release",2)=={"status":"released","lease_exists":False}
            and not file.exists(), "NEW_OWNER_RELEASE_FAILED")
    require(stale.stop()==b.stop()==0,"OWNED_CHILD_CLEAN_EXIT_FAILED")
    return {
        "distinct_live_owner_processes":True,
        "competing_process_refused_while_owner_alive":True,
        "two_real_renewals_extended_expiry":True,
        "competing_process_refused_past_original_TTL":True,
        "exact_original_child_process_killed_and_reaped":killed,
        "takeover_while_renewed_expiry_still_future":True,
        "new_owner_generation":2,
        "stale_owner_guarded_write_refused":True,
        "stale_owner_renewal_refused":True,
        "stale_owner_release_did_not_delete_successor_lease":True,
        "successor_owner_guarded_write_and_release":True,
        "remaining_lease_file":False,
    }

def _live_expiry():
    a=Child("live-expiry","owner-live","1.3")
    b=Child("live-expiry","owner-expire","1.3")
    original=a.command("claim")
    require(original["status"]=="claimed" and original["generation"]==1
            and original["recorded_pid"]==a.pid,
            "LIVE_EXPIRY_ORIGINAL_CLAIM_FAILED")
    require(b.command("claim")["status"]=="held",
            "LIVE_EXPIRY_COMPETITOR_NOT_FENCED")
    file,record=_lease_payload("live-expiry")
    require(record["owner_pid"]==a.pid,"LIVE_EXPIRY_PID_CHANGED")
    _wait_until_expired(original["expires_at"],2.8)
    require(a.process.poll() is None,"ORIGINAL_OWNER_NOT_ALIVE_FOR_EXPIRY")
    successor=b.command("claim")
    require(successor["status"]=="claimed"
            and successor["generation"]==2
            and successor["takeover"] is True
            and successor["recorded_pid"]==b.pid,
            "LIVE_OWNER_EXPIRED_LEASE_NOT_RECLAIMED")
    require(a.command("guard",1)=={"status":"lost"}
            and a.command("renew",1)=={"status":"lost"},
            "EXPIRED_LIVE_OWNER_WRITE_OR_RENEW_ACCEPTED")
    protected=file.read_bytes()
    require(a.command("release",1)=={"status":"released","lease_exists":True}
            and file.read_bytes()==protected,
            "EXPIRED_OWNER_RELEASE_MUTATED_SUCCESSOR")
    require(b.command("guard",2)=={"status":"guarded","generation":2},
            "EXPIRY_SUCCESSOR_GUARD_INVALID")
    require(b.command("release",2)=={"status":"released","lease_exists":False},
            "EXPIRY_SUCCESSOR_RELEASE_FAILED")
    require(a.stop()==b.stop()==0,"EXPIRY_CHILD_EXIT_FAILED")
    return {
        "original_owner_process_alive_during_expiry_takeover":True,
        "competing_claim_refused_before_TTL":True,
        "competing_claim_after_TTL_took_over_generation":2,
        "live_stale_owner_write_and_renew_fenced":True,
        "old_generation_release_did_not_mutate_successor":True,
        "new_owner_guarded_write_and_release":True,
        "remaining_lease_file":False,
    }

def main():
    started=time.monotonic()
    contract=_pins()
    result=None
    try:
        first=_renew_crash()
        second=_live_expiry()
        require(Child.launches==5 and len({p.pid for p in Child.all_children})==5,
                "INDEPENDENT_PROCESS_COUNT_INVALID")
        require(all(child.process.poll() is not None for child in Child.all_children),
                "OWNED_CHILD_PROCESS_LEFT_RUNNING")
        require(not any((BASE/scenario/"owner_lease.json").exists()
                        for scenario in ("renew-crash","live-expiry")),
                "LEASE_FILE_REMAINS")
        require(time.monotonic()-started<65.0,"PROBE_DEADLINE_EXCEEDED")
        result={
            "schema_version":1,
            "milestone":"SAT-B01m2f-e",
            "result":"REAL_INSTALLED_CONVERSATION_LEASE_INDEPENDENT_PROCESS_RENEWAL_CRASH_AND_EXPIRY_QUALIFIED",
            "scope":"same_host_independent_OS_processes_in_one_isolated_container",
            "source_sha256":LEASE_SHA,
            "child_source_sha256":contract["child_source_sha256"],
            "renew_then_dead_process_takeover":first,
            "live_process_expiry_takeover":second,
            "independent_child_processes":Child.launches,
            "intentionally_killed_owned_child_processes":1,
            "all_owned_children_reaped":True,
            "unexpected_child_processes":0,
            "cross_host_fencing_qualified":False,
            "full_AgentServerApp_in_separate_processes_qualified":False,
            "crash_of_full_application_qualified":False,
            "external_network_requests":0,
            "agent_runs":0,"sdk_tool_actions":0,"model_requests":0,
            "application_admission":"BLOCKED",
            "ready_for_unattended_coding":False,
        }
    finally:
        for child in Child.all_children:
            if child.process.poll() is None:
                # Exact child process reference, within owned container only.
                child.process.kill()
                child.process.wait(timeout=5)
    require(result is not None,"NATIVE_PROBE_REFUSED")
    print(json.dumps(result,sort_keys=True,separators=(",",":")),flush=True)

if __name__=="__main__":
    try:
        main()
    except BaseException as exc:
        # Fixed-field refusal; no host paths, process args, stack trace, secrets.
        code=exc.args[0] if type(exc) is Refused and exc.args else "PROBE_REFUSED"
        print(json.dumps({"schema_version":1,"milestone":"SAT-B01m2f-e",
                          "result":"REFUSED","error_code":str(code)[:90],
                          "application_admission":"BLOCKED",
                          "ready_for_unattended_coding":False},
                         sort_keys=True),flush=True)
        os._exit(4)
