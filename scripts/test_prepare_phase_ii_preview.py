"""Focused integrity tests for the reviewed native GUI executable pin."""
import json
from pathlib import Path
import unittest

import prepare_phase_ii_preview as preview


class ReviewedNativeExecutableTests(unittest.TestCase):
    def test_pin_matches_published_reconciliation_evidence(self):
        evidence = Path(__file__).resolve().parents[1] / "docs" / "evidence-phase-ii-reconciliation-2026-11-24.json"
        record = json.loads(evidence.read_text(encoding="utf-8"))
        self.assertEqual(preview.NATIVE_EXE_SHA256, record["preview"]["native_executable_sha256"])
        self.assertEqual(preview.SAT_COMMIT, record["candidate_satelligence_source"])
        self.assertEqual(preview.GUI_COMMIT, record["candidate_gui_source"])
        self.assertEqual(preview.CLI_COMMIT, record["cli_reference"])

    def test_reviewed_executable_is_admitted(self):
        preview.require_reviewed_native_executable(preview.NATIVE_EXE_SHA256)

    def test_unreviewed_executable_is_denied(self):
        with self.assertRaisesRegex(preview.PreviewDenied, "reviewed GUI build"):
            preview.require_reviewed_native_executable("0" * 64)


if __name__ == "__main__":
    unittest.main(verbosity=2)
