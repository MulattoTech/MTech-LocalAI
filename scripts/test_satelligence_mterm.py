import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import satelligence_mterm as m


class FakeGateway:
    calls = []
    available = True
    fail = False
    def __init__(self):
        self.calls = []
        FakeGateway.calls.append(self.calls)
    def call(self, method, params):
        self.calls.append((method, params))
        if method == "initialize":
            return {"protocolVersion": m._PROTOCOL, "serverInfo": {"name": "desktop-commander"}}
        if method == "tools/list":
            return {"tools": [{"name": "read_file", "inputSchema": {"type": "object", "additionalProperties": False, "required": ["path"], "properties": {"path": {"type": "string"}, "offset": {"type": "number"}, "length": {"type": "number"}}}}] + ([{"name": m._TOOL, "inputSchema": {"type": "object",
                "additionalProperties": False, "required": ["expression"],
                "properties": {"expression": {"type": "string", "maxLength": 500}}}}] if self.available else [])}
        if params.get("name") == "read_file" and self.fail:
            return {"isError": True, "content": [{"type": "text", "text": "private path"}]}
        if params.get("name") == "read_file":
            return {"content": [{"type": "text", "text": "# Satelligence\nOverview"}]}
        if self.fail:
            return {"isError": True, "content": [{"type": "text", "text": "private diagnostics"}]}
        return {"content": [{"type": "text", "text": json.dumps(
            {"exact": "4", "approximate": "4.0", "precision": 30})}]}
    def send(self, value): pass
    def finish(self): pass
    def close(self): pass


class MTermTests(unittest.TestCase):
    def setUp(self):
        FakeGateway.calls = []
        FakeGateway.available = True
        FakeGateway.fail = False
        self.gateway = patch.object(m, "_Gateway", FakeGateway)
        self.gateway.start()
        self.addCleanup(self.gateway.stop)

    def test_status_checks_catalog_and_probes_calculator(self):
        self.assertIn("calculator available", m.run(""))
        self.assertEqual([x[0] for x in FakeGateway.calls[-1]], ["initialize", "tools/list", "tools/call"])
        FakeGateway.available = False
        with self.assertRaises(m.MTermUnavailable): m.run("")

    def test_expression_uses_only_fixed_calculator(self):
        self.assertIn("Exact: 4", m.run(" 2+2 "))
        last = FakeGateway.calls[-1][-1]
        self.assertEqual(last, ("tools/call", {"name": "mterm_math_evaluate", "arguments": {"expression": "2+2"}}))

    def test_project_reads_only_fixed_deployment_readme(self):
        self.assertIn("Satelligence overview", m.run("project"))
        method, params = FakeGateway.calls[-1][-1]
        self.assertEqual(method, "tools/call")
        self.assertEqual(params, {"name": "read_file", "arguments": {
            "path": str(Path(m.__file__).resolve().parent.parent / "README.md"),
            "offset": 0, "length": 25}})

    def test_project_denial_is_sanitized(self):
        FakeGateway.fail = True
        with self.assertRaises(m.MTermUnavailable) as e: m.run("project")
        self.assertNotIn("private path", str(e.exception))

    def test_rejection_and_invalid_input_are_sanitized(self):
        FakeGateway.fail = True
        with self.assertRaises(m.MTermUnavailable) as e: m.run("2+2")
        self.assertNotIn("private diagnostics", str(e.exception))
        for bad in ("a" * 501, "a\0b", None):
            with self.assertRaises(m.MTermUnavailable): m.run(bad)


class InstallationTests(unittest.TestCase):
    def test_admin_home_selects_only_expected_fixed_files(self):
        with TemporaryDirectory() as d:
            home = Path(d).resolve()
            (home / "runtime").mkdir()
            (home / "state").mkdir()
            gateway = home / "runtime" / "gateway.mjs"
            config = home / "state" / "manager.json"
            gateway.touch()
            config.touch()
            with patch.dict(os.environ, {"SATELLIGENCE_MTERM_HOME": str(home)}):
                self.assertEqual(m._installation_paths(), (gateway, config))
                config.unlink()
                with self.assertRaises(m.MTermUnavailable): m._installation_paths()

    def test_relative_or_unc_home_is_rejected(self):
        for value in ("relative/path", r"\\server\share"):
            with patch.dict(os.environ, {"SATELLIGENCE_MTERM_HOME": value}):
                with self.assertRaises(m.MTermUnavailable): m._installation_paths()


class LiveMTerm(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("SATELLIGENCE_MTERM_LIVE") == "1", "live gateway not requested")
    def test_real_status_and_calculator(self):
        self.assertIn("calculator available", m.run(""))
        self.assertIn("Exact: 4\n", m.run("2+2"))
        self.assertIn("# Satelligence", m.run("project"))


if __name__ == "__main__": unittest.main()
