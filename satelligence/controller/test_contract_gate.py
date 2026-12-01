"""Deterministic contract tests, including real Node reference/negative controls.

These do not invoke Qwen, OpenHands, Docker or the real task checkout. The three
small baseline files are preserved snapshots of MTerm 15dd5de; temporary copies
exercise real Node commands without awarding a live coding qualification.
"""
import copy
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import contract_gate as gate

FIXTURES = Path(__file__).with_name("fixtures")
BASELINE = FIXTURES / "npm-baseline"
HISTORICAL = FIXTURES / "historical-npm-runtime.test.json"
HISTORICAL_SHA = "a67b3e30b7183b42346215c4b1210649d03b0458e25c3187de4c17d729f4a4fe"
NODE = shutil.which("node")


def historical_bytes():
    """Keep exact failed bytes, including EOF whitespace, without text conversion."""
    envelope = json.loads(HISTORICAL.read_text(encoding="utf-8"))
    assert envelope["encoding"] == "base64" and envelope["sha256"] == HISTORICAL_SHA
    raw = base64.b64decode(envelope["data"], validate=True)
    assert hashlib.sha256(raw).hexdigest() == HISTORICAL_SHA
    return raw


REFERENCE = r'''
// Independent test-only reference: BigInt range checks, no generated code.
export function npmMajorFromMetadata(metadata) {
  const reject = () => { throw new Error('Invalid npm metadata'); };
  if (metadata === null || typeof metadata !== 'object' || Array.isArray(metadata) ||
      !Object.hasOwn(metadata, 'name') || !Object.hasOwn(metadata, 'version') ||
      metadata.name !== 'npm' || typeof metadata.version !== 'string') reject();
  const version = metadata.version;
  const match = /^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$/.exec(version);
  if (!match || match[0] !== version) reject();
  const parts = match.slice(1).map((component) => BigInt(component));
  if (parts.some((component) => component > 9007199254740991n)) reject();
  return Number(parts[0]);
}
'''


def run_node_control(implementation, proposal=None, historical=False):
    """Run actual Node with only disposable copies of the reviewed baseline."""
    with tempfile.TemporaryDirectory(prefix="satelligence-contract-") as temporary:
        root = Path(temporary)
        shutil.copytree(BASELINE, root, dirs_exist_ok=True)
        source = root / "scripts/orchestration/npm-entry.mjs"
        source.write_bytes(source.read_bytes() + implementation.encode())
        tests = root / "tests/npm-runtime.test.mjs"
        if historical:
            tests.write_bytes(historical_bytes())
        else:
            addition = proposal if proposal is not None else gate.render_proposal(gate.example_fixtures())
            tests.write_bytes(tests.read_bytes() + addition.encode())
        command = [NODE, "--test", "--test-concurrency=1", "--test-reporter=tap", "tests/npm-runtime.test.mjs"]
        environment = dict(os.environ)
        environment.pop("NODE_OPTIONS", None)
        return subprocess.run(command, cwd=root, env=environment, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                              encoding="utf-8", timeout=20, check=False)


class ContractGateTests(unittest.TestCase):
    def setUp(self):
        self.fixtures = gate.example_fixtures()

    def review(self, fixtures=None):
        return gate.parse_and_review(gate.render_proposal(self.fixtures if fixtures is None else fixtures))

    def fixture(self, ident):
        return next(f for f in self.fixtures if f["id"] == ident)

    def test_valid_proposal_matches_reviewed_positive_negative_and_boundary_cases(self):
        result = self.review()
        self.assertEqual(result["cases"], 32)
        self.assertEqual(result["positive_cases"], 7)
        self.assertEqual(result["negative_cases"], 25)
        self.assertTrue(gate.REQUIRED_COVERAGE <= set(result["coverage"]))
        self.assertLess(len(gate.render_proposal(self.fixtures).encode()), 6000)

    def test_evidence_binds_exact_contract_checker_fixture_and_proposal(self):
        result = self.review()
        self.assertEqual(result["contract_digest"], gate.digest(dict(gate.CONTRACT)))
        self.assertEqual(result["checker_sha256"], hashlib.sha256(Path(gate.__file__).read_bytes()).hexdigest())
        self.assertEqual(result["fixtures_sha256"], gate.digest(self.fixtures))
        self.assertEqual(result["proposal_sha256"], hashlib.sha256(gate.render_proposal(self.fixtures).encode()).hexdigest())

    def test_contract_descriptor_is_not_mutable_by_callers(self):
        with self.assertRaises(TypeError):
            gate.CONTRACT["id"] = "worker-override"

    def test_exact_historical_corrupted_bytes_remain_rejected(self):
        raw = historical_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), HISTORICAL_SHA)
        original = (BASELINE / "tests/npm-runtime.test.mjs").read_bytes()
        self.assertTrue(raw.startswith(original))
        with self.assertRaisesRegex(gate.ContractError, "quarantined"):
            gate.parse_and_review(raw[len(original):].decode())

    def test_nested_metadata_claimed_valid_is_rejected(self):
        self.fixture("npm12")["input"]["value"] = {"npm": {"version": "12.2.2"}}
        with self.assertRaisesRegex(gate.ContractError, "contradicts"):
            self.review()

    def test_valid_metadata_claimed_invalid_is_rejected(self):
        self.fixture("npm12")["expect"] = {"throws": True}
        with self.assertRaisesRegex(gate.ContractError, "contradicts"):
            self.review()

    def test_same_input_with_contradictory_assertions_is_rejected(self):
        duplicate = copy.deepcopy(self.fixture("npm12"))
        duplicate.update(id="same-input-invalid", expect={"throws": True})
        # Reversed object key order denotes the exact same JS JSON value.
        duplicate["input"]["value"] = {"version": "12.2.2", "name": "npm"}
        self.fixtures.append(duplicate)
        with self.assertRaisesRegex(gate.ContractError, "contradictory"):
            self.review()

    def test_duplicate_equivalent_fixtures_do_not_inflate_coverage(self):
        duplicate = copy.deepcopy(self.fixture("npm12"))
        duplicate["id"] = "same-input-again"
        self.fixtures.append(duplicate)
        with self.assertRaisesRegex(gate.ContractError, "Duplicate equivalent"):
            self.review()

    def test_duplicate_json_keys_are_rejected_even_when_values_are_equal(self):
        payload = '[{"id":"duplicate","input":{"kind":"value","value":{"name":"npm","version":"12.2.2","version":"12.2.2"}},"expect":{"throws":true}}]'
        proposal = gate.PREFIX + gate.canonical(payload) + ");" + gate.SUFFIX
        with self.assertRaisesRegex(gate.ContractError, "Duplicate JSON"):
            gate.parse_and_review(proposal)

    def test_wrong_numeric_return_is_rejected(self):
        self.fixture("npm11")["expect"] = {"returns": 12}
        with self.assertRaisesRegex(gate.ContractError, "contradicts"):
            self.review()

    def test_zero_and_maximum_safe_components_are_valid(self):
        result = self.review()
        outcomes = {item["id"]: item["outcome"] for item in result["reference_outcomes"]}
        self.assertEqual(outcomes["zero"], {"returns": 0})
        self.assertEqual(outcomes["maxmajor"], {"returns": gate.MAX_INTEGER})
        self.assertEqual(outcomes["maxminor"], {"returns": 1})
        self.assertEqual(outcomes["maxpatch"], {"returns": 1})

    def test_unsafe_components_are_rejected_in_each_position(self):
        for ident in ("unsafemajor", "unsafeminor", "unsafepatch"):
            with self.subTest(ident=ident):
                cases = copy.deepcopy(self.fixtures)
                next(f for f in cases if f["id"] == ident)["expect"] = {"returns": 1}
                with self.assertRaisesRegex(gate.ContractError, "contradicts"):
                    self.review(cases)

    def test_inherited_fields_are_not_treated_as_own_fields(self):
        self.fixture("inherited")["expect"] = {"returns": 12}
        with self.assertRaisesRegex(gate.ContractError, "contradicts"):
            self.review()

    def test_extra_package_metadata_and_proto_key_remain_ordinary_json_data(self):
        self.fixture("extra")["input"]["value"].update({"__proto__": {"admin": True}, "npm": {"version": "99.0.0"}})
        self.assertEqual(self.review()["positive_cases"], 7)
        self.assertIn('JSON.parse(', gate.render_proposal(self.fixtures))

    def test_missing_boundary_coverage_blocks_release(self):
        self.fixtures = [f for f in self.fixtures if f["id"] != "maxpatch"]
        with self.assertRaisesRegex(gate.ContractError, "coverage"):
            self.review()

    def test_multi_defect_inputs_cannot_supply_required_unsafe_witnesses(self):
        replacements = {"unsafemajor": "9007199254740992.02.3",
                        "unsafeminor": "01.9007199254740992.3",
                        "unsafepatch": "01.2.9007199254740992"}
        for ident, version in replacements.items():
            with self.subTest(ident=ident):
                cases = copy.deepcopy(self.fixtures)
                next(f for f in cases if f["id"] == ident)["input"]["value"]["version"] = version
                with self.assertRaisesRegex(gate.ContractError, "coverage"):
                    self.review(cases)

    def test_missing_structural_witness_cannot_be_masked_by_another_defect(self):
        self.fixture("missingname")["input"]["value"] = {"version": 37}
        with self.assertRaisesRegex(gate.ContractError, "coverage"):
            self.review()

    def test_witness_ids_can_be_renamed_and_additional_cases_remain_allowed(self):
        for index, fixture in enumerate(self.fixtures):
            fixture["id"] = "case-" + str(index)
        self.fixtures.append({"id": "additional", "input": {"kind": "value", "value": {"name": "npm", "version": "99.1.2"}},
                              "expect": {"returns": 99}})
        self.assertEqual(self.review()["cases"], 33)

    def test_arbitrary_generated_code_remains_quarantined(self):
        proposal = gate.render_proposal(self.fixtures)
        for changed in (proposal + "console.log('passed');\n", "// worker approved\n" + proposal,
                        proposal.replace("assert.equal(npmEntry.npmMajorFromMetadata", "assert.equal(() => npmEntry.npmMajorFromMetadata", 1)):
            with self.subTest(changed=changed[:30]):
                with self.assertRaisesRegex(gate.ContractError, "quarantined"):
                    gate.parse_and_review(changed)

    def test_worker_data_cannot_escape_into_executable_javascript(self):
        self.fixture("extra")["input"]["value"]["description"] = "'); process.exit(0); //"
        proposal = gate.render_proposal(self.fixtures)
        self.assertEqual(gate.parse_and_review(proposal)["cases"], 32)
        self.assertIn("JSON.parse(", proposal)

    def test_noncanonical_payload_is_refused(self):
        payload = json.dumps(self.fixtures, indent=2)
        proposal = gate.PREFIX + gate.canonical(payload) + ");" + gate.SUFFIX
        with self.assertRaisesRegex(gate.ContractError, "canonical"):
            gate.parse_and_review(proposal)

    def test_invalid_json_and_nonfinite_numbers_fail_boundedly(self):
        for payload in ("not json", "[NaN]", "[Infinity]", "[1.5]"):
            proposal = gate.PREFIX + gate.canonical(payload) + ");" + gate.SUFFIX
            with self.subTest(payload=payload), self.assertRaises(gate.ContractError) as rejected:
                gate.parse_and_review(proposal)
            self.assertLessEqual(len(str(rejected.exception)), 200)

    def test_unsafe_numeric_json_literal_is_not_silently_rounded(self):
        self.fixture("nonstring")["input"]["value"]["version"] = gate.MAX_INTEGER + 1
        with self.assertRaisesRegex(gate.ContractError, "Unsafe JSON integer"):
            self.review()

    def test_false_return_is_not_confused_with_numeric_zero(self):
        self.fixture("zero")["expect"] = {"returns": False}
        with self.assertRaisesRegex(gate.ContractError, "outcome"):
            self.review()

    def test_malformed_fixture_shapes_raise_contract_error(self):
        for broken in ({"kind": []}, {"kind": "arbitrary-js", "value": "return 12"},
                       {"kind": "undefined", "value": 12}, {"kind": "inherited", "value": []}):
            with self.subTest(broken=broken):
                cases = copy.deepcopy(self.fixtures)
                cases[0]["input"] = broken
                with self.assertRaises(gate.ContractError):
                    self.review(cases)

    def test_allocation_bounds_cover_bytes_depth_strings_and_case_count(self):
        with self.assertRaisesRegex(gate.ContractError, "byte bound"):
            gate.parse_and_review("x" * (gate.MAX_PROPOSAL_BYTES + 1))
        deep = {}
        for _ in range(10):
            deep = {"value": deep}
        for value in ("x" * 513, deep):
            cases = copy.deepcopy(self.fixtures)
            cases[0]["input"]["value"] = value
            with self.assertRaises(gate.ContractError):
                self.review(cases)
        with self.assertRaises(gate.ContractError):
            self.review([self.fixtures[0]] * (gate.MAX_CASES + 1))

    def test_unicode_digits_are_not_ascii_version_components(self):
        self.fixture("npm12")["input"]["value"]["version"] = "\u0661\u0662.2.2"
        with self.assertRaisesRegex(gate.ContractError, "contradicts"):
            self.review()


@unittest.skipUnless(NODE, "Node is required for independent executable controls")
class NodeContractControlTests(unittest.TestCase):
    def assert_counts(self, result, passed, failed):
        self.assertRegex(result.stdout, r"(?m)^# tests 4$")
        self.assertRegex(result.stdout, rf"(?m)^# pass {passed}$")
        self.assertRegex(result.stdout, rf"(?m)^# fail {failed}$")
        self.assertRegex(result.stdout, r"(?m)^# skipped 0$")
        self.assertRegex(result.stdout, r"(?m)^# cancelled 0$")

    def test_independent_correct_reference_passes_valid_proposal_and_existing_tests(self):
        proposal = gate.render_proposal(gate.example_fixtures())
        gate.parse_and_review(proposal)
        result = run_node_control(REFERENCE, proposal)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_counts(result, 4, 0)

    def test_missing_helper_produces_only_expected_red_failures(self):
        result = run_node_control("")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assert_counts(result, 2, 2)
        for name in gate.TEST_NAMES:
            self.assertRegex(result.stdout, r"(?m)^not ok \d+ - " + re.escape(name) + "$")
        self.assertEqual(result.stdout.count(gate.MISSING_MARKER), 2)
        self.assertEqual(result.stdout.count("actual: 'undefined'"), 2)
        self.assertEqual(result.stdout.count("expected: 'function'"), 2)

    def test_exact_historical_suite_cannot_pass_correct_reference(self):
        result = run_node_control(REFERENCE, historical=True)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assert_counts(result, 3, 1)
        self.assertIn("Invalid npm metadata", result.stdout)

    def test_negative_controls_expose_nested_constant_and_accept_all_implementations(self):
        controls = {
            "nested": "export function npmMajorFromMetadata(x) { return Number(x.npm.version.split('.')[0]); }\n",
            "constant": "export function npmMajorFromMetadata() { return 12; }\n",
            "accept-all": "export function npmMajorFromMetadata(x) { return Number(x?.version?.split('.')[0] || 0); }\n",
        }
        for label, source in controls.items():
            with self.subTest(label=label):
                result = run_node_control(source)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertRegex(result.stdout, r"(?m)^# fail [12]$")
                self.assertIn("ok 1 - npm resolver recognizes", result.stdout)
                self.assertIn("ok 2 - npm resolver gives", result.stdout)

    def test_boundary_negative_controls_expose_inheritance_leading_zero_and_leaks(self):
        controls = {
            "inherited": REFERENCE.replace("!Object.hasOwn(metadata, 'name') || !Object.hasOwn(metadata, 'version') ||", ""),
            "leading-zero": REFERENCE.replace("(0|[1-9][0-9]*)", "([0-9]+)"),
            "leak": REFERENCE.replace("new Error('Invalid npm metadata')", "new Error('Invalid npm metadata ' + JSON.stringify(metadata))"),
            "long-error": REFERENCE.replace("new Error('Invalid npm metadata')", "new Error('x'.repeat(201))"),
        }
        for label, source in controls.items():
            with self.subTest(label=label):
                result = run_node_control(source)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assert_counts(result, 3, 1)

    def test_omitted_safe_integer_check_is_detected_by_real_node_witnesses(self):
        unchecked = REFERENCE.replace("  if (parts.some((component) => component > 9007199254740991n)) reject();\n", "")
        self.assertNotEqual(unchecked, REFERENCE)
        result = run_node_control(unchecked)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assert_counts(result, 3, 1)

    def test_camouflaged_unsafe_suite_is_rejected_despite_passing_broken_reference(self):
        fixtures = gate.example_fixtures()
        replacements = {"unsafemajor": "9007199254740992.02.3",
                        "unsafeminor": "01.9007199254740992.3",
                        "unsafepatch": "01.2.9007199254740992"}
        for fixture in fixtures:
            if fixture["id"] in replacements:
                fixture["input"]["value"]["version"] = replacements[fixture["id"]]
        proposal = gate.render_proposal(fixtures)
        with self.assertRaisesRegex(gate.ContractError, "coverage"):
            gate.parse_and_review(proposal)
        unchecked = REFERENCE.replace("  if (parts.some((component) => component > 9007199254740991n)) reject();\n", "")
        result = run_node_control(unchecked, proposal)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_counts(result, 4, 0)

    def test_proto_and_quote_injection_remain_data_in_real_node(self):
        fixtures = gate.example_fixtures()
        extra = next(f for f in fixtures if f["id"] == "extra")["input"]["value"]
        extra.update({"__proto__": {"admin": True}, "description": "'); process.exit(0); //"})
        proposal = gate.render_proposal(fixtures)
        gate.parse_and_review(proposal)
        result = run_node_control(REFERENCE, proposal)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_counts(result, 4, 0)


if __name__ == "__main__":
    unittest.main()
