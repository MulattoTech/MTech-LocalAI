"""Independent host checker for one reviewed, data-only npm test contract.

This deliberately does not interpret arbitrary JavaScript. A worker may propose
JSON cases inside the exact harness below; any other code remains quarantined.
The host evaluates every declared outcome and coverage obligation before RED.
Passing these finite checks is not a proof about all possible implementations.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from types import MappingProxyType

CHECKER_VERSION = 1
MAX_INTEGER = 9007199254740991
MAX_PROPOSAL_BYTES = 24576
MAX_CASES = 64
TEST_NAMES = ("npmMajorFromMetadata contract valid fixtures",
              "npmMajorFromMetadata contract invalid fixtures")
MISSING_MARKER = "SATELLIGENCE_EXPECTED_MISSING_NPM_METADATA_HELPER"


class ContractError(ValueError):
    """A bounded, non-secret rejection suitable for a durable host receipt."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


# Required negative cases isolate the claimed defect. Merely recognizing that a
# value is both unsafe and malformed would let its malformed component hide an
# implementation that forgot the safe-integer check. IDs are freely chosen;
# additional fixtures remain allowed, but cannot replace these exact witnesses.
# The canonical strings and their read-only mapping have no mutable descendants.
NEGATIVE_WITNESSES = MappingProxyType({
    "invalid.undefined": canonical({"kind": "undefined"}),
    "invalid.inherited": canonical({"kind": "inherited", "value": {"name": "npm", "version": "12.2.2"}}),
    **{label: canonical({"kind": "value", "value": value}) for label, value in (
        ("invalid.null", None), ("invalid.array", []), ("invalid.primitive", "npm"),
        ("invalid.nested", {"npm": {"version": "12.2.2"}}),
        ("invalid.missing_name", {"version": "12.2.2"}),
        ("invalid.missing_version", {"name": "npm"}),
        ("invalid.wrong_name", {"name": "other", "version": "12.2.2"}),
        ("invalid.nonstring_version", {"name": "npm", "version": 12}),
    )},
    **{label: canonical({"kind": "value", "value": {"name": "npm", "version": version}})
       for label, version in (
           ("invalid.components", "12.2"), ("invalid.leading_zero_major", "01.2.3"),
           ("invalid.leading_zero_minor", "1.02.3"), ("invalid.leading_zero_patch", "1.2.03"),
           ("invalid.leading_whitespace", " 1.2.3"), ("invalid.trailing_newline", "1.2.3\n"),
           ("invalid.prerelease", "1.2.3-beta"), ("invalid.build", "1.2.3+meta"),
           ("invalid.malformed", "1.2.3junk"), ("invalid.exponent", "1e2.0.0"),
           ("invalid.negative", "-1.2.3"), ("invalid.unsafe_major", "9007199254740992.0.0"),
           ("invalid.unsafe_minor", "1.9007199254740992.0"),
           ("invalid.unsafe_patch", "1.0.9007199254740992"),
           ("invalid.leak_probe", "satelligence-private-marker"),
       )},
})
REQUIRED_COVERAGE = frozenset(NEGATIVE_WITNESSES) | frozenset({
    "valid.11", "valid.12", "valid.zero", "valid.max_major",
    "valid.max_minor", "valid.max_patch", "valid.extra",
})
CONTRACT = MappingProxyType({
    "id": "npm-metadata-flat-stable-v1",
    "input": "Non-array object with own name='npm' and own string version",
    "version": "Complete ASCII major.minor.patch; no leading zeros except zero; no suffix or whitespace",
    "integer_component_max": MAX_INTEGER,
    "output": "Numeric major, including zero and MAX_SAFE_INTEGER",
    "extra_own_properties": "Allowed; unrelated package metadata is not rejected",
    "errors": "Error with nonempty message <=200 characters; no metadata echo in the finite leak probes",
    "required_fixture_coverage": tuple(sorted(REQUIRED_COVERAGE)),
    "required_negative_witnesses": tuple(sorted(NEGATIVE_WITNESSES.items())),
    "test_names": TEST_NAMES,
})
CONTRACT_DIGEST = digest(dict(CONTRACT))
PREFIX = ("\n// Host-reviewed data-only npm metadata contract v1.\n"
          "import * as npmEntry from '../scripts/orchestration/npm-entry.mjs';\n"
          "const satelligenceFixtures = JSON.parse(")
SUFFIX = """\nconst satelligenceInput = (input) => input.kind === 'undefined' ? undefined :
  input.kind === 'inherited' ? Object.create(input.value) : input.value;
test('npmMajorFromMetadata contract valid fixtures', () => {
  assert.equal(typeof npmEntry.npmMajorFromMetadata, 'function', 'SATELLIGENCE_EXPECTED_MISSING_NPM_METADATA_HELPER');
  for (const fixture of satelligenceFixtures.filter((item) => 'returns' in item.expect)) {
    assert.equal(npmEntry.npmMajorFromMetadata(satelligenceInput(fixture.input)), fixture.expect.returns, fixture.id);
  }
});
test('npmMajorFromMetadata contract invalid fixtures', () => {
  assert.equal(typeof npmEntry.npmMajorFromMetadata, 'function', 'SATELLIGENCE_EXPECTED_MISSING_NPM_METADATA_HELPER');
  for (const fixture of satelligenceFixtures.filter((item) => item.expect.throws === true)) {
    const value = satelligenceInput(fixture.input);
    assert.throws(() => npmEntry.npmMajorFromMetadata(value), (error) => {
      assert.ok(error instanceof Error);
      assert.ok(error.message.length > 0 && error.message.length <= 200);
      const serialized = JSON.stringify(value);
      assert.ok(!serialized || serialized.length < 4 || !error.message.includes(serialized));
      const version = value && typeof value === 'object' ? value.version : undefined;
      assert.ok(typeof version !== 'string' || version.length < 4 || !error.message.includes(version));
      assert.ok(!error.message.includes('satelligence-private-marker'));
      return true;
    }, fixture.id);
  }
});
"""


def render_proposal(fixtures):
    """Render data, never worker-supplied code, into the fixed reviewed harness."""
    return PREFIX + canonical(canonical(fixtures)) + ");" + SUFFIX


def _reject(message):
    raise ContractError(message)


def _pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            _reject("Duplicate JSON object keys are not accepted")
        value[key] = item
    return value


def _bad_number(_):
    _reject("Only finite safe integer JSON literals are supported")


def _load(text):
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_float=_bad_number,
                          parse_constant=_bad_number)
    except (ValueError, TypeError, RecursionError) as exc:
        if isinstance(exc, ContractError):
            raise
        raise ContractError("Malformed bounded JSON fixture data") from exc


def _bounded(value, depth=0):
    if depth > 8:
        _reject("Fixture nesting exceeds the reviewed bound")
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        if abs(value) > MAX_INTEGER:
            _reject("Unsafe JSON integer literal; express version components as strings")
        return
    if isinstance(value, str):
        if len(value) > 512 or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            _reject("Fixture strings exceed the reviewed bound or contain lone surrogates")
        return
    if isinstance(value, (list, dict)):
        if len(value) > MAX_CASES:
            _reject("Fixture collection exceeds the reviewed bound")
        if isinstance(value, dict):
            for key in value:
                _bounded(key, depth + 1)
        for child in value.values() if isinstance(value, dict) else value:
            _bounded(child, depth + 1)
        return
    _reject("Unsupported fixture value")


def _reference(input_spec):
    """Pure Python oracle independent of the generated JS test expectations."""
    kind = input_spec["kind"]
    if kind == "undefined":
        return None, {"invalid.undefined"}
    if kind == "inherited":
        return None, {"invalid.inherited"}
    value = input_spec["value"]
    if value is None:
        return None, {"invalid.null"}
    if isinstance(value, list):
        return None, {"invalid.array"}
    if not isinstance(value, dict):
        return None, {"invalid.primitive"}
    coverage = set()
    if "name" not in value:
        coverage.add("invalid.missing_name")
    elif value["name"] != "npm":
        coverage.add("invalid.wrong_name")
    if "version" not in value:
        coverage.add("invalid.missing_version")
    elif not isinstance(value["version"], str):
        coverage.add("invalid.nonstring_version")
    if "npm" in value and "name" not in value and "version" not in value:
        coverage.add("invalid.nested")
    if coverage:
        return None, coverage
    version = value["version"]
    if "satelligence-private-marker" in version:
        coverage.add("invalid.leak_probe")
    if any(char.isspace() for char in version):
        coverage.add("invalid.whitespace")
    if re.search(r"[0-9]\.[0-9]\.[0-9]-", version):
        coverage.add("invalid.prerelease")
    if "+" in version:
        coverage.add("invalid.build")
    parts = version.split(".")
    if len(parts) != 3:
        coverage.add("invalid.components")
    labels = ("major", "minor", "patch")
    if len(parts) == 3:
        for label, component in zip(labels, parts):
            if re.fullmatch(r"[0-9]+", component):
                if len(component) > 1 and component.startswith("0"):
                    coverage.add("invalid.leading_zero_" + label)
                if int(component) > MAX_INTEGER:
                    coverage.add("invalid.unsafe_" + label)
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        coverage.add("invalid.malformed")
    if coverage:
        return None, coverage
    numbers = [int(part) for part in parts]
    coverage = {"valid.stable"}
    for label, number in zip(labels, numbers):
        if number == MAX_INTEGER:
            coverage.add("valid.max_" + label)
    if version == "11.19.0":
        coverage.add("valid.11")
    if version == "12.2.2":
        coverage.add("valid.12")
    if version == "0.0.0":
        coverage.add("valid.zero")
    if set(value) - {"name", "version"}:
        coverage.add("valid.extra")
    return numbers[0], coverage


def parse_and_review(proposal):
    """Accept only canonical fixture data whose behavior matches this contract."""
    if not isinstance(proposal, str):
        _reject("Test proposal must be text")
    try:
        size = len(proposal.encode("utf-8"))
    except UnicodeError as exc:
        raise ContractError("Test proposal contains invalid Unicode") from exc
    if size > MAX_PROPOSAL_BYTES:
        _reject("Test proposal exceeds the reviewed byte bound")
    if not proposal.startswith(PREFIX) or not proposal.endswith(");" + SUFFIX):
        _reject("Unreviewed JavaScript remains quarantined; use the exact data-only harness")
    payload = _load(proposal[len(PREFIX):-len(");" + SUFFIX)])
    if not isinstance(payload, str):
        _reject("Fixture payload must be a JSON-encoded string")
    fixtures = _load(payload)
    _bounded(fixtures)
    if not isinstance(fixtures, list) or not 1 <= len(fixtures) <= MAX_CASES:
        _reject("Test proposal requires a bounded fixture list")
    if render_proposal(fixtures) != proposal:
        _reject("Test proposal differs from the canonical reviewed harness")
    identities, ids, outcomes, coverage = {}, set(), [], set()
    for fixture in fixtures:
        if not isinstance(fixture, dict) or set(fixture) != {"id", "input", "expect"}:
            _reject("Fixture fields differ from the reviewed schema")
        ident, input_spec, expected = fixture["id"], fixture["input"], fixture["expect"]
        if not isinstance(ident, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", ident) or ident in ids:
            _reject("Fixture IDs must be unique bounded identifiers")
        ids.add(ident)
        if (not isinstance(input_spec, dict) or not isinstance(input_spec.get("kind"), str)
                or input_spec["kind"] not in {"value", "undefined", "inherited"}):
            _reject("Fixture input kind is unsupported")
        fields = {"kind"} if input_spec["kind"] == "undefined" else {"kind", "value"}
        if set(input_spec) != fields or (input_spec["kind"] == "inherited" and not isinstance(input_spec["value"], dict)):
            _reject("Fixture input fields differ from the reviewed schema")
        valid_expectation = (isinstance(expected, dict) and
            ((set(expected) == {"returns"} and type(expected["returns"]) is int and 0 <= expected["returns"] <= MAX_INTEGER)
             or (set(expected) == {"throws"} and expected["throws"] is True)))
        if not valid_expectation:
            _reject("Fixture expected outcome is unsupported")
        identity = canonical(input_spec)
        if identity in identities:
            if identities[identity] != expected:
                _reject("Equivalent fixture inputs have contradictory expected outcomes")
            _reject("Duplicate equivalent fixtures cannot satisfy additional coverage")
        identities[identity] = expected
        major, classes = _reference(input_spec)
        actual = {"throws": True} if major is None else {"returns": major}
        if actual != expected:
            _reject("Fixture expectation contradicts the reviewed flat npm metadata contract")
        if major is None:
            coverage.update(label for label, witness in NEGATIVE_WITNESSES.items() if identity == witness)
        else:
            coverage.update(classes)
        outcomes.append({"id": ident, "outcome": actual})
    if not REQUIRED_COVERAGE <= coverage:
        _reject("Test proposal omits required positive, negative or boundary coverage")
    return {"contract_id": CONTRACT["id"], "contract_digest": CONTRACT_DIGEST,
            "checker_version": CHECKER_VERSION,
            "checker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "proposal_sha256": hashlib.sha256(proposal.encode()).hexdigest(),
            "fixtures_sha256": digest(fixtures), "cases": len(fixtures),
            "positive_cases": sum("returns" in f["expect"] for f in fixtures),
            "negative_cases": sum("throws" in f["expect"] for f in fixtures),
            "coverage": sorted(coverage), "reference_outcomes": outcomes,
            "method": "host-owned restricted-data oracle; no generated JavaScript executed"}


def example_fixtures():
    """A fresh matrix covering the reviewed contract, not a reusable approval."""
    cases = []
    def add(ident, value=None, major=None, kind="value"):
        item = {"kind": kind}
        if kind != "undefined":
            item["value"] = value
        cases.append({"id": ident, "input": item,
                      "expect": {"throws": True} if major is None else {"returns": major}})
    for ident, version, major in [("npm11", "11.19.0", 11), ("npm12", "12.2.2", 12),
                                  ("zero", "0.0.0", 0), ("maxmajor", str(MAX_INTEGER) + ".0.0", MAX_INTEGER),
                                  ("maxminor", "1." + str(MAX_INTEGER) + ".0", 1),
                                  ("maxpatch", "1.0." + str(MAX_INTEGER), 1)]:
        add(ident, {"name": "npm", "version": version}, major)
    add("extra", {"name": "npm", "version": "2.3.4", "description": "package"}, 2)
    add("undefined", kind="undefined")
    for ident, value in [("null", None), ("array", []), ("primitive", "npm"),
                         ("nested", {"npm": {"version": "12.2.2"}}),
                         ("missingname", {"version": "12.2.2"}), ("missingversion", {"name": "npm"}),
                         ("wrongname", {"name": "other", "version": "12.2.2"}),
                         ("nonstring", {"name": "npm", "version": 12})]:
        add(ident, value)
    add("inherited", {"name": "npm", "version": "12.2.2"}, kind="inherited")
    for ident, version in [("short", "12.2"), ("zeromajor", "01.2.3"), ("zerominor", "1.02.3"),
                           ("zeropatch", "1.2.03"), ("space", " 1.2.3"), ("newline", "1.2.3\n"),
                           ("prerelease", "1.2.3-beta"), ("build", "1.2.3+meta"), ("trailing", "1.2.3junk"),
                           ("exponent", "1e2.0.0"), ("negative", "-1.2.3"),
                           ("unsafemajor", "9007199254740992.0.0"), ("unsafeminor", "1.9007199254740992.0"),
                           ("unsafepatch", "1.0.9007199254740992"), ("leak", "satelligence-private-marker")]:
        add(ident, {"name": "npm", "version": version})
    return cases
