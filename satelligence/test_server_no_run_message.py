"""CPU-only SAT-B01m2e server method/persistence regressions.

These tests never start OpenHands, tmux, Docker, a user conversation, or a model.
They verify pinned public installed sources, failure boundaries and native receipts.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import socket
import unittest
from unittest import mock

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
PROBE=HERE/"server_no_run_message_probe.py"
CONTRACT=HERE/"server-message-source-contract-20261120.json"
INSTALLED=ROOT/".state/b01m2e-public-source"
STDLIB=ROOT/".state/b01m2e-stdlib-source"
NATIVE=ROOT/".state/b01m2e-native"

spec=importlib.util.spec_from_file_location("server_no_run_message_probe",PROBE)
assert spec is not None and spec.loader is not None
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class PinnedSources(unittest.TestCase):
    def test_fixed_manifest_and_blocked_admission(self):
        raw=CONTRACT.read_bytes()
        self.assertEqual(sha(raw),"fb9aebed2ce6cdebce4e75a60c7ff8b0de7f79029d4b88b07bffcda004738e61")
        manifest=json.loads(raw)
        self.assertEqual(manifest["parent_commit"],
                         "ea5429931e8a33388bbeb426ae012e043566bd2d")
        self.assertEqual(manifest["image_id"],
                         "sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1")
        self.assertEqual(len(manifest["files"]),6)
        self.assertTrue(manifest["no_run_only"])
        self.assertFalse(manifest["agent_tool_actions_allowed"])
        self.assertFalse(manifest["model_requests_allowed"])
        self.assertFalse(manifest["live_application_admission"])

    def test_six_installed_sources_match_hashes_and_parse(self):
        items=json.loads(CONTRACT.read_bytes())["files"]
        for item in items:
            name=item["path"].split("/site-packages/",1)[1].replace("/","__")
            with self.subTest(name=name):
                path=INSTALLED/name
                raw=path.read_bytes()
                self.assertEqual(len(raw),item["bytes"])
                self.assertEqual(sha(raw),item["sha256"])
                ast.parse(raw,filename=name)

    def test_two_stdlib_eventloop_sources_are_pinned(self):
        names={"selector_events.py":"1938ac8e095741b3c1237c6d7b72ede732b9dcbbe7452d81c171e2e9e48bb259",
               "socket.py":"382289c864b6a74abf0f411ec254a1dea596a45463746b05a590f9547db19d03"}
        self.assertEqual(set(probe.STD_LIB_PINS.values()),set(names.values()))
        for name,h in names.items():
            self.assertEqual(sha((STDLIB/name).read_bytes()),h)
            ast.parse((STDLIB/name).read_bytes(),filename=name)

    def test_installed_server_delegates_without_run_branch_on_false(self):
        tree=ast.parse((INSTALLED/"openhands__agent_server__event_service.py").read_bytes())
        cls=next(c for c in tree.body if isinstance(c,ast.ClassDef) and c.name=="EventService")
        method=next(m for m in cls.body if isinstance(m,ast.AsyncFunctionDef) and m.name=="send_message")
        self.assertEqual(method.lineno,909)
        source=(INSTALLED/"openhands__agent_server__event_service.py").read_text("utf-8")
        self.assertIn("await loop.run_in_executor(None, self._conversation.send_message, message)",source)
        self.assertIn("if run:",source)
        self.assertIn("await self.stop_goal_loop()",source)

    def test_installed_message_append_is_persistent(self):
        local=(INSTALLED/"openhands__sdk__conversation__impl__local_conversation.py").read_text("utf-8")
        state=(INSTALLED/"openhands__sdk__conversation__state.py").read_text("utf-8")
        disk=(INSTALLED/"openhands__sdk__conversation__event_store.py").read_text("utf-8")
        self.assertIn("self._state.append_event(e)",local)
        self.assertIn("seq = self._events.append(event)",state)
        self.assertIn("self._fs.write(self._file_path(disk_idx, evt_id), payload)",disk)

    def test_no_server_app_or_http_admission_in_native_probe(self):
        source=PROBE.read_text("utf-8")
        self.assertIn("EventService.send_message.__code__.co_firstlineno==909",source)
        self.assertIn("asyncio.run(service.send_message(synthetic,run=False))",source)
        self.assertIn("EventService.run=refuse_run",source)
        self.assertIn("EventService.run=original_run",source)
        self.assertNotIn("service.start(",source)
        self.assertNotIn("api.lifespan(",source)
        self.assertNotIn("send_message(synthetic,run=True)",source)

    def test_independent_disk_eventlog_recreated(self):
        text=PROBE.read_text("utf-8")
        self.assertIn('rebuilt=EventLog(LocalFileStore(str(file_root)),dir_path="events")',text)
        self.assertIn("cold[0].id==user[0].id",text)
        self.assertIn("cold_event_readback=True",text)
        self.assertIn('"event_log_independent_disk_readback":cold_event_readback',text)

    def test_guard_rejects_user_actions_and_live_inference(self):
        tree=ast.parse(PROBE.read_bytes())
        calls=[node.func.attr for node in ast.walk(tree)
               if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)]
        self.assertEqual(calls.count("send_message"),1)
        # asyncio.run() is needed to invoke the real async server method.
        # The actual EventService.run branch is separately trapped.
        for banned in ("arun","step","execute_tool","execute"):
            self.assertNotIn(banned,calls)
        text=PROBE.read_text("utf-8")
        self.assertIn('"agent_runs":0',text)
        self.assertIn('"sdk_tool_actions":0',text)
        self.assertIn('"model_requests":0',text)
        self.assertIn('"runtime_admission":"BLOCKED"',text)
        self.assertIn('"compiled_canvas_qualified":False',text)


class EventLoopGuardTests(unittest.TestCase):
    def setUp(self):
        probe.eventloop_socket_count=0
        probe.eventloop_sockets.clear()

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "AF_UNIX not exposed by Windows Python")
    def test_matching_source_socketpair_bounded(self):
        sockets=[object() for _ in range(4)]
        gate=mock.Mock()
        with mock.patch.object(probe,"_eventloop_self_pipe_caller",return_value=True):
            for obj in sockets:
                probe._audited_self_pipe_or_previous("socket.__new__",
                    (obj,socket.AF_UNIX,socket.SOCK_STREAM,0),gate)
        self.assertEqual(probe.eventloop_socket_count,4)
        self.assertEqual(probe.eventloop_sockets,sockets)
        gate.audit.assert_not_called()

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "AF_UNIX not exposed by Windows Python")
    def test_extra_socket_is_delegated_to_denial(self):
        probe.eventloop_socket_count=4
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with mock.patch.object(probe,"_eventloop_self_pipe_caller",return_value=True):
            with self.assertRaisesRegex(RuntimeError,"DENIED"):
                probe._audited_self_pipe_or_previous("socket.__new__",
                    (object(),socket.AF_UNIX,socket.SOCK_STREAM,0),gate)
        self.assertEqual(probe.eventloop_socket_count,4)

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "AF_UNIX not exposed by Windows Python")
    def test_wrong_family_refused(self):
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with mock.patch.object(probe,"_eventloop_self_pipe_caller",return_value=True):
            with self.assertRaises(RuntimeError):
                probe._audited_self_pipe_or_previous("socket.__new__",
                    (object(),socket.AF_INET,socket.SOCK_STREAM,0),gate)
        self.assertEqual(probe.eventloop_socket_count,0)

    @unittest.skipUnless(hasattr(socket, "AF_UNIX"), "AF_UNIX not exposed by Windows Python")
    def test_wrong_caller_refused(self):
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with mock.patch.object(probe,"_eventloop_self_pipe_caller",return_value=False):
            with self.assertRaises(RuntimeError):
                probe._audited_self_pipe_or_previous("socket.__new__",
                    (object(),socket.AF_UNIX,socket.SOCK_STREAM,0),gate)
        self.assertEqual(probe.eventloop_socket_count,0)

    def test_network_connect_always_delegated(self):
        gate=mock.Mock()
        gate.audit.side_effect=RuntimeError("DENIED")
        with self.assertRaises(RuntimeError):
            probe._audited_self_pipe_or_previous("socket.connect",
                (object(),("127.0.0.1",5555)),gate)

    def test_non_socket_event_delegated(self):
        gate=mock.Mock()
        probe._audited_self_pipe_or_previous("os.system",("true",),gate)
        gate.audit.assert_called_once()


class NativeEvidenceTests(unittest.TestCase):
    def test_successful_owning_receipt_matches_source_and_log(self):
        raw=(NATIVE/"attempt-04.json").read_bytes()
        receipt=json.loads(raw)
        self.assertEqual(receipt["exit_code"],0)
        self.assertTrue(receipt["container_absent"])
        self.assertEqual(receipt["probe_sha256"],sha(PROBE.read_bytes()))
        self.assertEqual(receipt["raw_log_sha256"],
                         sha((NATIVE/"attempt-04.log").read_bytes()))
        r=receipt["probe_result"]
        self.assertEqual(r["result"],"REAL_SERVER_NO_RUN_USER_EVENT_DURABLY_PERSISTED")
        self.assertEqual(r["effective_tool_names"],["finish","terminal"])
        self.assertEqual(r["user_messages"],1)
        self.assertEqual(r["server_run_branch_calls"],0)
        self.assertTrue(r["event_log_independent_disk_readback"])
        self.assertTrue(r["server_service_closed"])
        self.assertTrue(r["reusable_cleanup_qualified"])
        self.assertEqual(r["bounded_asyncio_self_pipe_sockets_created_and_closed"],4)
        self.assertEqual(r["agent_runs"],0)
        self.assertEqual(r["sdk_tool_actions"],0)
        self.assertEqual(r["model_requests"],0)
        self.assertEqual(r["runtime_admission"],"BLOCKED")

    def test_three_blocked_attempts_are_preserved_and_cleaned(self):
        for number in (1,2,3):
            p=NATIVE/f"attempt-{number:02d}.json"
            with self.subTest(n=number):
                doc=json.loads(p.read_bytes())
                self.assertNotEqual(doc["exit_code"],0)
                self.assertTrue(doc["container_absent"])
                self.assertEqual(doc["raw_log_sha256"],
                                 sha((NATIVE/f"attempt-{number:02d}.log").read_bytes()))

    def test_cleanup_module_is_unchanged_from_previous_gate(self):
        cleanup=HERE/"owned_tmux_cleanup.py"
        audit=HERE/"owned_tmux_cleanup_native_probe.py"
        self.assertEqual(sha(cleanup.read_bytes()),
                         "1bdc70f7725d2054d90283b390e11dcd50bddce5e69c7ee4a06f9435cb6cacd4")
        self.assertEqual(sha(audit.read_bytes()),
                         "0c11b15f3a415ff3d66bf8a79a69e19c96afffd29c086587c5820241b8353566")


if __name__=="__main__":
    unittest.main()
