"""CPU-only regressions for the SAT-B01m exact-source preflight.

No installed SDK is imported; actual source-only qualification is separated from
later runtime/tool/LLM tests. All temporary fixtures are owned and removed.
"""
from __future__ import annotations

import ast
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
SOURCE_PATH = HERE / "first_message_preflight.py"
SPEC = importlib.util.spec_from_file_location("first_message_preflight", SOURCE_PATH)
assert SPEC and SPEC.loader
preflight = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(preflight)


class SourcePreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources_available = preflight.SOURCE_DIR.is_dir() and all(
            (preflight.SOURCE_DIR / name).is_file() for name in preflight.FILE_NAMES
        )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name) / "source"
        self.directory.mkdir()
        if self.sources_available:
            for name in preflight.FILE_NAMES:
                shutil.copy2(preflight.SOURCE_DIR / name, self.directory / name)

    def source_required(self):
        if not self.sources_available:
            self.skipTest("Pinned image source snapshots are not staged on this platform")

    def test_exact_contract_is_pinned_to_reviewed_parent_and_image(self):
        manifest = json.loads(preflight.CONTRACT.read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["files"]), 8)
        self.assertEqual(manifest["derived_from_parent"],
                         "9cddd29b7904958ceaa4393925698e6af589d12e")
        self.assertEqual(manifest["runtime_admission"], "BLOCKED")
        self.assertFalse(manifest["execution_authorized"])
        self.assertFalse(manifest["model_requests_authorized"])
        self.assertEqual(hashlib.sha256(preflight.CONTRACT.read_bytes()).hexdigest(),
                         preflight.CONTRACT_SHA256)
        self.assertEqual(preflight.load_contract(), manifest["files"])

    def test_cli_unknown_options_refuse_without_reflecting_value(self):
        value = "PRIVATE_VALUE_CANARY_SHOULD_NOT_ECHO"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = preflight.main(["--json", "--not-valid", value])
        self.assertEqual(code, 3)
        self.assertIn("INVALID_ARGUMENTS", out.getvalue())
        self.assertNotIn(value, out.getvalue())

    def test_cli_missing_json_refuses(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = preflight.main([])
        self.assertEqual(code, 3)
        self.assertIn("INVALID_ARGUMENTS", out.getvalue())

    def test_contract_mutation_refuses_even_when_parseable(self):
        original = preflight.CONTRACT.read_bytes()
        changed = original.replace(b'"runtime_admission": "BLOCKED"',
                                   b'"runtime_admission": "ALLOWED"')
        p = Path(self.tmp.name) / "contract.json"
        p.write_bytes(changed)
        with mock.patch.object(preflight, "CONTRACT", p):
            with self.assertRaisesRegex(preflight.PreflightError,
                                        "SOURCE_CONTRACT_HASH_CHANGED"):
                preflight.load_contract()

    def test_manifest_is_never_an_activation_authorization(self):
        self.assertFalse(preflight.run_preflight(source_dir=self.directory)
                         ["ready_for_unattended_coding"]) if self.sources_available else self.skipTest(
                             "Pinned image source snapshots not staged")

    def test_exact_source_observation_passes_but_live_gates_remain_blocked(self):
        self.source_required()
        report = preflight.run_preflight(source_dir=self.directory)
        self.assertEqual(report["source_files_verified"], 8)
        self.assertEqual(set(report["stages"]), set(preflight.STAGES))
        self.assertTrue(all(report["stages"].values()))
        for field in ("installed_runtime_executed", "sdk_tool_executed",
                      "application_listener_started", "actual_tool_map_qualified",
                      "first_message_runtime_qualified", "inference_budget_qualified",
                      "gate_3_qualified", "ready_for_unattended_coding"):
            self.assertIs(report[field], False, field)
        self.assertEqual(report["model_requests"], 0)
        self.assertEqual(report["runtime_admission"], "BLOCKED")
        self.assertEqual(report["observed_structural_call_paths"]["send_message"]
                         ["eager_initialize_line"], 2057)

    def test_one_byte_snapshot_change_refused(self):
        self.source_required()
        target = self.directory / "base.py"
        content = bytearray(target.read_bytes())
        content[20] ^= 1
        target.write_bytes(content)
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_SNAPSHOT_HASH_CHANGED"):
            preflight.run_preflight(source_dir=self.directory)

    def test_missing_file_refused(self):
        self.source_required()
        (self.directory / "base.py").unlink()
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_SET_CHANGED"):
            preflight.run_preflight(source_dir=self.directory)

    def test_unexpected_extra_file_refused(self):
        self.source_required()
        (self.directory / "extra.py").write_text("pass")
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_SET_CHANGED"):
            preflight.run_preflight(source_dir=self.directory)

    def test_source_symlink_refused(self):
        self.source_required()
        p = self.directory / "registry.py"
        outside = Path(self.tmp.name) / "other.py"
        outside.write_bytes(p.read_bytes())
        p.unlink()
        try:
            p.symlink_to(outside)
        except (NotImplementedError, OSError):
            self.skipTest("Local symlinks require additional privileges")
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_NOT_SINGLE_REGULAR_FILE"):
            preflight.run_preflight(source_dir=self.directory)

    def test_source_hardlink_refused(self):
        self.source_required()
        p = self.directory / "registry.py"
        sibling = Path(self.tmp.name) / "hardlink.py"
        try:
            os.link(p, sibling)
        except (NotImplementedError, OSError):
            self.skipTest("Hardlinks unavailable on this filesystem")
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_NOT_SINGLE_REGULAR_FILE"):
            preflight.run_preflight(source_dir=self.directory)

    def test_changed_hash_is_not_filled_from_other_matching_source(self):
        self.source_required()
        a = self.directory / "base.py"
        b = self.directory / "agent.py"
        a.write_bytes(b.read_bytes())
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_SNAPSHOT_HASH_CHANGED"):
            preflight.run_preflight(source_dir=self.directory)

    def test_report_never_contains_raw_source_bodies(self):
        self.source_required()
        raw = json.dumps(preflight.run_preflight(source_dir=self.directory))
        for token in ("Only user messages are allowed", "SessionStart additional_context",
                      "Agent not initialized; call _initialize"):
            self.assertNotIn(token, raw)

    def test_refuse_missing_directory(self):
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_DIRECTORY_INVALID"):
            preflight.run_preflight(source_dir=Path(self.tmp.name) / "absent")

    def test_refuse_unexpected_input_type(self):
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_DIRECTORY_INVALID"):
            preflight.run_preflight(source_dir="not-a-path")


class SemanticGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not preflight.SOURCE_DIR.is_dir():
            cls.trees = None
            return
        cls.trees = {
            entry["role"]: ast.parse((preflight.SOURCE_DIR / entry["snapshot_leaf"]).read_bytes())
            for entry in preflight.load_contract()
        }

    def fixture(self):
        if self.trees is None:
            self.skipTest("Pinned image source snapshots not staged")
        return copy.deepcopy(self.trees)

    def test_call_graph_requires_all_checked_sections(self):
        findings = preflight.analyze(self.fixture())
        self.assertIn("ambient_paths", findings)
        self.assertIn("initialization", findings)
        self.assertIn("event_service", findings)
        self.assertIn("initial_server_message", findings)
        self.assertLess(findings["initial_server_message"]["send_message"],
                        findings["initial_server_message"]["run"])

    def test_unknown_class_rejected(self):
        tree = ast.parse("class SomeOtherClass:\n    def _initialize(self):\n        pass\n")
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_CLASS_MISSING"):
            preflight.method(tree, "AgentBase", "_initialize")

    def test_missing_method_rejected(self):
        tree = ast.parse("class AgentBase:\n    def unused(self):\n        pass\n")
        with self.assertRaisesRegex(preflight.PreflightError, "SOURCE_METHOD_MISSING"):
            preflight.method(tree, "AgentBase", "_initialize")

    def test_removing_eager_init_refused(self):
        trees = self.fixture()
        m = preflight.method(trees["sdk_local_conversation"], "LocalConversation", "send_message")
        for x in ast.walk(m):
            if isinstance(x, ast.Attribute) and x.attr == "_ensure_agent_ready":
                x.attr = "_skip_agent_ready"
        with self.assertRaisesRegex(preflight.PreflightError, "REQUIRED_CALL_MISSING"):
            preflight.analyze(trees)

    def test_change_regular_agent_gate_refused(self):
        trees = self.fixture()
        m = preflight.method(trees["sdk_local_conversation"], "LocalConversation",
                             "_should_initialize_agent_on_send_message")
        for x in ast.walk(m):
            if isinstance(x, ast.Return):
                x.value = ast.Constant(value=True)
        with self.assertRaisesRegex(preflight.PreflightError,
                                    "REGULAR_AGENT_EAGER_RULE_CHANGED"):
            preflight.analyze(trees)

    def test_disable_ambient_plugin_load_refused(self):
        trees = self.fixture()
        m = preflight.method(trees["sdk_local_conversation"], "LocalConversation",
                             "_ensure_plugins_loaded")
        for x in ast.walk(m):
            if isinstance(x, ast.Name) and x.id == "load_available_plugins":
                x.id = "skip_plugins"
        with self.assertRaisesRegex(preflight.PreflightError, "REQUIRED_CALL_MISSING"):
            preflight.analyze(trees)

    def test_inference_call_not_required_for_preflight_success(self):
        self.assertNotIn("inference", preflight.STAGES)
        self.assertNotIn("tool_execution", preflight.STAGES)
        self.assertIn("no_runtime_activities", preflight.STAGES)


if __name__ == "__main__":
    unittest.main()
