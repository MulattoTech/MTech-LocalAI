"""Slice 08: opt-in, local-only conversation memory and bounded lexical retrieval.

Trusted host code owns store paths, workspace identity, session activation,
retention approval and export/erasure. No model tool, network, automatic
ingestion, embeddings, or automatic prompt injection is exposed here.
The SQLite database is plaintext; owner-controlled storage/ACLs are required.
"""
from __future__ import annotations

from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import os
import re
import sqlite3
import stat
import time
import unicodedata
import uuid


class MemoryDenied(RuntimeError):
    """Sanitized denial; never include conversation text or local paths."""


_VERSION = 1
_MAX_DB_BYTES = 16 * 1024 * 1024
_MAX_WORKSPACES = 16
_MAX_TURNS = 128
_MAX_WORKSPACE_BYTES = 1024 * 1024
_MAX_TOTAL_BYTES = 8 * 1024 * 1024
_MAX_TEXT = 8192
_MAX_PAIR = 12288
_MAX_QUERY = 512
_MAX_TERMS = 16
_MAX_EXPORT = 4 * 1024 * 1024
_MAX_TIMESTAMP = 253402300799
_ID = re.compile(r"[A-Za-z0-9_-]{1,96}", re.ASCII)
_MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", re.ASCII)
_HEX = re.compile(r"[a-f0-9]{64}", re.ASCII)
_UUID = re.compile(r"[a-f0-9]{32}", re.ASCII)
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
# Exclude Win32 device/alternate-stream aliases even on portable test hosts.
_DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|COM[1-9¹²³]|LPT[1-9¹²³])", re.I)

_META = ("CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), "
         "store_id TEXT NOT NULL, last_seen INTEGER NOT NULL) STRICT")
_WORKSPACES = ("CREATE TABLE workspaces (workspace TEXT PRIMARY KEY, "
               "epoch TEXT NOT NULL, retention_days INTEGER NOT NULL "
               "CHECK(retention_days BETWEEN 1 AND 90)) STRICT")
_TURNS = ("CREATE TABLE turns (workspace TEXT NOT NULL REFERENCES workspaces(workspace) ON DELETE CASCADE, "
          "conversation TEXT NOT NULL, turn_id TEXT NOT NULL, user TEXT NOT NULL, assistant TEXT NOT NULL, "
          "provider TEXT NOT NULL, model TEXT NOT NULL, digest TEXT NOT NULL, bytes INTEGER NOT NULL "
          "CHECK(bytes BETWEEN 1 AND 12288), created INTEGER NOT NULL, expires INTEGER NOT NULL "
          "CHECK(expires>created), PRIMARY KEY(workspace, conversation, turn_id)) STRICT")
_SCHEMAS = {"meta": _META, "workspaces": _WORKSPACES, "turns": _TURNS}


def _need(condition, reason):
    if not condition:
        raise MemoryDenied(reason)


def _matches(pattern, value):
    return type(value) is str and pattern.fullmatch(value) is not None


def _integer(value, lo, hi):
    return type(value) is int and lo <= value <= hi


def _encoded(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("utf-8", "strict")
    except (UnicodeError, TypeError, ValueError, RecursionError, OverflowError):
        raise MemoryDenied("invalid memory data") from None


def _size(text, maximum):
    _need(type(text) is str and "\0" not in text and bool(text.strip()),
          "nonempty valid text required")
    try:
        n = len(text.encode("utf-8", "strict"))
    except UnicodeError:
        raise MemoryDenied("invalid memory text encoding") from None
    _need(n <= maximum, "memory text exceeds limit")
    return n


def _unlinked(path, directory=False):
    try:
        st = path.lstat()
        _need(not stat.S_ISLNK(st.st_mode) and not
              (getattr(st, "st_file_attributes", 0) &
               getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)),
              "memory storage links are not allowed")
        if directory:
            _need(stat.S_ISDIR(st.st_mode), "invalid memory storage directory")
        else:
            _need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
                  st.st_size <= _MAX_DB_BYTES, "invalid or oversized memory storage file")
        return st
    except OSError:
        raise MemoryDenied("memory storage unavailable") from None


def _path(value):
    _need(isinstance(value, Path) and value.is_absolute() and
          value.name.lower().endswith(".sqlite"), "explicit absolute memory database path required")
    name=value.name
    _need(not any(ch in name for ch in ':<>"/\\|?*') and
          not any(ord(ch)<32 for ch in name) and
          not _DEVICE.fullmatch(name.split(".",1)[0].rstrip(" ")),
          "reserved memory storage name")
    try:
        parent = value.parent.resolve(strict=True)
        _need(os.path.normcase(str(parent)) == os.path.normcase(str(value.parent)),
              "canonical storage directory required")
        for p in (parent, *parent.parents):
            _unlinked(p, directory=True)
        return parent / value.name
    except OSError:
        raise MemoryDenied("memory storage directory unavailable") from None


def _check_storage(path):
    _path(path)
    _unlinked(path)
    for suffix in ("-journal", "-wal", "-shm"):
        p = Path(str(path) + suffix)
        if os.path.lexists(p):
            _need(suffix == "-journal", "unexpected memory journal mode")
            _unlinked(p)


def _connect(path, *, enrollment=False):
    _check_storage(path)
    try:
        c = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True,
                            timeout=5, isolation_level=None)
        c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA trusted_schema=OFF")
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA secure_delete=ON")
            c.execute("PRAGMA synchronous=FULL")
            c.execute("PRAGMA busy_timeout=5000")
            _need(c.execute("PRAGMA journal_mode").fetchone()[0] == "delete",
                  "unexpected memory journal mode")
            page = c.execute("PRAGMA page_size").fetchone()[0]
            _need(512 <= page <= 65536 and
                  c.execute("PRAGMA page_count").fetchone()[0] * page <= _MAX_DB_BYTES,
                  "memory database exceeds physical limit")
            _need(c.execute(f"PRAGMA max_page_count={_MAX_DB_BYTES // page}").fetchone()[0]
                  <= _MAX_DB_BYTES // page, "unable to enforce storage limit")
            return c
        except BaseException:
            c.close()
            raise
    except sqlite3.Error:
        raise MemoryDenied("memory database unavailable") from None


def _schema(c):
    entries = c.execute("SELECT type,name,sql FROM sqlite_master "
                        "WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()
    _need({r["name"]:r["sql"] for r in entries if r["type"]=="table"} == _SCHEMAS
          and len(entries)==len(_SCHEMAS)
          and c.execute("PRAGMA user_version").fetchone()[0]==_VERSION,
          "memory database schema mismatch")


def _now(clock):
    try:
        value = clock()
    except Exception:
        raise MemoryDenied("memory clock unavailable") from None
    _need(_integer(value, 0, _MAX_TIMESTAMP-90*86400), "invalid memory clock")
    return value


@dataclass(frozen=True)
class CompletedTurn:
    conversation_id: str
    turn_id: str
    user: str
    assistant: str
    provider: str
    model: str
    status: str


@dataclass(frozen=True)
class MemorySession:
    store_id: str
    workspace: str
    epoch: str


def _validated_turn(turn):
    _need(type(turn) is CompletedTurn and _matches(_ID, turn.conversation_id)
          and _matches(_ID, turn.turn_id) and turn.status == "complete"
          and turn.provider == "lm-studio-local" and _matches(_MODEL, turn.model),
          "only completed local text turns can be retained")
    n = _size(turn.user, _MAX_TEXT) + _size(turn.assistant, _MAX_TEXT)
    _need(n <= _MAX_PAIR, "combined memory text exceeds limit")
    return n


def _digest(workspace, turn):
    return hashlib.sha256(_encoded({
        "workspace":workspace, "conversationId":turn.conversation_id,
        "turnId":turn.turn_id, "user":turn.user, "assistant":turn.assistant,
        "provider":turn.provider, "model":turn.model, "status":"complete"
    })).hexdigest()


def _record(row,now,days):
    t = CompletedTurn(row["conversation"], row["turn_id"], row["user"],
                      row["assistant"], row["provider"], row["model"], "complete")
    n = _validated_turn(t)
    _need(_matches(_ID,row["workspace"]) and _matches(_HEX,row["digest"])
          and n == row["bytes"] and _digest(row["workspace"],t) == row["digest"]
          and _integer(row["created"],0,now)
          and _integer(days,1,90)
          and _integer(row["expires"],max(now+1,row["created"]+1),
                       min(_MAX_TIMESTAMP,row["created"]+days*86400)),
          "stored memory integrity mismatch")
    return {"source":{"kind":"completed-local-turn","conversationId":t.conversation_id,
                      "turnId":t.turn_id,"provider":t.provider,"model":t.model},
            "user":t.user,"assistant":t.assistant,"createdAt":row["created"],
            "expiresAt":row["expires"],"sha256":row["digest"],"untrustedData":True}


def _terms(value):
    return set(_WORD.findall(unicodedata.normalize("NFKC", value).casefold()))


def _query_terms(query):
    _size(query,_MAX_QUERY)
    terms = _terms(query)
    _need(1 <= len(terms) <= _MAX_TERMS, "memory query term limit exceeded")
    return terms


def _result_limits(limit,max_bytes):
    _need(_integer(limit,1,10) and _integer(max_bytes,1024,65536),
          "invalid retrieval budget")


def _bounded(items,limit,max_bytes):
    result={"items":[],"matched":len(items),"omitted":len(items),"untrustedData":True}
    for item in items:
        if len(result["items"]) == limit:
            break
        result["items"].append(item)
        result["omitted"]-=1
        if len(_encoded(result))>max_bytes:
            result["items"].pop()
            result["omitted"]+=1
    _need(len(_encoded(result))<=max_bytes,"retrieval budget exceeded")
    return result


class MemoryStore:
    """Explicitly enrolled store. No constructor creates or imports memory.

    The *_from_host entry points are intended for a trusted owner-facing
    controller, not for a model. Sessions are scoped application handles,
    not cryptographically authenticated identities or an OS sandbox.
    """

    def __init__(self,path,*,clock=None):
        self.path=_path(path)
        self._clock=clock if clock is not None else lambda:int(time.time())
        _need(callable(self._clock),"invalid memory clock")
        try:
            with closing(_connect(self.path)) as c:
                c.execute("BEGIN IMMEDIATE")
                _schema(c)
                self._store_id=self._meta(c)["store_id"]
                c.commit()
        except sqlite3.Error:
            raise MemoryDenied("memory database unavailable") from None

    @classmethod
    def enroll(cls,path,*,clock=None):
        """Explicit one-time owner enrollment; never replaces an existing file."""
        path=_path(path)
        clock=clock if clock is not None else lambda:int(time.time())
        now=_now(clock)
        _need(not any(os.path.lexists(Path(str(path)+suffix))
                      for suffix in ("","-journal","-wal","-shm")),
              "memory enrollment cannot replace existing storage")
        try:
            fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            os.close(fd)
            with closing(_connect(path,enrollment=True)) as c:
                c.execute("BEGIN IMMEDIATE")
                for ddl in _SCHEMAS.values():
                    c.execute(ddl)
                c.execute("PRAGMA user_version=1")
                c.execute("INSERT INTO meta VALUES (1,?,?)",(uuid.uuid4().hex,now))
                c.commit()
        except (OSError,sqlite3.Error):
            # Preserve partial enrollment for owner review; no automatic reset.
            raise MemoryDenied("memory enrollment failed") from None
        return cls(path,clock=clock)

    @staticmethod
    def _meta(c):
        rows=c.execute("SELECT id,store_id,last_seen FROM meta").fetchall()
        _need(len(rows)==1 and rows[0]["id"]==1 and _matches(_UUID,rows[0]["store_id"])
              and _integer(rows[0]["last_seen"],0,_MAX_TIMESTAMP),
              "invalid memory store metadata")
        return rows[0]

    @contextmanager
    def _transaction(self,*,erase=False):
        """Serialize mutations and expiry. Preserve observed clock on rejected calls.

        Owner erasure remains possible during clock rollback; no data-returning
        operation may proceed until the wall clock catches up.
        """
        try:
            with closing(_connect(self.path)) as c:
                c.execute("BEGIN IMMEDIATE")
                _schema(c)
                meta=self._meta(c)
                _need(meta["store_id"]==self._store_id,"memory store identity changed")
                if erase:
                    now=None
                else:
                    now=_now(self._clock)
                    _need(now>=meta["last_seen"],"clock rollback; memory access denied")
                    c.execute("UPDATE meta SET last_seen=? WHERE id=1",(now,))
                    c.execute("DELETE FROM turns WHERE expires<=?",(now,))
                c.execute("SAVEPOINT operation")
                try:
                    yield c,now
                except MemoryDenied:
                    c.execute("ROLLBACK TO operation")
                    c.execute("RELEASE operation")
                    c.commit()
                    raise
                else:
                    c.execute("RELEASE operation")
                    c.commit()
        except sqlite3.Error:
            raise MemoryDenied("memory database operation failed") from None

    @staticmethod
    def _workspace(workspace):
        _need(_matches(_ID,workspace),"invalid workspace identity")

    def _session(self,c,s):
        _need(type(s) is MemorySession and s.store_id==self._store_id
              and _matches(_ID,s.workspace) and _matches(_UUID,s.epoch),
              "invalid memory session")
        row=c.execute("SELECT epoch,retention_days FROM workspaces WHERE workspace=?",
                      (s.workspace,)).fetchone()
        _need(row is not None and row["epoch"]==s.epoch and
              _integer(row["retention_days"],1,90),
              "memory disabled or session revoked")
        return row["retention_days"]

    def enable_from_host(self,workspace,retention_days):
        self._workspace(workspace)
        _need(_integer(retention_days,1,90),"explicit retention of 1 to 90 days required")
        epoch=uuid.uuid4().hex
        with self._transaction() as (c,now):
            current=c.execute("SELECT 1 FROM workspaces WHERE workspace=?",(workspace,)).fetchone()
            if current is None:
                _need(c.execute("SELECT count(*) FROM workspaces").fetchone()[0]<_MAX_WORKSPACES,
                      "memory workspace quota reached")
                c.execute("INSERT INTO workspaces VALUES (?,?,?)",(workspace,epoch,retention_days))
            else:
                c.execute("UPDATE workspaces SET epoch=?,retention_days=? WHERE workspace=?",
                          (epoch,retention_days,workspace))
                c.execute("UPDATE turns SET expires=min(expires,created+?) WHERE workspace=?",
                          (retention_days*86400,workspace))
                c.execute("DELETE FROM turns WHERE workspace=? AND expires<=?",(workspace,now))
        return MemorySession(self._store_id,workspace,epoch)

    def open_session_from_host(self,workspace):
        self._workspace(workspace)
        epoch=uuid.uuid4().hex
        with self._transaction() as (c,_):
            _need(c.execute("UPDATE workspaces SET epoch=? WHERE workspace=?",
                           (epoch,workspace)).rowcount==1,"workspace memory not enabled")
        return MemorySession(self._store_id,workspace,epoch)

    def save_completed(self,s,turn,*,retain=False):
        _need(retain is True,"explicit per-turn retention approval required")
        n=_validated_turn(turn)
        with self._transaction() as (c,now):
            days=self._session(c,s)
            digest=_digest(s.workspace,turn)
            key=(s.workspace,turn.conversation_id,turn.turn_id)
            prior=c.execute("SELECT * FROM turns WHERE workspace=? AND conversation=? AND turn_id=?",
                            key).fetchone()
            if prior is not None:
                r=_record(prior,now,days)
                _need(prior["digest"]==digest,"memory source identity conflict")
                return r
            count,size=c.execute("SELECT count(*),coalesce(sum(bytes),0) FROM turns WHERE workspace=?",
                                 (s.workspace,)).fetchone()
            total=c.execute("SELECT coalesce(sum(bytes),0) FROM turns").fetchone()[0]
            _need(count<_MAX_TURNS and size+n<=_MAX_WORKSPACE_BYTES and
                  total+n<=_MAX_TOTAL_BYTES,"memory quota reached; erase explicitly")
            c.execute("INSERT INTO turns VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (*key,turn.user,turn.assistant,turn.provider,turn.model,digest,n,now,now+days*86400))
            return _record(c.execute("SELECT * FROM turns WHERE workspace=? AND conversation=? AND turn_id=?",
                                     key).fetchone(),now,days)

    @staticmethod
    def _records(c,workspace,now,days,conversation=None):
        sql="SELECT * FROM turns WHERE workspace=?"
        args=(workspace,)
        if conversation is not None:
            sql+=" AND conversation=?"
            args+=(conversation,)
        rows=c.execute(sql+" ORDER BY created,conversation,turn_id LIMIT ?",(*args,_MAX_TURNS+1)).fetchall()
        _need(len(rows)<=_MAX_TURNS and sum(r["bytes"] for r in rows)<=_MAX_WORKSPACE_BYTES,
              "stored workspace exceeds bounds")
        return [_record(r,now,days) for r in rows]

    def search(self,s,query,*,limit=5,max_bytes=32768):
        terms=_query_terms(query)
        _result_limits(limit,max_bytes)
        with self._transaction() as (c,now):
            days=self._session(c,s)
            records=self._records(c,s.workspace,now,days)
            scored=[]
            for r in records:
                hits=len(terms & _terms(r["user"]+" "+r["assistant"]))
                if hits:
                    scored.append({"score":hits,"record":r})
            scored.sort(key=lambda x:(-x["score"],-x["record"]["createdAt"],
                                      x["record"]["source"]["conversationId"],
                                      x["record"]["source"]["turnId"]))
            return _bounded(scored,limit,max_bytes)

    def history(self,s,conversation,*,limit=10,max_bytes=65536):
        _need(_matches(_ID,conversation),"invalid conversation identity")
        _result_limits(limit,max_bytes)
        with self._transaction() as (c,now):
            days=self._session(c,s)
            records=self._records(c,s.workspace,now,days,conversation)
            # Most recent first; explicit omission count prevents silent truncation.
            records.reverse()
            return _bounded(records,limit,max_bytes)

    def export_from_host(self,s,*,max_bytes=_MAX_EXPORT):
        _need(_integer(max_bytes,1024,_MAX_EXPORT),"invalid owner export budget")
        with self._transaction() as (c,now):
            days=self._session(c,s)
            rows=self._records(c,s.workspace,now,days)
            out=_encoded({"schemaVersion":1,"workspaceId":s.workspace,
                          "count":len(rows),"records":rows,"untrustedData":True})
            _need(len(out)<=max_bytes,"complete export exceeds budget")
            return out

    def delete_turn_from_host(self,s,conversation,turn_id):
        _need(_matches(_ID,conversation) and _matches(_ID,turn_id),"invalid memory source identity")
        with self._transaction(erase=True) as (c,_):
            self._session(c,s)
            return c.execute("DELETE FROM turns WHERE workspace=? AND conversation=? AND turn_id=?",
                             (s.workspace,conversation,turn_id)).rowcount==1

    def delete_conversation_from_host(self,s,conversation):
        _need(_matches(_ID,conversation),"invalid conversation identity")
        with self._transaction(erase=True) as (c,_):
            self._session(c,s)
            return c.execute("DELETE FROM turns WHERE workspace=? AND conversation=?",
                             (s.workspace,conversation)).rowcount

    def disable_session_and_clear_from_host(self,s):
        """Check the exact session and erase in one serialized transaction."""
        with self._transaction(erase=True) as (c,_):
            self._session(c,s)
            count=c.execute("DELETE FROM turns WHERE workspace=?",(s.workspace,)).rowcount
            c.execute("DELETE FROM workspaces WHERE workspace=?",(s.workspace,))
            return count

    def disable_and_clear_from_host(self,workspace):
        """Erase workspace records and invalidate all its sessions atomically."""
        self._workspace(workspace)
        with self._transaction(erase=True) as (c,_):
            count=c.execute("DELETE FROM turns WHERE workspace=?",(workspace,)).rowcount
            c.execute("DELETE FROM workspaces WHERE workspace=?",(workspace,))
            return count
