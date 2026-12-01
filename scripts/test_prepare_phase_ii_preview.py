"""Focused integrity tests for the reviewed native GUI executable pin."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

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

    def test_manifest_verification_denies_unreviewed_native_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("app", "backend", "data", "workspace", "outputs"):
                (root / name).mkdir()
            external = {name: str(root / (name + ".exe")) for name in preview.EXTERNAL_PINS}
            profile = preview.fixed_profile(root, external)
            (root / "owner-profile.json").write_bytes(preview.canonical(profile))
            files = {
                "app/mterm.exe": {"bytes": 1, "sha256": "0" * 64},
                "app/platforms/qwindows.dll": {"bytes": 1, "sha256": "1" * 64},
                "app/sqldrivers/qsqlite.dll": {"bytes": 1, "sha256": "2" * 64},
                "owner-profile.json": preview.hash_file(root / "owner-profile.json"),
            }
            files.update({"backend/" + name: {"bytes": 1, "sha256": digest}
                          for name, digest in preview.PINS.items()})
            manifest = {
                "schemaVersion": 1,
                "kind": "unsigned-local-development-preview",
                "sources": {"satelligence": preview.SAT_COMMIT, "gui": preview.GUI_COMMIT,
                            "cli_reference": preview.CLI_COMMIT},
                "external": external,
                "files": files,
            }
            (root / "manifest.json").write_bytes(preview.canonical(manifest))
            digest = preview.hash_file(root / "manifest.json")["sha256"]
            with mock.patch.object(preview, "inventory", return_value=files):
                with self.assertRaisesRegex(preview.PreviewDenied, "reviewed GUI build"):
                    preview.verify(root, digest, external=False)
                files["app/mterm.exe"]["sha256"] = preview.NATIVE_EXE_SHA256
                (root / "manifest.json").write_bytes(preview.canonical(manifest))
                digest = preview.hash_file(root / "manifest.json")["sha256"]
                self.assertEqual(preview.verify(root, digest, external=False), manifest)


if __name__ == "__main__":
    unittest.main(verbosity=2)
