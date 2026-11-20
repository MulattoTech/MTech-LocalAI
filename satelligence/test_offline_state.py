"""Private-content canaries and real files for the offline admission projection."""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock

import offline_admission_state as state


PRIVATE = "offline-state-private-canary-5ab9"
MEMBERS = (
    "settings.json", "automations.db", "automations.db-wal",
    "automations.db-shm", "automations.db-journal",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(directory, *, exclude=()):
    """Hash fixture evidence without following links or traversing directories."""
    result = {}
    for path in Path(directory).iterdir():
        if path.name in exclude:
            continue
        info = path.lstat()
        if stat.S_ISREG(info.st_mode):
            result[path.name] = ("file", digest(path.read_bytes()), info.st_nlink)
        elif stat.S_ISLNK(info.st_mode):
            result[path.name] = ("symlink", os.readlink(path))
        else:
            result[path.name] = ("other", stat.S_IFMT(info.st_mode))
    return result


class SnapshotFixture:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir()
        self.capture = {
            "schema_version": 1,
            "capture_complete": True,
            "container_stable": True,
            "source_contract": {
                "id": "unreviewed-synthetic-source",
                "matched": False,
                "fingerprint_sha256": None,
            },
            "files": {name: {"state": "absent"} for name in MEMBERS},
            "projection_scope": ["settings", "automation"],
        }
        self.save()

    def save(self):
        (self.root / "capture.json").write_text(
            json.dumps(self.capture), encoding="utf-8",
        )

    def put(self, name, data):
        (self.root / name).write_bytes(data)
        self.capture["files"][name] = {
            "state": "present", "size": len(data), "sha256": digest(data),
        }
        self.save()


class ProjectionAssertions:
    def safe_report(self, root):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            report = state.inspect_snapshot(root)
        serialized = json.dumps(report)
        self.assertNotIn(PRIVATE, serialized + output.getvalue() + errors.getvalue())
        self.assertNotIn(str(root), serialized)
        self.assertNotIn("Traceback", serialized + errors.getvalue())
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(errors.getvalue(), "")
        self.assertEqual(report["admission"], "BLOCKED")
        self.assertEqual(report["capture_evidence"], "caller_supplied_not_runtime_attested")
        for name in ("conversations", "retention", "accounting"):
            self.assertEqual(report["components"][name]["status"], "unknown")
        return report

    def unknown_applications(self, report):
        for name in ("settings", "automation"):
            self.assertEqual(report["components"][name]["status"], "unknown")
            self.assertEqual(report["components"][name]["counts"], {})


class SnapshotIntegrityTests(ProjectionAssertions, unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="admission-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.fixture = SnapshotFixture(self.base / PRIVATE)

    def unchanged_report(self):
        before = fingerprint(self.fixture.root)
        report = self.safe_report(self.fixture.root)
        self.assertEqual(fingerprint(self.fixture.root), before)
        return report

    def test_missing_snapshot_is_not_created_or_treated_as_empty(self):
        missing = self.base / "not-created"
        report = self.safe_report(missing)
        self.assertFalse(missing.exists())
        self.assertFalse(report["file_integrity_verified"])
        self.unknown_applications(report)

    def test_missing_capture_is_not_synthesized(self):
        (self.fixture.root / "capture.json").unlink()
        report = self.unchanged_report()
        self.assertFalse(report["file_integrity_verified"])
        self.unknown_applications(report)

    def test_integrity_of_unknown_source_is_not_schema_or_runtime_attestation(self):
        self.fixture.put("settings.json", json.dumps({
            "api_key": PRIVATE, "prompt": PRIVATE, "base_url": "https://" + PRIVATE,
        }).encode())
        report = self.unchanged_report()
        self.assertTrue(report["file_integrity_verified"])
        self.assertFalse(report["source_contract_supported"])
        self.unknown_applications(report)

    def test_incomplete_or_unstable_capture_never_projects_safe_counts(self):
        for field in ("capture_complete", "container_stable"):
            with self.subTest(field=field):
                self.fixture.capture[field] = False
                self.fixture.save()
                report = self.unchanged_report()
                self.unknown_applications(report)
                self.fixture.capture[field] = True

    def test_manifest_types_scope_and_names_are_strict(self):
        initial = json.loads(json.dumps(self.fixture.capture))
        variants = [
            {"schema_version": True},
            {"capture_complete": "true"},
            {"container_stable": 1},
            {"projection_scope": ["settings", "settings"]},
            {"projection_scope": ["conversations"]},
            {"projection_scope": PRIVATE},
            {"source_contract": PRIVATE},
            {"extra": PRIVATE},
        ]
        for mutation in variants:
            with self.subTest(field=next(iter(mutation))):
                self.fixture.capture = {**initial, **mutation}
                self.fixture.save()
                report = self.unchanged_report()
                self.assertFalse(report["file_integrity_verified"])
                self.unknown_applications(report)
        self.fixture.capture = initial
        self.fixture.capture["files"]["../" + PRIVATE] = {"state": "absent"}
        self.fixture.save()
        self.assertFalse(self.unchanged_report()["file_integrity_verified"])

    def test_duplicate_json_fields_do_not_override_an_unsafe_capture(self):
        body = json.dumps(self.fixture.capture)
        body = body.replace('"capture_complete": true',
                            '"capture_complete": false, "capture_complete": true')
        (self.fixture.root / "capture.json").write_text(body, encoding="utf-8")
        report = self.unchanged_report()
        self.assertFalse(report["file_integrity_verified"])
        self.unknown_applications(report)

    def test_source_contract_claim_has_strict_field_types_and_hash_shape(self):
        initial = dict(self.fixture.capture["source_contract"])
        variants = (
            {"id": True}, {"matched": 1}, {"matched": "false"},
            {"matched": True, "fingerprint_sha256": None},
            {"fingerprint_sha256": "A" * 64},
            {"fingerprint_sha256": PRIVATE}, {"extra": PRIVATE},
        )
        for mutation in variants:
            with self.subTest(field=next(iter(mutation))):
                self.fixture.capture["source_contract"] = {**initial, **mutation}
                self.fixture.save()
                report = self.unchanged_report()
                self.assertFalse(report["file_integrity_verified"])
                self.unknown_applications(report)

    def test_member_hash_and_size_mismatches_are_not_projected(self):
        self.fixture.put("settings.json", b'{"key":"' + PRIVATE.encode() + b'"}')
        initial = dict(self.fixture.capture["files"]["settings.json"])
        for mutation in ({"sha256": "0" * 64}, {"size": 1}, {"size": True}):
            with self.subTest(field=next(iter(mutation))):
                self.fixture.capture["files"]["settings.json"] = {**initial, **mutation}
                self.fixture.save()
                report = self.unchanged_report()
                self.assertFalse(report["file_integrity_verified"])
                self.unknown_applications(report)

    def test_present_missing_absent_present_and_unknown_present_are_inconsistent(self):
        self.fixture.put("settings.json", PRIVATE.encode())
        payload = (self.fixture.root / "settings.json").read_bytes()
        (self.fixture.root / "settings.json").unlink()
        self.assertFalse(self.unchanged_report()["file_integrity_verified"])
        for claimed_state in ("absent", "unknown"):
            with self.subTest(claimed_state=claimed_state):
                (self.fixture.root / "settings.json").write_bytes(payload)
                self.fixture.capture["files"]["settings.json"] = {"state": claimed_state}
                self.fixture.save()
                self.assertFalse(self.unchanged_report()["file_integrity_verified"])

    def test_extra_snapshot_member_is_rejected_and_preserved(self):
        (self.fixture.root / PRIVATE).write_text(PRIVATE, encoding="utf-8")
        report = self.unchanged_report()
        self.assertFalse(report["file_integrity_verified"])
        self.unknown_applications(report)

    def test_directory_cannot_stand_in_for_a_regular_evidence_file(self):
        self.fixture.put("settings.json", b"{}")
        (self.fixture.root / "settings.json").unlink()
        (self.fixture.root / "settings.json").mkdir()
        self.assertFalse(self.unchanged_report()["file_integrity_verified"])

    def test_hardlinked_evidence_is_rejected_without_changing_either_name(self):
        outside = self.base / "outside"
        outside.write_bytes(PRIVATE.encode())
        target = self.fixture.root / "settings.json"
        try:
            os.link(outside, target)
        except OSError as error:
            self.skipTest("Hard links unavailable in the fixture filesystem: " + type(error).__name__)
        self.fixture.capture["files"]["settings.json"] = {
            "state": "present", "size": len(PRIVATE), "sha256": digest(PRIVATE.encode()),
        }
        self.fixture.save()
        self.assertFalse(self.unchanged_report()["file_integrity_verified"])
        self.assertEqual(outside.read_bytes(), PRIVATE.encode())

    def test_symlink_member_and_snapshot_root_are_rejected(self):
        outside = self.base / "outside"
        outside.write_bytes(PRIVATE.encode())
        target = self.fixture.root / "settings.json"
        try:
            target.symlink_to(outside)
        except OSError as error:
            self.skipTest("Symlinks unavailable in the fixture filesystem: " + type(error).__name__)
        self.fixture.capture["files"]["settings.json"] = {
            "state": "present", "size": len(PRIVATE), "sha256": digest(PRIVATE.encode()),
        }
        self.fixture.save()
        self.assertFalse(self.unchanged_report()["file_integrity_verified"])
        alias = self.base / "snapshot-link"
        alias.symlink_to(self.fixture.root, target_is_directory=True)
        self.assertFalse(self.safe_report(alias)["file_integrity_verified"])
        self.assertEqual(outside.read_bytes(), PRIVATE.encode())

    def test_actual_oversized_member_is_rejected_even_with_a_small_claim(self):
        (self.fixture.root / "settings.json").write_bytes(b"x" * (1024 * 1024 + 1))
        self.fixture.capture["files"]["settings.json"] = {
            "state": "present", "size": 2, "sha256": digest(b"{}"),
        }
        self.fixture.save()
        self.assertFalse(self.unchanged_report()["file_integrity_verified"])

    def test_cli_report_and_bad_options_never_print_input_values(self):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            exit_code = state.main(["--snapshot", str(self.fixture.root), "--json"])
        self.assertEqual(exit_code, 0)
        self.assertEqual(json.loads(output.getvalue())["admission"], "BLOCKED")
        self.assertNotIn(PRIVATE, output.getvalue() + errors.getvalue())
        for arguments in (
            ["--snapshot", str(self.fixture.root), "--timeout-seconds", "nan"],
            ["--snapshot", str(self.fixture.root), "--timeout-seconds", "inf"],
            ["--snapshot", str(self.fixture.root), "--" + PRIVATE],
        ):
            output, errors = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                with self.assertRaises(SystemExit) as caught:
                    state.main(arguments)
            self.assertEqual(caught.exception.code, 2)
            self.assertEqual(output.getvalue(), "")
            self.assertNotIn(PRIVATE, errors.getvalue())
            self.assertNotIn("Traceback", errors.getvalue())


class StrictJsonTests(unittest.TestCase):
    def test_normal_utf8_and_escaped_structure_inside_strings_are_preserved(self):
        value = {"text": 'é [ { \\" \\\\ } ]', "value": 1.25, "empty": None}
        self.assertEqual(
            state.strict_json(json.dumps(value).encode(), state.Budget(1)), value,
        )

    def test_ambiguous_nonfinite_huge_deep_and_invalid_json_fail_safely(self):
        fixtures = (
            b'{"nested":{"x":false,"x":true}}',
            b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}',
            b'{"x":1e999}', b'{"x":' + b"9" * 100 + b"}",
            b"\xff", b'{"x":"' + PRIVATE.encode(),
            b"[" * 1000 + b"0" + b"]" * 1000,
            b"[" + b"0," * 50000 + b"0]",
        )
        for index, raw in enumerate(fixtures):
            with self.subTest(index=index):
                with self.assertRaises(state.ProjectionError) as caught:
                    state.strict_json(raw, state.Budget(1))
                self.assertNotIn(PRIVATE, str(caught.exception))
                self.assertLessEqual(len(str(caught.exception)), 80)

    def test_invalid_public_time_budgets_are_rejected(self):
        for value in (True, 0, -1, float("nan"), float("inf"), 31, PRIVATE):
            with self.subTest(type=type(value).__name__):
                with self.assertRaises(ValueError) as caught:
                    state.inspect_snapshot(".", timeout_seconds=value)
                self.assertNotIn(PRIVATE, str(caught.exception))


class FileIdentityCompatibilityTests(unittest.TestCase):
    """Use real file handles with the observed Windows metadata discrepancy.

    Only stat observations/platform selection are synthetic; file opening,
    reading, replacement and closing still use the local filesystem.
    """

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="file-identity-")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "evidence.json"
        self.payload = PRIVATE.encode()
        self.path.write_bytes(self.payload)
        self.path_count = 0
        self.handle_count = 0
        self.path_change = lambda _count, value: value
        self.handle_change = lambda _count, value: value
        real_fstat = os.fstat
        self.os_proxy = SimpleNamespace(**vars(os))
        self.sys_proxy = SimpleNamespace(platform="win32")

        def metadata(value, *, handle=False):
            fields = {name: getattr(value, name) for name in dir(value) if name.startswith("st_")}
            # Python3.12.10's Windows path stat reports creation time here,
            # while the handle API can report change time. Shared birth agrees.
            fields.update(st_ctime_ns=1795161197430672500 if handle else 1795160267666684200,
                          st_birthtime_ns=1795160267666684200)
            return SimpleNamespace(**fields)

        def handle_stat(descriptor):
            self.handle_count += 1
            return self.handle_change(self.handle_count, metadata(real_fstat(descriptor), handle=True))

        def path_stat():
            self.path_count += 1
            return self.path_change(self.path_count, metadata(self.path.lstat()))

        class PathObservation:
            def __fspath__(inner):
                return str(self.path)

            def lstat(inner):
                return path_stat()

        self.observed_path = PathObservation()
        self.os_proxy.fstat = handle_stat
        patcher = mock.patch.object(state, "os", self.os_proxy)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(state, "sys", self.sys_proxy)
        patcher.start()
        self.addCleanup(patcher.stop)

    def read(self):
        return state._read_regular(self.observed_path, 4096, state.Budget(2))

    def changed(self):
        with self.assertRaises(state.ProjectionError) as caught:
            self.read()
        self.assertEqual(caught.exception.code, "SNAPSHOT_CHANGED")
        self.assertNotIn(PRIVATE, str(caught.exception))

    def test_windows_path_and_handle_ctime_semantics_can_differ_for_same_regular_file(self):
        payload, _identity = self.read()
        self.assertEqual(payload, self.payload)
        self.assertEqual((self.path_count, self.handle_count), (2, 2))
        self.assertEqual(self.path.read_bytes(), self.payload)

    def test_shared_birthtime_mismatch_still_rejects_different_file_identity(self):
        def different_birth(_count, value):
            value.st_birthtime_ns += 1
            return value
        self.handle_change = different_birth
        self.changed()

    def test_replacement_between_path_check_and_open_is_rejected_despite_equal_size_and_mtime(self):
        replacement = self.path.with_name("replacement.json")
        replacement.write_bytes(b"x" * len(self.payload))
        before = self.path.stat()
        os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
        real_open = os.open
        def replace_then_open(path, flags):
            replacement.replace(self.path)
            return real_open(path, flags)
        self.os_proxy.open = replace_then_open
        self.changed()

    def test_same_handle_change_time_is_still_checked_after_read(self):
        def changed_handle(count, value):
            if count == 2:
                value.st_ctime_ns += 1
            return value
        self.handle_change = changed_handle
        self.changed()

    def test_same_path_change_time_is_still_checked_after_handle_closes(self):
        def changed_path(count, value):
            if count == 2:
                value.st_ctime_ns += 1
            return value
        self.path_change = changed_path
        self.changed()

    def test_nonwindows_cross_api_ctime_comparison_remains_strict(self):
        self.sys_proxy.platform = "linux"
        self.changed()

    def test_windows_reparse_attribute_rejects_member_before_reading_its_contents(self):
        def reparse(_count, value):
            value.st_file_attributes = getattr(value, "st_file_attributes", 0) | 0x400
            return value
        for stage in ("path", "handle"):
            with self.subTest(stage=stage):
                self.path_change = reparse if stage == "path" else lambda _count, value: value
                self.handle_change = reparse if stage == "handle" else lambda _count, value: value
                with mock.patch.object(self.os_proxy, "open", wraps=self.os_proxy.open) as opened:
                    with self.assertRaises(state.ProjectionError) as caught:
                        self.read()
                    if stage == "path":
                        opened.assert_not_called()
                        self.assertEqual(caught.exception.code, "UNSAFE_SNAPSHOT_MEMBER")
                    else:
                        self.assertEqual(opened.call_count, 1)
                        self.assertEqual(caught.exception.code, "SNAPSHOT_CHANGED")
                self.assertEqual(self.path.read_bytes(), self.payload)


class SQLiteWorkcopyTests(unittest.TestCase):
    """These qualify SQLite mechanics, not any installed application schema."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="sqlite-evidence-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.path = self.source / "automations.db"
        self.connection = sqlite3.connect(self.path)
        self.addCleanup(self.connection.close)
        self.connection.executescript(
            "CREATE TABLE runs(status TEXT, secret TEXT);"
            "CREATE VIEW private_view AS SELECT secret FROM runs;"
        )
        self.connection.commit()

    def contents(self, *, omit_live_shm=False):
        # A controlled live-writer fixture copies durable main/WAL bytes but
        # deliberately omits its volatile index: Windows locks SHM byte ranges.
        return {path.name: path.read_bytes() for path in self.source.iterdir()
                if path.name.startswith("automations.db")
                and not (omit_live_shm and path.name == "automations.db-shm")}

    def test_committed_wal_is_seen_and_uncommitted_row_and_source_bytes_are_preserved(self):
        self.assertEqual(self.connection.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        self.connection.execute("PRAGMA wal_autocheckpoint=0")
        main_before = self.path.read_bytes()
        self.connection.execute("INSERT INTO runs VALUES ('PENDING', ?)", (PRIVATE,))
        self.connection.commit()
        self.connection.execute("INSERT INTO runs VALUES ('RUNNING', ?)", (PRIVATE,))
        self.assertEqual(self.path.read_bytes(), main_before,
                         "Fixture's committed row must reside only in WAL")
        contents = self.contents(omit_live_shm=True)
        self.assertGreater(len(contents["automations.db-wal"]), 32)
        self.assertNotIn("automations.db-shm", contents)
        before = fingerprint(self.source, exclude=("automations.db-shm",))
        captured_hashes = {name: digest(value) for name, value in contents.items()}
        budget = state.Budget(2)
        with state._database(contents, budget) as connection:
            rows = state._rows(connection, "SELECT status FROM runs ORDER BY rowid", budget)
        self.assertEqual(rows, [("PENDING",)])
        self.assertEqual(fingerprint(self.source, exclude=("automations.db-shm",)), before)
        self.assertEqual({name: digest(value) for name, value in contents.items()}, captured_hashes)

    def test_wal_index_reconstruction_is_confined_to_disposable_copy(self):
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA wal_autocheckpoint=0")
        self.connection.execute("INSERT INTO runs VALUES ('PENDING', ?)", (PRIVATE,))
        self.connection.commit()
        contents = self.contents()
        contents.pop("automations.db-shm")
        before = fingerprint(self.source)
        budget = state.Budget(2)
        with state._database(contents, budget) as connection:
            rows = state._rows(connection, "SELECT status FROM runs", budget)
        self.assertEqual(rows, [("PENDING",)])
        self.assertNotIn("automations.db-shm", contents)
        self.assertEqual(fingerprint(self.source), before)

    def test_sqlite_write_attach_view_and_extension_actions_are_denied(self):
        before = fingerprint(self.source)
        budget = state.Budget(2)
        with state._database(self.contents(), budget) as connection:
            statements = (
                "INSERT INTO runs VALUES ('PENDING','" + PRIVATE + "')",
                "CREATE TABLE unexpected(value TEXT)",
                "ATTACH DATABASE ':memory:' AS other",
                "SELECT secret FROM private_view",
                "SELECT load_extension('" + PRIVATE + "')",
            )
            for statement in statements:
                with self.subTest(operation=statement.split()[0]):
                    with self.assertRaises(sqlite3.Error):
                        connection.execute(statement).fetchall()
            self.assertEqual(state._rows(connection, "SELECT count(*) FROM runs", budget), [(0,)])
        self.assertEqual(fingerprint(self.source), before)

    def test_disposable_directory_is_removed_on_success_and_sqlite_failure(self):
        work = self.root / "owned-workcopies"
        work.mkdir()
        original = tempfile.TemporaryDirectory
        created = []

        def owned(*args, **kwargs):
            kwargs["dir"] = work
            result = original(*args, **kwargs)
            created.append(Path(result.name))
            return result

        with mock.patch.object(state.tempfile, "TemporaryDirectory", side_effect=owned):
            with state._database(self.contents(), state.Budget(2)) as connection:
                self.assertEqual(connection.execute("SELECT count(*) FROM runs").fetchone(), (0,))
            with self.assertRaises(state.ProjectionError) as caught:
                with state._database(self.contents(), state.Budget(2)) as connection:
                    connection.execute("SELECT * FROM " + PRIVATE.replace("-", "_"))
        self.assertNotIn(PRIVATE, str(caught.exception))
        self.assertEqual(len(created), 2)
        self.assertTrue(all(not path.exists() for path in created))
        self.assertEqual(list(work.iterdir()), [])

    def test_row_and_sqlite_vm_time_limits_do_not_return_truncated_success(self):
        self.connection.executemany(
            "INSERT INTO runs VALUES ('PENDING', ?)", [(PRIVATE,)] * 1000,
        )
        self.connection.commit()
        contents = self.contents()
        budget = state.Budget(2)
        with self.assertRaises(state.ProjectionError):
            with state._database(contents, budget) as connection:
                state._rows(connection, "SELECT status FROM runs", budget, limit=2)
        started = time.monotonic()
        budget = state.Budget(0.04)
        with self.assertRaises(state.ProjectionError) as caught:
            with state._database(contents, budget) as connection:
                state._rows(connection, "SELECT count(*) FROM runs a, runs b, runs c", budget)
        self.assertLess(time.monotonic() - started, 1.5)
        self.assertEqual(caught.exception.code, "TIME_BUDGET_EXHAUSTED")


# Independent fixture DDL transcribed from the immutable automation ORM at
# 1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e (models.py blob 532914a464e272cc3316cdac8b141c5996014bb2).
# No fixture is generated from the production module's TABLE_SIGNATURES.
AUTOMATION_DDL = """
CREATE TABLE alembic_version(version_num VARCHAR(32) NOT NULL PRIMARY KEY);
CREATE TABLE automations (
 id CHAR(32) NOT NULL PRIMARY KEY, user_id CHAR(32) NOT NULL,
 run_as_kind VARCHAR(16) NOT NULL, created_by_user_id CHAR(32) NOT NULL,
 org_id CHAR(32) NOT NULL, name VARCHAR(500) NOT NULL, description TEXT,
 telemetry_distinct_id VARCHAR(256), prompt TEXT, preset_metadata JSON,
 model VARCHAR(64), agent_profile_id CHAR(32), plugin_spec JSON,
 trigger JSON NOT NULL, observability_associations JSON, tags JSON NOT NULL,
 tarball_path TEXT NOT NULL, setup_script_path TEXT, entrypoint TEXT NOT NULL,
 timeout INTEGER, keep_alive BOOLEAN, enabled BOOLEAN NOT NULL,
 state VARCHAR(20) NOT NULL, disabled_reason TEXT, disabled_detail JSON,
 disabled_at DATETIME, deleted_at DATETIME, last_triggered_at DATETIME,
 last_polled_at DATETIME, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL
);
CREATE TABLE automation_runs (
 id CHAR(32) NOT NULL PRIMARY KEY, automation_id CHAR(32) NOT NULL,
 telemetry_distinct_id VARCHAR(256), status VARCHAR(20) NOT NULL,
 error_detail TEXT, status_detail JSON, current_phase VARCHAR(200),
 conversation_id VARCHAR(255), cost FLOAT, timeout_at DATETIME,
 sandbox_id VARCHAR(255), subject_key VARCHAR(500), subject_released_at DATETIME,
 sandbox_cleanup_due_at DATETIME, bash_command_id VARCHAR(64),
 trigger_source VARCHAR(32), triggered_by_user_id CHAR(32), trigger_event_id CHAR(32),
 observability_parent_span_context TEXT, observability_associations JSON,
 event_payload JSON, run_metadata JSON, resolved_runtime JSON,
 created_at DATETIME NOT NULL, started_at DATETIME, completed_at DATETIME
);
CREATE TABLE automation_git_sync_org_config (
 org_id CHAR(32) NOT NULL PRIMARY KEY, overrides TEXT NOT NULL,
 configured_by_user_id CHAR(32), last_synced_commit VARCHAR(64),
 last_synced_path VARCHAR(255), last_run_at DATETIME, last_error TEXT,
 last_error_at DATETIME, sync_started_at DATETIME,
 consecutive_auth_failures INTEGER NOT NULL, created_at DATETIME NOT NULL,
 updated_at DATETIME NOT NULL
);
CREATE TABLE integration_events (
 id CHAR(32) NOT NULL PRIMARY KEY, org_id CHAR(32) NOT NULL,
 source VARCHAR(255) NOT NULL, provider_event_id VARCHAR(255),
 event_key VARCHAR(255) NOT NULL, payload JSON NOT NULL,
 matched_count INTEGER NOT NULL, received_at DATETIME NOT NULL
);
INSERT INTO alembic_version VALUES ('037');
"""


def selected_settings():
    """A synthetic intended saved profile; it does not attest installed state."""
    return {
        "schema_version": 7,
        "agent_settings": {
            "schema_version": 10, "agent_kind": "openhands", "agent": "CodeActAgent",
            "llm": {"model": "openai/mtech-local", "base_url": "http://host.docker.internal:1234/v1",
                    "api_mode": "chat", "auth_type": "api_key", "api_key": PRIVATE,
                    "provider_connection_id": None, "subscription_vendor": None,
                    "is_subscription": False, "max_input_tokens": 24576,
                    "max_output_tokens": 4096, "max_message_chars": 8000, "num_retries": 0,
                    "timeout": 180, "stream": False, "caching_prompt": False,
                    "native_tool_calling": True, "extra_headers": None, "litellm_extra_body": {}},
            "tools": [{"name": "terminal", "params": {}}], "tool_concurrency_limit": 1,
            "enable_classify_and_switch_llm_tool": False, "active_meta_profile": None,
            "meta_profile": None, "meta_profile_llms": {}, "mcp_config": {}, "persona": None,
            "condenser": {"condenser_kind": "llm_summarizing", "enabled": False},
            "verification": {"critic_enabled": False, "enable_iterative_refinement": False},
            "agent_context": {"load_user_skills": False, "load_public_skills": False,
                              "load_project_skills": False, "load_memory": False, "skills": [],
                              "registered_marketplaces": [], "system_message_suffix": None,
                              "user_message_suffix": None, "secrets": None},
        },
        "conversation_settings": {"schema_version": 1, "max_iterations": 8,
                                  "confirmation_mode": True, "security_analyzer": "none",
                                  "default_runtime": "local"},
        "active_profile": None, "active_agent_profile_id": None,
        "active_meta_profile": None, "misc_settings": {},
    }


class ConditionalProjectionTests(ProjectionAssertions, unittest.TestCase):
    """Pinned synthetic schemas exercise app logic; all admission gates remain shut."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="conditional-state-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = SnapshotFixture(self.root / "snapshot")
        for name, value in (("SUPPORTED_CONTRACT_ID", "synthetic-schema-fixture-v1"),
                            ("SUPPORTED_CONTRACT_SHA256", "7" * 64)):
            patcher = mock.patch.object(state, name, value, create=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.fixture.capture["source_contract"] = {
            "id": "synthetic-schema-fixture-v1", "matched": True, "fingerprint_sha256": "7" * 64,
        }
        self.fixture.save()
        self.settings = selected_settings()
        self.save_settings()
        self.source = self.root / "database-source"
        self.source.mkdir()
        self.database_path = self.source / "automations.db"
        self.connection = sqlite3.connect(self.database_path)
        self.addCleanup(self.connection.close)
        self.connection.executescript(AUTOMATION_DDL)
        self.connection.commit()
        self.save_database()

    def save_settings(self):
        self.fixture.put("settings.json", json.dumps(self.settings).encode())

    def save_database(self, *, commit=True):
        if commit:
            self.connection.commit()
        # Only the deliberate uncommitted-writer fixture omits the transient
        # index. All copied evidence is still hashed and preserved in full.
        self.source_hash_exclusions = (("automations.db-shm",)
                                       if not commit and self.connection.in_transaction else ())
        for name in MEMBERS:
            if not name.startswith("automations.db"):
                continue
            source = self.source / name
            destination = self.fixture.root / name
            if source.exists() and name not in self.source_hash_exclusions:
                self.fixture.put(name, source.read_bytes())
            else:
                if destination.exists():
                    destination.unlink()
                self.fixture.capture["files"][name] = {"state": "absent"}
        self.fixture.save()

    def report(self):
        source_before = fingerprint(self.source, exclude=self.source_hash_exclusions)
        capture_before = fingerprint(self.fixture.root)
        report = self.safe_report(self.fixture.root)
        self.assertEqual(fingerprint(self.source, exclude=self.source_hash_exclusions), source_before)
        self.assertEqual(fingerprint(self.fixture.root), capture_before)
        self.assertTrue(report["file_integrity_verified"])
        self.assertTrue(report["source_contract_supported"])
        return report

    def insert(self, table, row):
        columns = ",".join(row)
        values = ",".join("?" for _ in row)
        self.connection.execute(f"INSERT INTO {table} ({columns}) VALUES ({values})", tuple(row.values()))

    def definition(self, **changes):
        row = {"id": "1" * 32, "user_id": "2" * 32, "run_as_kind": "USER",
               "created_by_user_id": "2" * 32, "org_id": "3" * 32, "name": PRIVATE,
               "description": PRIVATE, "prompt": PRIVATE, "trigger": json.dumps({"private": PRIVATE}),
               "tags": "[]", "tarball_path": PRIVATE, "entrypoint": PRIVATE,
               "enabled": 0, "state": "INACTIVE", "created_at": "2026-01-01 00:00:00",
               "updated_at": "2026-01-01 00:00:00"}
        row.update(changes)
        self.insert("automations", row)

    def run_row(self, **changes):
        row = {"id": "4" * 32, "automation_id": "1" * 32, "status": "PENDING",
               "trigger_source": "manual", "error_detail": PRIVATE,
               "event_payload": json.dumps({"private": PRIVATE}),
               "created_at": "2026-01-01 00:00:00"}
        row.update(changes)
        self.insert("automation_runs", row)

    def sync_row(self, **changes):
        row = {"org_id": "3" * 32, "overrides": json.dumps({"token": PRIVATE}),
               "consecutive_auth_failures": 0, "created_at": "2026-01-01 00:00:00",
               "updated_at": "2026-01-01 00:00:00", "last_error": PRIVATE}
        row.update(changes)
        self.insert("automation_git_sync_org_config", row)

    def test_positive_saved_fields_and_empty_selected_tables_still_block_runtime_admission(self):
        report = self.report()
        saved = report["components"]["settings"]
        self.assertEqual(saved["status"], "verified")
        self.assertEqual(saved["counts"]["mismatched_fields"], 0)
        self.assertEqual(saved["counts"]["unverified_fields"], 0)
        self.assertEqual(report["components"]["automation"]["status"], "verified")
        self.assertEqual(report["components"]["automation"]["counts"]["pending_run_rows"], 0)
        for name in ("active_binary_semantics", "effective_policy", "runtime_features", "cleanup"):
            self.assertEqual(report["components"][name]["status"], "unknown")
        self.assertFalse(any("fallback" in key for key in saved["observations"]))

    def test_known_model_policy_or_hidden_call_mismatches_are_blocked(self):
        variants = (
            (("agent_settings", "llm", "base_url"), "https://" + PRIVATE),
            (("agent_settings", "llm", "model"), PRIVATE),
            (("agent_settings", "llm", "api_mode"), "responses"),
            (("agent_settings", "llm", "num_retries"), 1),
            (("agent_settings", "llm", "fallback_strategy"), {"private": PRIVATE}),
            (("agent_settings", "llm", "max_output_tokens"), 8192),
            (("agent_settings", "tools"), [{"name": "file_editor", "params": {}}]),
            (("agent_settings", "tool_concurrency_limit"), 2),
            (("agent_settings", "enable_classify_and_switch_llm_tool"), True),
            (("agent_settings", "mcp_config"), {"server": PRIVATE}),
            (("agent_settings", "agent_context", "system_message_suffix"), PRIVATE),
            (("agent_settings", "condenser", "enabled"), True),
            (("conversation_settings", "security_analyzer"), "llm"),
            (("conversation_settings", "confirmation_mode"), False),
            (("active_profile",), PRIVATE),
        )
        for path, value in variants:
            with self.subTest(field=".".join(path)):
                self.settings = selected_settings()
                target = self.settings
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                self.save_settings()
                saved = self.report()["components"]["settings"]
                self.assertEqual(saved["status"], "blocked")
                self.assertGreater(saved["counts"]["mismatched_fields"], 0)

    def test_missing_malformed_and_unsupported_saved_fields_are_unknown(self):
        for kind in ("missing-llm", "missing-confirmation", "bool-as-number", "number-as-bool", "future-schema"):
            with self.subTest(kind=kind):
                self.settings = selected_settings()
                if kind == "missing-llm": del self.settings["agent_settings"]["llm"]
                elif kind == "missing-confirmation": del self.settings["conversation_settings"]["confirmation_mode"]
                elif kind == "bool-as-number": self.settings["agent_settings"]["llm"]["num_retries"] = False
                elif kind == "number-as-bool": self.settings["conversation_settings"]["confirmation_mode"] = 1
                else: self.settings["schema_version"] = 8
                self.save_settings()
                self.assertEqual(self.report()["components"]["settings"]["status"], "unknown")

    def test_malformed_settings_do_not_erase_independent_automation_projection(self):
        for raw in (b'{"key":1,"key":2}', b'{"key":1e999}', b"[" * 1000 + b"0" + b"]" * 1000):
            with self.subTest(length=len(raw)):
                self.fixture.put("settings.json", raw)
                report = self.report()
                self.assertEqual(report["components"]["settings"]["status"], "unknown")
                self.assertEqual(report["components"]["automation"]["status"], "verified")

    def test_none_analyzer_maps_to_saved_always_confirm_without_attesting_runtime_policy(self):
        self.settings["conversation_settings"]["security_analyzer"] = None
        self.save_settings()
        report = self.report()
        self.assertEqual(report["components"]["settings"]["status"], "verified")
        self.assertEqual(report["components"]["effective_policy"]["status"], "unknown")

    def test_saved_risk_is_retained_when_later_snapshot_identity_changes(self):
        self.settings["conversation_settings"]["confirmation_mode"] = False
        self.save_settings()
        original = state._settings_projection
        def changed_after_projection(data, budget):
            result = original(data, budget)
            (self.fixture.root / "unexpected-private-file").write_text(PRIVATE)
            return result
        with mock.patch.object(state, "_settings_projection", side_effect=changed_after_projection):
            report = self.safe_report(self.fixture.root)
        self.assertFalse(report["file_integrity_verified"])
        self.assertEqual(report["components"]["settings"]["status"], "blocked")
        self.assertIn("SNAPSHOT_CHANGED", report["errors"])

    def test_disabled_definition_is_counted_without_reading_name_prompt_or_trigger(self):
        self.definition()
        self.save_database()
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "verified")
        self.assertEqual(component["counts"]["definition_rows"], 1)
        self.assertEqual(component["counts"]["active_definition_rows"], 0)

    def test_manual_pending_run_under_inactive_definition_remains_actionable(self):
        self.definition()
        self.run_row()
        self.save_database()
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "blocked")
        self.assertEqual(component["counts"]["pending_run_rows"], 1)
        self.assertEqual(component["counts"]["manual_pending_run_rows"], 1)
        self.assertEqual(component["counts"]["manual_pending_under_inactive_rows"], 1)

    def test_active_inconsistent_running_and_scheduled_cleanup_states_block(self):
        self.definition(enabled=1, state="INACTIVE")
        self.run_row(status="RUNNING", sandbox_cleanup_due_at="2026-01-01 00:00:00")
        self.save_database()
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "blocked")
        for key in ("active_definition_rows", "inconsistent_definition_rows", "running_run_rows", "scheduled_cleanup_rows"):
            self.assertEqual(component["counts"][key], 1)

    def test_terminal_run_metadata_retains_retention_uncertainty(self):
        self.definition()
        self.run_row(status="COMPLETED", completed_at="2026-01-01 00:01:00")
        self.save_database()
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "unknown")
        self.assertEqual(component["counts"]["run_rows"], 1)
        self.assertEqual(component["counts"]["pending_run_rows"], 0)

    def test_secret_git_sync_overrides_are_not_parsed_or_claimed_disabled(self):
        self.sync_row(overrides="malformed secret blob " + PRIVATE)
        self.save_database()
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "unknown")
        self.assertEqual(component["counts"]["git_sync_override_rows"], 1)
        self.assertFalse(component["observations"]["override_contents_inspected"])

    def test_git_sync_lease_and_event_payload_do_not_disappear_from_partial_evidence(self):
        self.sync_row(sync_started_at="2026-01-01 00:01:00")
        self.insert("integration_events", {"id": "5" * 32, "org_id": "3" * 32,
                    "source": PRIVATE, "event_key": PRIVATE, "payload": json.dumps({"private": PRIVATE}),
                    "matched_count": 0, "received_at": "2026-01-01 00:00:00"})
        self.save_database()
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "blocked")
        self.assertEqual(component["counts"]["git_sync_lease_rows"], 1)
        self.assertEqual(component["counts"]["integration_event_rows"], 1)
        self.assertTrue(component["observations"]["event_retention_applicable"])

    def test_unknown_or_malformed_records_never_return_safe_empty_counts(self):
        self.definition()
        self.run_row()
        for column, value in (("status", "FUTURE_STATUS"), ("automation_id", "9" * 32),
                              ("id", PRIVATE), ("completed_at", "2026-99-99 00:00:00")):
            with self.subTest(column=column):
                self.connection.execute("SAVEPOINT malformed")
                self.connection.execute(f"UPDATE automation_runs SET {column}=?", (value,))
                self.connection.execute("RELEASE malformed")
                self.save_database()
                component = self.report()["components"]["automation"]
                self.assertEqual(component["status"], "unknown")
                self.assertEqual(component["counts"], {})
                self.connection.execute("DELETE FROM automation_runs")
                self.run_row()

    def test_wrong_revision_changed_columns_and_active_schema_objects_are_unsupported(self):
        for statement in ("UPDATE alembic_version SET version_num='036'",
                          "ALTER TABLE automations ADD COLUMN new_unknown TEXT",
                          "CREATE VIEW private_view AS SELECT prompt FROM automations",
                          "CREATE TRIGGER private_trigger AFTER INSERT ON automations BEGIN SELECT 1; END"):
            with self.subTest(operation=statement.split()[0]):
                altered = self.root / "altered.db"
                with contextlib.closing(sqlite3.connect(altered)) as connection:
                    self.connection.backup(connection)
                    connection.execute(statement)
                    connection.commit()
                self.fixture.put("automations.db", altered.read_bytes())
                component = self.report()["components"]["automation"]
                self.assertEqual(component["status"], "unknown")
                self.assertEqual(component["counts"], {})
                altered.unlink()

    def test_unknown_sidecar_missing_database_and_recovery_journal_remain_unknown(self):
        for kind in ("unknown-wal", "unknown-shm", "unknown-journal", "missing-db", "journal"):
            with self.subTest(kind=kind):
                self.save_database()
                if kind.startswith("unknown-"):
                    name = "automations.db-" + kind.removeprefix("unknown-")
                    self.fixture.capture["files"][name] = {"state": "unknown"}
                    self.fixture.save()
                elif kind == "missing-db":
                    (self.fixture.root / "automations.db").unlink()
                    self.fixture.capture["files"]["automations.db"] = {"state": "absent"}
                    self.fixture.save()
                else:
                    self.fixture.put("automations.db-journal", b"recovery-required " + PRIVATE.encode())
                component = self.report()["components"]["automation"]
                self.assertEqual(component["status"], "unknown")
                self.assertEqual(component["counts"], {})

    def test_corrupt_nonempty_wal_is_not_silently_ignored_as_an_empty_database(self):
        self.fixture.put("automations.db-wal", b"not-a-valid-wal " + PRIVATE.encode())
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "unknown")
        self.assertEqual(component["counts"], {})

    def test_corrupt_or_truncated_real_wal_cannot_hide_a_committed_queue_record(self):
        self.definition()
        self.connection.commit()
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA wal_autocheckpoint=0")
        self.run_row()
        self.connection.commit()
        self.save_database()
        original = (self.fixture.root / "automations.db-wal").read_bytes()
        self.assertGreater(len(original), 32 + 24 + 512)
        mutations = [("truncated-frame", original[:-1])]
        for label, offset in (("header-checksum", 24), ("frame-checksum", 32 + 16),
                              ("frame-payload", 32 + 24 + 100), ("frame-salt", 32 + 8)):
            changed = bytearray(original)
            changed[offset] ^= 1
            mutations.append((label, bytes(changed)))
        for label, payload in mutations:
            with self.subTest(kind=label):
                self.fixture.put("automations.db-wal", payload)
                component = self.report()["components"]["automation"]
                self.assertEqual(component["status"], "unknown")
                self.assertEqual(component["counts"], {})

    def test_real_committed_wal_manual_queue_is_seen_without_source_checkpoint_or_uncommitted_row(self):
        self.definition()
        self.connection.commit()
        self.assertEqual(self.connection.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        self.connection.execute("PRAGMA wal_autocheckpoint=0")
        main_before = self.database_path.read_bytes()
        self.run_row()
        self.connection.commit()
        self.run_row(id="6" * 32, status="RUNNING")
        self.assertEqual(self.database_path.read_bytes(), main_before)
        self.save_database(commit=False)
        self.assertEqual(self.fixture.capture["files"]["automations.db-shm"], {"state": "absent"})
        component = self.report()["components"]["automation"]
        self.assertEqual(component["status"], "blocked")
        self.assertEqual(component["counts"]["pending_run_rows"], 1)
        self.assertEqual(component["counts"]["running_run_rows"], 0)
        self.assertEqual(component["counts"]["manual_pending_under_inactive_rows"], 1)

    def test_transient_shm_cache_is_rebuilt_only_in_workcopy_and_cannot_hide_valid_wal_commit(self):
        self.definition()
        self.connection.commit()
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA wal_autocheckpoint=0")
        self.run_row(status="COMPLETED", completed_at="2026-01-01 00:01:00")
        self.connection.commit()
        stale_index = (self.source / "automations.db-shm").read_bytes()
        self.run_row(id="6" * 32, status="PENDING")
        self.connection.commit()
        self.save_database()
        for label, payload in (("stale", stale_index), ("malformed", PRIVATE.encode()), ("absent", None)):
            with self.subTest(index=label):
                if payload is None:
                    (self.fixture.root / "automations.db-shm").unlink()
                    self.fixture.capture["files"]["automations.db-shm"] = {"state": "absent"}
                    self.fixture.save()
                else:
                    self.fixture.put("automations.db-shm", payload)
                component = self.report()["components"]["automation"]
                self.assertEqual(component["status"], "blocked")
                self.assertEqual(component["counts"]["run_rows"], 2)
                self.assertEqual(component["counts"]["pending_run_rows"], 1)

    def test_projection_scope_does_not_expand_merely_because_extra_evidence_exists(self):
        self.definition(enabled=1, state="ACTIVE")
        self.save_database()
        self.fixture.capture["projection_scope"] = ["settings"]
        self.fixture.save()
        report = self.report()
        self.assertEqual(report["components"]["settings"]["status"], "verified")
        self.assertEqual(report["components"]["automation"]["status"], "unknown")
        self.assertEqual(report["components"]["automation"]["counts"], {})


if __name__ == "__main__":
    unittest.main()
