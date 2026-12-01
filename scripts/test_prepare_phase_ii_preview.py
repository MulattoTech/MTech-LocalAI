"""Focused integrity tests for reviewed preview source and package pins."""
import json
import hashlib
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

                manifest["sources"] = preview.TRANSPORT_SOURCES
                files["backend/scripts/satelligence_local_chat.py"]["sha256"] = \
                    preview.TRANSPORT_PINS["scripts/satelligence_local_chat.py"]
                (root / "manifest.json").write_bytes(preview.canonical(manifest))
                digest = preview.hash_file(root / "manifest.json")["sha256"]
                with self.assertRaisesRegex(preview.PreviewDenied, "owner profile"):
                    preview.verify(root, digest, external=False)

                new_profile = preview.fixed_profile(root, external, preview.TRANSPORT_PINS)
                (root / "owner-profile.json").write_bytes(preview.canonical(new_profile))
                files["owner-profile.json"] = preview.hash_file(root / "owner-profile.json")
                (root / "manifest.json").write_bytes(preview.canonical(manifest))
                digest = preview.hash_file(root / "manifest.json")["sha256"]
                self.assertEqual(preview.verify(root, digest, external=False), manifest)


class TransportUpgradeTests(unittest.TestCase):
    def test_transport_pin_table_changes_only_chat_module(self):
        changed = {name for name in preview.PINS if preview.PINS[name] != preview.TRANSPORT_PINS[name]}
        self.assertEqual(changed, {"scripts/satelligence_local_chat.py"})
        self.assertEqual(preview.TRANSPORT_PINS["scripts/satelligence_local_chat.py"],
                         "871f367282f998e42c227d80695f907cedb2fa941225c953225c6af7d0d0e1f2")

    def test_upgrade_copies_immutable_payload_and_replaces_only_transport(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            repo = base / "repository-fixture"
            repo.mkdir()
            source = base / "legacy"
            source.mkdir()
            for name in ("app", "backend", "data", "workspace", "outputs"):
                (source / name).mkdir()
            entries = {}
            for name, contents in {
                "app/mterm.exe": b"reviewed gui",
                "app/platforms/qwindows.dll": b"platform",
                "app/sqldrivers/qsqlite.dll": b"sqlite",
            }.items():
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(contents)
                entries[name] = preview.hash_file(path)
            for name in preview.PINS:
                blob = ("legacy fixture " + name).encode("utf-8")
                path = source / "backend" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(blob)
                entries["backend/" + name] = preview.hash_file(path)
            entries["owner-profile.json"] = {"bytes": 1, "sha256": "0" * 64}
            (source / "data" / "keep-private.txt").write_text("synthetic user data")
            external = {name: str(base / (name + ".exe")) for name in preview.EXTERNAL_PINS}
            legacy = {"sources": preview.LEGACY_SOURCES, "external": external, "files": entries}
            target = base / "upgraded"
            observed = {}
            chat_path = "scripts/satelligence_local_chat.py"
            chat_blob = b"approved transport fixture"
            chat_digest = hashlib.sha256(chat_blob).hexdigest()
            def finish_fixture(path, runtime, sources):
                (path / "owner-profile.json").write_bytes(preview.canonical(
                    preview.fixed_profile(path, runtime)))
                observed.update(path=path, external=runtime, sources=sources)
                return "new-manifest-digest", (1, 2)
            with mock.patch.object(preview, "verify", return_value=legacy), \
                 mock.patch.object(preview, "TRANSPORT_PINS", {chat_path: chat_digest}), \
                 mock.patch.object(preview, "git", return_value=chat_blob), \
                 mock.patch.object(preview, "_finish", side_effect=finish_fixture):
                result = preview.upgrade_transport(source, "a" * 64, repo, target)
            self.assertEqual(result, "new-manifest-digest")
            self.assertEqual(observed["sources"], preview.TRANSPORT_SOURCES)
            self.assertEqual(preview.hash_file(target / "backend/scripts/satelligence_local_chat.py")["sha256"],
                             chat_digest)
            self.assertEqual((target / "backend/config/deployment.json").read_bytes(),
                             (source / "backend/config/deployment.json").read_bytes())
            self.assertEqual((target / "app/mterm.exe").read_bytes(), b"reviewed gui")
            self.assertFalse((target / "data/keep-private.txt").exists())
            self.assertEqual(list((target / "workspace").iterdir()), [])
            self.assertEqual(list((target / "outputs").iterdir()), [])
            self.assertTrue((target / "Start-Satelligence-Preview.ps1").is_file())

    def test_upgrade_rejects_existing_target(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / "source"
            source.mkdir()
            repo = base / "repo"
            repo.mkdir()
            target = base / "target"
            target.mkdir()
            existing_manifest = target / "manifest.json"
            existing_manifest.write_text("preserve existing file", encoding="utf-8")
            before = existing_manifest.read_bytes()
            old = {"sources": preview.LEGACY_SOURCES}
            chat_blob = b"fixture"
            chat_pin = hashlib.sha256(chat_blob).hexdigest()
            with mock.patch.object(preview, "verify", return_value=old), \
                 mock.patch.object(preview, "TRANSPORT_PINS", {"scripts/satelligence_local_chat.py": chat_pin}), \
                 mock.patch.object(preview, "git", return_value=chat_blob):
                with self.assertRaisesRegex(preview.PreviewDenied, "fresh preview destination"):
                    preview.upgrade_transport(source, "a" * 64, repo, target)
            self.assertEqual(existing_manifest.read_bytes(), before)

    def test_finish_does_not_remove_preexisting_manifest_on_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("app", "backend", "data", "workspace", "outputs"):
                (root / name).mkdir()
            manifest = root / "manifest.json"
            manifest.write_bytes(b"existing manifest")
            with self.assertRaises(FileExistsError):
                preview.finish(root, {name: str(root / (name + ".exe")) for name in preview.EXTERNAL_PINS})
            self.assertEqual(manifest.read_bytes(), b"existing manifest")

    def test_finish_removes_only_its_manifest_when_verification_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("app", "backend", "data", "workspace", "outputs"):
                (root / name).mkdir()
            external = {name: str(root / (name + ".exe")) for name in preview.EXTERNAL_PINS}
            with mock.patch.object(preview, "verify", side_effect=preview.PreviewDenied("fixture failure")):
                with self.assertRaisesRegex(preview.PreviewDenied, "fixture failure"):
                    preview.finish(root, external)
            self.assertFalse((root / "manifest.json").exists())

    def test_versioned_helper_conflict_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "backend").mkdir()
            profile = preview.fixed_profile(root, {name: str(root / (name + ".exe"))
                                                    for name in preview.EXTERNAL_PINS})
            (root / "owner-profile.json").write_bytes(preview.canonical(profile))
            helper = root / "prepare_phase_ii_preview.py"
            helper.write_bytes(b"preserve existing helper")
            with self.assertRaises(FileExistsError):
                preview.install_versioned_launcher(root, "a" * 64)
            self.assertEqual(helper.read_bytes(), b"preserve existing helper")


if __name__ == "__main__":
    unittest.main(verbosity=2)
