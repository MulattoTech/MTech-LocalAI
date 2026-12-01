"""Independent guarded-reference qualification tests; no live SDK/runtime.

The one positive qualification uses the harness's fresh CPU-only child. All
failure injections below stop before that child or replace its bounded runner;
they never request a service, container, model, tool, or native workstation.
"""
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import stat
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest import mock

import offline_pilot_builder as builder
import offline_pilot_harness as harness


PRIVATE = "pilot-harness-private-canary-92af"


class QualificationAssertions:
    def assert_safe(self, result):
        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["kind"], "isolated_pilot_factory_qualification")
        self.assertEqual(result["admission"], "BLOCKED")
        self.assertIs(result["executable"], False)
        for flag in ("installed_factory_qualified", "full_sdk_validation_qualified", "platform_isolation_qualified"):
            self.assertIs(result[flag], False, flag)
        self.assertEqual(result["scope"], "reference_function_execution_with_synthetic_dependencies")
        self.assertTrue(result["limitations"])
        encoded = json.dumps(result, allow_nan=False)
        self.assertNotIn(PRIVATE, encoded)
        self.assertNotIn("Traceback", encoded)
        return result

    def assert_failed(self, result):
        self.assert_safe(result)
        self.assertEqual(result["qualification"], "failed")
        self.assertEqual(result["controls"], {})
        self.assertEqual(result["branches"], {})
        self.assertIs(type(result["error_code"]), str)
        self.assertLess(len(result["error_code"]), 100)


class ParentRefusalTests(QualificationAssertions, unittest.TestCase):
    def test_invalid_candidate_is_refused_before_any_child(self):
        candidate = builder.build_candidate()
        candidate[PRIVATE] = PRIVATE
        before = copy.deepcopy(candidate)
        with mock.patch.object(harness, "_run_child") as runner:
            result = harness.run_qualification(candidate)
        runner.assert_not_called()
        self.assert_failed(result)
        self.assertEqual(result["error_code"], "PILOT_CANDIDATE_INVALID")
        self.assertEqual(candidate, before)

    def test_non_mapping_candidate_inputs_never_reach_a_child(self):
        for candidate in (None, [], PRIVATE, True, 0, 1.0):
            with self.subTest(kind=type(candidate).__name__), \
                    mock.patch.object(harness, "_run_child") as runner:
                result = harness.run_qualification(candidate)
                runner.assert_not_called()
                self.assert_failed(result)
                self.assertEqual(result["error_code"], "PILOT_CANDIDATE_INVALID")

    def test_invalid_deadlines_are_refused_before_a_child(self):
        invalid = (None, True, False, PRIVATE, 0, -1, 30.000001,
                   float("nan"), float("inf"), -float("inf"), 10 ** 400)
        for timeout in invalid:
            with self.subTest(kind=type(timeout).__name__), \
                    mock.patch.object(harness, "_run_child") as runner:
                with self.assertRaises(ValueError) as failure:
                    harness.run_qualification(builder.build_candidate(), timeout_seconds=timeout)
                runner.assert_not_called()
                self.assertNotIn(PRIVATE, str(failure.exception))

    def test_missing_public_bundle_cannot_execute_a_child_or_disclose_its_path(self):
        with tempfile.TemporaryDirectory(prefix="pilot-missing-bundle-") as directory:
            missing = Path(directory) / PRIVATE
            with mock.patch.object(harness, "BUNDLE_PATH", missing), \
                    mock.patch.object(harness, "_run_child") as runner:
                result = harness.run_qualification(builder.build_candidate())
            runner.assert_not_called()
            self.assert_failed(result)
            self.assertFalse(missing.exists())

    def test_source_bundle_drift_is_refused_before_compile_or_child(self):
        original = Path(harness.BUNDLE_PATH).read_bytes()
        with tempfile.TemporaryDirectory(prefix="pilot-drift-bundle-") as directory:
            changed = Path(directory) / "public-source.json"
            changed.write_bytes(original + b"\n")
            before = changed.read_bytes()
            with mock.patch.object(harness, "BUNDLE_PATH", changed), \
                    mock.patch.object(harness, "_run_child") as runner:
                result = harness.run_qualification(builder.build_candidate())
            runner.assert_not_called()
            self.assert_failed(result)
            self.assertEqual(changed.read_bytes(), before)

    def test_unparseable_child_output_cannot_leave_positive_controls(self):
        for raw in (b"", b"{", b"\xff", b"[]", b"null", PRIVATE.encode(),
                    b'{"qualification":"complete","qualification":"failed"}',
                    b'{"qualification":"complete","value":1e999}'):
            with self.subTest(raw_size=len(raw)), \
                    mock.patch.object(harness, "_run_child", return_value=raw) as runner:
                result = harness.run_qualification(builder.build_candidate())
            runner.assert_called_once()
            self.assert_failed(result)

    def test_incomplete_claimed_success_from_child_is_refused(self):
        raw = json.dumps({"qualification": "complete", "admission": "BLOCKED",
                          "source_functions": [], "controls": {"safe": True},
                          "branches": {}, "guard": {"unexpected_denials": 0}}).encode()
        with mock.patch.object(harness, "_run_child", return_value=raw):
            result = harness.run_qualification(builder.build_candidate())
        self.assert_failed(result)

    def test_runner_errors_never_echo_exception_details(self):
        for failure in (OSError(PRIVATE), harness.HarnessError("HARNESS_TIME_LIMIT")):
            with self.subTest(kind=type(failure).__name__), \
                    mock.patch.object(harness, "_run_child", side_effect=failure):
                result = harness.run_qualification(builder.build_candidate())
            self.assert_failed(result)

    def test_oversized_or_nonbytes_child_reply_is_refused(self):
        for value in (b"x" * 65537, PRIVATE, None, bytearray(b"{}")):
            with self.subTest(kind=type(value).__name__), \
                    mock.patch.object(harness, "_run_child", return_value=value):
                result = harness.run_qualification(builder.build_candidate())
            self.assert_failed(result)


class ActualReferenceQualificationTests(QualificationAssertions, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.candidate = builder.build_candidate()
        cls.before = copy.deepcopy(cls.candidate)
        cls.result = harness.run_qualification(cls.candidate)

    def test_fresh_child_executes_reference_functions_with_explicit_synthetic_limits(self):
        result = self.assert_safe(self.result)
        self.assertEqual(result["qualification"], "complete")
        self.assertTrue(result["source_functions"])
        self.assertTrue(result["synthetic_boundaries"])
        self.assertTrue(result["controls"])
        self.assertTrue(result["branches"])
        self.assertEqual(result["guard"]["unexpected_denials"], 0)
        self.assertTrue(result["guard"]["self_tests"])
        for item in result["source_functions"]:
            self.assertTrue(item["id"])
            self.assertRegex(item["sha256"], r"\A[0-9a-f]{64}\Z")
        self.assertEqual(self.candidate, self.before)

    def test_recorded_execution_includes_constructor_and_actual_lazy_discovery(self):
        result = self.result
        executed = {item["id"] for item in result["source_functions"] if item["executed"]}
        required = {
            "server.launch_source", "server._decryption_context", "launch.finalize",
            "settings.create_agent", "settings.build_condenser", "settings.build_critic",
            "settings.noop_build_condenser", "auth.create_subscription_llm_from_config",
            "conversation.ensure_plugins_loaded", "conversation.register_file_based_agents",
            "plugins.load_available_plugins", "plugins.load_user_plugins", "plugins.load_project_plugins",
            "subagent.register_file_agents", "confirmation.should_confirm", "context.resolve_auto_skills",
        }
        self.assertTrue(required <= executed)
        self.assertEqual(len(result["source_functions"]), 42)
        self.assertEqual(len(executed), 35)
        for name in ("terminal_spec_only", "finish_control_retained", "inline_store_lookup_skipped",
                     "context_memory_off", "no_condenser", "no_critic", "no_mcp"):
            self.assertIs(result["controls"][name], True)
        for name in ("memory_overlay_detected", "ambient_plugin_attempt_detected",
                     "file_agent_attempt_detected", "hook_attempt_detected", "caught_denial_not_accepted"):
            self.assertIs(result["branches"][name], True)
        self.assertIn("FULL_SDK_IMPORT_AND_SCHEMA_VALIDATION_UNQUALIFIED", result["limitations"])
        self.assertIn("REAL_TOOL_INITIALIZATION_AND_INFERENCE_NOT_EXECUTED", result["limitations"])
        self.assertIn("PYTHON_INTERCEPTION_IS_NOT_OS_ISOLATION", result["limitations"])

    def test_guard_denials_identify_the_operations_that_were_actually_stopped(self):
        guard = self.result["guard"]
        expected = {"READ_OUTSIDE_FIXTURE", "WRITE_OUTSIDE_FIXTURE", "CORPUS_WRITE",
                    "NETWORK_DENIED", "PROCESS_DENIED", "IMPORT_DENIED", "METADATA_OUTSIDE_FIXTURE",
                    "PLUGIN_CONTENT_DENIED", "AGENT_CONTENT_DENIED", "HOOK_DENIED", "PROFILE_STORE_DENIED"}
        self.assertEqual(guard["events"], {code: 1 for code in expected})
        self.assertEqual(guard["expected_denials"], 11)
        self.assertEqual(guard["unexpected_denials"], 0)
        self.assertEqual(set(guard["self_tests"]),
                         {"outside_read", "outside_write", "corpus_write", "socket_creation",
                          "subprocess_creation", "unapproved_import", "outside_metadata",
                          "ambient_plugin", "file_agent", "hook_setup", "profile_store"})
        self.assertTrue(all(value is True for value in guard["self_tests"].values()))

    def test_public_bootstrap_manifest_has_a_bound_digest_without_physical_paths(self):
        result = self.result
        manifest = result["bootstrap_manifest"]
        self.assertGreater(len(manifest), 0)
        self.assertLessEqual(len(manifest), 256)
        self.assertEqual(sum(row["role"] == "interpreter" for row in manifest), 1)
        for row in manifest:
            self.assertEqual(set(row), {"role", "module_id", "basename", "bytes", "sha256"})
            self.assertNotIn("/", row["basename"])
            self.assertNotIn("\\", row["basename"])
            self.assertIs(type(row["bytes"]), int)
            if row["role"] == "interpreter":
                self.assertGreater(row["bytes"], 0)
            else:
                self.assertGreaterEqual(row["bytes"], 0)
                if row["bytes"] == 0:
                    self.assertEqual(row["sha256"], hashlib.sha256(b"").hexdigest())
            self.assertLessEqual(row["bytes"], 64 * 1024 * 1024)
            self.assertRegex(row["sha256"], r"\A[0-9a-f]{64}\Z")
        self.assertLessEqual(sum(row["bytes"] for row in manifest), 256 * 1024 * 1024)
        raw = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
        self.assertEqual(result["guard"]["bootstrap_manifest_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["guard"]["bootstrap_file_count"], len(manifest))
        self.assertEqual(result["python_runtime"], {"implementation": sys.implementation.name,
                                                    "version": list(sys.version_info[:3])})

    def forged(self, result):
        raw = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
        with mock.patch.object(harness, "_run_child", return_value=raw):
            self.assert_failed(harness.run_qualification(builder.build_candidate()))

    def test_claimed_success_cannot_omit_or_falsify_an_executed_source(self):
        for change in ("missing", "hash", "unexecuted", "all_unexecuted"):
            with self.subTest(change=change):
                result = copy.deepcopy(self.result)
                sources = result["source_functions"]
                if change == "missing":
                    sources.pop()
                elif change == "hash":
                    sources[0]["sha256"] = "0" * 64
                elif change == "unexecuted":
                    next(item for item in sources if item["id"] == "settings.create_agent")["executed"] = False
                else:
                    for item in sources:
                        item["executed"] = False
                self.forged(result)

    def test_failed_or_unknown_controls_cannot_be_promoted_to_completion(self):
        for group, key, value in (("controls", "terminal_spec_only", False),
                                  ("controls", "context_memory_off", None),
                                  ("controls", "inline_store_lookup_skipped", 1),
                                  ("branches", "memory_overlay_detected", False)):
            with self.subTest(group=group, key=key):
                result = copy.deepcopy(self.result)
                result[group][key] = value
                self.forged(result)
        result = copy.deepcopy(self.result)
        result[PRIVATE] = PRIVATE
        self.forged(result)

    def test_unexpected_or_misclassified_denials_cannot_count_as_a_guard_pass(self):
        for change in ("unexpected", "wrong_operation", "not_tested", "invalid_digest"):
            with self.subTest(change=change):
                result = copy.deepcopy(self.result)
                guard = result["guard"]
                if change == "unexpected":
                    guard["unexpected_denials"] = 1
                elif change == "wrong_operation":
                    del guard["events"]["NETWORK_DENIED"]
                    guard["events"]["IMPORT_DENIED"] += 1
                elif change == "not_tested":
                    guard["self_tests"]["outside_read"] = False
                else:
                    guard["bootstrap_manifest_sha256"] = "x" * 64
                self.forged(result)

    def test_bootstrap_protocol_rejects_drift_duplicates_and_path_disclosure(self):
        for change in ("digest", "count", "duplicate", "private_path", "qualified"):
            with self.subTest(change=change):
                result = copy.deepcopy(self.result)
                if change == "digest":
                    result["bootstrap_manifest"][0]["sha256"] = "0" * 64
                elif change == "count":
                    result["guard"]["bootstrap_file_count"] += 1
                elif change == "qualified":
                    result["installed_factory_qualified"] = True
                else:
                    if change == "duplicate":
                        result["bootstrap_manifest"].append(copy.deepcopy(result["bootstrap_manifest"][0]))
                    else:
                        result["bootstrap_manifest"][0]["basename"] = "/outside/" + PRIVATE
                    raw = json.dumps(result["bootstrap_manifest"], sort_keys=True,
                                     separators=(",", ":"), ensure_ascii=True).encode()
                    result["guard"]["bootstrap_file_count"] = len(result["bootstrap_manifest"])
                    result["guard"]["bootstrap_manifest_sha256"] = hashlib.sha256(raw).hexdigest()
                self.forged(result)

    def test_an_empty_interpreter_is_rejected_even_with_a_consistent_manifest_digest(self):
        result = copy.deepcopy(self.result)
        interpreter = next(row for row in result["bootstrap_manifest"] if row["role"] == "interpreter")
        interpreter["bytes"] = 0
        interpreter["sha256"] = hashlib.sha256(b"").hexdigest()
        raw = json.dumps(result["bootstrap_manifest"], sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True).encode()
        result["guard"]["bootstrap_manifest_sha256"] = hashlib.sha256(raw).hexdigest()
        self.forged(result)

    def test_cli_success_and_failure_exit_codes_do_not_activate_a_runtime(self):
        for result, expected_exit in ((self.result, 0), (harness._failed("HARNESS_TIME_LIMIT"), 3)):
            with self.subTest(expected_exit=expected_exit), \
                    mock.patch.object(harness, "run_qualification", return_value=result) as qualify, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                actual = harness.main(["--json"])
            self.assertEqual(actual, expected_exit)
            qualify.assert_called_once()
            self.assertEqual(json.loads(output.getvalue()), result)


class BoundedRunnerTests(unittest.TestCase):
    def test_owned_cpu_children_are_bounded_and_cleaned_without_environment_inheritance(self):
        original_popen = harness.subprocess.Popen
        scripts = (
            ("no_stdin_read", "import time; time.sleep(30)", 0.5, "HARNESS_TIME_LIMIT"),
            ("too_much_stdout", "import sys; sys.stdout.buffer.write(b'x' * 65537); sys.stdout.flush()", 3.0,
             "HARNESS_OUTPUT_TOO_LARGE"),
            ("stderr", "import sys; sys.stderr.write('" + PRIVATE + "')", 3.0, "HARNESS_CHILD_FAILED"),
        )
        for name, script, timeout, expected_code in scripts:
            with self.subTest(case=name):
                children = []
                owned_roots = []

                def spawn(_argv, **kwargs):
                    self.assertEqual(_argv[:4], [sys.executable, "-I", "-S", "-B"])
                    env = kwargs["env"]
                    for forbidden in ("HTTPS_PROXY", "OPENAI_API_KEY", "PYTHONPATH"):
                        self.assertNotIn(forbidden, env)
                    root = Path(env["SATELLIGENCE_PILOT_FIXTURE_ROOT"])
                    owned_roots.append(root)
                    self.assertEqual(kwargs["cwd"], root / "service")
                    self.assertEqual(env["HOME"], str(root / "home"))
                    self.assertEqual(env["OH_PERSISTENCE_DIR"], str(root / "state"))
                    # The original runner still owns its stdin/corpus/deadline,
                    # pipes/PID and cleanup. Only its fixed child is substituted
                    # with this explicit CPU-only fixture, which cannot use a
                    # service, endpoint or application executable.
                    child = original_popen([sys.executable, "-I", "-S", "-B", "-c", script], **kwargs)
                    children.append(child)
                    return child

                start = time.monotonic()
                try:
                    with mock.patch.dict(os.environ, {"HTTPS_PROXY": PRIVATE, "OPENAI_API_KEY": PRIVATE,
                                                       "PYTHONPATH": PRIVATE}, clear=False), \
                            mock.patch.object(harness.subprocess, "Popen", side_effect=spawn):
                        with self.assertRaises(harness.HarnessError) as failure:
                            harness._run_child(json.dumps(builder.build_candidate()).encode(), timeout)
                    self.assertEqual(str(failure.exception), expected_code)
                    self.assertNotIn(PRIVATE, str(failure.exception))
                    self.assertEqual(len(children), 1)
                    self.assertIsNotNone(children[0].poll())
                    self.assertTrue(all(not root.exists() for root in owned_roots))
                    self.assertLess(time.monotonic() - start, timeout + 2.5)
                finally:
                    # This is a test failure fallback for our own child only.
                    for child in children:
                        if child.poll() is None:
                            child.kill()
                            child.wait(timeout=2)


class HarnessCliPrivacyTests(unittest.TestCase):
    def test_rejected_apply_argument_does_not_echo_its_value(self):
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", str(Path(harness.__file__).resolve()), "--json", "--apply", PRIVATE],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=3,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(PRIVATE.encode(), result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)


class WindowsExecutableIdentityTests(unittest.TestCase):
    def test_observed_executable_stat_pair_allows_only_windows_cross_api_execute_bit_variance(self):
        # Mode values reproduce Python3.12.10's native python.exe observation:
        # lstat reports 0100777; fstat reports 0100666. Device/inode are synthetic
        # and equal; the known Windows path-birth versus handle-change ctime
        # distinction is also retained. No native path or volume ID is embedded.
        values = {"st_dev": 7, "st_ino": 314, "st_mode": 0o100777, "st_nlink": 1,
                  "st_size": 104952, "st_mtime_ns": 1744135056000000000,
                  "st_ctime_ns": 1744135056000000000,
                  "st_birthtime_ns": 1744135056000000000, "st_file_attributes": 32}
        path_info = SimpleNamespace(**values)
        handle = dict(values, st_mode=0o100666, st_ctime_ns=1787725042742697500)
        cases = [
            ("win32", "native_pair", {}, True),
            ("win32", "write_bit", {"st_mode": 0o100466}, False),
            ("win32", "read_bit", {"st_mode": 0o100266}, False),
            ("win32", "file_type", {"st_mode": stat.S_IFDIR | 0o666}, False),
            ("win32", "inode", {"st_ino": 315}, False),
            ("win32", "size", {"st_size": 104953}, False),
            ("win32", "birth_time", {"st_birthtime_ns": 1744135056000000001}, False),
            ("linux", "execute_bits_remain_significant", {"st_ctime_ns": values["st_ctime_ns"]}, False),
        ]
        for platform, case, update, expected in cases:
            with self.subTest(platform=platform, case=case), \
                    mock.patch.object(harness, "sys", SimpleNamespace(platform=platform)):
                self.assertIs(harness._same_open_identity(path_info, SimpleNamespace(**(handle | update))), expected)
        # Same-API comparisons retain every original identity field, including
        # mode and change time; the exception is confined to the open boundary.
        self.assertNotEqual(harness._identity(path_info), harness._identity(SimpleNamespace(**handle)))
        self.assertNotEqual(harness._identity(SimpleNamespace(**handle)),
                            harness._identity(SimpleNamespace(**(handle | {"st_ctime_ns": 1787725042742697501}))))


if __name__ == "__main__":
    unittest.main()
