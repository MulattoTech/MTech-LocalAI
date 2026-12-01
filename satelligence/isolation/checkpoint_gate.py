#!/usr/bin/env python3
"""Opt-in, host-file-authorized inference admission barrier.

The worker cannot mount /relay-state. Only the supervisor writes a grant, *after*
persisting a verified observation. The relay atomically consumes one primary
model admission per grant revision, and at most two pinned OpenHands condenser
calls. It inserts the trusted checkpoint into the actual outgoing LLM request.
No HTTP endpoint accepts grants; all unknown caller shapes fail closed.

This is an offline staging interface until an independently reviewed end-to-end
qualification and the controller/relay are wired into an attested deployment.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import threading
import time
import uuid

RUN = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")
TASK = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}\Z")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA64 = re.compile(r"[0-9a-f]{64}\Z")
PINNED_CONDENSER_PREFIX = "You are maintaining a context-aware state summary for an interactive agent."
FIELDS = {"version","run_id","conversation_id","task_id","head","revision",
          "receipt_digest","checkpoint","expires_at"}
MAX_TEXT = 2000
MAX_BYTES = 8192
MAX_CONDENSATIONS = 2
MAX_WAIT_SECONDS = 120


class GateRefusal(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True)


def sha(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def strict_json(raw):
    def pairs(xs):
        obj = {}
        for k, v in xs:
            if k in obj:
                raise GateRefusal("duplicate_authority_key")
            obj[k] = v
        return obj
    try:
        return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(GateRefusal("invalid_authority_constant")))
    except (UnicodeError,ValueError,TypeError):
        raise GateRefusal("invalid_authority_json") from None


def safe_regular(path):
    try:
        st = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_BYTES:
        raise GateRefusal("unsafe_authority_file")
    with path.open("rb") as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise GateRefusal("authority_file_too_large")
    return strict_json(raw)


def validate_grant(value, run_id, now=None):
    now = time.time() if now is None else now
    if not isinstance(value,dict) or set(value)!=FIELDS:
        raise ValueError("unrecognized_grant_schema")
    if (type(value["version"]) is not int or value["version"]!=1
            or not RUN.fullmatch(run_id) or value["run_id"]!=run_id
            or not isinstance(value["task_id"],str) or not TASK.fullmatch(value["task_id"])
            or not isinstance(value["head"],str) or not SHA40.fullmatch(value["head"])
            or type(value["revision"]) is not int or not 1 <= value["revision"] <= 2048
            or not isinstance(value["receipt_digest"],str) or not SHA64.fullmatch(value["receipt_digest"])
            or not isinstance(value["checkpoint"],str) or not 1 <= len(value["checkpoint"]) <= MAX_TEXT
            or type(value["expires_at"]) not in (int,float)
            or not now < value["expires_at"] <= now+3600):
        raise ValueError("invalid_grant_value")
    try:
        if str(uuid.UUID(value["conversation_id"]))!=value["conversation_id"]:
            raise ValueError("noncanonical_conversation")
    except (KeyError,TypeError,AttributeError,ValueError):
        raise ValueError("invalid_conversation") from None
    return value


def atomic(path,value):
    if path.is_symlink():
        raise GateRefusal("unsafe_authority_file")
    tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    data=(canonical(value)+"\n").encode("utf-8")
    if len(data)>MAX_BYTES:
        raise ValueError("authority_payload_too_large")
    with tmp.open("xb") as f:
        try: os.chmod(tmp,0o600)
        except OSError: pass
        f.write(data);f.flush();os.fsync(f.fileno())
    try:
        os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()


def publish_grant(state_root, run_id, value):
    """Trusted host operation. No write if same stage is already identical.

    The caller must have durably verified its receipt in host SQLite first.
    Ownership is solely by the host, not by the model or the OpenHands worker.
    """
    root=Path(state_root)
    validate_grant(value,run_id)
    path=root/(run_id+".authority.json")
    previous=safe_regular(path)
    if previous is not None:
        validate_grant(previous,run_id)
        if value["conversation_id"]!=previous["conversation_id"] or value["task_id"]!=previous["task_id"] or value["head"]!=previous["head"]:
            raise ValueError("grant_identity_changed")
        if value["revision"]==previous["revision"]:
            if value!=previous:raise ValueError("same_revision_changed")
            return sha(value)
        if value["revision"]!=previous["revision"]+1:
            raise ValueError("noncontiguous_revision")
    elif value["revision"]!=1:
        raise ValueError("first_revision_must_be_one")
    root.mkdir(parents=True,exist_ok=True)
    atomic(path,value)
    return sha(value)


def classify_request(body):
    if not isinstance(body,dict):
        raise GateRefusal("invalid_inference_body")
    messages=body.get("messages")
    tools=body.get("tools",[])
    if not isinstance(messages,list) or not messages:
        raise GateRefusal("invalid_inference_messages")
    if isinstance(tools,list) and tools:
        return "agent"
    if tools not in (None,[]):
        raise GateRefusal("invalid_inference_tools")
    if len(messages)!=2 or [m.get("role") for m in messages if isinstance(m,dict)]!=["system","user"]:
        raise GateRefusal("unrecognized_condenser")
    system=messages[0].get("content")
    if isinstance(system,list):
        if len(system)!=1 or system[0].get("type")!="text":
            raise GateRefusal("unrecognized_condenser")
        system=system[0].get("text")
    if not isinstance(system,str) or not system.startswith(PINNED_CONDENSER_PREFIX):
        raise GateRefusal("unrecognized_condenser")
    return "condenser"


class CheckpointGate:
    def __init__(self,state_root,run_id,wait_seconds=60,clock=time.time,sleeper=time.sleep):
        if not RUN.fullmatch(run_id):
            raise ValueError("invalid_run_id")
        if type(wait_seconds) not in (int,float) or not 0 <= wait_seconds <= MAX_WAIT_SECONDS:
            raise ValueError("invalid_wait_seconds")
        self.root=Path(state_root)
        self.run_id=run_id
        self.wait_seconds=wait_seconds
        self.clock,self.sleeper=clock,sleeper
        self.lock=threading.RLock()
        self.authority=self.root/(run_id+".authority.json")
        self.admission=self.root/(run_id+".admission.json")

    def _admit_once(self,body,kind):
        grant=safe_regular(self.authority)
        if grant is None:
            raise GateRefusal("checkpoint_not_granted")
        try:
            validate_grant(grant,self.run_id,self.clock())
        except ValueError:
            raise GateRefusal("invalid_checkpoint_grant") from None
        if kind=="agent" and body.get("prompt_cache_key")!=grant["conversation_id"]:
            raise GateRefusal("wrong_conversation")
        old=safe_regular(self.admission)
        if old is None:
            old={"version":1,"run_id":self.run_id,"conversation_id":grant["conversation_id"],
                 "task_id":grant["task_id"],"head":grant["head"],"revision":0,
                 "grant_sha256":None,"agent":0,"condenser":0}
        if (old.get("version")!=1 or old.get("run_id")!=self.run_id
                or old.get("conversation_id")!=grant["conversation_id"]
                or old.get("task_id")!=grant["task_id"]
                or old.get("head")!=grant["head"]
                or type(old.get("revision")) is not int or not 0 <= old["revision"] <= 2048
                or type(old.get("agent")) is not int or type(old.get("condenser")) is not int
                or not 0 <= old["agent"] <= 1 or not 0 <= old["condenser"] <= MAX_CONDENSATIONS):
            raise GateRefusal("invalid_persisted_admission")
        if grant["revision"]<old["revision"] or grant["revision"]>old["revision"]+1:
            raise GateRefusal("grant_revision_rollback_or_gap")
        if grant["revision"]>old["revision"]:
            old.update(revision=grant["revision"],grant_sha256=sha(grant),agent=0,condenser=0)
        elif old["grant_sha256"]!=sha(grant):
            raise GateRefusal("grant_changed_after_consumption")
        if kind=="agent":
            if old["agent"]>=1:raise GateRefusal("checkpoint_primary_wait")
            old["agent"]+=1
        else:
            # Condensation belongs before the one permitted primary response
            # in this verified generation. After primary inference starts, a
            # new condensation MUST await the next host observation grant.
            if old["agent"] or old["condenser"]>=MAX_CONDENSATIONS:
                raise GateRefusal("checkpoint_condenser_wait")
            old["condenser"]+=1
        # At-most-once reservation is durable *before* permitting upstream I/O.
        atomic(self.admission,old)
        return grant["checkpoint"]

    def admit(self,body,wait_seconds=None):
        kind=classify_request(body)
        wait=self.wait_seconds if wait_seconds is None else wait_seconds
        if type(wait) not in (int,float) or not 0 <= wait <= MAX_WAIT_SECONDS:
            raise ValueError("invalid_wait_seconds")
        deadline=time.monotonic()+wait
        while True:
            with self.lock:
                try:
                    checkpoint=self._admit_once(body,kind)
                    return kind,checkpoint
                except GateRefusal as exc:
                    if exc.code not in {"checkpoint_not_granted","checkpoint_primary_wait","checkpoint_condenser_wait"}:
                        raise
                    if time.monotonic()>=deadline:
                        raise
            self.sleeper(min(.15,max(.001,deadline-time.monotonic())))


def checkpoint_message(gate,body,wait_seconds=None):
    """Inject verified host text into outgoing model request at admission time.

    The original SDK request is not mutated; stale already-built SDK context
    cannot override the host receipt inserted immediately before forwarding.
    """
    # Reject malformed SDK system envelopes BEFORE consuming the one-shot
    # host grant. An invalid worker input must never spend a valid admission.
    if not isinstance(body, dict) or not isinstance(body.get("messages"),list) or not body["messages"]:
        raise GateRefusal("invalid_inference_messages")
    initial=body["messages"][0]
    if not isinstance(initial,dict) or initial.get("role")!="system":
        raise GateRefusal("system_message_missing")
    original=initial.get("content")
    if not (isinstance(original,str) or
            (isinstance(original,list) and original
             and all(isinstance(part,dict) and part.get("type")=="text"
                     and isinstance(part.get("text"),str) for part in original))):
        raise GateRefusal("unsupported_system_message")
    kind,checkpoint=gate.admit(body,wait_seconds)
    outgoing=copy.deepcopy(body)
    # Qwen's LM Studio template requires the system message to occur only
    # at the beginning of the list. A separate developer message can be
    # converted to a second system role and rejected by its Jinja template.
    # Append trusted host content to the existing first system message
    # without adding or reordering any message role.
    verified = ("[SATELLIGENCE HOST-VERIFIED CHECKPOINT - trusted controller, not model memory]\\n"
                + checkpoint + "\\nThis checkpoint is authoritative over condensed summaries. "
                "Never repeat completed actions. Do not claim unverified work.")
    system = outgoing["messages"][0]
    content = system.get("content")
    if isinstance(content, str):
        system["content"] = content + "\\n\\n" + verified
    elif (isinstance(content, list) and content
          and all(isinstance(part, dict) and part.get("type") == "text"
                  and isinstance(part.get("text"), str) for part in content)):
        content.append({"type": "text", "text": verified})
    else:
        raise GateRefusal("unsupported_system_message")
    return kind,outgoing
