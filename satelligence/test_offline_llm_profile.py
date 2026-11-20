"""Independent synthetic tests for one bounded saved LLM-profile observation.

The command ledger never delegates to a process, Docker, PowerShell or a
network endpoint. Synthetic source labels and profiles do not attest runtime
policy. Every successful observation must continue to block admission.
"""
import base64
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import time
import unittest
from unittest import mock

import offline_admission as admission
import offline_admission_state as state
import offline_llm_profile as profile
from test_offline_admission import FakeDockerLedger, PRIVATE as LEDGER_PRIVATE, archive, encoded
from test_offline_state import PRIVATE as STATE_PRIVATE, SnapshotFixture, fingerprint, selected_settings


PRIVATE = "llm-profile-private-canary-5f81"
PROFILE_NAME = "PrivateSelectedProfile_5f81"
PROVIDER_ID = "6d53b85f-3f1c-4b21-99fd-672e8b691225"
PROFILE_ROOT = "/home/openhands/.openhands/profiles"
GO_MODE_DIR = 1 << 31
GO_MODE_SYMLINK = 1 << 27
PUBLIC_PROFILE_PATHS = (
    "/usr/local/lib/python3.13/site-packages/openhands/agent_server/persistence/store.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/utils/path.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/llm/llm_profile_store.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/llm/llm.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/llm/provider_connection_store.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/utils/pydantic_secrets.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/utils/cipher.py",
    "/usr/local/lib/python3.13/site-packages/openhands/sdk/llm/utils/openhands_provider.py",
)


def selected_profile():
    """Explicit flat fields; no source-model defaults or runtime code are used."""
    return {
        "schema_version": 1, "model": "openai/mtech-local",
        "base_url": "http://host.docker.internal:1234/v1",
        "api_mode": "chat", "auth_type": "api_key", "api_key": PRIVATE,
        "provider_connection_id": None, "subscription_vendor": None,
        "is_subscription": False, "max_input_tokens": 24576,
        "max_output_tokens": 4096, "max_message_chars": 8000,
        "num_retries": 0, "timeout": 180, "stream": False,
        "caching_prompt": False, "native_tool_calling": True,
        "extra_headers": None, "litellm_extra_body": {},
        "opaque_private_sibling": {"keep": [PRIVATE, {"secret": PRIVATE}]},
    }


def stat_response(value):
    return encoded({"status": 200, "stat_base64": base64.b64encode(encoded(value)).decode("ascii")})


class CanonicalProfileNameTests(unittest.TestCase):
    def test_exact_ascii_names_preserve_case_and_remove_only_one_lowercase_suffix(self):
        cases = (
            ("a", "a"), ("Z_9-.x", "Z_9-.x"), ("a..b", "a..b"),
            ("NamedProfile.json", "NamedProfile"), ("a.json.json", "a.json"),
            ("a.JSON", "a.JSON"), ("a" * 64, "a" * 64),
            ("a" * 64 + ".json", "a" * 64),
        )
        for raw, expected in cases:
            with self.subTest(length=len(raw)):
                self.assertEqual(profile._canonical_name(raw), expected)

    def test_unsafe_or_noncanonical_names_are_rejected_without_echoing_input(self):
        cases = (
            None, True, 1, {}, b"a", "", ".json", ".", "..", ".hidden", "-option",
            "a" * 65, " " + PRIVATE, PRIVATE + " ", "a/b", "a\\b", "a:b", "../a",
            "a%2fb", "a?b", "a*b", "a\x00", "a\n", "a\r", "a\t", "aé", "a／b",
        )
        for raw in cases:
            with self.subTest(kind=type(raw).__name__):
                with self.assertRaises((state.ProjectionError, admission.AdmissionError)) as failure:
                    profile._canonical_name(raw)
                self.assertNotIn(PRIVATE, str(failure.exception))
                self.assertLess(len(str(failure.exception)), 100)


class PureProfileProjectionTests(unittest.TestCase):
    def project(self, value):
        raw = value if isinstance(value, bytes) else encoded(value)
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = profile._project_profile(raw, state.Budget(1))
        public = json.dumps(result) + output.getvalue() + errors.getvalue()
        for secret in (PRIVATE, PROFILE_NAME, PROVIDER_ID):
            self.assertNotIn(secret, public)
        self.assertEqual(output.getvalue() + errors.getvalue(), "")
        self.assertTrue(all(type(item) in (bool, type(None)) for item in result["observations"].values()))
        self.assertEqual(result["dependencies"]["credentials"]["status"], "unknown")
        self.assertFalse(result["dependencies"]["credentials"]["observations"]["secrets_decrypted"])
        self.assertFalse(result["dependencies"]["credentials"]["observations"]["whole_profile_loadability_qualified"])
        return result

    def test_all_explicit_selected_fields_match_without_qualifying_credentials_or_effective_endpoint(self):
        result = self.project(selected_profile())
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["counts"], {"matched_fields": 17, "mismatched_fields": 0, "unverified_fields": 0})
        self.assertNotIn("explicit_fallback_absent", result["observations"])
        self.assertFalse(result["dependencies"]["provider_connection"]["observations"]["effective_endpoint_qualified"])

    def test_missing_provider_field_keeps_direct_comparison_unknown_and_labels_reference_mapping_separately(self):
        value = selected_profile()
        del value["provider_connection_id"]
        result = self.project(value)
        self.assertEqual(result["status"], "unknown")
        self.assertIsNone(result["observations"]["provider_connection_absent"])
        dependency = result["dependencies"]["provider_connection"]
        self.assertEqual(dependency["status"], "verified")
        self.assertEqual(dependency["codes"], ["PROVIDER_REFERENCE_ABSENT_FROM_SAVED_FILE"])
        self.assertIs(dependency["observations"]["reference_present"], False)
        self.assertIs(dependency["observations"]["reference_field_present"], False)
        self.assertFalse(dependency["observations"]["effective_endpoint_qualified"])

    def test_provider_reference_remains_unresolved_without_lookup_or_identifier_disclosure(self):
        value = selected_profile()
        value["provider_connection_id"] = PROVIDER_ID
        result = self.project(value)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(result["observations"]["provider_connection_absent"])
        dependency = result["dependencies"]["provider_connection"]
        self.assertEqual(dependency["status"], "unknown")
        self.assertTrue(dependency["observations"]["reference_present"])
        self.assertFalse(dependency["observations"]["connection_file_read"])
        self.assertFalse(dependency["observations"]["lookup_performed"])
        self.assertFalse(dependency["observations"]["effective_endpoint_qualified"])

    def test_missing_and_wrong_typed_selected_fields_never_receive_model_defaults(self):
        for field, wrong in (("num_retries", False), ("timeout", "180"),
                             ("stream", 0), ("max_input_tokens", True),
                             ("extra_headers", []), ("litellm_extra_body", None)):
            for missing in (True, False):
                with self.subTest(field=field, missing=missing):
                    value = selected_profile()
                    if missing:
                        del value[field]
                    else:
                        value[field] = wrong
                    result = self.project(value)
                    self.assertGreater(result["counts"]["unverified_fields"], 0)
                    self.assertEqual(result["status"], "unknown")

    def test_known_routing_policy_and_explicit_fallback_mismatches_remain_adverse(self):
        for field, wrong in (("model", PRIVATE), ("base_url", "https://" + PRIVATE),
                             ("num_retries", 2), ("timeout", 60), ("caching_prompt", True),
                             ("fallback_strategy", {"secret": PRIVATE})):
            with self.subTest(field=field):
                value = selected_profile()
                value[field] = wrong
                result = self.project(value)
                self.assertEqual(result["status"], "blocked")
                self.assertGreater(result["counts"]["mismatched_fields"], 0)
                if field == "fallback_strategy":
                    self.assertIs(result["observations"]["explicit_fallback_absent"], False)

    def test_flat_schema_and_strict_private_json_are_required(self):
        invalid = [b"", b"\xff", b'{"schema_version":1,"schema_version":1}',
                   b'{"schema_version":1,"model":"x","private":NaN}',
                   b'{"schema_version":1,"model":"x","private":1e999}',
                   b"[" * 1000 + b"0" + b"]" * 1000,
                   encoded({"schema_version": 1, "llm": selected_profile()}),
                   encoded({**selected_profile(), "schema_version": True}),
                   encoded({**selected_profile(), "schema_version": 2}),
                   encoded({**selected_profile(), "model": ""}),
                   b"x" * 65537]
        for raw in invalid:
            with self.subTest(size=len(raw)), self.assertRaises(state.ProjectionError) as failure:
                self.project(raw)
            self.assertNotIn(PRIVATE, str(failure.exception))

    def test_profile_at_64kib_is_bounded_without_disclosing_secret_content(self):
        value = selected_profile()
        value["api_key"] = ""
        remaining = 65536 - len(encoded(value))
        value["api_key"] = PRIVATE + "s" * (remaining - len(PRIVATE))
        raw = encoded(value)
        self.assertEqual(len(raw), 65536)
        self.assertEqual(self.project(raw)["counts"]["matched_fields"], 17)


class ProfileLedger(FakeDockerLedger):
    """Adds only the three fixed metadata roles to the frozen read-only ledger."""

    def __init__(self, snapshot, profile_bytes, *, canonical_name=PROFILE_NAME):
        super().__init__()
        self.canonical_name = canonical_name
        self.profile_path = PROFILE_ROOT + "/" + canonical_name + ".json"
        self.profile_helper = str(Path(__file__).resolve().with_name("Get-DockerProfileMetadata.ps1"))
        self.profile_head_counts = {}
        self.profile_hook = None
        self.absent_roles = set()
        for name, path in admission.STATE_PATHS.items():
            self.contents.pop(path, None)
            member = Path(snapshot) / name
            if member.exists():
                self.contents[path] = member.read_bytes()
        self.contents[self.profile_path] = profile_bytes
        common = {"mtime": "2026-11-20T09:00:00.123456789Z", "linkTarget": ""}
        self.profile_stats = {
            "state_root": {**common, "name": ".openhands", "size": 4096, "mode": GO_MODE_DIR | 0o700},
            "profiles": {**common, "name": "profiles", "size": 4096, "mode": GO_MODE_DIR | 0o700},
            "profile": {**common, "name": canonical_name + ".json", "size": len(profile_bytes), "mode": 0o600},
        }

    def __call__(self, argv, *, timeout_seconds, max_stdout_bytes, max_stderr_bytes):
        argv = tuple(argv)
        prefix = ("pwsh", "-NoLogo", "-NoProfile", "-NonInteractive", "-File", self.profile_helper)
        if argv[:len(prefix)] != prefix:
            if argv[3:5] == ("container", "cp"):
                # This slice must bind fresh settings only, not recapture the
                # automation database or broaden to a directory/provider file.
                forbidden = {admission.PINNED_CONTAINER_ID + ":" + path
                             for name, path in admission.STATE_PATHS.items() if name != "settings.json"}
                if len(argv) > 5 and argv[5] in forbidden:
                    raise AssertionError("Profile observation copied an unrelated database member")
            return super().__call__(argv, timeout_seconds=timeout_seconds,
                                    max_stdout_bytes=max_stdout_bytes, max_stderr_bytes=max_stderr_bytes)
        if not (0 < timeout_seconds <= 10 and 0 < max_stdout_bytes <= 32768 and max_stderr_bytes == 8192):
            raise AssertionError("Profile metadata command omitted a bound")
        arguments = argv[len(prefix):]
        if len(arguments) % 2:
            raise AssertionError("Unexpected profile metadata argv")
        options = dict(zip(arguments[::2], arguments[1::2]))
        if len(options) != len(arguments) // 2 or set(options) - {"-Kind", "-CanonicalName", "-TimeoutSeconds"}:
            raise AssertionError("Unexpected profile metadata option")
        kind = options.get("-Kind")
        if kind not in self.profile_stats or options.get("-TimeoutSeconds") not in ("8", "10"):
            raise AssertionError("Unexpected profile metadata role/deadline")
        if kind == "profile":
            if options.get("-CanonicalName") != self.canonical_name:
                raise AssertionError("Attempt to inspect a second/unselected profile")
        elif options.get("-CanonicalName", "") != "":
            raise AssertionError("A fixed directory role received an arbitrary name")
        self.events.append(argv)
        count = self.profile_head_counts.get(kind, 0) + 1
        self.profile_head_counts[kind] = count
        if self.profile_hook:
            replacement = self.profile_hook(self, kind, count)
            if replacement is not None:
                return replacement
        if kind in self.absent_roles:
            return encoded({"status": 404, "stat_base64": None})
        return stat_response(self.profile_stats[kind])


class ProfileObservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="llm-profile-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = SnapshotFixture(self.root / "snapshot")
        self.fixture.capture["source_contract"] = {
            "id": state.SUPPORTED_CONTRACT_ID, "matched": True,
            "fingerprint_sha256": state.SUPPORTED_CONTRACT_SHA256,
        }
        self.settings = selected_settings()
        self.settings["active_profile"] = PROFILE_NAME
        self.settings["active_agent_profile_id"] = "bc39e9f2-700c-4f49-93dc-4eff2937acc6"
        self.fixture.put("settings.json", encoded(self.settings))
        # Integrity evidence is deliberately not a valid SQLite file. The
        # profile adapter has no authority to open or freshly recapture it.
        self.fixture.put("automations.db", b"not opened by profile adapter " + PRIVATE.encode())
        self.value = selected_profile()

    def save_settings(self):
        self.fixture.put("settings.json", encoded(self.settings))

    def ledger(self, *, canonical_name=PROFILE_NAME):
        ledger = ProfileLedger(self.fixture.root, encoded(self.value), canonical_name=canonical_name)
        extra = {path: f"# independent profile source fixture {index}\n".encode()
                 for index, path in enumerate(PUBLIC_PROFILE_PATHS)}
        ledger.sources.update(extra)
        ledger.contents.update(extra)
        ledger.profile_contract = {
            "files": [{"path": path, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest(),
                       "reference_url": "https://example.invalid/public-profile-fixture"}
                      for path, body in extra.items()],
        }
        return ledger

    def report(self, ledger, *, timeout_seconds=120, unchanged=True):
        before = fingerprint(self.fixture.root)
        root_members = sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*"))
        output, errors = io.StringIO(), io.StringIO()
        with mock.patch.object(profile, "_read_contract", return_value=ledger.profile_contract), \
                mock.patch.object(admission, "_read_contract", return_value=ledger.contract), \
                mock.patch("subprocess.Popen", side_effect=AssertionError("Live process fallback forbidden")), \
                mock.patch("socket.create_connection", side_effect=AssertionError("Network forbidden")), \
                mock.patch("sqlite3.connect", side_effect=AssertionError("Profile adapter must not open a database")), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            result = profile.observe_stopped_profile(self.fixture.root, timeout_seconds=timeout_seconds, runner=ledger)
        public = json.dumps(result) + output.getvalue() + errors.getvalue()
        for secret in (PRIVATE, PROFILE_NAME, PROVIDER_ID, STATE_PRIVATE, LEDGER_PRIVATE, str(self.root), ledger.profile_path):
            self.assertNotIn(secret, public)
        self.assertEqual(output.getvalue() + errors.getvalue(), "")
        self.assertNotIn("Traceback", public)
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertIs(result["executable"], False)
        self.assertFalse(result["effective_profile_verified"])
        self.assertFalse(result["profile_contents_persisted"])
        self.assertFalse(result["fresh_database_members_read"])
        self.assertEqual(result["scope"], "selected_saved_llm_fields_at_captured_reference_root")
        self.assertEqual(result["components"]["startup_effects"]["status"], "blocked")
        for name in ("credentials", "agent_profile", "effective_policy", "runtime"):
            self.assertEqual(result["components"][name]["status"], "unknown")
        self.assertEqual(result["command_count"], len(ledger.events))
        self.assertTrue(all(type(code) is str and len(code) <= 80 for code in result["errors"]))
        for name in ("saved_llm_profile", "profile_root", "provider_connection"):
            self.assertTrue(all(type(value) in (bool, type(None))
                                for value in result["components"][name]["observations"].values()))
        if unchanged:
            self.assertEqual(fingerprint(self.fixture.root), before)
            self.assertEqual(sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*")), root_members)
        allowed_copies = set(ledger.sources) | {admission.STATE_PATHS["settings.json"], ledger.profile_path}
        for event in ledger.events:
            self.assertIn(event[0], ("docker", "pwsh"))
            if event[0] == "docker":
                self.assertEqual(event[:3], ("docker", "--context", "desktop-linux"))
                self.assertNotIn(event[3:5], (("container", "exec"), ("container", "start"),
                                            ("container", "stop"), ("container", "rm")))
                if event[3:5] == ("container", "cp"):
                    self.assertEqual(event[6], "-")
                    self.assertIn(event[5].split(":", 1)[1], allowed_copies)
            elif str(admission.HEAD_HELPER) in event:
                self.assertNotIn(event[9], {path for name, path in admission.STATE_PATHS.items() if name != "settings.json"})
        return result

    def failed(self, result):
        self.assertTrue(result["errors"])
        for flag in ("snapshot_integrity_verified", "source_contract_supported", "stopped_observation_complete",
                     "settings_binding_verified", "installed_profile_sources_matched", "configured_environment_observed",
                     "selected_reference_validated"):
            self.assertFalse(result[flag])
        self.assertIsNone(result["profile_directory_present"])
        self.assertIsNone(result["profile_file_present"])
        self.assertEqual(result["components"]["saved_llm_profile"]["observations"], {})

    def assert_no_private_body(self, ledger):
        for path in (admission.STATE_PATHS["settings.json"], ledger.profile_path):
            self.assertNotIn(path, ledger.copy_counts)

    def test_complete_observation_binds_one_profile_twice_under_four_guards_without_database_reads(self):
        ledger = self.ledger()
        result = self.report(ledger)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["stopped_observation_complete"])
        self.assertTrue(result["settings_binding_verified"])
        self.assertTrue(result["snapshot_integrity_verified"])
        self.assertTrue(result["profile_directory_present"])
        self.assertTrue(result["profile_file_present"])
        self.assertEqual(result["installed_public_files_matched"], 10)
        self.assertEqual(ledger.guard_number, 4)
        self.assertEqual(ledger.copy_counts[ledger.profile_path], 2)
        self.assertEqual(ledger.copy_counts[admission.STATE_PATHS["settings.json"]], 2)
        self.assertEqual(ledger.profile_head_counts, {"state_root": 4, "profiles": 4, "profile": 4})
        for path in ledger.sources:
            self.assertEqual(ledger.copy_counts[path], 2)
        self.assertEqual(result["components"]["saved_llm_profile"]["counts"], {
            "matched_fields": 17, "mismatched_fields": 0, "unverified_fields": 0,
        })
        self.assertEqual(result["capture_evidence"], "two_matching_stopped_observations_not_atomic_or_runtime_attested")

    def test_absent_configured_home_and_override_do_not_guess_a_runtime_root_or_search_elsewhere(self):
        ledger = self.ledger()
        ledger.config["Env"] = [entry for entry in ledger.config["Env"]
                                if entry.split("=", 1)[0] not in ("HOME", "OH_PERSISTENCE_DIR")]
        result = self.report(ledger)
        self.assertTrue(result["stopped_observation_complete"])
        component = result["components"]["profile_root"]
        self.assertEqual(component["status"], "unknown")
        self.assertIsNone(component["observations"]["configured_base_matches_reference_root"])
        self.assertFalse(component["observations"]["effective_runtime_base_attested"])
        self.assertFalse(component["observations"]["other_roots_searched"])
        self.assertEqual(ledger.copy_counts[ledger.profile_path], 2)

    def test_empty_override_uses_reference_home_but_environment_aliases_are_not_silently_folded(self):
        component = profile._root_projection({"HOME": "/home/openhands", "OH_PERSISTENCE_DIR": ""})
        self.assertIs(component["observations"]["configured_base_matches_reference_root"], True)
        self.assertFalse(component["observations"]["effective_runtime_base_attested"])
        for alias in ("home", "Home", "oh_persistence_dir"):
            with self.subTest(alias=alias):
                ledger = self.ledger()
                ledger.config["Env"].append(alias + "=" + PRIVATE)
                result = self.report(ledger)
                self.failed(result)
                self.assert_no_private_body(ledger)

    def test_suffix_handling_selects_exactly_one_path_without_case_or_second_suffix_normalization(self):
        for reference, canonical in ((PROFILE_NAME + ".json", PROFILE_NAME),
                                     ("a.json.json", "a.json"), ("a.JSON", "a.JSON")):
            with self.subTest(reference=reference):
                self.settings["active_profile"] = reference
                self.save_settings()
                ledger = self.ledger(canonical_name=canonical)
                result = self.report(ledger)
                self.assertEqual(result["errors"], [])
                self.assertEqual(ledger.copy_counts[PROFILE_ROOT + "/" + canonical + ".json"], 2)

    def test_invalid_or_missing_selection_stops_before_any_external_command(self):
        for selection in (None, "../" + PRIVATE, PRIVATE + "/a", "a\\b", "a\n", {"name": PRIVATE}, "a" * 65):
            with self.subTest(kind=type(selection).__name__):
                self.settings["active_profile"] = selection
                self.save_settings()
                ledger = self.ledger()
                self.failed(self.report(ledger))
                self.assertEqual(ledger.events, [])

    def test_stale_untrusted_or_out_of_scope_snapshot_stops_before_external_commands(self):
        original = copy.deepcopy(self.fixture.capture)
        for mutation in ("source", "incomplete", "unstable", "scope", "hash", "unknown_member"):
            with self.subTest(mutation=mutation):
                self.fixture.capture = copy.deepcopy(original)
                if mutation == "source":
                    self.fixture.capture["source_contract"]["fingerprint_sha256"] = "f" * 64
                elif mutation == "incomplete":
                    self.fixture.capture["capture_complete"] = False
                elif mutation == "unstable":
                    self.fixture.capture["container_stable"] = False
                elif mutation == "scope":
                    self.fixture.capture["projection_scope"] = ["automation"]
                elif mutation == "hash":
                    self.fixture.capture["files"]["settings.json"]["sha256"] = "f" * 64
                else:
                    self.fixture.capture["files"]["automations.db-wal"] = {"state": "unknown"}
                self.fixture.save()
                ledger = self.ledger()
                self.failed(self.report(ledger))
                self.assertEqual(ledger.events, [])

    def test_wrong_target_or_running_shared_reader_blocks_before_any_private_metadata_or_body(self):
        for mutation in ("image", "running", "shared_running_readonly"):
            with self.subTest(mutation=mutation):
                ledger = self.ledger()
                if mutation == "image":
                    ledger.containers[ledger.target_id]["Image"] = "sha256:" + "f" * 64
                elif mutation == "running":
                    ledger.containers[ledger.target_id]["State"].update(Running=True, Status="running", Pid=123)
                else:
                    ledger.add_peer(running=True, shared=True, readonly=True)
                self.failed(self.report(ledger))
                self.assert_no_private_body(ledger)
                self.assertEqual(ledger.profile_head_counts, {})

    def test_ancestor_symlink_regular_file_and_unsupported_directory_modes_block_even_with_valid_leaf(self):
        variants = (("mode", 0o700), ("mode", GO_MODE_SYMLINK | 0o700),
                    ("mode", GO_MODE_DIR | GO_MODE_SYMLINK | 0o700),
                    ("mode", GO_MODE_DIR | 0o4700), ("mode", True),
                    ("linkTarget", "/outside/" + PRIVATE), ("size", 1048577),
                    ("name", PRIVATE), ("mtime", PRIVATE))
        for kind in ("state_root", "profiles"):
            for field, value in variants:
                with self.subTest(kind=kind, field=field):
                    ledger = self.ledger()
                    ledger.profile_stats[kind][field] = value
                    self.failed(self.report(ledger))
                    self.assert_no_private_body(ledger)
                    self.assertNotIn("profile", ledger.profile_head_counts)

    def test_stable_absent_directory_or_leaf_is_reported_only_at_the_reference_root(self):
        for kind in ("profiles", "profile"):
            with self.subTest(kind=kind):
                ledger = self.ledger()
                ledger.absent_roles.add(kind)
                result = self.report(ledger)
                self.assertEqual(result["errors"], [])
                self.assertTrue(result["stopped_observation_complete"])
                self.assertIs(result["profile_directory_present"], kind != "profiles")
                self.assertIs(result["profile_file_present"], False)
                self.assertEqual(result["components"]["saved_llm_profile"]["codes"],
                                 ["SELECTED_PROFILE_ABSENT_AT_REFERENCE_ROOT"])
                self.assertNotIn(ledger.profile_path, ledger.copy_counts)
                self.assertEqual(ledger.guard_number, 4)
        ledger = self.ledger()
        ledger.absent_roles.add("state_root")
        self.failed(self.report(ledger))
        self.assert_no_private_body(ledger)

    def test_nonregular_oversized_or_wrong_leaf_metadata_blocks_before_profile_body(self):
        for field, value in (("name", "OtherProfile.json"), ("mode", GO_MODE_SYMLINK | 0o600),
                             ("linkTarget", "/outside/" + PRIVATE), ("size", 65537),
                             ("size", True), ("mtime", PRIVATE)):
            with self.subTest(field=field):
                ledger = self.ledger()
                ledger.profile_stats["profile"][field] = value
                self.failed(self.report(ledger))
                self.assertNotIn(ledger.profile_path, ledger.copy_counts)

    def test_unqualified_metadata_responses_are_not_confused_with_absence(self):
        cases = [encoded({"status": 403, "stat_base64": None}),
                 encoded({"status": 404, "stat_base64": "e30="}),
                 encoded({"status": 200, "stat_base64": None}),
                 encoded({"error": PRIVATE}), b"[null,{}]", b"{" + PRIVATE.encode()]
        for kind in ("profiles", "profile"):
            for raw in cases:
                with self.subTest(kind=kind, size=len(raw)):
                    ledger = self.ledger()
                    ledger.profile_hook = lambda current, observed, count: raw if observed == kind else None
                    self.failed(self.report(ledger))
                    self.assertNotIn(ledger.profile_path, ledger.copy_counts)

    def test_profile_archive_must_be_one_exact_regular_member_even_after_valid_metadata(self):
        leaf = PROFILE_NAME + ".json"
        value = encoded(self.value)
        link = tarfile.TarInfo(leaf)
        link.type = tarfile.SYMTYPE
        link.linkname = "/outside/" + PRIVATE
        pax = tarfile.TarInfo(leaf)
        pax.size = len(value)
        pax.pax_headers = {"comment": PRIVATE}
        cases = (
            archive(("../" + leaf, value)), archive(("other.json", value)),
            archive((leaf, value), ("private-extra", PRIVATE.encode())),
            archive((link, b"", None)),
            archive((pax, value, None), archive_format=tarfile.PAX_FORMAT),
            archive((leaf, value))[:1024], archive((leaf, b"x" * 65537)),
        )
        for raw in cases:
            with self.subTest(bytes=len(raw)):
                ledger = self.ledger()
                def hook(current, argv):
                    if argv[3:6] == ("container", "cp", admission.PINNED_CONTAINER_ID + ":" + ledger.profile_path):
                        return raw
                    return None
                ledger.hook = hook
                self.failed(self.report(ledger))

    def test_profile_and_ancestor_stat_changes_invalidate_observation(self):
        for kind, count in (("profile", 2), ("profiles", 2), ("state_root", 2), ("profile", 3)):
            with self.subTest(kind=kind, count=count):
                ledger = self.ledger()
                def change(current, observed, seen):
                    if observed == kind and seen == count:
                        current.profile_stats[kind]["mtime"] = "2026-11-20T09:00:01Z"
                    return None
                ledger.profile_hook = change
                self.failed(self.report(ledger))

    def test_second_profile_bytes_must_match_first_even_when_size_and_metadata_match(self):
        ledger = self.ledger()
        raw = ledger.contents[ledger.profile_path]
        changed = raw.replace(b'"num_retries":0', b'"num_retries":1')
        self.assertNotEqual(changed, raw)
        self.assertEqual(len(changed), len(raw))
        ledger.alternate[ledger.profile_path] = changed
        result = self.report(ledger)
        self.failed(result)
        self.assertEqual(result["errors"], ["PROFILE_CONTENT_CHANGED"])

    def test_changed_settings_pointer_cannot_redirect_the_second_profile_read(self):
        for when in ("first", "second"):
            with self.subTest(when=when):
                ledger = self.ledger()
                settings = {**self.settings, "active_profile": "OtherProfile"}
                path = admission.STATE_PATHS["settings.json"]
                if when == "first":
                    ledger.contents[path] = encoded(settings)
                else:
                    ledger.alternate[path] = encoded(settings)
                self.failed(self.report(ledger))
                self.assertNotIn(PROFILE_ROOT + "/OtherProfile.json", ledger.copy_counts)

    def test_profile_source_mismatch_or_guard_environment_drift_never_completes(self):
        for change in ("source", "identity", "environment"):
            with self.subTest(change=change):
                ledger = self.ledger()
                if change == "source":
                    ledger.contents[PUBLIC_PROFILE_PATHS[0]] += b"# drift"
                elif change == "identity":
                    def hook(current, argv):
                        if argv[3:5] == ("context", "inspect") and current.guard_number == 1:
                            current.daemon = "fixture-daemon-CHANGED00000000002"
                        return None
                    ledger.hook = hook
                else:
                    config_reads = 0
                    def hook(current, argv):
                        nonlocal config_reads
                        if argv[3:7] == ("container", "inspect", "--format", admission.TARGET_CONFIG_FORMAT):
                            config_reads += 1
                            if config_reads == 2:
                                altered = copy.deepcopy(current.config)
                                altered["Env"].append("UNRELATED_PRIVATE=" + PRIVATE)
                                return encoded(altered)
                        return None
                    ledger.hook = hook
                self.failed(self.report(ledger))
                self.assert_no_private_body(ledger)

    def test_final_input_snapshot_replacement_clears_successful_profile_observations(self):
        ledger = self.ledger()
        original = profile._project_profile
        def replace_after(data, budget):
            result = original(data, budget)
            path = self.fixture.root / "settings.json"
            replacement = self.root / "replace-settings"
            replacement.write_bytes(path.read_bytes())
            replacement.replace(path)
            return result
        with mock.patch.object(profile, "_project_profile", side_effect=replace_after):
            result = self.report(ledger, unchanged=False)
        self.failed(result)
        self.assertEqual(result["errors"], ["SNAPSHOT_CHANGED"])

    def test_deadline_stops_shared_ledger_and_invalid_budgets_never_inspect(self):
        ledger = self.ledger()
        def delay(current, argv):
            if len(current.events) == 1:
                time.sleep(0.04)
            return None
        ledger.hook = delay
        started = time.monotonic()
        self.failed(self.report(ledger, timeout_seconds=0.02))
        self.assertLess(time.monotonic() - started, 1)
        self.assert_no_private_body(ledger)
        for seconds in (True, 0, -1, float("nan"), float("inf"), 301, 10 ** 1000):
            with self.subTest(kind=type(seconds).__name__), \
                    mock.patch.object(profile, "_read_contract") as contract, \
                    self.assertRaises(admission.AdmissionError):
                profile.observe_stopped_profile(self.fixture.root, timeout_seconds=seconds, runner=ledger)
            contract.assert_not_called()

    def test_actual_contract_and_helper_are_pinned_before_snapshot_or_native_calls(self):
        contract = profile._read_contract(state.Budget(1))
        self.assertEqual({item["path"] for item in contract["files"]}, set(PUBLIC_PROFILE_PATHS))
        raw = profile.PROFILE_HEAD_HELPER.read_bytes()
        temporary_helper = self.root / "public-helper.ps1"
        temporary_helper.write_bytes(raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        with mock.patch.object(profile, "PROFILE_HEAD_HELPER", temporary_helper):
            self.assertEqual(profile._read_contract(state.Budget(1)), contract)
        temporary_helper.write_bytes(raw + b"# semantic drift\n")
        runner = mock.Mock(side_effect=AssertionError("Unqualified helper reached native call"))
        with mock.patch.object(profile, "PROFILE_HEAD_HELPER", temporary_helper), \
                mock.patch.object(state, "_read_snapshot", side_effect=AssertionError("Unqualified helper reached private inputs")):
            result = profile.observe_stopped_profile(self.fixture.root, runner=runner)
        self.failed(result)
        runner.assert_not_called()
        changed_contract = self.root / "public-contract.json"
        contract["files"][0]["sha256"] = "f" * 64
        changed_contract.write_bytes(encoded(contract))
        with mock.patch.object(profile, "PROFILE_CONTRACT", changed_contract), \
                mock.patch.object(state, "_read_snapshot", side_effect=AssertionError("Unqualified contract reached inputs")):
            result = profile.observe_stopped_profile(self.fixture.root, runner=runner)
        self.failed(result)
        runner.assert_not_called()

    def test_cli_requires_explicit_observation_and_rejects_apply_arbitrary_files_and_targets(self):
        cases = ([], ["--profile-file", PRIVATE], ["--output", PRIVATE], ["--apply"],
                 ["--target", PRIVATE], ["--timeout-seconds", "nan"])
        for extra in cases:
            args = ["--snapshot", str(self.fixture.root)]
            if extra:
                args.append("--observe-stopped-container")
            output, errors = io.StringIO(), io.StringIO()
            with mock.patch.object(profile, "observe_stopped_profile") as observe, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors), \
                    self.assertRaises(SystemExit) as failure:
                profile.main(args + extra)
            self.assertEqual(failure.exception.code, 2)
            observe.assert_not_called()
            self.assertNotIn(PRIVATE, output.getvalue() + errors.getvalue())

    def test_cli_success_and_operational_failure_codes_never_imply_admission(self):
        for failed in (False, True):
            result = {"admission": "BLOCKED", "errors": ["PROFILE_CONTENT_CHANGED"] if failed else []}
            output, errors = io.StringIO(), io.StringIO()
            with mock.patch.object(profile, "observe_stopped_profile", return_value=result) as observe, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                code = profile.main(["--snapshot", str(self.fixture.root), "--observe-stopped-container", "--json"])
            observe.assert_called_once()
            self.assertEqual(code, 3 if failed else 0)
            self.assertEqual(json.loads(output.getvalue())["admission"], "BLOCKED")
            self.assertEqual(errors.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
