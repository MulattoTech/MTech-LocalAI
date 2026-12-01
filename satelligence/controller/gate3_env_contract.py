"""Host-owned fixed Gate 3 pilot: credential-env filtering in package-workspace.

This is NOT a general JavaScript interpreter. The only approved change is one
known expression replacement in a reviewed MTerm source file. A disposable
standalone Node verifier uses a self-owned OS temporary directory and never
spawns subprocesses, touches real credentials, or writes to the task checkout.
The external controller must record genuine RED, host observation, GREEN, then
independent final validators before committing an owned branch.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

SOURCE = "scripts/package-workspace.mjs"
CHECKER_ID = "credential-env-isolation-pilot-v1"
BEFORE = "/token|secret|password/i.test(key)"
AFTER = "/token|secret|password|credential|oauth|(?:api|private)[_-]?key/i.test(key)"
RED_MARKER = "SATELLIGENCE_GATE3_EXPECTED_MISSING_CREDENTIAL_FILTER"
GREEN_MARKER = "SATELLIGENCE_GATE3_CREDENTIAL_FILTER_PASS"
SOURCE_MAX_BYTES = 16 * 1024
FIXED_CASES = ("SATELLIGENCE_API_KEY", "SATELLIGENCE_CREDENTIAL",
               "SATELLIGENCE_PRIVATE_KEY", "SATELLIGENCE_OAUTH")
PRESERVED = "MTERM_ISOLATION_IMAGE_ID"

# Node's built-in primitives only. No shell, network, package installation,
# or external account state. The selected paths are generated under an owned
# disposable OS directory and removed inside a finally block.
NODE_CHECK = r"""
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { withPackageWorkspace } from './scripts/package-workspace.mjs';
const parent = await fs.mkdtemp(path.join(os.tmpdir(), 'satelligence-gate3-env-'));
const checkout = path.join(parent, 'checkout');
const temporary = path.join(parent, 'temp');
const required = ['SATELLIGENCE_API_KEY','SATELLIGENCE_CREDENTIAL','SATELLIGENCE_PRIVATE_KEY','SATELLIGENCE_OAUTH'];
try {
  await fs.mkdir(checkout);
  await fs.mkdir(temporary);
  const env = Object.fromEntries(required.map((name) => [name,'nonsecret-owned-fixture']));
  env.MTERM_ISOLATION_IMAGE_ID = 'owned-image-fixture';
  await withPackageWorkspace(checkout, ({env: observed}) => {
    for (const name of required) {
      assert.equal(Object.hasOwn(observed,name), false, 'UNFILTERED_' + name);
    }
    assert.equal(observed.MTERM_ISOLATION_IMAGE_ID, 'owned-image-fixture');
  }, {temporaryRoot:temporary, inheritedEnv:env});
  console.log('SATELLIGENCE_GATE3_CREDENTIAL_FILTER_PASS');
} catch (error) {
  if (error?.code === 'ERR_ASSERTION' && String(error.message).startsWith('UNFILTERED_')) {
    console.log('SATELLIGENCE_GATE3_EXPECTED_MISSING_CREDENTIAL_FILTER');
    process.exitCode = 1;
  } else {
    console.error('SATELLIGENCE_GATE3_UNEXPECTED_FAILURE:' + (error?.code ?? 'unknown'));
    process.exitCode = 2;
  }
} finally {
  await fs.rm(parent, {recursive:true, force:true});
}
""".strip()

FIXED_ARGV = ("node", "--input-type=module", "-e", NODE_CHECK)
CONTRACT = {
    "id": CHECKER_ID,
    "source": SOURCE,
    "old_expression": BEFORE,
    "replacement_expression": AFTER,
    "cases": FIXED_CASES,
    "retained_env_field": PRESERVED,
    "expected_red": RED_MARKER,
    "expected_green": GREEN_MARKER,
    "source_max_bytes": SOURCE_MAX_BYTES,
}

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def identity() -> dict:
    return {
        "contract_id": CHECKER_ID,
        "contract_sha256": digest(json.dumps(CONTRACT,sort_keys=True,separators=(",",":")).encode()),
        "checker_sha256": digest(Path(__file__).read_bytes()),
        "node_test_sha256": digest(NODE_CHECK.encode()),
    }

def approve_baseline(source: bytes) -> str:
    if not isinstance(source,bytes) or len(source) > SOURCE_MAX_BYTES:
        raise ValueError("Gate3 source baseline must be bounded bytes")
    text=source.decode("utf-8")
    if text.count(BEFORE)!=1 or AFTER in text:
        raise ValueError("Gate3 fixed credential filter baseline does not match")
    return digest(source)

def approve_implementation(baseline: bytes, candidate: bytes) -> str:
    approve_baseline(baseline)
    if not isinstance(candidate,bytes) or len(candidate) > SOURCE_MAX_BYTES:
        raise ValueError("Gate3 candidate is not bounded source bytes")
    # Requires exact one-expression replacement; no unrelated source edits,
    # appended code, credential values, imports, or command execution.
    expected=baseline.decode("utf-8").replace(BEFORE, AFTER, 1).encode("utf-8")
    if candidate!=expected:
        raise ValueError("Gate3 candidate differs from the one reviewed pure filter expression")
    return digest(candidate)

def assess_test(phase: str, returncode: int, output: str) -> str:
    if phase not in {"red","green"} or type(returncode) is not int or not isinstance(output,str) or len(output)>32768:
        raise ValueError("Invalid Gate3 test observation")
    expected=RED_MARKER if phase=="red" else GREEN_MARKER
    code=1 if phase=="red" else 0
    if returncode!=code or output.count(expected)!=1:
        raise ValueError("Gate3 test did not return its exact expected independent marker")
    if (GREEN_MARKER if phase=="red" else RED_MARKER) in output or "UNEXPECTED_FAILURE" in output:
        raise ValueError("Contradictory Gate3 output")
    return digest(output.encode())
