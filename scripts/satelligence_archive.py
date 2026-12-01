"""Local, indefinite conversation archive and explicitly saved facts.

This archive is independent of the opt-in 90-day enrolled memory store. Its
absolute local path must come from trusted host configuration. The database
is plaintext and protected by inherited Windows filesystem ACLs or restrictive
POSIX ownership and mode checks.

No network, model, or ingestion hooks are provided. A host should call
``save_turn`` only after a complete local turn has been accepted for archival.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import os
import re
import sqlite3
import stat
import time
import unicodedata
import uuid


class ArchiveError(RuntimeError):
    """Invalid request or unavailable archive, without leaking stored text."""


_DB_NAME = "archive.sqlite3"
_MAX_DB_BYTES = 1024 * 1024 * 1024
_MAX_TEXT_BYTES = 1024 * 1024
_MAX_ID_BYTES = 256
_MAX_QUERY_BYTES = 1024
_THREAD_PAGE_PAIRS = 256
_THREAD_PAGE_BYTES = 8 * 1024 * 1024
_MAX_MEMORY_RESULT_BYTES = 64 * 1024 * 1024
_MAX_MEMORIES = 100_000
_MAX_MESSAGES_PER_THREAD = 1_000_000
_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_STOP = frozenset("a an and are as at be been being but by can could did do does for from had has have he her hers him his how i if in into is it its me my of on or our ours she should so than that the their theirs them then there these they this those to too us was we were what when where which who why will with would you your yours".split())


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ArchiveError(message)


def _text(value: object, label: str, maximum: int = _MAX_TEXT_BYTES) -> str:
    _require(type(value) is str and bool(value.strip()) and "\x00" not in value,
             f"{label} must be nonempty text")
    try:
        size = len(value.encode("utf-8", "strict"))
    except UnicodeError:
        raise ArchiveError(f"{label} has invalid text encoding") from None
    _require(size <= maximum, f"{label} exceeds the {maximum}-byte limit")
    return value


def _id(value: object, label: str) -> str:
    value = _text(value, label, _MAX_ID_BYTES)
    _require(value == value.strip(), f"{label} cannot have surrounding whitespace")
    return value


def _safe_directory(path: Path) -> Path:
    _require(isinstance(path, Path) and path.is_absolute(),
             "archive directory must be an absolute Path from trusted host configuration")
    try:
        # Resolve existing ancestors while preserving a nonexistent final path.
        resolved = path.resolve(strict=False)
        _require(os.path.normcase(str(resolved)) == os.path.normcase(str(path)),
                 "archive directory must not use symlinks or reparse points")
        _require(os.path.normcase(str(resolved)) != os.path.normcase(str(Path(resolved.anchor))),
                 "archive directory cannot be a filesystem root")
        return resolved
    except (OSError, ValueError):
        raise ArchiveError("archive directory is unavailable") from None


def _directory(path: Path) -> None:
    try:
        if not path.exists():
            path.mkdir(parents=True, mode=0o700, exist_ok=True)
        st = path.lstat()
        _require(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode)
                 and not (getattr(st, "st_file_attributes", 0) & 0x400),
                 "archive directory must be a real directory")
        if os.name != "nt":
            _require(st.st_uid == os.getuid(), "archive directory must belong to the current user")
            _require(stat.S_IMODE(st.st_mode) & 0o077 == 0,
                     "archive directory permissions must be private to the current user")
    except ArchiveError:
        raise
    except OSError:
        raise ArchiveError("archive directory is unavailable") from None


def _db_file(path: Path) -> None:
    try:
        st = path.lstat()
        _require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1
                 and not (getattr(st, "st_file_attributes", 0) & 0x400)
                 and st.st_size <= _MAX_DB_BYTES,
                 "archive database is linked, invalid, or exceeds its storage limit")
        if os.name != "nt":
            _require(st.st_uid == os.getuid() and stat.S_IMODE(st.st_mode) & 0o077 == 0,
                     "archive database permissions must be private to the current user")
        for suffix in ("-journal", "-wal", "-shm"):
            sidecar = Path(str(path) + suffix)
            if os.path.lexists(sidecar):
                side = sidecar.lstat()
                _require(stat.S_ISREG(side.st_mode) and side.st_nlink == 1
                         and not (getattr(side, "st_file_attributes", 0) & 0x400),
                         "archive database sidecar is invalid")
    except ArchiveError:
        raise
    except OSError:
        raise ArchiveError("archive database is unavailable") from None


class Archive:
    """Thread-safe, host-owned SQLite archive with no age-based eviction.

    Construction validates the configured location but does not create a
    database. Each operation opens a short-lived connection and serializes
    writes through SQLite transactions, so separate processes can share it.
    """

    def __init__(self, directory: Path):
        self.directory = _safe_directory(directory)
        self.path = self.directory / _DB_NAME

    def _connect(self) -> sqlite3.Connection:
        _directory(self.directory)
        if not os.path.lexists(self.path):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
            except FileExistsError:
                pass
            except OSError:
                raise ArchiveError("archive database could not be created") from None
        _db_file(self.path)
        try:
            connection = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True,
                                         timeout=10, isolation_level=None)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA trusted_schema=OFF")
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA synchronous=FULL")
            connection.execute("PRAGMA busy_timeout=10000")
            _require(connection.execute("PRAGMA journal_mode").fetchone()[0] == "delete",
                     "archive database journal mode is invalid")
            page = connection.execute("PRAGMA page_size").fetchone()[0]
            _require(connection.execute("PRAGMA page_count").fetchone()[0] * page <= _MAX_DB_BYTES,
                     "archive database exceeds its storage limit")
            connection.execute(f"PRAGMA max_page_count={_MAX_DB_BYTES // page}")
            self._schema(connection)
            return connection
        except ArchiveError:
            try:
                connection.close()
            except (UnboundLocalError, sqlite3.Error):
                pass
            raise
        except sqlite3.Error:
            try:
                connection.close()
            except (UnboundLocalError, sqlite3.Error):
                pass
            raise ArchiveError("archive database operation failed") from None

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            yield connection
        except sqlite3.Error:
            raise ArchiveError("archive database operation failed") from None
        finally:
            connection.close()

    @staticmethod
    def _schema(c: sqlite3.Connection) -> None:
        c.execute("BEGIN IMMEDIATE")
        try:
            version = c.execute("PRAGMA user_version").fetchone()[0]
            objects = c.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
            if version == 0 and not objects:
                c.execute("CREATE TABLE threads (thread_id TEXT PRIMARY KEY, title TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL)")
                c.execute("CREATE TABLE messages (thread_id TEXT NOT NULL REFERENCES threads(thread_id) ON DELETE CASCADE, turn_id TEXT NOT NULL, ordinal INTEGER NOT NULL, role TEXT NOT NULL CHECK(role IN ('user','assistant')), content TEXT NOT NULL, generated INTEGER NOT NULL CHECK(generated IN (0,1)), created REAL NOT NULL, PRIMARY KEY(thread_id,turn_id,role), UNIQUE(thread_id,ordinal))")
                c.execute("CREATE INDEX messages_thread_order ON messages(thread_id,ordinal)")
                c.execute("CREATE TABLE memories (memory_id TEXT PRIMARY KEY, normalized TEXT NOT NULL UNIQUE, text TEXT NOT NULL, created REAL NOT NULL)")
                c.execute("CREATE INDEX memories_created ON memories(created DESC)")
                c.execute("PRAGMA user_version=1")
            else:
                expected = {("table", "threads"), ("table", "messages"),
                            ("index", "messages_thread_order"), ("table", "memories"),
                            ("index", "memories_created")}
                _require(version == 1 and {(r["type"], r["name"]) for r in objects} == expected,
                         "archive database schema mismatch")
            c.commit()
        except BaseException:
            c.rollback()
            raise

    @staticmethod
    def _stamp() -> float:
        # Wall time is only for ordering; it never expires archive rows.
        return time.time()

    def save_turn(self, thread_id: str, turn_id: str, user: str, assistant: str,
                  *, generated: bool = False, explicit_memory: str | None = None) -> bool:
        """Append one immutable pair; return False for an identical replay.

        ``explicit_memory`` is reserved for a user-authored, explicitly parsed
        remember command. It is written atomically with a new turn only, so a
        replay cannot recreate a fact that was explicitly forgotten later.
        """
        thread_id = _id(thread_id, "thread_id")
        turn_id = _id(turn_id, "turn_id")
        user = _text(user, "user message")
        assistant = _text(assistant, "assistant message")
        _require(type(generated) is bool, "generated must be a boolean")
        if explicit_memory is not None:
            explicit_memory = _text(explicit_memory, "saved memory")
            _require(not generated,
                     "generated prompts cannot create explicitly saved memories")
        memory_normalized = (_normalize(explicit_memory)
                             if explicit_memory is not None else None)
        now = self._stamp()
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                latest = c.execute("SELECT max(updated) FROM threads").fetchone()[0]
                if latest is not None:
                    now = max(now, latest + 0.000001)
                prior = c.execute("SELECT role,content,generated FROM messages WHERE thread_id=? AND turn_id=? ORDER BY role",
                                  (thread_id, turn_id)).fetchall()
                if prior:
                    _require(len(prior) == 2 and prior[0]["role"] == "assistant"
                             and prior[1]["role"] == "user", "stored turn identity is corrupt")
                    _require(prior[0]["content"] == assistant
                             and prior[0]["generated"] == 0
                             and prior[1]["content"] == user
                             and prior[1]["generated"] == int(generated),
                             "turn ID already exists with different content")
                    c.commit()
                    return False
                thread = c.execute("SELECT title FROM threads WHERE thread_id=?", (thread_id,)).fetchone()
                if thread is None:
                    title = " ".join(user.split())[:160] or "Untitled conversation"
                    c.execute("INSERT INTO threads VALUES (?,?,?,?)", (thread_id, title, now, now))
                    ordinal = 0
                else:
                    ordinal = c.execute("SELECT coalesce(max(ordinal),-1)+1 FROM messages WHERE thread_id=?",
                                        (thread_id,)).fetchone()[0]
                _require(ordinal + 2 <= _MAX_MESSAGES_PER_THREAD,
                         "thread message limit reached; archive data was not changed")
                c.execute("INSERT INTO messages VALUES (?,?,?,?,?,?,?)",
                          (thread_id, turn_id, ordinal, "user", user, int(generated), now))
                c.execute("INSERT INTO messages VALUES (?,?,?,?,?,?,?)",
                          (thread_id, turn_id, ordinal + 1, "assistant", assistant, 0, now))
                if memory_normalized is not None:
                    self._remember_in_transaction(c, explicit_memory, memory_normalized, now)
                c.execute("UPDATE threads SET updated=max(updated,?) WHERE thread_id=?",
                          (now, thread_id))
                c.commit()
                return True
            except BaseException:
                c.rollback()
                raise

    def list_threads(self, query: str = "") -> list[dict]:
        """List threads newest first; nonempty queries search all message text."""
        if query != "":
            query = _text(query, "query", _MAX_QUERY_BYTES)
        needle = unicodedata.normalize("NFKC", query).casefold().strip()
        with self._connection() as c:
            c.execute("BEGIN")
            threads = c.execute("SELECT thread_id,title,updated FROM threads ORDER BY updated DESC,thread_id")
            result = []
            for row in threads:
                if needle:
                    found = unicodedata.normalize("NFKC", row["title"]).casefold()
                    if needle not in found:
                        messages = c.execute("SELECT content FROM messages WHERE thread_id=?",
                                             (row["thread_id"],))
                        if not any(needle in unicodedata.normalize("NFKC", m["content"]).casefold()
                                   for m in messages):
                            continue
                result.append({"id": row["thread_id"], "title": row["title"],
                               "updated": row["updated"]})
            c.commit()
            return result

    def thread(self, thread_id: str, *, before: int | None = None) -> dict:
        """Read a bounded chronological page; ``before`` pages into older turns.

        The returned ``before`` is a positive even message ordinal for the
        preceding page, or ``None`` when this is the oldest page. A byte cap
        can make a page shorter than the pair count, but never splits a turn.
        """
        thread_id = _id(thread_id, "thread_id")
        if before is not None:
            _require(type(before) is int and 0 < before <= 2**63 - 1 and before % 2 == 0,
                     "before must be a positive pair-boundary message ordinal")
        with self._connection() as c:
            c.execute("BEGIN")
            row = c.execute("SELECT title FROM threads WHERE thread_id=?", (thread_id,)).fetchone()
            if row is None:
                raise ArchiveError("archive thread was not found")
            if before is None:
                latest = c.execute("SELECT max(ordinal)+1 FROM messages WHERE thread_id=?",
                                    (thread_id,)).fetchone()[0]
                boundary = latest if latest is not None else 0
            else:
                boundary = before
            cursor = c.execute("SELECT ordinal,role,content,generated FROM messages WHERE thread_id=? AND ordinal<? ORDER BY ordinal DESC LIMIT ?",
                               (thread_id, boundary, _THREAD_PAGE_PAIRS * 2))
            messages = []
            size = 0
            page_rows = []
            while True:
                pair = (cursor.fetchone(), cursor.fetchone())
                if pair[0] is None or pair[1] is None:
                    break
                _require(pair[0]["role"] == "assistant" and pair[1]["role"] == "user"
                         and pair[0]["ordinal"] == pair[1]["ordinal"] + 1
                         and pair[1]["ordinal"] % 2 == 0,
                         "archive thread pair integrity mismatch")
                pair_size = sum(len(message["content"].encode("utf-8")) for message in pair)
                if page_rows and size + pair_size > _THREAD_PAGE_BYTES:
                    break
                _require(pair_size <= _THREAD_PAGE_BYTES,
                         "one turn exceeds the thread page byte limit")
                size += pair_size
                page_rows.extend(pair)
                if len(page_rows) >= _THREAD_PAGE_PAIRS * 2:
                    break
            for message in reversed(page_rows):
                item = {"role": message["role"], "content": message["content"]}
                if message["generated"]:
                    item["generated"] = True
                messages.append(item)
            if page_rows:
                first_ordinal = min(message["ordinal"] for message in page_rows)
                has_older = c.execute("SELECT 1 FROM messages WHERE thread_id=? AND ordinal<? LIMIT 1",
                                      (thread_id, first_ordinal)).fetchone() is not None
                next_before = first_ordinal if has_older else None
            else:
                next_before = None
            result = {"id": thread_id, "title": row["title"], "messages": messages,
                      "before": next_before}
            c.commit()
            return result

    def forget_thread(self, thread_id: str) -> bool:
        thread_id = _id(thread_id, "thread_id")
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                deleted = c.execute("DELETE FROM threads WHERE thread_id=?", (thread_id,)).rowcount == 1
                c.commit()
                return deleted
            except BaseException:
                c.rollback()
                raise

    def remember(self, text: str) -> dict:
        """Explicitly save one user-provided fact; never promote assistant text."""
        text = _text(text, "saved memory")
        normalized = _normalize(text)
        _require(len(normalized.encode("utf-8")) <= _MAX_TEXT_BYTES,
                 "saved memory exceeds the storage limit")
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                memory_id = self._remember_in_transaction(c, text, normalized, self._stamp())
                stored = c.execute("SELECT text FROM memories WHERE memory_id=?", (memory_id,)).fetchone()
                result = {"id": memory_id, "text": stored["text"]}
                c.commit()
                return result
            except BaseException:
                c.rollback()
                raise

    @staticmethod
    def _remember_in_transaction(c: sqlite3.Connection, text: str,
                                 normalized: str, now: float) -> str:
        existing = c.execute("SELECT memory_id FROM memories WHERE normalized=?",
                             (normalized,)).fetchone()
        if existing:
            return existing["memory_id"]
        _require(c.execute("SELECT count(*) FROM memories").fetchone()[0] < _MAX_MEMORIES,
                 "saved memory limit reached; archive data was not changed")
        memory_id = uuid.uuid4().hex
        c.execute("INSERT INTO memories VALUES (?,?,?,?)",
                  (memory_id, normalized, text, now))
        return memory_id

    def memories(self) -> list[dict]:
        with self._connection() as c:
            rows = c.execute("SELECT memory_id,text FROM memories ORDER BY created DESC,memory_id")
            result = []
            size = 0
            for row in rows:
                size += len(row["text"].encode("utf-8"))
                _require(size <= _MAX_MEMORY_RESULT_BYTES,
                         "saved memories exceed the listing size limit; none were omitted")
                result.append({"id": row["memory_id"], "text": row["text"]})
            return result

    def forget_memory(self, memory_id: str) -> bool:
        memory_id = _id(memory_id, "memory_id")
        with self._connection() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                deleted = c.execute("DELETE FROM memories WHERE memory_id=?", (memory_id,)).rowcount == 1
                c.commit()
                return deleted
            except BaseException:
                c.rollback()
                raise

    def recall(self, query: str, *, exclude_thread: str | None = None) -> list[str]:
        """Lexically retrieve saved facts and user-authored archive content.

        Generated assistant responses are deliberately excluded, preventing a
        speculative answer from becoming evidence in later recall. Saved facts
        are explicitly user-authored through ``remember``.
        """
        _require(type(query) is str and "\x00" not in query, "query must be text")
        try:
            query_size = len(query.encode("utf-8", "strict"))
        except UnicodeError:
            raise ArchiveError("query has invalid text encoding") from None
        _require(query_size <= _MAX_QUERY_BYTES, "query exceeds the retrieval limit")
        if exclude_thread is not None:
            exclude_thread = _id(exclude_thread, "exclude_thread")
        terms = _terms(query) - _STOP
        with self._connection() as c:
            c.execute("BEGIN")
            candidates: list[tuple[float, int, str, str, int]] = []
            candidate_bytes = 0
            now = self._stamp()

            def offer(score: float, kind: int, text: str) -> None:
                nonlocal candidate_bytes
                encoded = len(text.encode("utf-8"))
                if encoded > 16 * 1024:
                    return
                key = _normalize(text)
                candidate = (score, kind, text, key, encoded)
                for index, prior in enumerate(candidates):
                    if prior[3] == key:
                        if (-score, kind, text) < (-prior[0], prior[1], prior[2]):
                            candidate_bytes -= prior[4]
                            candidates.pop(index)
                            break
                        return
                candidates.append(candidate)
                candidates.sort(key=lambda item: (-item[0], item[1], item[2]))
                candidate_bytes += encoded
                while (len(candidates) > 10 or candidate_bytes > 16 * 1024) and candidates:
                    removed = candidates.pop()
                    candidate_bytes -= removed[4]

            facts = c.execute("SELECT text,created FROM memories ORDER BY created DESC,memory_id")
            for row in facts:
                fact_terms = _terms(row["text"])
                score = _score(query, terms, row["text"], fact_terms)
                # Generic requests can still recover a modest number of recent
                # explicitly saved facts, but never a large unranked dump.
                if score or not terms:
                    offer(score + 0.05 / (1 + max(0.0, now-row["created"]) / 86400),
                          0, row["text"])
            rows = c.execute("SELECT m.content,m.created FROM messages m JOIN threads t USING(thread_id) WHERE m.role='user' AND m.generated=0 AND (? IS NULL OR m.thread_id<>?) ORDER BY m.created DESC,m.ordinal DESC",
                             (exclude_thread, exclude_thread))
            for row in rows:
                user_terms = _terms(row["content"])
                score = _score(query, terms, row["content"], user_terms)
                if score:
                    offer(score + 0.02 / (1 + max(0.0, now-row["created"]) / 86400),
                          1, row["content"])
            result = [item[2] for item in candidates]
            c.commit()
            return result


def _terms(value: str) -> set[str]:
    return set(_WORD.findall(unicodedata.normalize("NFKC", value).casefold()))


def _normalize(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _score(query: str, query_terms: set[str], text: str, text_terms: set[str]) -> float:
    if not query_terms:
        return 0.0
    overlap = query_terms & text_terms
    if not overlap:
        return 0.0
    # Balanced term coverage with a modest exact phrase bonus.
    coverage = len(overlap) / len(query_terms)
    score = coverage + min(len(overlap), 4) * 0.1
    q = _normalize(query)
    normalized_text = _normalize(text)
    if q and q in normalized_text:
        score += 0.3
    return score
