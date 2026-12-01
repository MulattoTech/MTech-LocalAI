"""Synthetic tests for the host-side indefinite archive (no personal data)."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

from satelligence_archive import Archive, ArchiveError


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(prefix="sat-archive-test-", dir=Path.home())
        self.root = Path(self.temp.name) / "private"
        self.archive = Archive(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_database_is_lazy_private_and_durable_after_four_hundred_days(self):
        self.assertFalse(self.root.exists())
        with patch("satelligence_archive.time.time", return_value=1_800_000_000):
            self.assertTrue(self.archive.save_turn("chat-1", "turn-1", "User asks for cobalt.",
                                                   "Assistant answer."))
        created = self.archive.path.stat().st_mtime
        with patch("satelligence_archive.time.time", return_value=1_800_000_000 + 400 * 86400):
            reopened = Archive(self.root)
            self.assertEqual(reopened.thread("chat-1")["messages"], [
                {"role": "user", "content": "User asks for cobalt."},
                {"role": "assistant", "content": "Assistant answer."},
            ])
        self.assertTrue(self.archive.path.exists())
        self.assertGreaterEqual(self.archive.path.stat().st_mtime, created)

    def test_append_idempotent_pair_immutable_and_generated_prompt_metadata(self):
        self.assertTrue(self.archive.save_turn("chat", "turn", "generated prompt", "answer",
                                               generated=True))
        self.assertFalse(self.archive.save_turn("chat", "turn", "generated prompt", "answer",
                                                generated=True))
        with self.assertRaises(ArchiveError):
            self.archive.save_turn("chat", "turn", "different user", "answer", generated=True)
        with self.assertRaises(ArchiveError):
            self.archive.save_turn("chat", "turn-3", "generated prompt", "answer",
                                   generated=True, explicit_memory="generated fact")
        self.archive.save_turn("chat", "turn-2", "ordinary prompt", "second answer")
        self.assertEqual(self.archive.thread("chat")["messages"], [
            {"role": "user", "content": "generated prompt", "generated": True},
            {"role": "assistant", "content": "answer"},
            {"role": "user", "content": "ordinary prompt"},
            {"role": "assistant", "content": "second answer"},
        ])

    def test_concurrent_duplicate_turn_is_atomic(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(
                lambda _: self.archive.save_turn("chat", "turn", "question", "answer"), range(8)))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 7)
        self.assertEqual(len(self.archive.thread("chat")["messages"]), 2)

    def test_explicit_saved_fact_dedup_and_atomic_turn_replay_after_forget(self):
        self.assertTrue(self.archive.save_turn("chat", "turn", "remember this", "Okay.",
                                               explicit_memory="Project marker: <cobalt/cedar>"))
        fact, = self.archive.memories()
        self.assertEqual(fact["text"], "Project marker: <cobalt/cedar>")
        duplicate = self.archive.remember("  PROJECT MARKER: <COBALT/CEDAR>  ")
        self.assertEqual(duplicate, fact)
        self.assertTrue(self.archive.forget_memory(fact["id"]))
        self.assertFalse(self.archive.forget_memory(fact["id"]))
        self.assertFalse(self.archive.save_turn("chat", "turn", "remember this", "Okay.",
                                                explicit_memory="Project marker: <cobalt/cedar>"))
        self.assertEqual(self.archive.memories(), [])

    def test_explicit_fact_and_turn_rollback_together_on_memory_limit(self):
        with patch("satelligence_archive._MAX_MEMORIES", 0):
            with self.assertRaises(ArchiveError):
                self.archive.save_turn("chat", "turn", "question", "answer",
                                       explicit_memory="fact")
        self.assertEqual(self.archive.list_threads(), [])
        self.assertEqual(self.archive.memories(), [])

    def test_recall_uses_saved_facts_and_user_text_only_and_excludes_active_thread(self):
        self.archive.remember("My workspace uses marker <blue-cedar> exactly.")
        self.archive.save_turn("past", "turn-1", "We discussed cobalt branch naming.",
                               "A generated claim says remember cobalt means launch.")
        self.archive.save_turn("active", "turn-2", "cobalt query should be excluded here",
                               "Another cobalt answer.")
        self.archive.save_turn("generated", "turn-3", "cobalt came from generated prompt",
                               "generated answer", generated=True)
        recalled = self.archive.recall("cobalt", exclude_thread="active")
        self.assertTrue(any("cobalt" in item for item in recalled))
        self.assertFalse(any("generated claim" in item or "generated prompt" in item
                             or "excluded here" in item for item in recalled))
        self.assertIn("My workspace uses marker <blue-cedar> exactly.",
                      self.archive.recall("workspace marker"))

    def test_thread_search_order_forget_and_not_found(self):
        self.archive.save_turn("older", "1", "old message","answer")
        self.archive.save_turn("newer", "1", "needle in user text", "answer")
        self.assertEqual([item["id"] for item in self.archive.list_threads()], ["newer", "older"])
        self.assertEqual([item["id"] for item in self.archive.list_threads("NEEDLE")], ["newer"])
        self.assertEqual(self.archive.thread("newer")["id"], "newer")
        self.assertTrue(self.archive.forget_thread("newer"))
        self.assertFalse(self.archive.forget_thread("newer"))
        with self.assertRaises(ArchiveError):
            self.archive.thread("newer")

    def test_long_thread_paginates_pairs_without_losing_older_turns(self):
        for index in range(257):
            question = "question 0 rare older phrase" if index == 0 else f"question {index}"
            self.archive.save_turn("long", f"turn-{index}", question,
                                   f"answer {index}")
        latest = self.archive.thread("long")
        self.assertEqual(len(latest["messages"]), 512)
        self.assertEqual(latest["messages"][0], {"role": "user", "content": "question 1"})
        self.assertEqual(latest["messages"][-1], {"role": "assistant", "content": "answer 256"})
        self.assertEqual(latest["before"], 2)
        oldest = self.archive.thread("long", before=latest["before"])
        self.assertEqual(oldest["messages"], [
            {"role": "user", "content": "question 0 rare older phrase"},
            {"role": "assistant", "content": "answer 0"},
        ])
        self.assertIsNone(oldest["before"])
        self.assertIn("question 0 rare older phrase", self.archive.recall("rare older phrase"))
        with self.assertRaises(ArchiveError):
            self.archive.thread("long", before=True)

    def test_invalid_inputs_and_profile_boundary_fail_explicitly(self):
        for args in (("chat", "turn", "", "answer"),
                     ("chat", "turn", "question", "\0"),
                     ("chat", "turn", "question", "answer")):
            with self.subTest(args=args):
                if args[-1] == "answer":
                    with self.assertRaises(ArchiveError):
                        self.archive.save_turn(*args, generated=1)
                else:
                    with self.assertRaises(ArchiveError):
                        self.archive.save_turn(*args)
        alternate = Path(Path.home().anchor) / "SatelligenceArchiveConfiguredElsewhere"
        self.assertEqual(Archive(alternate).directory, alternate)
        with self.assertRaises(ArchiveError):
            Archive(Path(Path.home().anchor))
        with self.assertRaises(ArchiveError):
            Archive(Path("relative/archive"))
        self.assertFalse(self.archive.path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
