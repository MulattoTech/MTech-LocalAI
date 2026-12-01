"""Offline behavioral and source-structure tests for the B01m2a trap probe.

The installed SDK is not imported, a Docker daemon is not used, and no model
or tool execution occurs in this Python unit module.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import os
from pathlib import Path
import socket
import tempfile
import types
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
PROBE = HERE / "first_message_entry_probe.py"

spec = importlib.util.spec_from_file_location("first_message_entry_probe", PROBE)
assert spec is not None and spec.loader is not None
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class ProbeIdentityTests(unittest.TestCase):
    def test_public_candidate_and_source_hash_constants_match(self):
        root = HERE.parent
        self.assertEqual(
            hashlib.sha256((root / "agent-canvas" /
                            "offline-pilot-candidate-20261120.json").read_bytes()).hexdigest(),
            probe.CANDIDATE_SHA,
        )
        self.assertEqual(
            hashlib.sha256((HERE / "first-message-source-contract-20261120.json").read_bytes()).hexdigest(),
            probe.MANIFEST_SHA,
        )
        self.assertEqual(probe.IPV6_SOURCE_SHA256,
                         "2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74")
        self.assertEqual(probe.MAX_SECONDS, 50)

    def test_probe_has_only_one_send_message_boundary_and_no_agent_run(self):
        tree = ast.parse(PROBE.read_bytes())
        calls = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                calls.append(node.func.attr)
        self.assertEqual(calls.count("send_message"), 1)
        self.assertNotIn("arun", calls)
        self.assertNotIn("execute_tool", calls)
        self.assertNotIn("astep", calls)
        self.assertNotIn("step", calls)
        self.assertNotIn("run", calls)

    def test_source_does_not_embody_live_release(self):
        raw = PROBE.read_text()
        self.assertIn('"runtime_admission": "BLOCKED"', raw)
        self.assertIn('"actual_tool_map_qualified": False', raw)
        self.assertIn('"first_message_end_to_end_qualified": False', raw)
        self.assertIn('"run_true_authorized": False', raw)
        self.assertIn('"model_requests": 0', raw)
        self.assertIn('"sdk_tool_execution": 0', raw)

    def test_sentinel_is_not_regular_exception(self):
        self.assertTrue(issubclass(probe.BoundaryTrap, BaseException))
        self.assertFalse(issubclass(probe.BoundaryTrap, Exception))

    def test_only_single_explicit_audit_source_binding(self):
        self.assertNotIn("socket.bind", probe.DENIED_EVENTS - {"socket.bind"})
        self.assertIn("subprocess.Popen", probe.DENIED_EVENTS)
        self.assertIn("socket.connect", probe.DENIED_EVENTS)


class InputHashTests(unittest.TestCase):
    def test_fixed_bounded_input_is_read(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "safe.json"
            raw = b'{"synthetic":true}'
            p.write_bytes(raw)
            self.assertEqual(probe.read_exact(p, 50, hashlib.sha256(raw).hexdigest()), raw)

    def test_mutated_input_is_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "safe.json"
            p.write_bytes(b"a" * 10)
            with self.assertRaisesRegex(probe.Refused, "INPUT_HASH_MISMATCH"):
                probe.read_exact(p, 50, hashlib.sha256(b"a" * 9 + b"b").hexdigest())

    def test_oversize_input_is_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "safe.json"
            p.write_bytes(b"a" * 25)
            with self.assertRaisesRegex(probe.Refused, "INPUT_HASH_MISMATCH"):
                probe.read_exact(p, 24, hashlib.sha256(b"a" * 25).hexdigest())

    def test_missing_input_is_denied(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(probe.Refused, "INPUT_NOT_REGULAR"):
                probe.read_exact(Path(directory) / "absent.json", 50, "0" * 64)

    def test_symlink_input_is_denied_when_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            target = base / "real.json"
            target.write_bytes(b"hello")
            link = base / "link.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation unavailable")
            with self.assertRaisesRegex(probe.Refused, "INPUT_NOT_REGULAR"):
                probe.read_exact(link, 50, hashlib.sha256(b"hello").hexdigest())


class AuditEnforcementTests(unittest.TestCase):
    def setUp(self):
        probe.events_denied.clear()
        probe.ipv6_socket = None
        probe.ipv6_creation_count = 0
        probe.ipv6_bind_count = 0

    def test_all_explicit_process_network_actions_are_denied(self):
        for event in ("subprocess.Popen", "os.system", "os.posix_spawn",
                      "socket.connect", "socket.listen"):
            with self.subTest(event=event):
                with self.assertRaisesRegex(probe.Refused, "FORBIDDEN_PROCESS_OR_NETWORK_EFFECT"):
                    probe.audit(event, ())
        self.assertEqual(len(probe.events_denied), 5)

    def test_wrong_ipv6_socket_family_is_denied(self):
        fake = types.SimpleNamespace(fileno=lambda: 8)
        with mock.patch.object(probe, "_ipv6_source_caller", return_value=True):
            with self.assertRaisesRegex(probe.Refused, "FORBIDDEN_PROCESS_OR_NETWORK_EFFECT"):
                probe.audit("socket.__new__", (fake, socket.AF_INET, socket.SOCK_STREAM, 0))
        self.assertEqual(probe.ipv6_creation_count, 0)

    def test_correct_owned_ipv6_capability_check_is_accepted_once(self):
        fake = types.SimpleNamespace(fileno=lambda: -1)
        with mock.patch.object(probe, "_ipv6_source_caller", return_value=True):
            probe.audit("socket.__new__", (fake, socket.AF_INET6, socket.SOCK_STREAM, 0))
            probe.audit("socket.bind", (fake, ("::1", 0)))
        self.assertIs(probe.ipv6_socket, fake)
        self.assertEqual(probe.ipv6_creation_count, 1)
        self.assertEqual(probe.ipv6_bind_count, 1)
        self.assertEqual(probe.events_denied, [])

    def test_repeat_ipv6_bind_is_denied(self):
        fake = types.SimpleNamespace(fileno=lambda: -1)
        with mock.patch.object(probe, "_ipv6_source_caller", return_value=True):
            probe.audit("socket.__new__", (fake, socket.AF_INET6, socket.SOCK_STREAM, 0))
            probe.audit("socket.bind", (fake, ("::1", 0)))
            with self.assertRaisesRegex(probe.Refused, "FORBIDDEN_PROCESS_OR_NETWORK_EFFECT"):
                probe.audit("socket.bind", (fake, ("::1", 0)))

    def test_wrong_ipv6_address_is_denied(self):
        fake = types.SimpleNamespace(fileno=lambda: 10)
        with mock.patch.object(probe, "_ipv6_source_caller", return_value=True):
            probe.audit("socket.__new__", (fake, socket.AF_INET6, socket.SOCK_STREAM, 0))
            with self.assertRaisesRegex(probe.Refused, "FORBIDDEN_PROCESS_OR_NETWORK_EFFECT"):
                probe.audit("socket.bind", (fake, ("::", 0)))

    def test_foreign_socket_cannot_reuse_binding(self):
        first, second = object(), object()
        with mock.patch.object(probe, "_ipv6_source_caller", return_value=True):
            probe.audit("socket.__new__", (first, socket.AF_INET6, socket.SOCK_STREAM, 0))
            with self.assertRaisesRegex(probe.Refused, "FORBIDDEN_PROCESS_OR_NETWORK_EFFECT"):
                probe.audit("socket.bind", (second, ("::1", 0)))

    def test_wrong_caller_denies_even_correct_socket(self):
        fake = object()
        with mock.patch.object(probe, "_ipv6_source_caller", return_value=False):
            with self.assertRaisesRegex(probe.Refused, "FORBIDDEN_PROCESS_OR_NETWORK_EFFECT"):
                probe.audit("socket.__new__", (fake, socket.AF_INET6, socket.SOCK_STREAM, 0))

    def test_owned_ipv6_helper_source_requires_pinned_filename(self):
        self.assertEqual(probe.IPV6_SOURCE.name, "connection.py")
        self.assertEqual(probe.IPV6_SOURCE.parts[-3:], ("urllib3", "util", "connection.py"))


if __name__ == "__main__":
    unittest.main()
