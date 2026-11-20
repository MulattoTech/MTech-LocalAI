"""SAT-B01m2c native terminal lifecycle evidence and fail-closed policy tests.

Offline only: never imports installed OpenHands, connects to Docker, starts a
tmux session, runs a command, or submits inference.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CONTRACT = HERE / "terminal-backend-source-contract-20261120.json"
SOURCE = ROOT / ".state/b01m2c-source"
MODULES = {}
for name in ("terminal_backend_presession_probe", "terminal_backend_pool_probe"):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    assert spec is not None and spec.loader is not None
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    MODULES[name] = loaded


def sha(data):
    return hashlib.sha256(data).hexdigest()


class SourceContractTests(unittest.TestCase):
    def test_immutable_contract_id_and_locked_parent(self):
        raw = CONTRACT.read_bytes()
        self.assertEqual(sha(raw), "1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9")
        data = json.loads(raw)
        self.assertEqual(data["parent"], "bc283e02dc190dd001108b4842ac43fffc8fd2d8")
        self.assertEqual(data["image"], "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertFalse(data["agent_commands_authorized"])
        self.assertFalse(data["model_requests_authorized"])
        self.assertFalse(data["tool_execution_authorized"])
        self.assertFalse(data["full_tool_map_qualified"])
        self.assertEqual(len(data["files"]), 10)

    def test_pinned_image_file_hashes(self):
        data = json.loads(CONTRACT.read_bytes())
        for item in data["files"]:
            file = SOURCE / item["path"].split("/site-packages/", 1)[1].replace("/", "__")
            with self.subTest(item=item["path"]):
                self.assertTrue(file.is_file())
                raw = file.read_bytes()
                self.assertEqual(len(raw), item["length"])
                self.assertEqual(sha(raw), item["sha256"])
        binary = SOURCE / "tmux-binary"
        self.assertEqual(len(binary.read_bytes()), 1094216)
        self.assertEqual(sha(binary.read_bytes()), data["tmux_binary"]["sha256"])

    def test_pinned_library_cleanup_source(self):
        source = SOURCE / "libtmux__server.py"
        self.assertEqual(sha(source.read_bytes()),
                         "ad56040e6aed1bc48d9b80f9f6f14361475427e4b62c8fabc7540218f477ff1b")
        tree = ast.parse(source.read_bytes())
        server = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == "Server")
        methods = {x.name: x for x in server.body if isinstance(x, ast.FunctionDef)}
        self.assertIn("kill", methods)
        self.assertEqual(methods["kill"].lineno, 454)

    def test_source_structural_shutdown_limitations(self):
        pool_source = (SOURCE/"openhands__tools__terminal__terminal__tmux_pane_pool.py").read_text()
        self.assertIn("self._session.kill()", pool_source)
        self.assertNotIn("self._server.kill()", pool_source)
        self.assertNotIn("os.unlink(", pool_source)
        terminal_source = (SOURCE/"openhands__tools__terminal__impl.py").read_text()
        self.assertIn("self._pool.close()", terminal_source)
        self.assertIn("use_pool = terminal_type in (None, \"tmux\")", terminal_source)

    def test_presession_source_has_no_server_start_or_tool_execution(self):
        code = (HERE/"terminal_backend_presession_probe.py").read_text()
        self.assertIn("pane_pool._new_owned_session = stop_before_session", code)
        self.assertIn("TMUX_VERSION_AND_PRESESSION_BOUNDARY_QUALIFIED", code)
        self.assertIn('"tmux_session_created": False', code)
        self.assertIn('"model_requests": 0', code)
        self.assertIn('"sdk_tool_actions": 0', code)

    def test_pool_source_reports_explicit_recovery_not_sdk_only_success(self):
        code = (HERE/"terminal_backend_pool_probe.py").read_text()
        self.assertIn('server.kill()', code)
        self.assertIn('socket_file.unlink()', code)
        self.assertIn('"sdk_only_server_cleanup_qualified":False', code)
        self.assertIn('"explicit_owned_stale_socket_removal_required":stale_socket_removed', code)
        self.assertIn('"initialized_agent_tool_map_qualified":False', code)
        self.assertIn('"user_shell_commands":0', code)
        self.assertIn('"ready_for_unattended_coding":False', code)

    def test_source_inputs_are_safe_python_syntax(self):
        for filename in ("terminal_backend_presession_probe.py", "terminal_backend_pool_probe.py"):
            ast.parse((HERE/filename).read_bytes(), filename=filename)

    def test_missing_pinned_input_refused(self):
        probe = MODULES["terminal_backend_presession_probe"]
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(FileNotFoundError):
                probe.read_regular(Path(folder)/"missing.json", 64, "0"*64)

    def test_corrupted_pinned_input_refused(self):
        probe = MODULES["terminal_backend_presession_probe"]
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"fixed.json"
            p.write_bytes(b"opaque-test-data")
            with self.assertRaises(probe.Refused):
                probe.read_regular(p, 128, "0"*64)

    def test_symlink_refused_if_supported(self):
        probe = MODULES["terminal_backend_presession_probe"]
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            p=root/"original"
            p.write_bytes(b"safe")
            link=root/"alias"
            try:
                link.symlink_to(p)
            except (OSError, NotImplementedError):
                self.skipTest("symlink fixture requires local privilege")
            with self.assertRaises(probe.Refused):
                probe.read_regular(link, 128, sha(b"safe"))


class ProcessGuardTests(unittest.TestCase):
    def setUp(self):
        module = MODULES["terminal_backend_pool_probe"]
        module.process_calls.clear()
        module.process_argv.clear()
        module.forbidden_effects.clear()
        module.spawn_calls = 0
        module.sdk_close_called = False
        module.session_created = 0
        module.captured_pool = None

    def test_exact_first_tmux_version_call(self):
        module=MODULES["terminal_backend_pool_probe"]
        module.audit("subprocess.Popen", ("tmux",["tmux","-V"],None,{}))
        self.assertEqual(module.process_calls, ["-V"])

    def test_non_tmux_binary_rejected(self):
        module=MODULES["terminal_backend_pool_probe"]
        with self.assertRaises(module.Refused):
            module.audit("subprocess.Popen", ("/bin/sh",["/bin/sh","-c","echo test"],None,{}))

    def test_run_shell_command_rejected(self):
        module=MODULES["terminal_backend_pool_probe"]
        with self.assertRaises(module.Refused):
            module.audit("subprocess.Popen", ("tmux",["tmux","run-shell","echo test"],None,{}))

    def test_send_keys_command_rejected(self):
        module=MODULES["terminal_backend_pool_probe"]
        with self.assertRaises(module.Refused):
            module.audit("subprocess.Popen", ("tmux",["tmux","send-keys","echo test"],None,{}))

    def test_owned_kill_server_rejected_before_sdk_close(self):
        module=MODULES["terminal_backend_pool_probe"]
        module.audit("subprocess.Popen", ("tmux",["tmux","-V"],None,{}))
        with self.assertRaises(module.Refused):
            module.audit("subprocess.Popen", ("tmux",["tmux","kill-server"],None,{}))

    def test_arbitrary_spawn_rejected(self):
        module=MODULES["terminal_backend_pool_probe"]
        with self.assertRaises(module.Refused):
            module.audit("os.posix_spawn", ("/bin/sh",["/bin/sh"],None))

    def test_unknown_command_rejected(self):
        module=MODULES["terminal_backend_pool_probe"]
        module.audit("subprocess.Popen", ("tmux",["tmux","-V"],None,{}))
        with self.assertRaises(module.Refused):
            module.audit("subprocess.Popen", ("tmux",["tmux","unknown-cmd"],None,{}))

    def test_network_connect_rejected(self):
        module=MODULES["terminal_backend_pool_probe"]
        with self.assertRaises(module.Refused):
            module.audit("socket.connect", (object(), ("127.0.0.1", 1234)))

    def test_repeat_version_check_finite(self):
        module=MODULES["terminal_backend_pool_probe"]
        module.audit("subprocess.Popen", ("tmux",["tmux","-V"],None,{}))
        for _ in range(3):
            module.audit("subprocess.Popen", ("tmux",["tmux","-V"],None,{}))
        with self.assertRaises(module.Refused):
            module.audit("subprocess.Popen", ("tmux",["tmux","-V"],None,{}))


class NativeReceiptTests(unittest.TestCase):
    def _receipt(self, directory, n, source):
        place=ROOT/".state"/directory
        receipt=place/f"attempt-{n:02d}.json"
        data=json.loads(receipt.read_bytes())
        self.assertEqual(data["exit_code"], 0)
        self.assertTrue(data["container_absent"])
        self.assertEqual(data["probe_sha256"], sha((HERE/source).read_bytes()))
        self.assertEqual(data["raw_log_sha256"],
                         sha((place/f"attempt-{n:02d}.log").read_bytes()))
        self.assertEqual(data["runtime_admission"], "BLOCKED")
        return data["probe_result"]

    def test_presession_real_version_and_trap(self):
        data=self._receipt("b01m2c-presession",1,"terminal_backend_presession_probe.py")
        self.assertEqual(data["result"], "TMUX_VERSION_AND_PRESESSION_BOUNDARY_QUALIFIED")
        self.assertTrue(data["actual_tmux_version_check"])
        self.assertFalse(data["tmux_session_created"])
        self.assertEqual(data["tmux_version_child_process_calls"], 1)
        self.assertFalse(data["initialized_tool_map_qualified"])

    def test_explicit_owned_recovery_of_actual_pool(self):
        data=self._receipt("b01m2c-pool",12,"terminal_backend_pool_probe.py")
        self.assertEqual(data["result"], "REAL_TMUX_POOL_WITH_EXPLICIT_OWNED_SERVER_KILL_QUALIFIED")
        self.assertTrue(data["tmux_session_created"])
        self.assertTrue(data["sdk_session_close_observed"])
        self.assertFalse(data["sdk_only_server_cleanup_qualified"])
        self.assertTrue(data["explicit_owned_server_kill_observed"])
        self.assertTrue(data["explicit_owned_stale_socket_removal_required"])
        self.assertTrue(data["owned_server_cleanup_qualified"])
        self.assertEqual(data["remaining_tmux_or_shell_process_count"], 0)
        self.assertFalse(data["tmux_socket_leftover"])
        self.assertFalse(data["initialized_agent_tool_map_qualified"])
        self.assertEqual(data["user_shell_commands"], 0)
        self.assertEqual(data["model_requests"], 0)
        self.assertEqual(data["sdk_tool_actions"], 0)

    def test_negative_pool_history_preserved(self):
        folder=ROOT/".state/b01m2c-pool"
        for n in range(1,12):
            receipt=json.loads((folder/f"attempt-{n:02d}.json").read_bytes())
            self.assertNotEqual(receipt["exit_code"], 0)
            self.assertTrue(receipt["container_absent"])
            self.assertEqual(receipt["runtime_admission"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
