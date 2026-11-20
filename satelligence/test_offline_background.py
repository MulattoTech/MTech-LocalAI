"""Synthetic SQLite and explicit read-only ledgers for background diagnostics.

These fixtures never call Docker, PowerShell, a model, or a network endpoint.
Source-contract labels in synthetic captures are caller claims, not evidence
about an installed runtime. The separate contract test checks the actual pins.
"""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest import mock

import offline_admission as admission
import offline_admission_state as state
import offline_background as background
from test_offline_admission import FakeDockerLedger, PRIVATE as LEDGER_PRIVATE, encoded
from test_offline_state import AUTOMATION_DDL, PRIVATE as STATE_PRIVATE, SnapshotFixture, fingerprint


PRIVATE = "background-private-canary-7b3c2"
PUBLIC_PATHS = (
    "config.py", "git_sync/config_override.py", "git_sync/loop.py",
    "git_sync/secret_store.py", "watchdog.py", "streams/supervisor.py",
    "streams/slack.py", "utils/workspace.py",
)
PUBLIC_ROOT = "/usr/local/lib/python3.13/site-packages/openhands/automation/"


class BackgroundProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="background-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = SnapshotFixture(self.root / "snapshot")
        self.fixture.capture["source_contract"] = {
            "id": state.SUPPORTED_CONTRACT_ID, "matched": True,
            "fingerprint_sha256": state.SUPPORTED_CONTRACT_SHA256,
        }
        self.fixture.put("settings.json", encoded({"private_settings": PRIVATE}))
        self.source = self.root / "synthetic-database"
        self.source.mkdir()
        self.connection = sqlite3.connect(self.source / "automations.db")
        self.addCleanup(self.connection.close)
        self.connection.executescript(AUTOMATION_DDL)
        self.save_database()

    def save_database(self):
        self.connection.commit()
        self.fixture.put("automations.db", (self.source / "automations.db").read_bytes())

    def rows(self, values, *, lease=False):
        self.connection.execute("DELETE FROM automation_git_sync_org_config")
        for index, value in enumerate(values, 1):
            raw = value if type(value) in (str, bytes) else json.dumps(value, separators=(",", ":"))
            self.connection.execute(
                "INSERT INTO automation_git_sync_org_config "
                "(org_id,overrides,consecutive_auth_failures,created_at,updated_at,last_error,sync_started_at) "
                "VALUES (?,?,?,?,?,?,?)",
                (f"{index:032x}", raw, 0, "2026-01-01 00:00:00", "2026-01-01 00:00:00",
                 PRIVATE, "2026-01-01 00:00:00" if lease else None),
            )
        self.save_database()

    def ledger(self, environment=None):
        ledger = FakeDockerLedger()
        if environment is not None:
            replacements = set(environment)
            ledger.config["Env"] = [item for item in ledger.config["Env"]
                                    if item.split("=", 1)[0] not in replacements]
            ledger.config["Env"].extend(key + "=" + value for key, value in environment.items())
        for name, path in admission.STATE_PATHS.items():
            ledger.contents.pop(path, None)
            source = self.fixture.root / name
            if source.exists():
                ledger.contents[path] = source.read_bytes()
        extra = {PUBLIC_ROOT + name: f"# independent public fixture {index}\n".encode()
                 for index, name in enumerate(PUBLIC_PATHS)}
        ledger.sources.update(extra)
        ledger.contents.update(extra)
        ledger.background_contract = {
            "schema_version": 1, "id": "synthetic-background-contract",
            "files": [{"path": path, "bytes": len(data),
                       "sha256": hashlib.sha256(data).hexdigest(),
                       "reference_url": "https://example.invalid/public-fixture"}
                      for path, data in extra.items()],
        }
        return ledger

    def report(self, ledger=None, *, unchanged=True, timeout_seconds=None):
        before = fingerprint(self.fixture.root)
        source_before = fingerprint(self.source)
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch("subprocess.Popen", side_effect=AssertionError("Live fallback forbidden")))
            stack.enter_context(mock.patch("socket.create_connection", side_effect=AssertionError("Network forbidden")))
            stack.enter_context(contextlib.redirect_stdout(output))
            stack.enter_context(contextlib.redirect_stderr(errors))
            if ledger is None:
                result = background.inspect_background_snapshot(
                    self.fixture.root, **({} if timeout_seconds is None else {"timeout_seconds": timeout_seconds}))
            else:
                stack.enter_context(mock.patch.object(background, "_read_contract", return_value=ledger.background_contract))
                stack.enter_context(mock.patch.object(admission, "_read_contract", return_value=ledger.contract))
                result = background.observe_stopped_background(
                    self.fixture.root, runner=ledger,
                    **({} if timeout_seconds is None else {"timeout_seconds": timeout_seconds}))
        public = json.dumps(result) + output.getvalue() + errors.getvalue()
        self.assertNotIn(PRIVATE, public)
        self.assertNotIn(STATE_PRIVATE, public)
        self.assertNotIn(LEDGER_PRIVATE, public)
        self.assertNotIn(str(self.root), public)
        self.assertNotIn(admission.PINNED_CONTAINER_ID, public)
        self.assertNotIn("Traceback", public)
        self.assertEqual(output.getvalue() + errors.getvalue(), "")
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertEqual(result["components"]["startup_effects"]["status"], "blocked")
        self.assertEqual(result["components"]["runtime"]["status"], "unknown")
        self.assertFalse(result["components"]["retention"]["observations"].get("complete_retention_qualified", False))
        self.assertFalse(result["components"]["automatic_git_sync"]["observations"].get("loop_absence_established", False))
        self.assertTrue(all(type(code) is str and len(code) < 100 for code in result["errors"]))
        if unchanged:
            self.assertEqual(fingerprint(self.fixture.root), before)
        self.assertEqual(fingerprint(self.source), source_before)
        if ledger is not None:
            self.assertEqual(result["command_count"], len(ledger.events))
            for event in ledger.events:
                self.assertIn(event[0], ("docker", "pwsh"))
                if event[0] == "docker":
                    self.assertEqual(event[:3], ("docker", "--context", "desktop-linux"))
                    self.assertNotIn(event[3:5], (("container", "exec"), ("container", "start"),
                                                ("container", "stop"), ("container", "rm")))
        return result

    def failed(self, result):
        self.assertTrue(result["errors"])
        for flag in ("file_integrity_verified", "stopped_observation_complete", "live_state_matches_snapshot",
                     "installed_background_sources_matched", "configured_environment_observed"):
            self.assertFalse(result[flag])
        for name in ("automatic_git_sync", "streams", "retention"):
            self.assertEqual(result["components"][name]["status"], "unknown")

    def assert_no_external_file_reads(self, ledger):
        self.assertFalse(any(event[0] == "pwsh" or event[3:5] == ("container", "cp")
                             for event in ledger.events))

    def test_empty_selected_tables_leave_streams_retention_and_runtime_unqualified(self):
        result = self.report()
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["file_integrity_verified"])
        self.assertTrue(result["source_contract_supported"])
        self.assertEqual(result["capture_evidence"], "caller_supplied_not_runtime_attested")
        self.assertFalse(result["configured_environment_observed"])
        self.assertEqual(result["components"]["automatic_git_sync"]["counts"]["configuration_rows"], 0)
        self.assertEqual(result["components"]["streams"]["status"], "unknown")
        self.assertEqual(result["components"]["retention"]["status"], "unknown")
        self.assertEqual(result["command_count"], 0)

    def test_zero_interval_excludes_automatic_dispatch_without_resolving_manual_controls(self):
        self.rows([{}])
        result = self.report()
        component = result["components"]["automatic_git_sync"]
        self.assertEqual(component["status"], "verified")
        self.assertEqual(component["counts"]["interval_zero_rows"], 1)
        self.assertEqual(component["counts"]["automatic_ineligible_rows"], 1)
        self.assertEqual(component["counts"]["manual_controls_unknown_rows"], 1)
        self.assertTrue(result["components"]["startup_effects"]["observations"]["git_sync_loop_starts_under_reference_mapping"])

    def test_positive_interval_does_not_guess_unobserved_environment(self):
        self.rows([{"git_sync_interval_seconds": 60}])
        component = self.report()["components"]["automatic_git_sync"]
        self.assertEqual(component["status"], "unknown")
        self.assertEqual(component["counts"]["automatic_unknown_rows"], 1)

    def test_explicit_saved_controls_distinguish_true_false_and_unknown_without_environment(self):
        self.rows([
            {"git_sync_enabled": True, "git_sync_repo_url": "https://" + PRIVATE,
             "git_sync_interval_seconds": 60},
            {"git_sync_enabled": False, "git_sync_interval_seconds": 60},
            {"git_sync_repo_url": "", "git_sync_interval_seconds": 60},
            {"git_sync_enabled": True, "git_sync_repo_url": " "},
        ])
        component = self.report()["components"]["automatic_git_sync"]
        self.assertEqual(component["status"], "blocked")
        self.assertEqual(component["counts"]["automatic_eligible_rows"], 1)
        self.assertEqual(component["counts"]["automatic_ineligible_rows"], 3)
        self.assertEqual(component["counts"]["automatic_unknown_rows"], 0)
        self.assertEqual(component["counts"]["manual_controls_eligible_rows"], 2)

    def test_lease_remains_actionable_even_when_controls_disable_automatic_sync(self):
        self.rows([{"git_sync_enabled": False}], lease=True)
        component = self.report()["components"]["automatic_git_sync"]
        self.assertEqual(component["status"], "blocked")
        self.assertEqual(component["counts"]["lease_timestamp_rows"], 1)

    def test_secret_overrides_are_counted_without_decryption_or_public_values(self):
        self.rows([{"git_sync_enabled": False, "git_sync_token": PRIVATE,
                    "git_sync_encryption_key": PRIVATE, "git_sync_author_email": PRIVATE}])
        component = self.report()["components"]["automatic_git_sync"]
        self.assertEqual(component["counts"]["secret_override_rows"], 1)
        self.assertFalse(component["observations"]["secrets_decrypted"])
        self.assertFalse(component["observations"]["due_times_and_secret_resolution_qualified"])

    def test_raw_null_and_wrong_types_are_unknown_not_api_clears_or_favorable_defaults(self):
        cases = [
            {"git_sync_enabled": None}, {"git_sync_enabled": 0}, {"git_sync_enabled": "false"},
            {"git_sync_repo_url": None}, {"git_sync_repo_url": False},
            {"git_sync_interval_seconds": None}, {"git_sync_interval_seconds": True},
            {"git_sync_interval_seconds": "0"}, {"git_sync_interval_seconds": -1},
            {"git_sync_interval_seconds": 2147483648}, {"git_sync_token": None},
            {"git_sync_encryption_key": {"private": PRIVATE}}, {"unknown_" + PRIVATE: True},
        ]
        for value in cases:
            with self.subTest(field=next(iter(value))):
                self.rows([value])
                self.failed(self.report())

    def test_malformed_override_json_or_blob_never_yields_partial_favorable_counts(self):
        cases = ["{", '[]', '{"git_sync_enabled":true,"git_sync_enabled":false}',
                 '{"git_sync_interval_seconds":NaN}', '{"git_sync_interval_seconds":1e999}',
                 '[[' * 80 + '0' + ']]' * 80, b"{\xff" + PRIVATE.encode()]
        for raw in cases:
            with self.subTest(kind=type(raw).__name__):
                self.rows([{"git_sync_enabled": False}, raw])
                result = self.report()
                self.failed(result)
                self.assertEqual(result["components"]["automatic_git_sync"]["counts"], {})

    def test_override_byte_row_and_total_caps_are_enforced_on_real_database(self):
        empty = json.dumps({"git_sync_token": ""}, separators=(",", ":"))
        bounded = {"git_sync_token": "s" * (65536 - len(empty))}
        self.rows([bounded])
        self.assertEqual(self.report()["errors"], [])
        for values in ([{"git_sync_token": bounded["git_sync_token"] + "x"}],
                       [{}] * 1025, [bounded] * 17):
            with self.subTest(rows=len(values)):
                self.rows(values)
                self.failed(self.report())

    def test_full_stopped_observation_uses_four_guards_two_source_passes_and_two_exact_state_reads(self):
        self.rows([{}])
        ledger = self.ledger()
        result = self.report(ledger)
        self.assertEqual(result["errors"], [])
        self.assertEqual(ledger.guard_number, 4)
        self.assertTrue(result["file_integrity_verified"])
        self.assertTrue(result["stopped_observation_complete"])
        self.assertTrue(result["live_state_matches_snapshot"])
        self.assertTrue(result["installed_background_sources_matched"])
        self.assertTrue(result["configured_environment_observed"])
        self.assertEqual(result["installed_public_files_matched"], 10)
        self.assertEqual(result["capture_evidence"], "two_matching_stopped_observations_not_atomic_or_runtime_attested")
        for path in ledger.sources:
            self.assertEqual(ledger.copy_counts[path], 2)
        for name in ("settings.json", "automations.db"):
            self.assertEqual(ledger.copy_counts[admission.STATE_PATHS[name]], 2)
        for name in ("automations.db-wal", "automations.db-shm", "automations.db-journal"):
            self.assertNotIn(admission.STATE_PATHS[name], ledger.copy_counts)
            self.assertEqual(ledger.head_counts[admission.STATE_PATHS[name]], 2)
        config_reads = [event for event in ledger.events
                        if event[3:7] == ("container", "inspect", "--format", admission.TARGET_CONFIG_FORMAT)]
        self.assertEqual(len(config_reads), 6)

    def test_saved_override_precedence_is_distinct_from_observed_environment_defaults(self):
        self.rows([
            {"git_sync_interval_seconds": 15},
            {"git_sync_enabled": False, "git_sync_interval_seconds": 15},
            {"git_sync_repo_url": "", "git_sync_interval_seconds": 15},
            {"git_sync_enabled": True, "git_sync_repo_url": " "},
        ])
        ledger = self.ledger({"AUTOMATION_GIT_SYNC_REPO_URL": "https://" + PRIVATE})
        component = self.report(ledger)["components"]["automatic_git_sync"]
        self.assertEqual(component["counts"]["automatic_eligible_rows"], 1)
        self.assertEqual(component["counts"]["automatic_ineligible_rows"], 3)
        self.assertEqual(component["counts"]["manual_controls_eligible_rows"], 2)

    def test_default_stream_and_retention_numbers_do_not_claim_background_absence(self):
        result = self.report(self.ledger())
        streams = result["components"]["streams"]
        self.assertEqual(streams["status"], "verified")
        self.assertEqual(streams["counts"]["configured_app_count"], 0)
        self.assertFalse(streams["observations"]["all_integration_activity_absent"])
        retention = result["components"]["retention"]
        self.assertEqual(retention["status"], "unknown")
        observed = retention["observations"]
        self.assertEqual(observed["workspace_retention_seconds"], 604800)
        self.assertEqual(observed["integration_event_retention_days"], 14)
        self.assertEqual(observed["sandbox_cleanup_delay_seconds"], 0)
        self.assertTrue(observed["workspace_path_matches_reference_default"])
        self.assertFalse(observed["workspace_catalog_inspected"])

    def test_configured_stream_apps_only_request_supervisor_when_enabled(self):
        app = {"org_id": "8ff36acc-0123-4567-8567-0123456789ab", "app_token": PRIVATE,
               "bot_token": PRIVATE, "team_id": PRIVATE, "bot_user_id": PRIVATE}
        for enabled, expected in (("true", "blocked"), ("false", "verified")):
            with self.subTest(enabled=enabled):
                ledger = self.ledger({"AUTOMATION_SLACK_APPS": json.dumps([app]),
                                      "AUTOMATION_STREAMS_ENABLED": enabled})
                result = self.report(ledger)
                self.assertEqual(result["errors"], [])
                self.assertEqual(result["components"]["streams"]["status"], expected)
                self.assertEqual(result["components"]["streams"]["counts"]["configured_app_count"], 1)

    def test_zero_retention_values_and_custom_workspace_do_not_qualify_cleanup(self):
        ledger = self.ledger({"AUTOMATION_WORKSPACE_RETENTION_SECONDS": "0",
                              "AUTOMATION_INTEGRATION_EVENT_RETENTION_DAYS": "0",
                              "AUTOMATION_SANDBOX_CLEANUP_DELAY_SECONDS": "0",
                              "AUTOMATION_WORKSPACE_BASE": "/private/" + PRIVATE})
        result = self.report(ledger)
        retention = result["components"]["retention"]
        self.assertEqual(retention["status"], "unknown")
        self.assertEqual(retention["observations"]["workspace_retention_seconds"], 0)
        self.assertEqual(retention["observations"]["integration_event_retention_days"], 0)
        self.assertEqual(retention["observations"]["sandbox_cleanup_delay_seconds"], 0)
        self.assertFalse(retention["observations"]["workspace_path_matches_reference_default"])
        self.assertFalse(retention["observations"]["complete_retention_qualified"])

    def test_workspace_comparison_distinguishes_unobserved_home_and_explicit_paths(self):
        cases = (
            ({}, None),
            ({"HOME": ""}, False),
            ({"HOME": "/private/" + PRIVATE}, False),
            ({"HOME": "/home/openhands"}, True),
            ({"AUTOMATION_WORKSPACE_BASE": "/home/openhands/.openhands/workspaces"}, True),
            ({"AUTOMATION_WORKSPACE_BASE": "/private/" + PRIVATE}, False),
            ({"HOME": "", "AUTOMATION_WORKSPACE_BASE": "/home/openhands/.openhands/workspaces"}, True),
        )
        for environment, expected in cases:
            with self.subTest(keys=sorted(environment), expected=expected):
                projection = background._environment_projection(environment, state.Budget(1))
                self.assertIs(projection["workspace_path_matches_reference_default"], expected)
        for alias in ("home", "Home", "automation_git_sync_enabled"):
            with self.subTest(alias=alias), self.assertRaises(state.ProjectionError) as failure:
                background._environment_projection({"HOME": "/home/openhands", alias: PRIVATE}, state.Budget(1))
            self.assertEqual(failure.exception.code, "BACKGROUND_ENVIRONMENT_AMBIGUOUS")
        for value in ("", "/home/openhands/.openhands/workspaces"):
            projection = background._environment_projection(
                {"HOME": "/home/openhands", "AUTOMATION_WORKSPACE_BASE": value}, state.Budget(1))
            self.assertTrue(projection["workspace_path_matches_reference_default"])

    def test_missing_configured_home_preserves_independent_observed_controls_without_runtime_admission(self):
        self.rows([{"git_sync_interval_seconds": 60}])
        ledger = self.ledger({"AUTOMATION_GIT_SYNC_REPO_URL": "https://" + PRIVATE})
        ledger.config["Env"] = [item for item in ledger.config["Env"] if not item.startswith("HOME=")]
        result = self.report(ledger)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["stopped_observation_complete"])
        self.assertTrue(result["configured_environment_observed"])
        self.assertTrue(result["live_state_matches_snapshot"])
        self.assertEqual(ledger.guard_number, 4)
        git_sync = result["components"]["automatic_git_sync"]
        self.assertEqual(git_sync["status"], "blocked")
        self.assertEqual(git_sync["counts"]["automatic_eligible_rows"], 1)
        streams = result["components"]["streams"]
        self.assertEqual(streams["status"], "verified")
        self.assertEqual(streams["counts"]["configured_app_count"], 0)
        retention = result["components"]["retention"]
        self.assertEqual(retention["status"], "unknown")
        self.assertIsNone(retention["observations"]["workspace_path_matches_reference_default"])
        self.assertEqual(retention["observations"]["workspace_retention_seconds"], 604800)
        self.assertEqual(retention["observations"]["integration_event_retention_days"], 14)
        self.assertEqual(retention["observations"]["sandbox_cleanup_delay_seconds"], 0)
        self.assertEqual(result["scope"], "selected_controls_conditional_on_reference_startup_mapping")

    def test_bad_boolean_integer_and_stream_shapes_invalidate_environment_projection(self):
        cases = [
            {"AUTOMATION_GIT_SYNC_ENABLED": PRIVATE},
            {"AUTOMATION_WORKSPACE_RETENTION_SECONDS": "-1"},
            {"AUTOMATION_WORKSPACE_RETENTION_SECONDS": "1.0"},
            {"AUTOMATION_INTEGRATION_EVENT_RETENTION_DAYS": "2147483648"},
            {"AUTOMATION_SLACK_APPS": "null"}, {"AUTOMATION_SLACK_APPS": "[{}]"},
            {"AUTOMATION_SLACK_APPS": "[" + ",".join("{}" for _ in range(65)) + "]"},
            {"AUTOMATION_SLACK_APPS": '[{"org_id":"' + PRIVATE + '"}]'},
        ]
        for values in cases:
            with self.subTest(field=next(iter(values))):
                self.failed(self.report(self.ledger(values)))

    def test_running_shared_reader_or_wrong_target_blocks_before_any_archive_read(self):
        for mutation in ("running_target", "shared_running_readonly", "wrong_image", "shadow_mount"):
            with self.subTest(mutation=mutation):
                ledger = self.ledger()
                target = ledger.containers[ledger.target_id]
                if mutation == "running_target":
                    target["State"].update(Running=True, Status="running", Pid=123)
                elif mutation == "shared_running_readonly":
                    ledger.add_peer(running=True, shared=True, readonly=True)
                elif mutation == "wrong_image":
                    target["Image"] = "sha256:" + "a" * 64
                else:
                    target["Mounts"].append({"Type": "bind", "Source": "/private/" + PRIVATE,
                                             "Destination": admission.STATE_ROOT + "/settings.json", "RW": False})
                self.failed(self.report(ledger))
                self.assert_no_external_file_reads(ledger)

    def test_missing_stale_or_untrusted_capture_blocks_before_external_commands(self):
        original = copy.deepcopy(self.fixture.capture)
        for mutation in ("incomplete", "unstable", "source", "scope", "unknown_sidecar", "hash"):
            with self.subTest(mutation=mutation):
                self.fixture.capture = copy.deepcopy(original)
                if mutation == "incomplete":
                    self.fixture.capture["capture_complete"] = False
                elif mutation == "unstable":
                    self.fixture.capture["container_stable"] = False
                elif mutation == "source":
                    self.fixture.capture["source_contract"]["fingerprint_sha256"] = "f" * 64
                elif mutation == "scope":
                    self.fixture.capture["projection_scope"] = ["settings"]
                elif mutation == "unknown_sidecar":
                    self.fixture.capture["files"]["automations.db-wal"] = {"state": "unknown"}
                else:
                    self.fixture.capture["files"]["settings.json"]["sha256"] = "f" * 64
                self.fixture.save()
                ledger = self.ledger()
                self.failed(self.report(ledger))
                self.assertEqual(ledger.events, [])

    def test_stale_saved_bytes_or_second_capture_drift_clear_every_observed_flag(self):
        for when in ("first", "second"):
            with self.subTest(when=when):
                ledger = self.ledger()
                path = admission.STATE_PATHS["settings.json"]
                if when == "first":
                    ledger.contents[path] = encoded({"changed_private": PRIVATE})
                else:
                    ledger.alternate[path] = encoded({"changed_private": PRIVATE})
                result = self.report(ledger)
                self.failed(result)
                self.assertEqual(result["errors"], ["SNAPSHOT_NO_LONGER_MATCHES_STOPPED_STATE"])

    def test_installed_background_source_mismatch_stops_before_private_capture(self):
        for when in ("first", "second"):
            with self.subTest(when=when):
                ledger = self.ledger()
                path = PUBLIC_ROOT + "config.py"
                if when == "first":
                    ledger.contents[path] += b"# drift"
                else:
                    ledger.alternate[path] = b"# changed"
                result = self.report(ledger)
                self.failed(result)
                if when == "first":
                    self.assertFalse(any(path in ledger.copy_counts for path in admission.STATE_PATHS.values()))

    def test_environment_rereads_must_match_the_guarded_exact_configuration(self):
        for failing_read in (2, 5):
            with self.subTest(failing_read=failing_read):
                ledger = self.ledger()
                reads = 0
                def hook(current, argv):
                    nonlocal reads
                    if argv[3:7] == ("container", "inspect", "--format", admission.TARGET_CONFIG_FORMAT):
                        reads += 1
                        if reads == failing_read:
                            changed = copy.deepcopy(current.config)
                            changed["Env"].append("AUTOMATION_GIT_SYNC_REPO_URL=https://" + PRIVATE)
                            return encoded(changed)
                    return None
                ledger.hook = hook
                result = self.report(ledger)
                self.failed(result)
                self.assertEqual(result["errors"], ["BACKGROUND_ENVIRONMENT_CHANGED"])

    def test_stopped_identity_change_during_collection_is_not_accepted(self):
        ledger = self.ledger()
        def hook(current, argv):
            if argv[3:5] == ("context", "inspect") and current.guard_number == 1:
                current.containers[current.target_id]["State"]["FinishedAt"] = "2026-11-20T07:59:00Z"
            return None
        ledger.hook = hook
        result = self.report(ledger)
        self.failed(result)
        self.assertEqual(result["errors"], ["BACKGROUND_IDENTITY_CHANGED"])
        self.assertFalse(any(path in ledger.copy_counts for path in admission.STATE_PATHS.values()))

    def test_snapshot_replacement_after_projection_invalidates_pure_and_observed_reports(self):
        real_project = background._project
        for observed in (False, True):
            with self.subTest(observed=observed):
                ledger = self.ledger() if observed else None
                def replace_after(contents, environment, budget):
                    result = real_project(contents, environment, budget)
                    destination = self.fixture.root / "settings.json"
                    replacement = self.root / "replacement"
                    replacement.write_bytes(destination.read_bytes())
                    replacement.replace(destination)
                    return result
                with mock.patch.object(background, "_project", side_effect=replace_after):
                    result = self.report(ledger, unchanged=False)
                self.failed(result)
                self.assertEqual(result["errors"], ["SNAPSHOT_CHANGED"])

    def test_shared_process_deadline_stops_the_ledger_without_private_reads(self):
        ledger = self.ledger()
        def delay(current, argv):
            if len(current.events) == 1:
                time.sleep(0.04)
            return None
        ledger.hook = delay
        started = time.monotonic()
        result = self.report(ledger, timeout_seconds=0.02)
        self.failed(result)
        self.assertLess(time.monotonic() - started, 1.0)
        self.assert_no_external_file_reads(ledger)

    def test_database_schema_or_rollback_evidence_cannot_be_reclassified_as_inactive(self):
        self.connection.execute("UPDATE alembic_version SET version_num='038'")
        self.save_database()
        self.failed(self.report())
        self.connection.execute("UPDATE alembic_version SET version_num='037'")
        self.save_database()
        self.fixture.put("automations.db-journal", PRIVATE.encode())
        self.failed(self.report())

    def test_actual_public_contract_is_pinned_and_semantic_drift_stops_before_inputs(self):
        value = background._read_contract(state.Budget(1))
        self.assertEqual(value["id"], "canvas-1.40.0-background-v1")
        self.assertEqual(len(value["files"]), 8)
        self.assertEqual({item["path"] for item in value["files"]}, {PUBLIC_ROOT + name for name in PUBLIC_PATHS})
        raw = background.BACKGROUND_CONTRACT.read_bytes()
        path = self.root / "public-contract.json"
        path.write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        with mock.patch.object(background, "BACKGROUND_CONTRACT", path):
            self.assertEqual(background._read_contract(state.Budget(1)), value)
        value["files"][0]["sha256"] = "f" * 64
        path.write_bytes(encoded(value))
        with mock.patch.object(background, "BACKGROUND_CONTRACT", path), \
                mock.patch.object(state, "_read_snapshot", side_effect=AssertionError("Unqualified source reached inputs")):
            self.failed(self.report())

    def test_invalid_budgets_and_cli_write_options_never_read_or_launch(self):
        with mock.patch.object(background, "_read_inputs") as inputs, \
                mock.patch.object(background, "_read_contract") as contract:
            for seconds in (True, 0, -1, float("nan"), float("inf"), 10 ** 1000):
                with self.subTest(seconds_type=type(seconds).__name__):
                    with self.assertRaises(ValueError):
                        background.inspect_background_snapshot(self.fixture.root, timeout_seconds=seconds)
                    with self.assertRaises(admission.AdmissionError):
                        background.observe_stopped_background(self.fixture.root, timeout_seconds=seconds,
                                                              runner=mock.Mock(side_effect=AssertionError("No call")))
            inputs.assert_not_called()
            contract.assert_not_called()
        for option in ("--apply", "--output", "--target"):
            output, errors = io.StringIO(), io.StringIO()
            with mock.patch.object(background, "inspect_background_snapshot") as inspect, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors), \
                    self.assertRaises(SystemExit) as failure:
                background.main(["--snapshot", str(self.fixture.root), option, PRIVATE])
            self.assertEqual(failure.exception.code, 2)
            inspect.assert_not_called()
            self.assertNotIn(PRIVATE, output.getvalue() + errors.getvalue())

    def test_cli_json_is_safe_stdout_only_and_zero_is_report_produced(self):
        before = fingerprint(self.fixture.root)
        output, errors = io.StringIO(), io.StringIO()
        with mock.patch("subprocess.Popen", side_effect=AssertionError("No process")), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            exit_code = background.main(["--snapshot", str(self.fixture.root), "--json"])
        self.assertEqual(exit_code, 0)
        self.assertEqual(errors.getvalue(), "")
        result = json.loads(output.getvalue())
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertFalse(result["configured_environment_observed"])
        self.assertNotIn(PRIVATE, output.getvalue())
        self.assertEqual(fingerprint(self.fixture.root), before)


if __name__ == "__main__":
    unittest.main()
