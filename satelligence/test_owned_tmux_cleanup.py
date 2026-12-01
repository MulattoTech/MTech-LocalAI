"""CPU-only regressions for the SAT-B01m2d fixture-scoped tmux cleanup.

No tmux subprocess is started, no SDK tool is imported or executed, and no
existing host resource may be terminated or unlinked by these tests.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import socket
import stat
import tempfile
import types
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
POLICY_PATH = HERE / "owned_tmux_cleanup.py"
PROBE_PATH = HERE / "owned_tmux_cleanup_native_probe.py"

spec = importlib.util.spec_from_file_location("owned_tmux_cleanup", POLICY_PATH)
assert spec is not None and spec.loader is not None
policy = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = policy
spec.loader.exec_module(policy)

probespec = importlib.util.spec_from_file_location("owned_tmux_cleanup_native_probe", PROBE_PATH)
assert probespec is not None and probespec.loader is not None
probe = importlib.util.module_from_spec(probespec)
probespec.loader.exec_module(probe)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class IdentityAndSourceTests(unittest.TestCase):
    def test_fixed_fixture_root_and_identity(self):
        self.assertEqual(policy.OWNED_ROOT.as_posix(), "/tmp/b01d-owned")
        self.assertEqual(policy.TMUX_ROOT.as_posix(), "/tmp/b01d-owned/tmux")
        self.assertEqual(policy.EXPECTED_UID, 10001)
        self.assertEqual(policy.EXPECTED_GID, 10001)
        self.assertTrue(policy.SERVER_PATTERN.fullmatch("openhands-" + "a"*32))
        self.assertFalse(policy.SERVER_PATTERN.fullmatch("user-" + "a"*32))
        self.assertFalse(policy.SERVER_PATTERN.fullmatch("../openhands-" + "a"*32))
        self.assertFalse(policy.SERVER_PATTERN.fullmatch("openhands-" + "a"*33))

    def test_exact_pinned_source_hashes(self):
        self.assertEqual(policy.LIBTMUX_SHA,
                         "ad56040e6aed1bc48d9b80f9f6f14361475427e4b62c8fabc7540218f477ff1b")
        self.assertEqual(policy.TERMINAL_SHA,
                         "e2a9aa8414e2f604bf9b6f06d463df7233ed68e7225d1958920badb885dec599")
        self.assertEqual(policy.POOL_SHA,
                         "69d8886a27477a1712d45ed7e0f2c41e775243f64c7832e1524ca2fd5642b794")

    def test_host_or_unowned_fixture_is_refused(self):
        with self.assertRaises(policy.CleanupRefused):
            policy.validate_fixture()

    def test_unknown_object_refused(self):
        with self.assertRaisesRegex(policy.CleanupRefused, "INVALID_OWNED_HANDLE"):
            policy.close_owned_pool(object())

    def test_source_is_parsed_not_imported_by_test_runner(self):
        ast.parse(POLICY_PATH.read_bytes(), filename=str(POLICY_PATH))
        ast.parse(PROBE_PATH.read_bytes(), filename=str(PROBE_PATH))

    def test_native_probe_invokes_policy_without_user_message(self):
        source = PROBE_PATH.read_text("utf-8")
        self.assertIn("policy.capture_owned_pool(executor)", source)
        self.assertIn("policy.close_owned_pool(owned_handle)", source)
        self.assertNotIn("send_message(", source)
        self.assertNotIn("agent.run(", source)
        self.assertIn('"model_requests":0', source)
        self.assertIn('"sdk_tool_actions":0', source)
        self.assertIn('"sdk_only_server_cleanup_qualified":False', source)


class GuardTests(unittest.TestCase):
    def test_unsafe_server_name_refused(self):
        for bad in ("abc", "openhands-" + "g"*32,
                    "openhands-" + "a"*31 + "/",
                    "openhands-" + "a"*32 + "/../"):
            self.assertIsNone(policy.SERVER_PATTERN.fullmatch(bad))

    def test_wait_no_processes_success(self):
        with mock.patch.object(policy, "_process_labels", side_effect=[["tmux:S"], []]):
            with mock.patch.object(policy.time, "sleep") as sleep:
                self.assertEqual(policy._wait_no_processes(max_polls=3, delay=0.0), 0)
                self.assertEqual(sleep.call_count, 1)

    def test_wait_rejects_zombie(self):
        with mock.patch.object(policy, "_process_labels", return_value=["tmux:Z"]):
            with self.assertRaisesRegex(policy.CleanupRefused, "TMUX_OR_SHELL_PROCESS_LEFTOVER"):
                policy._wait_no_processes(max_polls=2, delay=0.0)

    def test_wait_rejects_bad_budget(self):
        for n in (0, 41, -1):
            with self.assertRaisesRegex(policy.CleanupRefused, "POLL_BUDGET_INVALID"):
                policy._wait_no_processes(max_polls=n, delay=0.0)

    def test_socket_unlink_rejects_live_process_before_opening_dir(self):
        handle=policy.OwnedHandle(None,None,None,"openhands-"+"f"*32,
                                  policy.TMUX_ROOT/("tmux-"+str(policy.EXPECTED_UID)),
                                  policy.TMUX_ROOT/("tmux-"+str(policy.EXPECTED_UID))/
                                    ("openhands-"+"f"*32),1,2)
        with mock.patch.object(policy, "validate_fixture"):
            with mock.patch.object(policy, "_process_labels", return_value=["tmux:S"]):
                with self.assertRaisesRegex(policy.CleanupRefused, "LIVE_PROCESS_BEFORE_UNLINK"):
                    policy._unlink_exact_stale_socket(handle, process_count=0)

    def test_socket_unlink_rejects_wrong_process_count(self):
        handle=policy.OwnedHandle(None,None,None,"openhands-"+"f"*32,
                                  policy.TMUX_ROOT/("tmux-"+str(policy.EXPECTED_UID)),
                                  policy.TMUX_ROOT/("tmux-"+str(policy.EXPECTED_UID))/
                                    ("openhands-"+"f"*32),1,2)
        with mock.patch.object(policy, "validate_fixture"):
            with self.assertRaisesRegex(policy.CleanupRefused, "SOCKET_CLEANUP_NOT_OWNED"):
                policy._unlink_exact_stale_socket(handle, process_count=1)

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "Unix socket files unavailable")
    def test_exact_stale_socket_unlinked_inside_synthetic_tempdir(self):
        if os.name != "posix":
            self.skipTest("POSIX socket mode/owner required")
        with tempfile.TemporaryDirectory(prefix="b01d-unit-") as folder:
            root=Path(folder)
            tmux=root/"tmux"
            tmux.mkdir(mode=0o700)
            uid=os.getuid()
            d=tmux/f"tmux-{uid}"
            d.mkdir(mode=0o700)
            server_name="openhands-"+"a"*32
            sock=d/server_name
            x=socket.socket(socket.AF_UNIX)
            x.bind(str(sock))
            x.close()  # owned stale socket
            info=sock.lstat()
            handle=policy.OwnedHandle(None,None,None,server_name,d,sock,info.st_dev,info.st_ino)
            with mock.patch.object(policy,"OWNED_ROOT",root):
                with mock.patch.object(policy,"TMUX_ROOT",tmux):
                    with mock.patch.object(policy,"EXPECTED_UID",uid):
                        with mock.patch.object(policy,"validate_fixture"):
                            with mock.patch.object(policy,"_process_labels",return_value=[]):
                                self.assertTrue(policy._unlink_exact_stale_socket(handle,process_count=0))
            self.assertFalse(sock.exists())

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "Unix socket files unavailable")
    def test_changed_inode_refused_and_socket_preserved(self):
        if os.name != "posix":
            self.skipTest("POSIX sockets required")
        with tempfile.TemporaryDirectory(prefix="b01d-unit-") as folder:
            root=Path(folder);tmux=root/"tmux";tmux.mkdir(mode=0o700)
            uid=os.getuid()
            d=tmux/f"tmux-{uid}";d.mkdir(mode=0o700)
            name="openhands-"+"b"*32
            sock=d/name
            x=socket.socket(socket.AF_UNIX);x.bind(str(sock));x.close()
            info=sock.lstat()
            handle=policy.OwnedHandle(None,None,None,name,d,sock,info.st_dev,info.st_ino+1)
            with mock.patch.object(policy,"OWNED_ROOT",root):
                with mock.patch.object(policy,"TMUX_ROOT",tmux):
                    with mock.patch.object(policy,"EXPECTED_UID",uid):
                        with mock.patch.object(policy,"validate_fixture"):
                            with mock.patch.object(policy,"_process_labels",return_value=[]):
                                with self.assertRaisesRegex(policy.CleanupRefused, "SOCKET_IDENTITY_CHANGED"):
                                    policy._unlink_exact_stale_socket(handle,process_count=0)
            self.assertTrue(sock.exists())


class ClosePolicyTests(unittest.TestCase):
    def setup_handle(self, *, sdk_failure=False, server_failure=False):
        sequence=[]
        pool=types.SimpleNamespace(_closed=False, _server=None)
        server=types.SimpleNamespace(socket_name="openhands-"+"a"*32)
        pool._server=server
        def close():
            sequence.append("sdk_close")
            pool._closed=True
            if sdk_failure:
                raise RuntimeError("synthetic_sdk_close_failure")
        def kill():
            sequence.append("server_kill")
            if server_failure:
                raise RuntimeError("synthetic_server_kill_failure")
        executor=types.SimpleNamespace(_pool=pool,close=close)
        server.kill=kill
        sock=policy.TMUX_ROOT/"tmux-10001"/server.socket_name
        handle=policy.OwnedHandle(executor,pool,server,server.socket_name,sock.parent,sock,1,2)
        return handle,sequence

    def run_mocks(self, handle):
        return [
            mock.patch.object(policy,"validate_fixture"),
            mock.patch.object(policy,"_socket_info",
                              return_value=types.SimpleNamespace(st_dev=1,st_ino=2)),
            mock.patch.object(policy,"_wait_no_processes",return_value=0),
            mock.patch.object(policy,"_unlink_exact_stale_socket",return_value=True),
            mock.patch.object(policy,"_process_labels",return_value=[]),
            mock.patch.object(Path,"exists",return_value=False),
        ]

    def apply(self, patches):
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_success_calls_sdk_close_before_exact_server_kill(self):
        handle,history=self.setup_handle()
        self.apply(self.run_mocks(handle))
        result=policy.close_owned_pool(handle)
        self.assertEqual(history,["sdk_close","server_kill"])
        self.assertTrue(result["owned_recovery_qualified"])
        self.assertFalse(result["sdk_only_cleanup_qualified"])
        self.assertEqual(result["remaining_processes"],0)

    def test_sdk_close_error_is_not_reclassified_as_success(self):
        handle,history=self.setup_handle(sdk_failure=True)
        self.apply(self.run_mocks(handle))
        with self.assertRaisesRegex(policy.CleanupRefused, "SDK_CLOSE_FAILED_RECOVERY_ONLY"):
            policy.close_owned_pool(handle)
        self.assertEqual(history,["sdk_close","server_kill"])

    def test_server_kill_error_is_not_swallowed(self):
        handle,history=self.setup_handle(server_failure=True)
        self.apply(self.run_mocks(handle))
        with self.assertRaisesRegex(RuntimeError,"synthetic_server_kill_failure"):
            policy.close_owned_pool(handle)
        self.assertEqual(history,["sdk_close","server_kill"])

    def test_server_identity_change_refused_before_sdk_close(self):
        handle,history=self.setup_handle()
        handle.server.socket_name="not-original"
        self.apply(self.run_mocks(handle))
        with self.assertRaisesRegex(policy.CleanupRefused, "OWNED_POOL_CHANGED"):
            policy.close_owned_pool(handle)
        self.assertEqual(history,[])

    def test_socket_inode_change_refused_before_sdk_close(self):
        handle,history=self.setup_handle()
        patches=self.run_mocks(handle)
        self.apply(patches)
        with mock.patch.object(policy,"_socket_info",
                               return_value=types.SimpleNamespace(st_dev=999,st_ino=2)):
            with self.assertRaisesRegex(policy.CleanupRefused,"SOCKET_CHANGED_BEFORE_CLOSE"):
                policy.close_owned_pool(handle)
        self.assertEqual(history,[])

    def test_live_process_refuses_success(self):
        handle,history=self.setup_handle()
        self.apply(self.run_mocks(handle))
        with mock.patch.object(policy,"_wait_no_processes",
                               side_effect=policy.CleanupRefused("TMUX_OR_SHELL_PROCESS_LEFTOVER")):
            with self.assertRaisesRegex(policy.CleanupRefused,"TMUX_OR_SHELL_PROCESS_LEFTOVER"):
                policy.close_owned_pool(handle)
        self.assertEqual(history,["sdk_close","server_kill"])


class NativeEvidenceTests(unittest.TestCase):
    def test_integrated_policy_passing_native_receipt(self):
        location=ROOT/".state/b01m2d-native"
        receipt=location/"attempt-01.json"
        data=json.loads(receipt.read_bytes())
        self.assertEqual(data["exit_code"],0)
        self.assertTrue(data["container_absent"])
        self.assertEqual(data["probe_sha256"],sha(PROBE_PATH.read_bytes()))
        self.assertEqual(data["raw_log_sha256"],sha((location/"attempt-01.log").read_bytes()))
        r=data["probe_result"]
        self.assertEqual(r["result"],"OWNED_TMUX_CLEANUP_POLICY_NATIVE_QUALIFIED")
        self.assertTrue(r["reusable_policy_called"])
        self.assertEqual(r["reusable_cleanup_policy_sha256"],sha(POLICY_PATH.read_bytes()))
        self.assertTrue(r["owned_server_cleanup_qualified"])
        self.assertFalse(r["sdk_only_server_cleanup_qualified"])
        self.assertEqual(r["remaining_tmux_or_shell_process_count"],0)
        self.assertEqual(r["model_requests"],0)
        self.assertEqual(r["sdk_tool_actions"],0)
        self.assertEqual(r["user_shell_commands"],0)
        self.assertFalse(r["initialized_agent_tool_map_qualified"])


if __name__=="__main__":
    unittest.main()
