"""Offline regression fixtures for B01m2b real-discovery/tool-init boundaries.

No SDK module, model, Docker daemon, or terminal backend is imported/executed.
Native receipts are checked only as retained evidence of separate owned runs.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / ".state/b01m2b-public-source"
PROJECT = ROOT / "satelligence"
PUBLIC_CANDIDATE = ROOT / "agent-canvas/offline-pilot-candidate-20261120.json"
PUBLIC_MANIFEST = PROJECT / "first-message-source-contract-20261120.json"

PINNED = {
    "openhands__sdk__plugin__discovery.py": (7416, "7b47f338cd62e744b1eba8d7f2155eb4ba251762a50c303e7b673af7ffb75790"),
    "openhands__sdk__plugin__installed.py": (4277, "979109c849e3c4cc01f49f5831890b39b9e4977aff2f09f865350d5b033ff8e0"),
    "openhands__sdk__skills__skill.py": (60895, "362d38917cf77ea45c3ae6173008dd501871b458c44bf6733e85cd8ae356b411"),
    "openhands__sdk__subagent__registry.py": (17107, "c83d46eb715d6f13e50ecd539ba4360f049fffb322ca43ebeea5b7fa867a6915"),
    "openhands__sdk__subagent__load.py": (7667, "f0c36042b281074aabd60c83b985a025ac89a938acb6a4b44b8ae63f2c5ba73c"),
    "openhands__tools__terminal__definition.py": (14969, "a978161b8512762607288fe1e3459dfd9b9d3ed79f46b6495cda9d5d2da6e3a3"),
    "openhands__tools__terminal__impl.py": (24261, "e2a9aa8414e2f604bf9b6f06d463df7233ed68e7225d1958920badb885dec599"),
}

NAMES = ("first_message_ambient_probe", "first_message_file_agents_probe",
         "first_message_terminal_boundary_probe")
MODULES = {}
for name in NAMES:
    spec = importlib.util.spec_from_file_location(name, PROJECT / (name + ".py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    MODULES[name] = module


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class PinTests(unittest.TestCase):
    def test_fixed_public_candidate_has_no_initial_message(self):
        payload = json.loads(PUBLIC_CANDIDATE.read_bytes())
        self.assertIsNone(payload["request"]["initial_message"])
        self.assertEqual(payload["request"]["plugins"], [])
        self.assertIsNone(payload["request"]["hook_config"])
        self.assertEqual(payload["request"]["confirmation_policy"], {"kind": "AlwaysConfirm"})

    def test_legacy_contract_unchanged(self):
        expected = "f61efc62c4643c4e778b7f950afbecfd30219301e0855a882362cd4f8cfda584"
        self.assertEqual(digest(PUBLIC_MANIFEST.read_bytes()), expected)
        data = json.loads(PUBLIC_MANIFEST.read_bytes())
        self.assertEqual(len(data["files"]), 8)

    def test_source_contracts_pin_actual_existing_public_image_sources(self):
        self.assertEqual(len(PINNED), 7)
        for name, (size, sha) in PINNED.items():
            with self.subTest(file=name):
                path = SOURCE / name
                self.assertTrue(path.is_file())
                raw = path.read_bytes()
                self.assertEqual(len(raw), size)
                self.assertEqual(digest(raw), sha)

    def test_three_probe_sources_have_different_named_boundaries(self):
        expected = {
            NAMES[0]: "FIRST_MESSAGE_REAL_AMBIENT_DISCOVERY_OBSERVED",
            NAMES[1]: "FIRST_MESSAGE_AMBIENT_AND_FILE_AGENTS_PRE_TOOL_OBSERVED",
            NAMES[2]: "FIRST_MESSAGE_TERMINAL_BACKEND_TRAP_OBSERVED",
        }
        for name, result in expected.items():
            self.assertIn(result, (PROJECT / (name + ".py")).read_text("utf-8"))

    def test_pinned_installed_source_and_prior_step_remain_read_only(self):
        for name in NAMES:
            module = MODULES[name]
            self.assertEqual(module.CANDIDATE_SHA,
                             "0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26")
            self.assertEqual(module.MANIFEST_SHA,
                             "f61efc62c4643c4e778b7f950afbecfd30219301e0855a882362cd4f8cfda584")
            self.assertEqual(module.IPV6_SOURCE_SHA256,
                             "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74")

    def test_terminal_source_proves_backend_created_by_constructor(self):
        lines = (SOURCE / "openhands__tools__terminal__impl.py").read_text("utf-8")
        self.assertIn("self._initialize_pool()", lines)
        self.assertIn("self._session.initialize()", lines)
        self.assertIn("class TerminalExecutor", lines)

    def test_underlying_source_models_can_be_parsed_without_imports(self):
        for name in PINNED:
            ast.parse((SOURCE / name).read_bytes(), filename=name)

    def test_trap_target_changes_only_after_completed_discovery(self):
        ambient = (PROJECT / (NAMES[0] + ".py")).read_text("utf-8")
        file_agents = (PROJECT / (NAMES[1] + ".py")).read_text("utf-8")
        terminal = (PROJECT / (NAMES[2] + ".py")).read_text("utf-8")
        self.assertIn("LocalConversation._register_file_based_agents = deny_after_real_ambient", ambient)
        self.assertIn("AgentBase._initialize = deny_before_tool_resolution", file_agents)
        self.assertIn("TerminalExecutor.__init__ = deny_before_terminal_backend", terminal)
        self.assertIn("original_discovery(work_dir=work_dir", ambient)
        self.assertIn("original_agents(work_dir, cipher=cipher)", file_agents)

    def test_no_sdk_run_is_invoked_by_any_probe(self):
        for name in NAMES:
            tree = ast.parse((PROJECT / (name + ".py")).read_bytes())
            calls = [node.func.attr for node in ast.walk(tree)
                     if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
            self.assertEqual(calls.count("send_message"), 1)
            for unexpected in ("arun", "execute_tool", "astep", "run", "step"):
                self.assertNotIn(unexpected, calls)

    def test_success_reports_explicit_false_readiness(self):
        for name in NAMES:
            text = (PROJECT / (name + ".py")).read_text("utf-8")
            for required in ('"actual_tool_map_qualified": False',
                             '"model_requests": 0',
                             '"sdk_tool_execution": 0',
                             '"user_message_persisted": False',
                             '"runtime_admission": "BLOCKED"',
                             '"ready_for_unattended_coding": False'):
                self.assertIn(required, text, (name, required))


class GuardTests(unittest.TestCase):
    def setUp(self):
        for module in MODULES.values():
            module.events_denied.clear()
            module.ipv6_socket = None
            module.ipv6_creation_count = 0
            module.ipv6_bind_count = 0

    def test_network_and_process_are_denied(self):
        for name, module in MODULES.items():
            for event in ("socket.connect", "socket.listen",
                          "subprocess.Popen", "os.posix_spawn"):
                with self.subTest(probe=name, effect=event):
                    with self.assertRaises(module.Refused):
                        module.audit(event, ())

    def test_foreign_ipv6_bind_is_denied(self):
        for name, module in MODULES.items():
            sock = types.SimpleNamespace(fileno=lambda: 15)
            with mock.patch.object(module, "_ipv6_source_caller", return_value=True):
                module.audit("socket.__new__", (sock, socket.AF_INET6, socket.SOCK_STREAM, 0))
                with self.assertRaises(module.Refused):
                    module.audit("socket.bind", (object(), ("::1", 0)))

    def test_single_source_bound_ipv6_capability_can_pass(self):
        for module in MODULES.values():
            sock = types.SimpleNamespace(fileno=lambda: -1)
            with mock.patch.object(module, "_ipv6_source_caller", return_value=True):
                module.audit("socket.__new__", (sock, socket.AF_INET6, socket.SOCK_STREAM, 0))
                module.audit("socket.bind", (sock, ("::1", 0)))
            self.assertEqual(module.events_denied, [])
            self.assertEqual(module.ipv6_bind_count, 1)

    def test_repeated_bind_refused(self):
        for module in MODULES.values():
            sock = object()
            with mock.patch.object(module, "_ipv6_source_caller", return_value=True):
                module.audit("socket.__new__", (sock, socket.AF_INET6, socket.SOCK_STREAM, 0))
                module.audit("socket.bind", (sock, ("::1", 0)))
                with self.assertRaises(module.Refused):
                    module.audit("socket.bind", (sock, ("::1", 0)))

    def test_wrong_socket_family_refused(self):
        for module in MODULES.values():
            with mock.patch.object(module, "_ipv6_source_caller", return_value=True):
                with self.assertRaises(module.Refused):
                    module.audit("socket.__new__", (object(), socket.AF_INET, socket.SOCK_STREAM, 0))

    def test_no_actual_terminal_backend_on_module_import(self):
        for name, module in MODULES.items():
            self.assertEqual(module.trap_called, 0)
            self.assertEqual(module.events_denied, [])
            self.assertFalse(hasattr(module, "terminal_session_started"))

    def test_boundary_trap_is_baseexception(self):
        for module in MODULES.values():
            self.assertTrue(issubclass(module.BoundaryTrap, BaseException))
            self.assertFalse(issubclass(module.BoundaryTrap, Exception))

    def test_bounded_input_hash_denied_on_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "fixed.json"
            file.write_bytes(b'{"x":true}')
            for module in MODULES.values():
                with self.assertRaises(module.Refused):
                    module.read_exact(file, 256, digest(b'{"x":false}'))

    def test_cannot_read_outside_missing_fixed_input(self):
        with tempfile.TemporaryDirectory() as d:
            for module in MODULES.values():
                with self.assertRaises(module.Refused):
                    module.read_exact(Path(d) / "missing.json", 256, "0"*64)


class NativeReceiptTests(unittest.TestCase):
    @staticmethod
    def receipt(folder, number):
        directory = ROOT / ".state" / folder
        receipt_file = directory / f"attempt-{number:02d}.json"
        doc = json.loads(receipt_file.read_bytes())
        source = PROJECT / {
            "b01m2b": "first_message_ambient_probe.py",
            "b01m2b-files": "first_message_file_agents_probe.py",
            "b01m2b-terminal": "first_message_terminal_boundary_probe.py",
        }[folder]
        assert doc["probe_source_sha256"] == digest(source.read_bytes())
        assert doc["stdout_stderr_sha256"] == digest(
            (directory / f"attempt-{number:02d}.log").read_bytes()
        )
        assert doc["container_absent"] is True and doc["code"] == 0
        return doc["probe_result"]

    def test_real_ambient_discovery_passed(self):
        p = self.receipt("b01m2b", 3)
        self.assertEqual(p["result"], "FIRST_MESSAGE_REAL_AMBIENT_DISCOVERY_OBSERVED")
        self.assertEqual(p["real_ambient_discovery_calls"], 1)
        self.assertEqual(p["real_ambient_discovery_errors"], 0)
        self.assertTrue(p["real_ambient_plugin_result_empty"])
        self.assertFalse(p["actual_tool_map_qualified"])

    def test_real_file_agent_discovery_passed(self):
        p = self.receipt("b01m2b-files", 1)
        self.assertEqual(p["result"], "FIRST_MESSAGE_AMBIENT_AND_FILE_AGENTS_PRE_TOOL_OBSERVED")
        self.assertEqual(p["real_file_agent_discovery_calls"], 1)
        self.assertTrue(p["file_agent_discovery_result_empty"])
        self.assertEqual(p["pre_tool_resolution_trap_calls"], 1)
        self.assertFalse(p["effective_tool_resolution_executed"])

    def test_real_terminal_resolver_boundary_passed(self):
        p = self.receipt("b01m2b-terminal", 1)
        self.assertEqual(p["result"], "FIRST_MESSAGE_TERMINAL_BACKEND_TRAP_OBSERVED")
        self.assertEqual(p["terminal_constructor_trap_calls"], 1)
        self.assertTrue(p["effective_tool_resolution_executed"])
        self.assertFalse(p["terminal_backend_initialized"])
        self.assertFalse(p["actual_tool_map_qualified"])

    def test_all_passes_have_no_model_or_tool_action(self):
        for folder, number in (("b01m2b", 3), ("b01m2b-files", 1),
                               ("b01m2b-terminal", 1)):
            p = self.receipt(folder, number)
            self.assertEqual(p["model_requests"], 0)
            self.assertEqual(p["sdk_tool_execution"], 0)
            self.assertFalse(p["user_message_persisted"])
            self.assertTrue(p["cleanup_confirmed"])
            self.assertEqual(p["network_or_process_effects_denied"], 0)
            self.assertEqual(p["runtime_admission"], "BLOCKED")
            self.assertFalse(p["ready_for_unattended_coding"])


if __name__ == "__main__":
    unittest.main()
