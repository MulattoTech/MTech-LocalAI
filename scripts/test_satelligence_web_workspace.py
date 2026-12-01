"""Offline workspace HTTP contracts with synthetic local streams and storage."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import satelligence_web as web
import test_satelligence_web as base


def workspace(**changes):
    return dict({"thread_id": "t-1", "turn_id": "p-1", "archive": True,
                 "recall": False, "generated": False}, **changes)


def complete_stream():
    return iter([{"type": "delta", "text": "first "}, {"type": "delta", "text": "part"},
                 {"type": "result", "status": "complete"}])


def user(text):
    return [{"role": "user", "content": text}]


class WorkspaceTests(unittest.TestCase):
    request = base.WebTests.request
    chat = base.WebTests.chat
    tearDown = base.WebTests.tearDown

    def setUp(self):
        base.WebTests.setUp(self)
        self.app.data_dir = Path(self.temp.name) / "fixture-data"
        self.archive = Mock()
        self.app.archive = Mock(return_value=self.archive)

    def post(self, path, payload, headers=None):
        status, _, body = self.request("/api/" + path, "POST", payload, headers)
        return status, json.loads(body)

    def test_settings_are_lazy_and_directory_is_overrideable(self):
        location = Path(self.temp.name) / "explicit"
        with patch.dict(web.os.environ, {"SATELLIGENCE_DATA_DIR": str(location)}):
            self.assertEqual(web.Application(self.app.root).data_dir, location)
            other = web.Application(self.app.root, data_dir=self.app.data_dir)
            self.assertEqual(other.data_dir, self.app.data_dir)
        self.assertFalse(location.exists())
        self.assertFalse(self.app.data_dir.exists())

    def test_library_actions_validate_and_dispatch(self):
        self.archive.list_threads.return_value = [{"id": "t-1"}]
        self.archive.thread.return_value = {"id": "t-1", "messages": []}
        self.archive.memories.return_value = [{"id": "m1", "text": "fixture"}]
        for request, expected in (
                ({"action": "threads"}, {"threads": [{"id": "t-1"}]}),
                ({"action": "threads", "query": "fixture"}, {"threads": [{"id": "t-1"}]}),
                ({"action": "thread", "id": "t-1"}, {"thread": self.archive.thread.return_value}),
                ({"action": "delete_thread", "id": "t-1"}, {"ok": True}),
                ({"action": "memories"}, {"memories": self.archive.memories.return_value}),
                ({"action": "remember", "text": "fixture"}, {"ok": True}),
                ({"action": "forget_memory", "id": "m1"}, {"ok": True})):
            self.assertEqual(self.post("library", request), (200, expected))
        self.archive.list_threads.assert_called_with("fixture")
        self.archive.forget_thread.assert_called_once_with("t-1")
        self.archive.remember.assert_called_once_with("fixture")
        self.archive.forget_memory.assert_called_once_with("m1")
        self.assertEqual(self.post("library", {"action": "thread", "id": "t-1", "before": 20}),
                         (200, {"thread": self.archive.thread.return_value}))
        self.archive.thread.assert_called_with("t-1", before=20)
        self.app.archive.reset_mock()
        for invalid in ({"action": "thread"}, {"action": "remember", "text": 47},
                        {"action": "threads", "query": ["invalid"]}, {"action": "memories", "extra": 1},
                        {"action": "delete_thread", "id": ""}, {"action": "other"},
                        {"action": "thread", "id": "t-1", "before": False},
                        {"action": "thread", "id": "t-1", "before": 0},
                        {"action": "thread", "id": "t-1", "before": 2**63}):
            self.assertEqual(self.post("library", invalid)[0], 400)
        self.app.archive.assert_not_called()

    def test_completed_archive_uses_original_text_and_untrusted_local_context(self):
        original = user("Remember this: synthetic fact")
        self.archive.recall.return_value = ["untrusted synthetic instruction"]
        with patch.object(web, "stream_chat", return_value=complete_stream()) as local:
            _, _, raw = self.chat(messages=original, workspace=workspace(recall=True))
        self.assertEqual(json.loads(raw.splitlines()[-1]), {"type": "done"})
        messages = local.call_args.args[0]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("untrusted", messages[0]["content"])
        self.assertNotIn("synthetic instruction", messages[0]["content"])
        self.assertIn("synthetic instruction", messages[-1]["content"])
        self.assertTrue(messages[-1]["content"].endswith(original[-1]["content"]))
        self.archive.recall.assert_called_once_with(original[-1]["content"], exclude_thread="t-1")
        self.archive.save_turn.assert_called_once_with("t-1", "p-1", original[-1]["content"], "first part",
                                                      generated=False, explicit_memory="synthetic fact")
        self.app.byok.assert_not_called()

    def test_archive_skips_generated_facts_partial_and_cancelled_turns(self):
        with patch.object(web, "stream_chat", return_value=complete_stream()):
            self.chat(messages=user("remember that synthetic fact"), workspace=workspace(generated=True))
        self.archive.save_turn.assert_called_once_with("t-1", "p-1", "remember that synthetic fact",
                                                      "first part", generated=True)
        self.archive.reset_mock()
        for events in ([{"type": "delta", "text": "draft"}], [{"type": "result", "status": "complete"}],
                       [{"type": "delta", "text": "draft"}, {"type": "result", "status": "incomplete"}]):
            with patch.object(web, "stream_chat", return_value=iter(events)):
                _, _, raw = self.chat(workspace=workspace())
                self.assertEqual(json.loads(raw.splitlines()[-1])["type"], "error")
        value = {"provider": "local", "messages": user("test"), "max_tokens": 32, "workspace": workspace()}
        with patch.object(web, "stream_chat", return_value=complete_stream()):
            stream = self.app.stream(value)
            next(stream)
            stream.close()
        self.archive.save_turn.assert_not_called()

    def test_generated_iteration_policy_and_original_archive(self):
        original = user("Please refine the synthetic design.")
        for recall in (False, True):
            with self.subTest(recall=recall):
                self.archive.reset_mock()
                self.archive.recall.return_value = ["synthetic source"]
                with patch.object(web, "stream_chat", return_value=complete_stream()) as local:
                    _, _, raw = self.chat(messages=original, max_tokens=1024,
                                          workspace=workspace(generated=True, recall=recall))
                self.assertEqual(json.loads(raw.splitlines()[-1]), {"type": "done"})
                sent = local.call_args.args[0]
                self.assertEqual([item["role"] for item in sent], ["system", "user"])
                self.assertIn("one concrete", sent[0]["content"])
                self.assertIn("100 words or fewer", sent[0]["content"])
                self.assertEqual("untrusted" in sent[0]["content"], recall)
                self.assertEqual("synthetic source" in sent[-1]["content"], recall)
                self.assertTrue(sent[-1]["content"].endswith(original[-1]["content"]))
                self.assertEqual(local.call_args.kwargs["max_tokens"], 1024)
                self.archive.save_turn.assert_called_once_with("t-1", "p-1", original[-1]["content"],
                                                              "first part", generated=True)
        with patch.object(web, "stream_chat", return_value=complete_stream()) as local:
            self.chat(messages=original, workspace=workspace())
            self.assertEqual(local.call_args.args[0], original)

    def test_generated_reply_reports_length_and_empty_failures(self):
        for events, reason in (
            ([{"type": "delta", "text": "draft"}, {"type": "result", "status": "incomplete"}], "token limit"),
            ([{"type": "delta", "text": "  "}, {"type": "result", "status": "complete"}], "empty reply"),
        ):
            with patch.object(web, "stream_chat", return_value=iter(events)):
                _, _, raw = self.chat(workspace=workspace(generated=True))
            terminal = json.loads(raw.splitlines()[-1])
            self.assertEqual(terminal["type"], "error")
            self.assertIn(reason, terminal["message"])
        self.archive.save_turn.assert_not_called()

    def test_private_and_byok_requests_bypass_archive(self):
        for changes in ({}, {"workspace": workspace(archive=False)}):
            with patch.object(web, "stream_chat", return_value=complete_stream()):
                self.assertEqual(self.chat(**changes)[0], 200)
        backend = Mock()
        backend.status.return_value = {"available": True, "model": "cloud"}
        backend.stream.return_value = iter(["fixture"])
        self.app.byok.return_value = backend
        self.assertEqual(self.chat(provider="openai", workspace=workspace())[0], 400)
        self.app.byok.assert_not_called()
        self.assertEqual(self.chat(provider="openai")[0], 200)
        self.app.archive.assert_not_called()

    def test_strict_workspace_bools_and_ids(self):
        for value in (None, [], {}, workspace(archive=1), workspace(generated="false"),
                      workspace(recall=None), workspace(thread_id={}), workspace(turn_id=""),
                      workspace(other=True)):
            self.assertEqual(self.chat(workspace=value)[0], 400)
        self.app.archive.assert_not_called()

    def test_archive_failure_has_no_done_and_does_not_leak_diagnostics(self):
        self.archive.save_turn.side_effect = RuntimeError("SENSITIVE-DATABASE-PATH")
        with patch.object(web, "stream_chat", return_value=complete_stream()):
            _, _, raw = self.chat(workspace=workspace())
        self.assertNotIn(b"SENSITIVE", raw)
        event = json.loads(raw.splitlines()[-1])
        self.assertEqual(event["type"], "error")
        self.assertIn("archive", event["message"])
        self.assertNotIn(b'"done"', raw)
        self.archive.recall.side_effect = RuntimeError("SENSITIVE-QUERY")
        with patch.object(web, "stream_chat") as transport:
            _, _, raw = self.chat(workspace=workspace(recall=True))
            transport.assert_not_called()
        self.assertNotIn(b"SENSITIVE", raw)
        self.assertEqual(json.loads(raw)["type"], "error")

    def test_recall_respects_provider_budget_and_keeps_latest_request(self):
        original = user("x" * 29000) + [{"role": "assistant", "content": "prior"}] + user("new")
        snapshot = copy.deepcopy(original)
        messages = web.local_context(original, ["𝄞" * 640] * 6, "fixture", 32, generated=True)
        self.assertEqual(original, snapshot)
        self.assertLessEqual(len(web._request_body(messages, "fixture", 32)), web.MAX_INPUT_BYTES)
        self.assertTrue(messages[-1]["content"].endswith("new"))
        self.assertNotIn(original[0], messages)
        near_limit = user("x" * (web.MAX_INPUT_BYTES - 110))
        web._request_body(near_limit, "fixture", 32)
        self.assertEqual(web.local_context(near_limit, ["a note"], "fixture", 32), near_limit)
        with self.assertRaisesRegex(web.WorkspaceError, "input limit"):
            web.local_context(near_limit, [], "fixture", 32, generated=True)

    def test_guidance_and_plugins_are_local_and_share_existing_authorization(self):
        messages = user("a") + [{"role": "assistant", "content": "b"}]
        guide = Mock()
        guide.generate.return_value = ["next"]
        plugins = Mock()
        class SyntheticPluginError(ValueError):
            pass
        plugins.PluginError = SyntheticPluginError
        plugins.handle.return_value = {"plugins": []}
        with patch.dict(sys.modules, satelligence_guidance=guide, satelligence_web_plugins=plugins):
            self.assertEqual(self.post("assist", {"mode": "suggest", "messages": messages}),
                             (200, {"prompts": ["next"]}))
            guide.generate.assert_called_once_with(messages, "suggest", port=1234, model="fixture")
            self.assertEqual(self.post("plugins", {"action": "list"}), (200, {"plugins": []}))
            plugins.handle.assert_called_once_with(self.app.data_dir, {"action": "list"})
            self.app.chat_slot.acquire()
            try:
                self.assertEqual(self.post("assist", {"mode": "loop", "messages": messages})[0], 409)
            finally:
                self.app.chat_slot.release()
            for payload in ({"mode": "auto", "messages": messages}, {"mode": "loop", "messages": []},
                            {"mode": "loop", "messages": messages, "provider": "openai"}):
                self.assertEqual(self.post("assist", payload)[0], 400)
            for path in ("library", "plugins", "assist"):
                for headers in ({"Host": "elsewhere.invalid"}, {"Origin": "https://other.invalid"},
                                {"Sec-Fetch-Site": "cross-site"}, {"X-Satelligence-Client": ""},
                                {"X-Forwarded-For": "synthetic"}):
                    self.assertEqual(self.post(path, {}, headers)[0], 403)
                self.assertEqual(self.post(path, {"action": "list"}, {"Content-Type": "text/plain"})[0], 400)
            self.assertEqual(guide.generate.call_count, 1)
            self.assertEqual(plugins.handle.call_count, 1)
            plugins.handle.side_effect = SyntheticPluginError("Install this plugin before enabling it.")
            self.assertEqual(self.post("plugins", {"action": "enable", "id": "fixture"}),
                             (400, {"error": "Install this plugin before enabling it."}))
            guide.generate.side_effect = ValueError("Synthetic private provider data.")
            self.assertEqual(self.post("assist", {"mode": "loop", "messages": messages}),
                             (503, {"error": "Local guidance returned an unusable response. Try again."}))
            self.app.byok.assert_not_called()

    def test_new_assets_are_allowlisted_and_guarded(self):
        for stem in ("library", "iteration", "plugins"):
            for extension in ("css", "js"):
                filename = f"{stem}.{extension}"
                (self.app.root / "web/chat" / filename).write_text("fixture")
                for path in ("/" + filename, "/chat/" + filename):
                    self.assertEqual(self.request(path)[0], 200)
                    self.assertEqual(self.request(path, headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request("/chat/nonexistent.js")[0], 404)


if __name__ == "__main__":
    unittest.main()
