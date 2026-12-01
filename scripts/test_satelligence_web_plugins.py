"""Offline lifecycle tests for the owner-managed web plugin catalogue."""
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import satelligence_web_plugins as plugins


class PluginsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = Path(temp.name) / "local-state"

    def call(self, action, **fields):
        return plugins.handle(self.data_dir, {"action": action, **fields})

    def catalogue(self):
        return {plugin["id"]: plugin for plugin in self.call("list")["plugins"]}

    def create_plugin(self):
        self.assertEqual(self.call("create", name=" Structured review ", description="Drafts a review",
                                   template="Review this {input}\nThen quote {input} and keep {other}."),
                         {"ok": True})
        return next(plugin for plugin in self.catalogue().values() if plugin["custom"])

    def test_builtins_default_to_available_and_disabled(self):
        for plugin_id, kind in (("mterm-cli", "mterm"), ("iteration-critique", "template")):
            with self.subTest(plugin=plugin_id):
                plugin = self.catalogue()[plugin_id]
                self.assertEqual(plugin["kind"], kind)
                self.assertTrue(plugin["name"])
                self.assertTrue(plugin["description"])
                self.assertFalse(plugin["custom"])
                self.assertFalse(plugin["installed"])
                self.assertFalse(plugin["enabled"])
                with self.assertRaises(ValueError):
                    self.call("enable", id=plugin_id)
                with self.assertRaises(ValueError):
                    self.call("run", id=plugin_id, input="Sample")

    def test_curated_template_lifecycle(self):
        plugin_id = "iteration-critique"
        self.assertEqual(self.call("install", id=plugin_id), {"ok": True})
        self.assertTrue(self.catalogue()[plugin_id]["installed"])
        self.assertFalse(self.catalogue()[plugin_id]["enabled"])
        with self.assertRaises(ValueError):
            self.call("run", id=plugin_id, input="Sample")
        self.assertEqual(self.call("enable", id=plugin_id), {"ok": True})
        self.assertEqual(self.call("install", id=plugin_id), {"ok": True})
        self.assertTrue(self.catalogue()[plugin_id]["enabled"])
        self.assertIn("Synthetic criterion", self.call("run", id=plugin_id, input="Synthetic criterion")["draft"])
        self.assertEqual(self.call("disable", id=plugin_id), {"ok": True})
        self.assertTrue(self.catalogue()[plugin_id]["installed"])
        self.assertFalse(self.catalogue()[plugin_id]["enabled"])
        with self.assertRaises(ValueError):
            self.call("run", id=plugin_id, input="Sample")
        self.call("enable", id=plugin_id)
        self.assertEqual(self.call("uninstall", id=plugin_id), {"ok": True})
        self.call("install", id=plugin_id)
        self.assertFalse(self.catalogue()[plugin_id]["enabled"])
        with self.assertRaises(ValueError):
            self.call("delete", id=plugin_id)

    def test_owner_template_preview_survives_reopening_and_does_not_reinterpret_input(self):
        plugin = self.create_plugin()
        plugin_id = plugin["id"]
        self.assertEqual(plugin["name"], "Structured review")
        self.assertEqual(plugin["description"], "Drafts a review")
        self.assertEqual(plugin["kind"], "template")
        self.assertFalse(plugin["installed"])
        self.assertFalse(plugin["enabled"])
        self.call("install", id=plugin_id)
        self.call("enable", id=plugin_id)
        self.assertEqual(
            self.call("run", id=plugin_id, input=" é {input} "),
            {"draft": "Review this  é {input} \nThen quote  é {input}  and keep {other}."},
        )
        self.call("uninstall", id=plugin_id)
        self.assertFalse(self.catalogue()[plugin_id]["installed"])
        self.assertEqual(self.call("delete", id=plugin_id), {"ok": True})
        self.assertNotIn(plugin_id, self.catalogue())
        with self.assertRaises(ValueError):
            self.call("install", id=plugin_id)

    def test_manual_mterm_run_is_gated_by_lifecycle(self):
        connector = SimpleNamespace(MTermUnavailable=RuntimeError, run=Mock(side_effect=["Connected", "42"]))
        plugin_id = "mterm-cli"
        with patch.dict(sys.modules, {"satelligence_mterm": connector}):
            self.call("list")
            self.call("install", id=plugin_id)
            with self.assertRaises(ValueError):
                self.call("run", id=plugin_id, input="20+22")
            connector.run.assert_not_called()
            self.call("enable", id=plugin_id)
            connector.run.assert_not_called()
            self.assertEqual(self.call("run", id=plugin_id), {"result": "Connected"})
            self.assertEqual(self.call("run", id=plugin_id, input="20+22"), {"result": "42"})
            self.call("disable", id=plugin_id)
            with self.assertRaises(ValueError):
                self.call("run", id=plugin_id)
        self.assertEqual([entry.args for entry in connector.run.call_args_list], [("",), ("20+22",)])

    def test_mterm_unavailability_is_reported_as_a_plugin_error(self):
        class MTermUnavailable(RuntimeError):
            pass

        connector = SimpleNamespace(
            MTermUnavailable=MTermUnavailable,
            run=Mock(side_effect=MTermUnavailable("Synthetic connector is unavailable.")),
        )
        plugin_id = "mterm-cli"
        self.call("install", id=plugin_id)
        self.call("enable", id=plugin_id)
        with patch.dict(sys.modules, {"satelligence_mterm": connector}):
            with self.assertRaisesRegex(plugins.PluginError, "Synthetic connector is unavailable"):
                self.call("run", id=plugin_id)
        self.assertTrue(self.catalogue()[plugin_id]["enabled"])

    def test_rendered_draft_is_bounded_and_run_input_is_not_retained(self):
        self.call("create", name="Repeated review", template="{input}" * 3)
        plugin = next(plugin for plugin in self.catalogue().values() if plugin["custom"])
        self.call("install", id=plugin["id"])
        self.call("enable", id=plugin["id"])
        with self.assertRaises(ValueError):
            self.call("run", id=plugin["id"], input="x" * 12000)
        run_input = "synthetic preview data 826524"
        self.assertEqual(self.call("run", id=plugin["id"], input=run_input), {"draft": run_input * 3})
        database, = self.data_dir.glob("*.sqlite3")
        self.assertNotIn(run_input.encode("utf-8"), database.read_bytes())

    def test_rejects_malformed_requests_without_mutation(self):
        invalid_requests = (
            None,
            {"action": []},
            {"action": "enable", "id": []},
            {"action": "install", "id": "missing"},
            {"action": "create", "name": " ", "template": "{input}"},
            {"action": "create", "name": "Bad", "template": "{other}"},
            {"action": "create", "name": "Bad", "template": "{input}" * 40},
            {"action": "create", "name": "Bad", "template": "{input}", "description": "\ud800"},
            {"action": "run", "id": "mterm-cli", "input": 42},
            {"action": "create", "name": "Bad", "template": "{input}", "kind": "mterm"},
        )
        original = self.catalogue()
        for request in invalid_requests:
            with self.subTest(request=request), self.assertRaises(ValueError):
                plugins.handle(self.data_dir, request)
        self.assertEqual(self.catalogue(), original)

    def test_unknown_schema_version_fails_closed(self):
        self.call("list")
        database, = self.data_dir.glob("*.sqlite3")
        connection = sqlite3.connect(database)
        try:
            connection.execute("PRAGMA user_version = 99")
        finally:
            connection.close()
        with self.assertRaises(ValueError):
            self.call("list")


if __name__ == "__main__":
    unittest.main()
