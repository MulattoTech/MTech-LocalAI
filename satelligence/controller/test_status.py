"""Real SQLite/CLI regressions for inspection without controller mutation."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import satelligence_controller as sc


def stored_task(task_id="blocked-task", status="blocked_isolation"):
    return {
        "spec": {"id": task_id, "objective": "Private task details"},
        "status": status,
        "attempts": [{"strategy": "original", "conversation_id": "saved-conversation"}],
        "deadline": 1234567890,
        "failures": {"isolation": 1},
        "progress_state": {"receipts": [{"digest": "retained-receipt"}]},
    }


def expected_summary(task_id="blocked-task", status="blocked_isolation"):
    return {
        "status": status, "branch": None, "head": None, "commit": None,
        "conversation_id": None, "usage_total": None, "last_error": None,
        "id": task_id, "attempts": 1,
    }


@contextlib.contextmanager
def native_lock(path):
    """Probe ownership without reading a Windows mandatory-locked byte."""
    with path.open("r+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = Path(self.temp.name) / "state"

    def database(self, records=(), *, wal=False):
        self.state.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.state / "tasks.sqlite3")
        self.addCleanup(db.close)
        if wal:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone()[0], "wal")
        db.executescript(
            "CREATE TABLE tasks (id TEXT PRIMARY KEY, value TEXT NOT NULL);"
            "CREATE TABLE events (conversation TEXT, id TEXT, value TEXT NOT NULL, PRIMARY KEY(conversation,id));"
            "CREATE TABLE journal (seq INTEGER PRIMARY KEY AUTOINCREMENT, task TEXT, at TEXT, kind TEXT, value TEXT);"
        )
        for task in records:
            db.execute("INSERT INTO tasks VALUES (?, ?)", (task["spec"]["id"], json.dumps(task)))
        db.commit()
        return db

    def run_status(self):
        return subprocess.run(
            [sys.executable, "-B", str(Path(sc.__file__).resolve()), "--state", str(self.state), "status"],
            capture_output=True, text=True, timeout=12,
        )

    def snapshot(self, *, exclude=()):
        return {str(p.relative_to(self.state)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.state.rglob("*") if p.is_file() and str(p.relative_to(self.state)) not in exclude}

    def assert_error(self, result, code):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        error = json.loads(result.stderr)
        self.assertEqual(set(error), {"error", "code"})
        self.assertEqual(error["code"], code)
        self.assertLess(len(error["error"]), 300)
        self.assertNotIn("private-record-secret", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_missing_state_is_not_created(self):
        result = self.run_status()
        self.assertFalse(self.state.exists(), "Status created a missing authoritative state directory")
        self.assert_error(result, "status_missing")

    def test_missing_database_preserves_existing_directory(self):
        self.state.mkdir()
        (self.state / "retained.txt").write_text("Preserve this evidence", encoding="utf-8")
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(self.snapshot(), before)
        self.assert_error(result, "status_missing")

    def test_nonfile_database_is_rejected_without_changes(self):
        (self.state / "tasks.sqlite3").mkdir(parents=True)
        result = self.run_status()
        self.assertEqual(list(self.state.iterdir()), [self.state / "tasks.sqlite3"])
        self.assert_error(result, "status_missing")

    def test_existing_empty_queue_is_successful_and_unchanged(self):
        self.database().close()
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])
        self.assertEqual(self.snapshot(), before)

    def test_summary_contract_and_insertion_order_are_preserved(self):
        first = stored_task("z-last-alphabetically")
        first.update(branch="satelligence/example", head="a" * 40, commit="b" * 40,
                     conversation_id="saved-conversation", usage_total={"requests": 3, "tokens": 41},
                     last_error={"code": "isolation", "detail": "Saved failure"})
        first["attempts"].append({"strategy": "second"})
        second = stored_task("a-first-alphabetically", "complete")
        self.database([first, second]).close()
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = expected_summary("z-last-alphabetically")
        expected.update(branch="satelligence/example", head="a" * 40, commit="b" * 40,
                        conversation_id="saved-conversation", usage_total={"requests": 3, "tokens": 41},
                        last_error={"code": "isolation", "detail": "Saved failure"}, attempts=2)
        self.assertEqual(json.loads(result.stdout), [expected, expected_summary("a-first-alphabetically", "complete")])
        self.assertNotIn("Private task details", result.stdout)
        self.assertEqual(self.snapshot(), before)

    def test_terminal_records_and_other_tables_remain_byte_identical(self):
        db = self.database([stored_task(), stored_task("earlier-task", "blocked_progress_repeated")])
        db.execute("INSERT INTO events VALUES ('saved-conversation', 'event-1', 'retained-event')")
        db.execute("INSERT INTO journal(task, at, kind, value) VALUES ('blocked-task', 'old', 'failure', 'retained-budget')")
        db.commit()
        db.close()
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [expected_summary(), expected_summary("earlier-task", "blocked_progress_repeated")])
        self.assertEqual(self.snapshot(), before)

    def test_status_does_not_compete_for_controller_ownership(self):
        self.database([stored_task()]).close()
        lock = self.state / "controller.lock"
        lock.write_bytes(b"0")
        before = self.snapshot()
        evidence_before = {name: digest for name, digest in before.items() if name != "controller.lock"}
        with sc.single_worker(self.state):
            result = self.run_status()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), [expected_summary()])
            # Windows denies reads of the locked byte, even from this process.
            # Compare evidence now, then compare the lock bytes after release.
            self.assertEqual(self.snapshot(exclude={"controller.lock"}), evidence_before)
            with self.assertRaises(OSError):
                with native_lock(lock):
                    self.fail("Status released the existing controller's lock")
        with native_lock(lock):
            pass  # Reacquisition proves the failed probe left no leaked lock.
        self.assertEqual(self.snapshot(), before)

    def test_wal_snapshot_sees_committed_rows_and_excludes_pending_write(self):
        db = self.database([stored_task("committed-task", "queued")], wal=True)
        committed = stored_task("committed-task", "blocked_progress_repeated")
        committed_json = json.dumps(committed)
        db.execute("UPDATE tasks SET value=? WHERE id='committed-task'", (committed_json,))
        db.commit()
        wal = self.state / "tasks.sqlite3-wal"
        self.assertGreater(wal.stat().st_size, 0)
        before = {(self.state / "tasks.sqlite3").name: (self.state / "tasks.sqlite3").read_bytes(), wal.name: wal.read_bytes()}
        db.execute("INSERT INTO tasks VALUES (?, ?)", ("pending-task", json.dumps(stored_task("pending-task"))))
        try:
            result = self.run_status()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), [expected_summary("committed-task", "blocked_progress_repeated")])
            self.assertTrue(db.in_transaction)
            self.assertEqual({name: (self.state / name).read_bytes() for name in before}, before)
        finally:
            db.rollback()
        self.assertEqual(db.execute("SELECT value FROM tasks").fetchall(), [(committed_json,)])

    def test_uri_reserved_and_unicode_path(self):
        self.state = Path(self.temp.name) / ("state # 100% caf\u00e9" + ("?" if os.name != "nt" else ""))
        self.database([stored_task()]).close()
        result = self.run_status()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [expected_summary()])

    def test_corrupt_database_has_bounded_error_and_is_not_repaired(self):
        self.state.mkdir()
        (self.state / "tasks.sqlite3").write_bytes(b"private-record-secret: not a SQLite database")
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(self.snapshot(), before)
        self.assert_error(result, "status_database")

    def test_empty_database_file_is_not_initialized(self):
        self.state.mkdir()
        (self.state / "tasks.sqlite3").touch()
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(self.snapshot(), before)
        self.assert_error(result, "status_database")

    def test_missing_task_schema_is_not_created(self):
        self.state.mkdir()
        with contextlib.closing(sqlite3.connect(self.state / "tasks.sqlite3")) as db:
            db.execute("CREATE TABLE evidence(value TEXT)")
            db.commit()
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(self.snapshot(), before)
        self.assert_error(result, "status_database")

    def test_incompatible_task_schema_is_not_migrated(self):
        self.state.mkdir()
        with contextlib.closing(sqlite3.connect(self.state / "tasks.sqlite3")) as db:
            db.execute("CREATE TABLE tasks(private_record_secret TEXT)")
            db.commit()
        before = self.snapshot()
        result = self.run_status()
        self.assertEqual(self.snapshot(), before)
        self.assert_error(result, "status_database")

    def test_invalid_task_records_have_no_partial_output_or_private_error(self):
        db = self.database([stored_task()])
        db.close()
        invalid = [
            "private-record-secret: invalid JSON", "null", "[]", "{}",
            json.dumps({"spec": None, "attempts": []}),
            json.dumps({"spec": {"id": "different-id"}, "attempts": []}),
            json.dumps({"spec": {"id": "invalid-task"}, "attempts": "private-record-secret"}),
            json.dumps({"spec": {"id": "invalid-task"}, "attempts": None}),
        ]
        for raw in invalid:
            with self.subTest(record=raw[:35]):
                with contextlib.closing(sqlite3.connect(self.state / "tasks.sqlite3")) as writer:
                    writer.execute("INSERT OR REPLACE INTO tasks VALUES ('invalid-task', ?)", (raw,))
                    writer.commit()
                before = self.snapshot()
                result = self.run_status()
                self.assertEqual(self.snapshot(), before)
                self.assert_error(result, "status_record")

    def test_status_does_not_construct_writer_or_runtime_interfaces(self):
        self.database([stored_task()]).close()
        output = io.StringIO()
        with mock.patch.object(sc, "Store", side_effect=AssertionError("Writer store used")), \
             mock.patch.object(sc, "single_worker", side_effect=AssertionError("Writer lock used")), \
             mock.patch.object(sc, "Docker", side_effect=AssertionError("Docker used")), \
             mock.patch.object(sc, "Canvas", side_effect=AssertionError("Canvas used")), \
             contextlib.redirect_stdout(output):
            self.assertEqual(sc.main(["--state", str(self.state), "status"]), 0)
        self.assertEqual(json.loads(output.getvalue()), [expected_summary()])


if __name__ == "__main__":
    unittest.main(verbosity=2)
