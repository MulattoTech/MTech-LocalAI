"""Independent CPU-only tests of the owned no-message server qualifier.

No Docker, installed SDK, application endpoint, model or real user state is
accessed. Any process/network operation in a fixture is explicitly owned.
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

import installed_runtime as host_base
import server_workspace as host
import server_workspace_probe as probe
import test_installed_runtime as previous_tests


CANARY = "PUBLIC_SERVER_QUALIFICATION_CANARY"
HERE = Path(__file__).resolve().parent
STAGES = ("extra_source_pins", "owned_workspace", "server_imports", "derived_request",
          "event_loop_creation", "server_factory", "server_cleanup", "event_loop_cleanup",
          "imported_module_inventory")
QUALIFIED = ("extra_source_pins_matched", "owned_workspace_verified", "derived_request_validated",
             "no_message_service_factory_qualified", "service_cleanup_qualified",
             "event_loop_cleanup_qualified")
UNQUALIFIED = ("full_fastapi_application_qualified", "http_authentication_qualified",
               "conversation_lease_lifecycle_qualified", "full_agent_tool_initialization_qualified",
               "first_message_ambient_paths_qualified", "normal_interpreter_and_sdk_shutdown_qualified",
               "model_or_inference_qualified", "compiled_canvas_server_qualified",
               "live_application_admission_qualified")


def setUpModule():
    # The product probe runs only in its Linux container. Windows may lack the
    # native _socket.socketpair primitive entirely. Pure guard-logic fixtures
    # need only capture a callable, not execute it; make that narrow model
    # explicit and fail if any test accidentally uses it. Real descriptor tests
    # remain Linux-only and never substitute a TCP-emulated pair.
    if sys.platform == "win32" and not hasattr(probe._socket, "socketpair"):
        patcher = mock.patch.object(probe._socket, "socketpair", create=True,
                                    side_effect=AssertionError("native Unix primitive unavailable in this fixture"))
        patcher.start()
        unittest.addModuleCleanup(patcher.stop)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def candidate():
    return json.loads((HERE.parent / "agent-canvas/offline-pilot-candidate-20261120.json").read_bytes())


def remove_owned_tree(root):
    if root.exists():
        # Fixtures deliberately contain read-only public files/directories.
        for path in root.rglob("*"):
            if not path.is_symlink():
                path.chmod(0o700)
        root.chmod(0o700)
        shutil.rmtree(root)


def positive_report(manifest):
    """Synthetic extension around one immutable historical public baseline.

    This fixture supplies no installed SDK evidence for the new server route.
    Exact source/body bindings come from the public candidate/contract; the
    lifecycle observations below are explicit synthetic claims for validation.
    """
    raw = (HERE.parent / "agent-canvas/installed-runtime-qualification-20261120.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "fae40dc624b5a1da6e126331e84466a51ab0e410471760d1922901460667b536"
    baseline = json.loads(raw)["report"]["probe"]
    source = json.loads((HERE / "server-workspace-contract.json").read_bytes())
    records = [{key: entry[key] for key in ("path", "bytes", "sha256")} for entry in source["files"]]
    public_candidate = candidate()
    files = {entry["path"]: dict(entry) for entry in public_candidate["corpus"]["files"]}
    for path, body in {".git/HEAD": b"ref: refs/heads/pilot\n",
                       ".git/config": b"[core]\n\trepositoryformatversion = 0\n\tbare = false\n"}.items():
        files[path] = {"path": path, "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}
    workspace_records = [files[path] for path in sorted(files)]
    request = public_candidate["request"]
    request["workspace"]["working_dir"] = "/pilot/workspace"
    entry = next(item for item in manifest if item["name"] == "server_workspace_probe.py")
    factory_true = (
        "real_conversation_service", "real_event_service", "real_local_conversation",
        "created_new_conversation", "one_owned_conversation", "conversation_id_matches",
        "workspace_matches_owned_copy", "always_confirm", "security_analyzer_none", "event_log_empty",
        "agent_not_ready", "plugins_not_loaded", "hook_processor_not_created", "tools_not_initialized",
        "run_task_absent", "goal_task_absent", "bash_service_absent", "webhooks_empty", "browser_disabled",
        "single_concurrent_run", "lease_disabled_by_explicit_configuration", "idle_eviction_disabled",
        "max_iterations_eight", "stuck_detection_enabled", "central_renewal_task_created",
        "autotitle_disabled", "no_credentials_or_mcp_provider", "skill_loading_flags_and_memory_disabled",
        "explicit_skills_and_context_secrets_empty", "condenser_and_critic_disabled", "one_terminal_spec",
        "finish_only_default_control", "mcp_empty", "tool_concurrency_one", "candidate_llm_retained",
        "initial_state_subscription_activity_expected", "returned_id_matches")
    factory = dict.fromkeys(factory_true, True)
    factory.update(final_materialized_tool_map_qualified=False, conversation_lease_lifecycle_qualified=False)
    cleanup = dict.fromkeys(("service_map_cleared", "record_map_cleared", "credential_map_cleared",
                             "central_renewal_task_cancelled", "idle_eviction_task_absent", "run_executor_released",
                             "service_fully_entered", "event_service_closed", "local_conversation_closed"), True)
    cleanup["normal_sdk_or_interpreter_shutdown_qualified"] = False
    old_modules = baseline["provenance"]["imported_modules"]
    existing = {entry["module"] for entry in old_modules["sdk_server_tools_modules"]}
    added = []
    for name in ("openhands.agent_server.conversation_service", "openhands.agent_server.event_service"):
        if name not in existing:
            filename = "/usr/local/lib/python3.13/site-packages/" + name.replace(".", "/") + ".py"
            base_pins = json.loads((HERE / "installed-runtime-contract.json").read_bytes())["files"]
            pin = next(item for item in [*records, *base_pins] if item["path"] == filename)
            added.append({"module": name, "origin": "site-packages/" + name.replace(".", "/") + ".py",
                          "bytes": pin["bytes"], "sha256": pin["sha256"]})
    inventory = {key: value for key, value in old_modules.items() if key != "sdk_server_tools_modules"}
    inventory.update(new_sdk_server_tools_modules=added, baseline_module_records_retained=True)
    server = {
        "contract_sha256": "0e4ed3cddb8e418ea19ab5b3079df14c71b474c4cb9faf74b326590cb3aa2bd8",
        "entry_source": {"origin": "probe/server_workspace_probe.py", "bytes": entry["bytes"],
                         "sha256": entry["sha256"], "identity_verified_by_host_not_process": True},
        "stages": [{"name": name, "status": "PASS", "code": "COMPLETED"} for name in STAGES],
        "qualifications": {**dict.fromkeys(QUALIFIED, True), **dict.fromkeys(UNQUALIFIED, False)},
        "controls": {"factory": factory,
                     "persistence": {"meta_json_present": True, "base_state_json_present": True,
                                     "fresh_owned_conversation_only": True, "contents_emitted": False},
                     "fresh_state": dict.fromkeys(("settings_file_absent_before", "settings_store_empty",
                                    "default_memory_disabled", "process_telemetry_disabled", "settings_file_absent_after"), True),
                     "cleanup": cleanup,
                     "event_loop_cleanup": {"other_asyncio_tasks_absent": True,
                         "async_generators_shutdown_observed": True, "default_executor_threads_observed_joined": True,
                         "default_executor_thread_count": 1, "all_sdk_threads_or_normal_shutdown_qualified": False}},
        "provenance": {
            "extra_source_pins": {"contract_sha256": host.CONTRACT_SHA256, "matched_files": 13,
                "matched_bytes": 4378339, "manifest_sha256": hashlib.sha256(canonical(records)).hexdigest(),
                "files": records, "full_native_library_closure_qualified": False},
            "workspace": {"files": workspace_records, "directories": [".git", ".git/objects", ".git/refs", ".git/refs/heads", "docs"],
                "manifest_sha256": hashlib.sha256(canonical(workspace_records)).hexdigest(), "public_corpus_files": 4,
                "git_metadata_files": 2, "source_checkout_or_private_state_copied": False, "git_commits_or_remotes_created": False},
            "request": {"base_candidate_sha256": host_base.CANDIDATE_SHA256,
                "derived_request_sha256": hashlib.sha256(canonical(request)).hexdigest(),
                "changed_fields": ["workspace.working_dir"], "conversation_id_preserved": True},
            "imported_modules": inventory},
        "guard": {"unexpected_denials": 0, "counts": {}, "denied_process_attempts": [],
            "application_methods_stubbed_to_success": False, "python_interception_is_os_sandbox": False,
            "all_subprocess_internals_intercepted": False,
            "git_validation": {"source_verified": True, "binary_verified": True, "environment_rechecked": True,
                "validation_calls": 1, "process_attempts": 1, "returncode": 0, "expected_output_observed": True,
                "completed": True, "window_closed": True},
            "asyncio_self_pipe": {"source_verified": True, "loop_creations": 1, "raw_socketpair_attempts": 1,
                "socket_creation_attempts": 2, "socket_pair_observed": True, "wakeup_send_attempts": 1,
                "wakeup_bytes_sent": 1, "wakeup_read_attempts": 2, "wakeup_bytes_received": 1,
                "closed_or_never_opened": True, "window_closed": True, "completed": True}},
        "captured_output": {"observed_bytes": 0, "hashed_prefix_bytes": 0,
            "sha256": hashlib.sha256(b"").hexdigest(), "overflow": False, "raw_content_emitted": False,
            "scope": "python_stdout_and_stderr_streams"},
        "limits": {"overall_cooperative_seconds": 60.0, "report_bytes": 131072,
                   "python_log_bytes": 262144, "separate_host_deadline_and_cleanup_required": True},
        "elapsed_ms": 20000.0, "error_code": None}
    return {"schema_version": 1, "scope": "installed_no_message_server_factory_owned_workspace",
            "admission": "BLOCKED", "activation_released": False, "completed": True,
            "baseline": baseline, "server": server, "elapsed_ms": 20000.0, "error_code": None}


class HostReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="server-report-fixture-"))
        cls.addClassCleanup(remove_owned_tree, cls.root)
        cls.manifest = host.stage_inputs(cls.root / "inputs")
        cls.positive = positive_report(cls.manifest)

    def setUp(self):
        self.report = copy.deepcopy(self.positive)

    def test_positive_synthetic_protocol_is_accepted_without_runtime_promotion(self):
        self.assertIs(host.validate_probe_report(self.report, self.manifest), self.report)
        self.assertTrue(host.probe_succeeded(self.report))
        self.assertEqual(self.report["admission"], "BLOCKED")
        self.assertFalse(self.report["activation_released"])
        self.assertTrue(all(self.report["server"]["qualifications"][key] is False for key in UNQUALIFIED))

    def test_shared_capture_budget_and_prefix_consistency_cannot_claim_success(self):
        mutations = (
            (0, 262145, 262144, False),
            (100, 262144, 262144, False),
            (0, 4, 0, False),
            (0, 0, 1, False),
        )
        for baseline_bytes, observed, prefix, overflow in mutations:
            with self.subTest(values=(baseline_bytes, observed, prefix, overflow)):
                report = copy.deepcopy(self.positive)
                report["baseline"]["captured_output"].update(observed_bytes=baseline_bytes,
                                                            hashed_prefix_bytes=baseline_bytes)
                report["server"]["captured_output"].update(observed_bytes=observed,
                                                          hashed_prefix_bytes=prefix, overflow=overflow)
                with self.assertRaises(host_base.QualificationError):
                    host.validate_probe_report(report, self.manifest)

    def test_source_entry_and_request_bindings_refuse_drift(self):
        paths = (("server", "contract_sha256"), ("server", "entry_source", "sha256"),
                 ("server", "provenance", "extra_source_pins", "manifest_sha256"),
                 ("server", "provenance", "request", "derived_request_sha256"),
                 ("server", "provenance", "workspace", "manifest_sha256"))
        for path in paths:
            with self.subTest(path=path):
                report = copy.deepcopy(self.positive); target = report
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = "0" * 64
                with self.assertRaises(host_base.QualificationError) as caught:
                    host.validate_probe_report(report, self.manifest)
                self.assertNotIn(CANARY, str(caught.exception))
        manifest = copy.deepcopy(self.manifest); manifest[-1] = manifest[0]
        with self.assertRaises(host_base.QualificationError):
            host.validate_probe_report(self.report, manifest)

    def test_no_message_cleanup_and_unreleased_claims_are_required(self):
        mutations = (
            ("factory", "event_log_empty", False), ("factory", "run_task_absent", False),
            ("factory", "tools_not_initialized", False), ("factory", "always_confirm", 1),
            ("fresh_state", "settings_store_empty", False),
            ("cleanup", "central_renewal_task_cancelled", False),
            ("cleanup", "event_service_closed", False),
            ("event_loop_cleanup", "default_executor_threads_observed_joined", False),
            ("event_loop_cleanup", "all_sdk_threads_or_normal_shutdown_qualified", True),
        )
        for section, key, value in mutations:
            with self.subTest(section=section, key=key):
                report = copy.deepcopy(self.positive)
                report["server"]["controls"][section][key] = value
                with self.assertRaises(host_base.QualificationError):
                    host.validate_probe_report(report, self.manifest)
        for key in UNQUALIFIED:
            with self.subTest(unreleased=key):
                report = copy.deepcopy(self.positive)
                report["server"]["qualifications"][key] = True
                with self.assertRaises(host_base.QualificationError):
                    host.validate_probe_report(report, self.manifest)

    def test_guard_source_counts_and_cleanup_cannot_be_forged(self):
        for section, key, value in (
            ("git_validation", "environment_rechecked", False),
            ("git_validation", "process_attempts", 0), ("git_validation", "returncode", True),
            ("asyncio_self_pipe", "source_verified", False),
            ("asyncio_self_pipe", "raw_socketpair_attempts", 0),
            ("asyncio_self_pipe", "socket_creation_attempts", 3),
            ("asyncio_self_pipe", "closed_or_never_opened", False),
            ("asyncio_self_pipe", "window_closed", False),
            ("asyncio_self_pipe", "wakeup_bytes_received", 2),
        ):
            with self.subTest(section=section, key=key):
                report = copy.deepcopy(self.positive)
                report["server"]["guard"][section][key] = value
                with self.assertRaises(host_base.QualificationError):
                    host.validate_probe_report(report, self.manifest)
        self.report["server"]["guard"].update(counts={"CAUGHT_REFUSAL": 1}, unexpected_denials=1)
        with self.assertRaises(host_base.QualificationError):
            host.validate_probe_report(self.report, self.manifest)

    def test_baseline_success_does_not_promote_an_unattempted_server(self):
        server = self.report["server"]
        server["qualifications"] = dict.fromkeys((*QUALIFIED, *UNQUALIFIED), False)
        server["stages"] = [{"name": name, "status": "NOT_RUN", "code": "PREVIOUS_STAGE_REQUIRED"}
                            for name in STAGES]
        server["stages"][0].update(status="FAILED", code="PUBLIC_SOURCE_DRIFT")
        server["controls"] = {}; server["provenance"] = {}
        server["guard"] = probe.ServerEffectGuard().server_result()
        server["error_code"] = self.report["error_code"] = "PUBLIC_SOURCE_DRIFT"
        host.validate_probe_report(self.report, self.manifest)
        self.assertFalse(host.probe_succeeded(self.report))
        self.assertTrue(self.report["baseline"]["qualifications"]["direct_local_conversation_qualified"])

    def test_unknown_error_values_and_extra_report_fields_are_refused(self):
        for code in (CANARY.lower() + "/private", {"private": CANARY}, object()):
            with self.subTest(type=type(code).__name__):
                report = copy.deepcopy(self.positive)
                report["error_code"] = report["server"]["error_code"] = code
                with self.assertRaises(host_base.QualificationError) as caught:
                    host.validate_probe_report(report, self.manifest)
                self.assertNotIn(CANARY, str(caught.exception))
        self.report["private"] = CANARY
        with self.assertRaises(host_base.QualificationError):
            host.validate_probe_report(self.report, self.manifest)


class PlanAndInputsTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="server-plan-fixture-"))
        self.addCleanup(remove_owned_tree, self.root)

    def test_recipe_changes_only_owned_identity_entry_and_fresh_cache(self):
        old = host_base.build_plan(self.root, previous_tests.RUN, previous_tests.IMAGE_ENV)
        new = host.build_plan(self.root, previous_tests.RUN, previous_tests.IMAGE_ENV)
        self.assertEqual(new["name"], "satelligence-b01k-" + previous_tests.RUN)
        self.assertEqual(new["qualifier"], "b01k")
        for key in ("environment", "binds", "entrypoint", "input_dir", "run_id"):
            self.assertEqual(new[key], old[key])
        expected = list(old["command"])
        index = expected.index("/opt/pilot/installed_runtime_probe.py")
        expected[index:index + 1] = ["-X", "pycache_prefix=/pilot/cache/pyc", "/opt/pilot/server_workspace_probe.py"]
        self.assertEqual(new["command"], expected)
        self.assertNotIn("-X", old["command"])
        self.assertEqual(new["create_args"][new["create_args"].index("--network") + 1], "none")
        self.assertIn("--read-only", new["create_args"])
        self.assertEqual(new["create_args"][new["create_args"].index("--cap-drop") + 1], "ALL")
        self.assertNotIn(CANARY, " ".join(new["command"]))
        meta = previous_tests.metadata(new)
        meta["Config"]["Labels"][host_base.LABEL] = "b01k"
        host_base.validate_created(meta, new)
        with self.assertRaises(host_base.QualificationError):
            host_base._owned(meta, old, previous_tests.CONTAINER)
        meta["Config"]["Labels"][host_base.LABEL] = "b01j"
        with self.assertRaises(host_base.QualificationError):
            host_base._owned(meta, new, previous_tests.CONTAINER)

    def test_staging_contains_only_five_public_inputs_and_exact_corpus(self):
        target = self.root / "inputs"; manifest = host.stage_inputs(target)
        expected = {"candidate.json", "public-source-pins.json", "installed_runtime_probe.py",
                    "server_workspace_probe.py", "server-source-pins.json"}
        self.assertEqual({item["name"] for item in manifest}, expected)
        self.assertEqual({path.name for path in target.iterdir()}, expected | {"corpus"})
        for item in manifest:
            raw = (target / item["name"]).read_bytes()
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (item["bytes"], item["sha256"]))
        host_base.validate_corpus(target / "corpus")
        before = {path.relative_to(target).as_posix(): path.read_bytes()
                  for path in target.rglob("*") if path.is_file()}
        with self.assertRaises(FileExistsError):
            host.stage_inputs(target)
        self.assertEqual(before, {path.relative_to(target).as_posix(): path.read_bytes()
                                 for path in target.rglob("*") if path.is_file()})

    def test_changed_contract_refuses_before_any_runtime_command(self):
        with mock.patch.object(host, "CONTRACT_SHA256", "0" * 64), \
             mock.patch.object(host_base.subprocess, "Popen", side_effect=AssertionError("unexpected process")):
            with self.assertRaises(host_base.QualificationError) as caught:
                host.stage_inputs(self.root / "inputs")
        self.assertEqual(caught.exception.code, "SERVER_CONTRACT_PIN_MISMATCH")
        self.assertFalse((self.root / "inputs/server_workspace_probe.py").exists())


class ServerDockerLedger(previous_tests.FakeDockerLedger):
    """Reuse only common strict Docker shapes; new create/lookup are explicit."""
    def __call__(self, argv, **limits):
        args = list(argv)
        if args[:2] == ["docker", "--config"] and args[5:7] == ["container", "ls"]:
            self.root = Path(args[2]).parent
            command = args[5:]; self.calls.append(("ls", command))
            assert command == ["container", "ls", "--all", "--no-trunc", "--filter",
                               "name=^/satelligence-b01k-" + previous_tests.RUN + "$", "--format", "{{.ID}}"]
            return (previous_tests.CONTAINER + "\n").encode() if self.exists else b""
        if args[:2] == ["docker", "--config"] and args[5:7] == ["container", "create"]:
            command = args[5:]; self.calls.append(("create", command))
            self.plan = host.build_plan(self.root / "inputs", previous_tests.RUN, previous_tests.IMAGE_ENV)
            assert command == self.plan["create_args"]
            self.object = previous_tests.metadata(self.plan)
            self.object["Config"]["Labels"][host_base.LABEL] = "b01k"
            self.created = self.exists = True
            Path(self.plan["cidfile"]).write_text(previous_tests.CONTAINER + "\n", encoding="ascii")
            if self.failure == "create_timeout":
                raise host_base.QualificationError("COMMAND_TIMEOUT")
            return (previous_tests.CONTAINER + "\n").encode()
        return super().__call__(argv, **limits)


class HostLifecycleTests(unittest.TestCase):
    def run_fake(self, failure=None):
        ledger = ServerDockerLedger(failure=failure)
        self.addCleanup(ledger.dispose_retained_test_inputs)
        # Manifest content is deterministic and bound again by real staging.
        root = Path(tempfile.mkdtemp(prefix="server-ledger-report-"))
        self.addCleanup(remove_owned_tree, root)
        ledger.report = positive_report(host.stage_inputs(root / "inputs"))
        with mock.patch.object(host_base.uuid, "uuid4", return_value=types.SimpleNamespace(hex=previous_tests.RUN)), \
             mock.patch.object(host_base.subprocess, "Popen", side_effect=AssertionError("real process forbidden")):
            report = host.run_qualification(runner=ledger)
        return ledger, report

    def test_valid_recipe_reports_success_only_after_exact_id_cleanup(self):
        ledger, report = self.run_fake()
        self.assertTrue(report["completed"])
        self.assertTrue(report["cleanup_confirmed"])
        self.assertTrue(report["input_cleanup_confirmed"])
        self.assertEqual(report["qualification_result"], "SERVER_FACTORY_NO_MESSAGE_QUALIFIED")
        self.assertEqual(report["scope"], "installed_server_factory_cpu_only")
        self.assertEqual(report["admission"], "BLOCKED")
        self.assertFalse(report["activation_released"])
        self.assertTrue(ledger.removed)
        self.assertFalse(ledger.root.exists())
        removals = [args for kind, args in ledger.calls if kind == "rm"]
        self.assertEqual(removals, [["container", "rm", previous_tests.CONTAINER]])

    def test_late_cleanup_failure_clears_host_success_but_retains_inner_evidence(self):
        ledger, report = self.run_fake("rm_failure")
        self.assertFalse(report["completed"])
        self.assertFalse(report["cleanup_confirmed"])
        self.assertEqual(report["qualification_result"], "CONSTRUCTION_BLOCKED")
        self.assertTrue(report["probe"]["server"]["qualifications"]["no_message_service_factory_qualified"])
        # Validated evidence from the exited probe remains historical evidence;
        # only overall qualification/cleanup acceptance is withdrawn.
        self.assertEqual(report["model_requests"], 0)
        self.assertTrue(report["owned_input_retained"])
        self.assertNotIn(CANARY, json.dumps(report))

    def test_ambiguous_create_and_wait_failure_still_use_only_captured_owned_identity(self):
        for failure in ("create_timeout", "wait_timeout", "logs_overflow"):
            with self.subTest(failure=failure):
                ledger, report = self.run_fake(failure)
                self.assertFalse(report["completed"])
                self.assertTrue(report["cleanup_confirmed"])
                self.assertTrue(ledger.removed)
                for kind, args in ledger.calls:
                    if kind in ("kill", "rm"):
                        self.assertEqual(args[-1], previous_tests.CONTAINER)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="server-owned-workspace-"))
        self.addCleanup(remove_owned_tree, self.root)
        inputs = self.root / "inputs"; host.stage_inputs(inputs)
        self.public = candidate(); self.corpus = inputs / "corpus"
        self.workspace = self.root / "workspace"
        self.original = {path.relative_to(self.corpus).as_posix(): path.read_bytes()
                         for path in self.corpus.rglob("*") if path.is_file()}
        for patcher in (mock.patch.object(probe, "WORKSPACE", self.workspace),
                        mock.patch.object(probe.base, "CORPUS", self.corpus)):
            patcher.start(); self.addCleanup(patcher.stop)

    @unittest.skipUnless(sys.platform == "linux", "actual POSIX workspace identity/mode fixture requires Linux")
    def test_owned_copy_is_exact_and_source_corpus_remains_unchanged(self):
        manifest = probe._prepare_workspace(self.public)
        self.assertEqual(manifest["public_corpus_files"], 4)
        self.assertEqual(manifest["git_metadata_files"], 2)
        self.assertEqual((self.workspace / ".git/HEAD").read_bytes(), b"ref: refs/heads/pilot\n")
        self.assertEqual((self.workspace / ".git/config").read_bytes(),
                         b"[core]\n\trepositoryformatversion = 0\n\tbare = false\n")
        self.assertFalse(manifest["source_checkout_or_private_state_copied"])
        self.assertFalse(manifest["git_commits_or_remotes_created"])
        for name, raw in self.original.items():
            self.assertEqual((self.workspace / name).read_bytes(), raw)
            self.assertEqual((self.corpus / name).read_bytes(), raw)
        self.assertEqual(probe._workspace_manifest(self.public), manifest)
        with self.assertRaises(probe.base.ProbeError):
            probe._prepare_workspace(self.public)

    @unittest.skipUnless(sys.platform == "linux", "actual POSIX workspace identity/mode fixture requires Linux")
    def test_extra_workspace_content_writable_member_and_byte_drift_refuse(self):
        probe._prepare_workspace(self.public)
        extra = self.workspace / "unexpected.txt"; extra.write_text(CANARY)
        with self.assertRaises(probe.base.ProbeError):
            probe._workspace_manifest(self.public)
        extra.unlink()
        readme = self.workspace / "README.md"; readme.chmod(0o644)
        with self.assertRaises(probe.base.ProbeError):
            probe._workspace_manifest(self.public)
        readme.write_bytes(b"altered public fixture\n"); readme.chmod(0o444)
        with self.assertRaises(probe.base.ProbeError):
            probe._workspace_manifest(self.public)
        self.assertEqual((self.corpus / "README.md").read_bytes(), self.original["README.md"])

    @unittest.skipUnless(sys.platform == "linux", "actual POSIX workspace identity/mode fixture requires Linux")
    def test_symlink_member_is_not_accepted_as_matching_corpus(self):
        probe._prepare_workspace(self.public)
        target = self.workspace / "README.md"; target.chmod(0o600); target.unlink()
        try:
            target.symlink_to(self.corpus / "README.md")
        except OSError:
            self.skipTest("platform does not permit unprivileged real symlink creation")
        with self.assertRaises(probe.base.ProbeError):
            probe._workspace_manifest(self.public)

    def test_derived_request_changes_only_workspace_and_requires_actual_policy_readback(self):
        # This is a request-boundary test with an explicit synthetic model. It
        # does not qualify Pydantic, the installed SDK, or the real factory.
        received = []
        def validate(data):
            received.append(copy.deepcopy(data))
            value = types.SimpleNamespace(**data)
            value.model_fields_set = set(data) - {key for key in ("agent", "agent_settings") if data.get(key) is None}
            value.workspace = types.SimpleNamespace(**data["workspace"])
            value.confirmation_policy = type("AlwaysConfirm", (), {})()
            return value
        modules = (None, None, None, types.SimpleNamespace(StartConversationRequest=types.SimpleNamespace(model_validate=validate)))
        original = copy.deepcopy(self.public)
        request, info = probe._derived_request(self.public, modules)
        expected = copy.deepcopy(original["request"]); expected["workspace"]["working_dir"] = str(self.workspace)
        self.assertEqual(received, [expected]); self.assertEqual(self.public, original)
        self.assertEqual(info["changed_fields"], ["workspace.working_dir"])
        self.assertIsNone(request.initial_message)
        def wrong(data):
            value = validate(data); value.initial_message = CANARY; return value
        modules[3].StartConversationRequest.model_validate = wrong
        with self.assertRaises(probe.base.ProbeError) as caught:
            probe._derived_request(self.public, modules)
        self.assertNotIn(CANARY, str(caught.exception))


def source_tagged_facade(name, body, *, module, path, line, namespace):
    """Own fixture code with source-shaped frames, not copied SDK/CPython code."""
    scope = {"__name__": module, **namespace}
    exec(compile("\n" * (line - 1) + body, path, "exec"), scope)
    return scope[name]


@unittest.skipUnless(sys.platform == "linux", "real AF_UNIX primitive/descriptor fixture requires Linux")
class SelfPipeTests(unittest.TestCase):
    def make_pipe(self):
        guard = probe.ServerEffectGuard(); guard.active = True
        guard.mark_sources_verified(); guard.stage = "event_loop_creation"; guard.open_loop_window()
        pair = source_tagged_facade("socketpair", "def socketpair(family, kind, proto):\n    return guard.raw_socketpair(family, kind, proto)\n",
            module="socket", path=probe.SOCKET_SOURCE, line=657, namespace={"guard": guard})
        loop = types.SimpleNamespace(closed=False)
        loop.is_closed = lambda: loop.closed
        maker = source_tagged_facade("_make_self_pipe", '''def _make_self_pipe(self):
    frame = sys._getframe()
    guard.enter_make_self_pipe(frame)
    first, second = pair(socket.AF_UNIX, socket.SOCK_STREAM, 0)
    self._ssock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM, 0, fileno=first.detach())
    self._csock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM, 0, fileno=second.detach())
    for current in (self._ssock, self._csock):
        guard.track_self_pipe_socket((current, socket.AF_UNIX, socket.SOCK_STREAM, 0))
        current.setblocking(False)
    guard.leave_make_self_pipe(frame, None)
''', module="asyncio.selector_events", path=probe.SELECTOR_SOURCE, line=118,
            namespace={"guard": guard, "pair": pair, "socket": socket, "sys": sys})
        maker(loop)
        self.addCleanup(loop._ssock.close); self.addCleanup(loop._csock.close)
        send = source_tagged_facade("_write_to_self", "def _write_to_self(self, data=b'\\0', flags=0):\n    return guard.self_pipe_send(self._csock, data, flags)\n",
            module="asyncio.selector_events", path=probe.SELECTOR_SOURCE, line=141, namespace={"guard": guard})
        recv = source_tagged_facade("_read_from_self", "def _read_from_self(self, count=4096, flags=0):\n    return guard.self_pipe_recv(self._ssock, count, flags)\n",
            module="asyncio.selector_events", path=probe.SELECTOR_SOURCE, line=129, namespace={"guard": guard})
        return guard, loop, send, recv

    def test_actual_owned_unix_wakeup_round_trip_and_descriptor_cleanup(self):
        guard, loop, send, recv = self.make_pipe()
        self.assertEqual(send(loop), 1)
        self.assertEqual(recv(loop), b"\0")
        loop._ssock.close(); loop._csock.close(); loop.closed = True
        guard.close_loop_window()
        evidence = guard.server_result()
        self.assertEqual(evidence["unexpected_denials"], 0)
        self.assertTrue(evidence["asyncio_self_pipe"]["completed"])
        self.assertEqual(evidence["asyncio_self_pipe"]["raw_socketpair_attempts"], 1)
        self.assertEqual(evidence["asyncio_self_pipe"]["socket_creation_attempts"], 2)
        self.assertEqual(evidence["asyncio_self_pipe"]["wakeup_bytes_sent"], 1)

    def test_wrong_caller_payload_endpoint_counts_and_open_descriptors_refuse(self):
        guard, loop, send, recv = self.make_pipe()
        operations = [lambda: guard.self_pipe_send(loop._csock, b"\0"),
                      lambda: send(loop, CANARY.encode()), lambda: send(loop, b"\0", 1),
                      lambda: recv(loop, 4095),
                      lambda: guard.raw_socketpair(socket.AF_INET, socket.SOCK_STREAM, 0),
                      lambda: guard.track_self_pipe_socket((loop._csock, socket.AF_UNIX, socket.SOCK_STREAM, 0))]
        for operation in operations:
            with self.subTest(operation=operations.index(operation)), self.assertRaises(probe.base.GuardDenied):
                operation()
        guard._pipe["wakeup_send_attempts"] = 256
        with self.assertRaises(probe.base.GuardDenied):
            send(loop)
        with self.assertRaises(probe.base.GuardDenied):
            guard.close_loop_window()
        self.assertFalse(guard.server_result()["asyncio_self_pipe"]["completed"])
        self.assertNotIn(CANARY, json.dumps(guard.server_result()))

    def test_nonzero_received_payload_is_latched_and_never_reported(self):
        guard, loop, send, recv = self.make_pipe()
        loop._csock.send(b"x")  # Own socket only; deliberately bypass facade for adversarial input.
        with self.assertRaises(probe.base.GuardDenied):
            recv(loop)
        self.assertEqual(guard.server_result()["counts"], {"SELF_PIPE_READ_RESULT_INVALID": 1})


class GitAndExecutionGuardTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="server-git-logic-")
        self.addCleanup(self.temporary.cleanup)
        # These fixtures model only argument/frame policy, with no process or
        # workspace I/O. Use one owned canonical path on each test platform;
        # '/pilot/workspace' is already canonical inside the Linux product.
        patcher = mock.patch.object(probe, "WORKSPACE", (Path(self.temporary.name) / "workspace").resolve())
        patcher.start(); self.addCleanup(patcher.stop)

    def guard(self):
        guard = probe.ServerEffectGuard(); guard.active = True; guard.mark_sources_verified()
        guard.stage = "server_factory"; guard._git["validation_calls"] = 1
        return guard

    def test_git_requires_live_ancestor_exact_argv_workspace_and_single_call(self):
        for mismatch in ("ancestor", "command", "workspace", "environment", "repeat"):
            with self.subTest(mismatch=mismatch):
                guard = self.guard(); guard._git_frame = sys._getframe(); guard._git_subprocess_frame = sys._getframe()
                args = ["git", ["git", "rev-parse", "--git-dir"], str(probe.WORKSPACE), None]
                if mismatch == "ancestor": guard._git_frame = object()
                if mismatch == "command": args[1] = ["git", "init"]
                if mismatch == "workspace": args[2] = "/projects/MTerm-CLI"
                if mismatch == "environment": args[3] = dict(host_base.PROCESS_ENV)
                if mismatch == "repeat": guard._git["process_attempts"] = 1
                with mock.patch.dict(os.environ, host_base.PROCESS_ENV, clear=True):
                    with self.assertRaises(probe.base.GuardDenied):
                        guard.track_git_process(tuple(args))
        guard = self.guard(); guard._git_frame = sys._getframe(); guard._git_subprocess_frame = sys._getframe()
        with mock.patch.dict(os.environ, host_base.PROCESS_ENV, clear=True):
            guard.track_git_process(("git", ["git", "rev-parse", "--git-dir"], str(probe.WORKSPACE), None))
        self.assertEqual(guard._git["process_attempts"], 1)
        self.assertTrue(guard._git["environment_rechecked"])

    def test_git_returncode_stdout_stderr_and_result_type_are_checked(self):
        for result in (subprocess.CompletedProcess(["git", "rev-parse", "--git-dir"], 1, ".git\n", ""),
                       subprocess.CompletedProcess(["git", "rev-parse", "--git-dir"], 0, CANARY, ""),
                       subprocess.CompletedProcess(["git", "rev-parse", "--git-dir"], 0, ".git\n", CANARY),
                       types.SimpleNamespace(args=["git", "rev-parse", "--git-dir"], returncode=0, stdout=".git\n", stderr="")):
            guard = self.guard()
            with self.assertRaises(probe.base.GuardDenied):
                guard.leave_git_subprocess(result)
            self.assertNotIn(CANARY, json.dumps(guard.server_result()))
        guard = self.guard()
        guard.leave_git_subprocess(subprocess.CompletedProcess(["git", "rev-parse", "--git-dir"], 0, ".git\n", ""))
        self.assertTrue(guard._git["expected_output_observed"])

    def test_server_effectful_methods_are_latched_even_if_caller_catches(self):
        for name in ("run", "send_message", "generate_title", "ask_agent", "condense", "start_goal_loop"):
            with self.subTest(name=name):
                guard = self.guard()
                frame = types.SimpleNamespace(f_globals={"__name__": "openhands.agent_server.event_service"},
                                               f_code=types.SimpleNamespace(co_name=name))
                try:
                    guard.profile(frame, "call", None)
                except probe.base.GuardDenied:
                    pass
                self.assertEqual(guard.server_result()["counts"], {"SERVER_CONVERSATION_EXECUTION_DENIED": 1})


class InitialBoundaryRegressions(unittest.TestCase):
    def test_none_sentinel_cannot_establish_a_live_ancestor(self):
        self.assertFalse(probe._in_stack(None))
        self.assertTrue(probe._in_stack(sys._getframe()))

    def git_fixture(self, root, mode=0o755):
        path = root / "git"
        raw = b"public non-executable fixture bytes\n"
        path.write_bytes(raw)
        path.chmod(mode)
        # The installed image binary is root-owned; this scratch account is
        # deliberately unprivileged. Model only that ownership metadata, while
        # keeping actual file mode, inode, link count, bytes and read identity.
        original_lstat, original_fstat = Path.lstat, os.fstat
        identity = original_lstat(path)

        def root_owner(value):
            if (value.st_dev, value.st_ino) != (identity.st_dev, identity.st_ino):
                return value
            attributes = {key: getattr(value, key) for key in dir(value) if key.startswith("st_")}
            attributes.update(st_uid=0, st_gid=0)
            return types.SimpleNamespace(**attributes)

        for patcher in (mock.patch.object(Path, "lstat", lambda p, *a, **k: root_owner(original_lstat(p, *a, **k))),
                        mock.patch.object(os, "fstat", lambda fd: root_owner(original_fstat(fd)))):
            patcher.start(); self.addCleanup(patcher.stop)
        return path, raw

    @unittest.skipUnless(sys.platform == "linux", "actual POSIX Git-file metadata fixture requires Linux")
    def test_git_reader_accepts_real_readonly_mount_dictionary_shape(self):
        with tempfile.TemporaryDirectory(prefix="server-git-image-") as temporary:
            root = Path(temporary).resolve(); path, raw = self.git_fixture(root)
            with mock.patch.object(probe, "GIT_PATH", path), \
                 mock.patch.object(probe, "GIT_BYTES", len(raw)), \
                 mock.patch.object(probe, "GIT_SHA256", hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(probe.base, "_IMAGE_MOUNTS", {str(root): {"read_only": True}}), \
                 mock.patch("shutil.which", return_value=str(path)):
                self.assertEqual(probe._image_git_bytes(), raw)

    @unittest.skipUnless(sys.platform == "linux", "actual POSIX Git-file metadata fixture requires Linux")
    def test_git_image_requires_exact_reviewed_mode(self):
        for mode in (0o700, 0o711, 0o775, 0o4755):
            with self.subTest(mode=oct(mode)), tempfile.TemporaryDirectory(prefix="server-git-mode-") as temporary:
                root = Path(temporary).resolve(); path, raw = self.git_fixture(root, mode)
                with mock.patch.object(probe, "GIT_PATH", path), \
                     mock.patch.object(probe, "GIT_BYTES", len(raw)), \
                     mock.patch.object(probe, "GIT_SHA256", hashlib.sha256(raw).hexdigest()), \
                     mock.patch.object(probe.base, "_IMAGE_MOUNTS", {str(root): {"read_only": True}}), \
                     mock.patch("shutil.which", return_value=str(path)):
                    with self.assertRaises(probe.base.ProbeError):
                        probe._image_git_bytes()

    def test_git_environment_drift_is_refused_before_process_admission(self):
        for key in ("GIT_CONFIG_GLOBAL", "PATH", "HOME", "LD_PRELOAD", "PYTHONPATH"):
            with self.subTest(key=key):
                guard = probe.ServerEffectGuard(); guard.active = True
                guard.stage = "server_factory"; guard.sources_verified = True
                guard._git_frame = sys._getframe()
                guard._git_subprocess_frame = sys._getframe()
                guard._git["validation_calls"] = 1
                environment = dict(host_base.PROCESS_ENV); environment[key] = CANARY
                with mock.patch.dict(os.environ, environment, clear=True):
                    with self.assertRaises(probe.base.GuardDenied):
                        guard.track_git_process(("git", ["git", "rev-parse", "--git-dir"],
                                                 str(probe.WORKSPACE), None))
                self.assertEqual(guard._git["process_attempts"], 0)
                self.assertNotIn(CANARY, json.dumps(guard.server_result()))


class ErrorPrivacyRegressions(unittest.TestCase):
    def test_arbitrary_exception_code_cannot_escape_safe_fatal_report(self):
        class UntrustedFailure(RuntimeError):
            pass
        for code in (CANARY, {"untrusted": CANARY}, object()):
            with self.subTest(code_type=type(code).__name__):
                error = UntrustedFailure(CANARY); error.code = code
                output = io.StringIO()
                with mock.patch.object(probe, "run_server_probe", side_effect=error), \
                     mock.patch.object(probe.sys, "stdout", output):
                    status = probe.main(["--json"])
                self.assertEqual(status, 3)
                self.assertNotIn(CANARY, output.getvalue())
                report = json.loads(output.getvalue())
                self.assertEqual(report["error_code"], "SERVER_PROBE_FATAL")
                self.assertFalse(report["completed"])


if __name__ == "__main__":
    unittest.main()
