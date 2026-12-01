"""SAT-B01m2f-f-i — fixture-only durable DENY-ONLY session ledger.

One source-pinned backend UID owns a 0700 state directory inside a new
disposable Docker named volume. Its JSON ledger is bounded, hash-chained,
schema-checked, fsync'd and atomically replaced. It records only SHA256
hashes of random nonces and tokens, never credentials or user commands.

ASSUMPTIONS: one cooperative backend writer at a time, trusted backend UID,
local POSIX filesystem. This is not a hostile same-UID, cross-host, NFS,
production crash recovery, or secure distributed session authority.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import time

ROOT=Path("/tmp/sat-b01m2f-i-backend")
LEDGER=ROOT/"deny-sessions.json"
SCHEMA=1
MAX_BYTES=65536
MAX_EVENTS=96
MAX_SESSIONS=16
MAX_NONCES=32
OWNER_UID=10002
OWNER_GID=10003
NULL_HASH="0"*64
EVENT_CODES=frozenset({
    "BOOT","ISSUED","REPLAY_REFUSED","REVOKED",
    "SESSION_REVOKED","ISSUED_SHORT","SESSION_EXPIRED",
    "PEER_UID_REFUSED","BAD_TOKEN_REFUSED"
})

class UnsafeSessionLedger(RuntimeError):
    """Present or unexpected state must never be treated as fresh."""

def check(ok:bool,code:str)->None:
    if not ok:raise UnsafeSessionLedger(code)

def canonical(obj:object)->bytes:
    return json.dumps(obj,sort_keys=True,separators=(",",":"),
                      ensure_ascii=True,allow_nan=False).encode("ascii")

def digest(value:str)->str:
    return hashlib.sha256(value.encode("ascii")).hexdigest()

def strict_pairs(pairs:list[tuple[str,object]])->dict:
    output={}
    for key,value in pairs:
        if key in output:
            raise UnsafeSessionLedger("DUPLICATE_JSON_KEY")
        output[key]=value
    return output

def refuse_constant(name:str):
    raise UnsafeSessionLedger("INVALID_JSON_CONSTANT")

def _ensure_dir(*,new:bool)->None:
    check(os.name=="posix" and hasattr(os,"O_NOFOLLOW")
          and os.geteuid()==OWNER_UID and os.getegid()==OWNER_GID,
          "FIXED_POSIX_BACKEND_UID_REQUIRED")
    if new:
        check(not ROOT.exists() and not ROOT.is_symlink(),
              "STATE_DIR_ALREADY_PRESENT")
        ROOT.mkdir(mode=0o700)
    try:
        info=ROOT.lstat()
    except OSError as exc:
        raise UnsafeSessionLedger("PRIVATE_LEDGER_DIR_MISSING") from exc
    check(stat.S_ISDIR(info.st_mode)
          and (info.st_uid,info.st_gid)==(OWNER_UID,OWNER_GID)
          and stat.S_IMODE(info.st_mode)==0o700,
          "PRIVATE_LEDGER_DIR_UNSAFE")

def _read_disk()->dict|None:
    _ensure_dir(new=False)
    try:
        info=LEDGER.lstat()
    except FileNotFoundError:
        return None
    check(stat.S_ISREG(info.st_mode) and info.st_nlink==1
          and (info.st_uid,info.st_gid)==(OWNER_UID,OWNER_GID)
          and stat.S_IMODE(info.st_mode)==0o600
          and 2<=info.st_size<=MAX_BYTES,
          "LEDGER_EXISTING_FILE_IDENTITY_UNSAFE")
    fd=None
    try:
        fd=os.open(LEDGER,os.O_RDONLY|os.O_NOFOLLOW|
                   getattr(os,"O_CLOEXEC",0))
        held=os.fstat(fd)
        check((held.st_dev,held.st_ino)==(info.st_dev,info.st_ino)
              and held.st_nlink==1 and held.st_size==info.st_size,
              "LEDGER_READ_INODE_CHANGED")
        raw=os.read(fd,MAX_BYTES+1)
        check(0<len(raw)<=MAX_BYTES and len(raw)==info.st_size,
              "LEDGER_RAW_SIZE_CHANGED")
    finally:
        if fd is not None:os.close(fd)
    try:
        data=json.loads(raw.decode("utf-8"),object_pairs_hook=strict_pairs,
                        parse_constant=refuse_constant)
    except (UnicodeError,ValueError,TypeError) as exc:
        raise UnsafeSessionLedger("LEDGER_BAD_JSON") from exc
    validate(data)
    return data

def validate(state:object)->None:
    check(type(state) is dict and set(state)=={
       "schema","boot_count","used_nonce_hashes","sessions","audit"},
       "LEDGER_SCHEMA_KEYS_INVALID")
    check(type(state["schema"]) is int and state["schema"]==SCHEMA
          and type(state["boot_count"]) is int
          and 0<=state["boot_count"]<=8,
          "LEDGER_SCHEMA_OR_BOOT_INVALID")
    nonces=state["used_nonce_hashes"]
    sessions=state["sessions"]
    audit=state["audit"]
    check(type(nonces) is list and len(nonces)<=MAX_NONCES
          and all(type(n) is str and len(n)==64
                  and all(c in "0123456789abcdef" for c in n)
                  for n in nonces),
          "LEDGER_NONCES_INVALID")
    check(len(set(nonces))==len(nonces),"LEDGER_DUPLICATE_NONCES")
    check(type(sessions) is dict and len(sessions)<=MAX_SESSIONS,
          "LEDGER_SESSIONS_INVALID")
    for sid,item in sessions.items():
        check(type(sid) is str and len(sid)==32
              and all(c in "0123456789abcdef" for c in sid)
              and type(item) is dict
              and set(item)=={"token_hash","expires_at_ms","revoked"}
              and type(item["token_hash"]) is str
              and len(item["token_hash"])==64
              and all(c in "0123456789abcdef" for c in item["token_hash"])
              and type(item["expires_at_ms"]) is int
              and 1700000000000<=item["expires_at_ms"]<4000000000000
              and type(item["revoked"]) is bool,
              "LEDGER_SESSION_INVALID")
    check(type(audit) is list and 1<=len(audit)<=MAX_EVENTS,
          "LEDGER_AUDIT_MISSING")
    prev=NULL_HASH
    for i,entry in enumerate(audit,1):
        check(type(entry) is dict and set(entry)=={
            "seq","event","time_ms","prev","hash"}
            and type(entry["seq"]) is int and entry["seq"]==i
            and type(entry["event"]) is str
            and entry["event"] in EVENT_CODES
            and type(entry["time_ms"]) is int
            and 1700000000000<=entry["time_ms"]<4000000000000
            and entry["prev"]==prev
            and type(entry["hash"]) is str
            and len(entry["hash"])==64,
            "LEDGER_AUDIT_SEQUENCE_UNSAFE")
        check(entry["hash"]==hashlib.sha256(canonical({
           "seq":i,"event":entry["event"],"time_ms":entry["time_ms"],
           "prev":prev,
        })).hexdigest(),"LEDGER_AUDIT_HASH_CHAIN_INVALID")
        prev=entry["hash"]
    check(sum(event["event"]=="BOOT" for event in audit)==
          state["boot_count"],"LEDGER_BOOT_AUDIT_COUNT_MISMATCH")
    check(len(sessions)<=len(nonces),"LEDGER_SESSION_NONCE_COUNT_INVALID")

def _persist(state:dict)->None:
    validate(state)
    _ensure_dir(new=False)
    current=_read_disk()
    if current is None:
        check(len(state["audit"])==1 and
              state["audit"][0]["event"]=="BOOT",
              "UNEXPECTED_FRESH_LEDGER_WRITE")
    else:
        check(len(state["audit"])==len(current["audit"])+1
              and state["audit"][:len(current["audit"])]==current["audit"],
              "LEDGER_NON_APPEND_UPDATE_REFUSED")
    encoded=canonical(state)
    check(len(encoded)<=MAX_BYTES,"LEDGER_OUTPUT_OVER_BUDGET")
    temp=ROOT/(".deny-sessions."+secrets.token_hex(16)+".tmp")
    fd=None;renamed=False
    try:
        fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|
                   os.O_NOFOLLOW|getattr(os,"O_CLOEXEC",0),0o600)
        info=os.fstat(fd)
        check(stat.S_ISREG(info.st_mode) and info.st_nlink==1
              and info.st_uid==OWNER_UID and info.st_gid==OWNER_GID
              and stat.S_IMODE(info.st_mode)==0o600,
              "LEDGER_TMP_FILE_UNSAFE")
        pos=0
        while pos<len(encoded):
            written=os.write(fd,encoded[pos:])
            check(written>0,"LEDGER_TMP_WRITE_FAILED")
            pos+=written
        os.fsync(fd)
        os.close(fd);fd=None
        # One cooperative backend owns the directory. Avoid silently
        # overwriting a same-UID replacement of the expected record.
        if current is None:
            check(not LEDGER.exists() and not LEDGER.is_symlink(),
                  "LEDGER_TARGET_CREATED_DURING_WRITE")
        else:
            check(_read_disk()==current,
                  "LEDGER_CHANGED_BEFORE_ATOMIC_REPLACE")
        os.replace(temp,LEDGER)
        renamed=True
        dirfd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(dirfd)
        finally:os.close(dirfd)
    finally:
        if fd is not None:os.close(fd)
        if not renamed:
            try:temp.unlink(missing_ok=True)
            except OSError:pass

def _audit(state:dict,event:str)->None:
    check(event in EVENT_CODES and len(state["audit"])<MAX_EVENTS,
          "INVALID_OR_EXHAUSTED_AUDIT_EVENT")
    before=state["audit"][-1]["hash"] if state["audit"] else NULL_HASH
    record={"seq":len(state["audit"])+1,"event":event,
            "time_ms":int(time.time()*1000),"prev":before}
    record["hash"]=hashlib.sha256(canonical(record)).hexdigest()
    state["audit"].append(record)

def boot(phase:int)->dict:
    check(type(phase) is int and phase in (1,2),"UNEXPECTED_BACKEND_PHASE")
    _ensure_dir(new=phase==1)
    before=_read_disk()
    if phase==1:
        check(before is None,"FIRST_BOOT_FOUND_PREEXISTING_LEDGER")
        state={"schema":SCHEMA,"boot_count":0,
               "used_nonce_hashes":[],"sessions":{},"audit":[]}
    else:
        check(before is not None and before["boot_count"]==1
              and len(before["sessions"])==1
              and len(before["used_nonce_hashes"])==1,
              "RESTART_DURABLE_LEDGER_NOT_READY")
        state=before
    state["boot_count"]+=1
    _audit(state,"BOOT")
    _persist(state)
    return state

def now_ms()->int:return int(time.time()*1000)

def handle(state:dict,doc:dict,uid:int)->dict:
    """Pure deny-only protocol semantics followed by one durable audit write.

    Returns a *test-only* ephemeral session token for a fresh HELLO.
    Tokens are never recorded in the ledger or any audit log.
    """
    check(type(uid) is int,"PEER_UID_INVALID")
    if uid!=10001:
        event="PEER_UID_REFUSED"
        response={"status":"PEER_UID_REFUSED"}
    elif type(doc) is not dict:
        event="BAD_TOKEN_REFUSED"
        response={"status":"SCHEMA_REFUSED"}
    elif set(doc)=={"op","nonce","ttl_class"} and doc.get("op")=="HELLO":
        nonce=doc["nonce"];ttl=doc["ttl_class"]
        if (type(nonce) is not str or len(nonce)!=32 or
            any(x not in "0123456789abcdef" for x in nonce) or
            ttl not in ("long","short")):
            event="BAD_TOKEN_REFUSED";response={"status":"SCHEMA_REFUSED"}
        else:
            noncehash=digest(nonce)
            if noncehash in state["used_nonce_hashes"]:
                event="REPLAY_REFUSED";response={"status":"REPLAY_REFUSED"}
            else:
                check(len(state["sessions"])<MAX_SESSIONS
                      and len(state["used_nonce_hashes"])<MAX_NONCES,
                      "SESSION_LEDGER_CAPACITY_EXHAUSTED")
                sid=secrets.token_hex(16);token=secrets.token_hex(32)
                state["used_nonce_hashes"].append(noncehash)
                state["sessions"][sid]={
                    "token_hash":digest(token),
                    "expires_at_ms":now_ms()+(120000 if ttl=="long" else 2000),
                    "revoked":False,
                }
                event="ISSUED" if ttl=="long" else "ISSUED_SHORT"
                response={"status":"DENY_ALL_ACTIONS","session_id":sid,
                          "token":token,"nonce":nonce}
    elif set(doc)=={"op","session_id","token"} and doc.get("op") in ("REVOKE","STATUS"):
        sid=doc["session_id"];token=doc["token"]
        obj=state["sessions"].get(sid) if type(sid) is str else None
        if (obj is None or type(token) is not str or
            len(token)!=64 or any(c not in "0123456789abcdef" for c in token)
            or not secrets.compare_digest(digest(token),obj["token_hash"])):
            event="BAD_TOKEN_REFUSED"
            response={"status":"AUTH_REFUSED"}
        elif doc["op"]=="REVOKE":
            obj["revoked"]=True
            event="REVOKED"
            response={"status":"SESSION_REVOKED"}
        elif obj["revoked"]:
            event="SESSION_REVOKED"
            response={"status":"SESSION_REVOKED"}
        elif now_ms()>=obj["expires_at_ms"]:
            event="SESSION_EXPIRED"
            response={"status":"SESSION_EXPIRED"}
        else:
            # Even a valid active session cannot run actions. Explicit
            # deny response; this path isn't used in the native test.
            event="BAD_TOKEN_REFUSED"
            response={"status":"ACTIVE_DENY_ALL_ACTIONS"}
    else:
        event="BAD_TOKEN_REFUSED";response={"status":"SCHEMA_REFUSED"}
    _audit(state,event)
    _persist(state)
    return {"protocol":"SAT-B01m2f-f-i/1","actions_allowed":False,**response}

def summary(state:dict)->dict:
    validate(state)
    events=[e["event"] for e in state["audit"]]
    return {
        "boot_count":state["boot_count"],
        "audit_event_count":len(events),
        "audit_event_codes":events,
        "audit_hash_chain_valid":True,
        "durable_nonce_hashes":len(state["used_nonce_hashes"]),
        "durable_session_count":len(state["sessions"]),
        "revoked_sessions":sum(x["revoked"] for x in state["sessions"].values()),
        "audit_contains_no_raw_tokens_or_nonces":True,
        "ledger_owned_private_mode_0700":True,
        "ledger_regular_mode_0600":True,
        "actions_allowed":False,
    }
