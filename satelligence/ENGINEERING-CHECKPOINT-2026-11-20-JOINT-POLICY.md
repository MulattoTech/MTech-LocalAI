# SAT-B01h — joint policy preview and isolated pilot specification

**November 20, 2026, America/Chicago. Offline implementation complete;
startup admission remains BLOCKED.**

This slice delivers a reproducible comparison of the two existing saved-profile
observations and a concrete specification for a future isolated pilot. It adds
no launch or submit path and creates no runtime state. Full SAT-B01, complete
offline admission, Gate 3 and unattended coding remain unqualified.

## Delivered work

| Artifact | Purpose |
| --- | --- |
| [Preview generator](offline_joint_policy.py) | Stdlib-only CLI over one fixed public ledger |
| [Independent fixture](test_offline_joint_policy.py) | 28 cases for mapping, provenance, parser/reader boundaries and non-executable output |
| [Public ledger](joint-policy-evidence-20261120.json) | Exact safe projections from the original B01f/g receipts |
| [Generated JSON review](../agent-canvas/joint-policy-preview-20261120.json) | Ready-to-review 32-row output reproduced on Linux and Windows |
| [Preview guide](../agent-canvas/JOINT-POLICY-PREVIEW.md) | Complete target tables, provenance and interpretation |
| [Isolated pilot guide](../agent-canvas/ISOLATED-PILOT-PLAN.md) and [structured specification](../agent-canvas/isolated-pilot-plan.json) | Explicit future construction requirements and a bounded next implementation scope |

Development is on `satelligence/offline-joint-policy-20261120`, parent
`cfbcfa91107fccb17a2a258bfc29695cba4f701a`, parent tree
`1fa4a8f36e36aaa9550ace8dcdd6866c9fb81b10`. The authoritative native worktree is
`C:\Tools\Dev\MTech-LocalAI-JointPolicy-20261120`. The scratch baseline is a
synthetic reconstruction of that tree and is never published as native history.
The existing executable launch pin remains
`8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0`; no shortcut or prior branch is advanced.

## What the joint preview says

| Source | Original observation, November 20 (CST) | Matched | Mismatched | Unknown |
| --- | --- | ---: | ---: | ---: |
| B01f saved LLM profile, 17 comparisons | 03:09:01–03:09:38 | 7 | 6 | 4 |
| B01g saved agent profile, 15 comparisons | 03:36:49–03:37:29 | 9 | 5 | 1 |
| Historical total, 32 comparisons | Two separate windows | 16 | 11 | 5 |

The six LLM mismatches concern explicit Chat API mode, output and message limits,
ordinary retries, timeout and prompt caching. Its four unknowns concern the input
limit, explicit-null provider/subscription-vendor fields and empty extra headers.
The five agent mismatches concern empty MCP/secret/integration selections, the
no-LLM condenser comparison and public-skill selection. Its terminal-only tool
comparison remains unknown. The fixed target values are listed in the guide and
generated artifact; the old private values are neither reconstructed nor emitted.

The original safe receipt bytes were read and their exact SHA256 values verified
at **03:54:08 CST**, before exporting the 4,516-byte public ledger. The binding
receipt is `historical-receipt-binding.json`, SHA256
`6021d71330d065b529344e0c86be551c21b97011b0465d52039903861e7a1948`.
Both original time intervals and publication/source fingerprints are retained.
This export does not reobserve private profiles or make the two captures atomic.

The generated review keeps `joint_snapshot_binding_verified`,
`runtime_freshness_verified`, `candidate_document_validated` and `executable`
false. Every dependency remains unresolved, and admission is always BLOCKED.
Positive historical predicates do not establish the exact proposed serialized
value: some original comparisons accept more than one representation. The
`retain_policy_intent` action preserves the intent without claiming a private
value was recovered. Unknowns remain null alongside explicit proposed values.

The separate historical provider-field absence observation does not convert the
explicit-null comparison into a match. Likewise, the agent's canonical LLM
reference match does not refresh B01f's LLM body, qualify an effective endpoint,
or prove user/project skills disabled. Neither saved reference is modified.

B01e's earlier settings simulation remains separate. Its 37/8 to 43/2 result
was an analytical private-settings copy with both pointers retained. B01h
does not combine that score with the saved-profile results or claim that a
replacement document preserves all untargeted private fields.

## Native reproduction and fixed input boundary

The native CLI completed at **03:59:06 CST**, in **0.062 seconds**, exit 0.
Its stdout after CRLF-to-LF normalization exactly matched the Linux-generated
13,408-byte review artifact. This was a public-file computation, not a runtime
observation. The ignored `actual-joint-policy-preview.json` receipt is SHA256
`3f0171342ffa4d6e4bc08e81556bf520a7b4da28bab1c7e85183c06121ef9253`.

| Frozen item | SHA256 |
| --- | --- |
| Generator | `f27f676f171e8a11aa5b1158d65b755e799819b73a5594ed63cad46904688a7a` |
| Independent fixture | `de24cf53c51848fb5c383f0a096df8bb61f0436cd8058463254a1d278792f850` |
| Public ledger | `d1938e0ac039d19b52b47e757f848ee4ac1e1fcdf10c2bdc894b9f3922bac8ff` |
| Published review / normalized stdout | `46b41b9505716d0a3640f423f440d32e5c383329b7febba05c3ee8c82e8a01d7` |
| Native raw stdout | `9640c1e6c319f1be2aa494c25840a16ab0f9ace7884151b8d4e63fc09f426883` |

The generator reads only its adjacent fixed public ledger, bounded to 64 KiB,
with ordinary single-link/non-reparse file checks, stable path/handle identity
checks, an exact byte pin, strict JSON and exact schema validation. It recomputes
counts from strict Boolean/null comparisons. It uses a five-second default
cooperative budget, maximum thirty seconds; stalled filesystem calls are not
hard-preempted. Failure clears partial rows, counts and positive evidence flags.

There is no arbitrary input path, profile selector, target override, apply/start
option or output-file option. The published artifact was saved from stdout by
the development wrapper. Invalid CLI arguments expose fixed codes without
echoing caller-supplied values. No application package, collector, subprocess,
network or database is used by the generator. It does not read the original
receipt files when reproducing the preview.

## Isolated construction specification

The plan defines a fresh standalone agent-server process, owned HOME and
persistence roots set before imports, a restricted working environment, and a
read-only four-file task corpus derived from the pinned MTerm source commit.
It does not reuse the existing Canvas state volume or assert that the normal
Canvas profile-selection route is qualified.

Inline settings are a supported public reference route, but they do not by
themselves exclude stored memory preferences, ambient plugins, project/user
skills, hooks or file-agent discovery. The plan identifies those paths and
requires explicit empty/disabled construction intent plus effective readback.
Conversation controls include explicit AlwaysConfirm, no analyzer, no first
message during create-and-inspect, disabled automatic titles, no launch
additions, client tools, supplied delegates or inherited secrets. Empty
selectors and empty exclusion lists retain their distinct semantics.

The structured plan cites **16 immutable public source files, 607,014 bytes**,
with Git-blob and SHA256 identities verified against the retrieved reference
bodies. This is public-reference research, not a new installed-source or active
compiled-binary attestation. The original B01g 25-pin observation is not extended
by merely adding these references.

The proposed task corpus contains four pinned source files totaling **54,404
bytes**. A future builder must create/verify those owned copies and their
read-only boundary. No corpus, directory, volume, server or conversation was
created here. The intended result is one unapplied README link proposal, with
three individually approved reads and at most one optional verification read.
It cannot establish full-repository source-editing acceptance.

Proposed ceilings remain one attempt/conversation, eight cumulative agent
iterations, ten total inference requests, four external reads, six total
tool/control approvals, and twenty minutes including five reserved for cleanup.
Per-run SDK limits and post-step cost checks do not prove those cumulative
ceilings. The plan requires a qualified request observer/interruption path and
owned-instance cleanup before a later live release.

## Validation and actual defects found

| Check | Result |
| --- | --- |
| New joint-preview fixture | 28/28 pass |
| Full Linux offline suite, Python 3.12.14 | 248/248 pass; no skips/errors/failures |
| Full Windows offline suite, Python 3.12.10 | 248 discovered; 246 pass, two existing privilege skips; no errors/failures |
| Python syntax | 53 files parsed on both platforms |
| PowerShell 7.6.10 syntax | 16 existing scripts/modules parsed; zero errors |

Linux ran **04:00:34.296001–04:00:36.855595 CST**: 2.436 seconds in unittest,
2.560 seconds including discovery. Receipt SHA256
`080105d3f923958d4a325ca79b012a4a13fff424583bd6ac383c96bfb5b9ac5c`;
log SHA256 `e8cda4fe74c6cba5c9025f1460a93a3964bcc88a3a05a19d297cd92f6b0c41d4`.

Windows ran **04:00:44.391113–04:00:52.649719 CST**, 8.266 seconds.
Receipt SHA256 `76e2d848106ea59d64dab31f8addd90cd53c45c2edda67dd395b5c429569bad5`;
log SHA256 `3a10a1877bef02e615c69293fbafa0c0b091912fe72ca0c94ddc0c4e97cc06d8`.
Both skips are the preexisting symlink-creation privilege cases in
`test_offline_admission` and `test_offline_state`; they pass on Linux. No new
joint-preview case skips or privilege elevation were introduced.

PowerShell parsing completed at **03:59:45 CST**. Its receipt SHA256 is
`38eb90e093c654dd49953f66921d4999bee845533fbcd59863c640d11e7072a7`.
No PowerShell source changed, and the existing 131-case helper fixture suites
were not rerun for this slice. Their earlier results remain historical.

The exact initial generator, SHA256
`6f60d90fb7db5a81d2783badf4e3ee5ba9bb0d31a4a47931efac868b8edb4904`,
failed three focused regression cases: two assertion failures and one error.
The initial fixture SHA256 was
`b9eb597972954d7101c021c2f8f3b3ab54097178df8edc666571482f4c98504c`.
The fixes were:

1. Use the saved condenser discriminator `condenser_kind`, not the incorrect
   example field `kind`; the fixed example satisfies the frozen B01g comparator.
2. Account for Python 3.12 Windows path-stat birth time versus handle-stat change
   time when comparing different APIs, while retaining full same-API change
   detection. The RED is a synthetic replication of the previously observed
   Windows behavior; the corrected reader subsequently passed the real native run.
3. Reject overflow JSON exponents such as `1e999` in the strict parser. The
   existing byte pin and exact schema already prevented such hostile input
   from becoming accepted public evidence; this was a strict-helper defect.

All three original regression methods remain unchanged and pass after the
production fixes. The original source, fixture, RED log and receipt were retained;
the RED receipt SHA256 is
`0b0cb4dd7653aeaf16dcd9cd8151fd7b6d96256f7669a0dc400f602d617da6bc`.

One later fixture expectation was corrected separately: a valid deeply nested
array need not fail inside JSON parsing when the ledger schema already rejects
its root. That was **not a production defect**. The first expanded run's 27/28
result and correction classification are retained, with correction receipt
SHA256 `43c260eb2b32a24abe6ae522434252abf60fad0a310061a8e79161482c192fbb`.

## Preservation and publication

The baseline at **03:52:16 CST** matched prior preservation and all twelve
published-parent files, then created the isolated native worktree. The check at
**04:01:16 CST** confirmed **32 protected file hashes, 14 prior checkout records
and four stopped-container records unchanged**, including existing dirty states.
Baseline SHA256: `191af39b6a553e142952aeed7e3ba5b21963d11e0acd21cbd3fd5e806a277c3d`.
After receipt: `2fc6acdd6d852a51fe348745d792eff28b7820246876f4c03daaed7d6d9cb5e2`.

Preservation checks read the known protected files for hashing; they are not
fresh private application-state captures. B01h requested no new saved profile,
credential, skill, conversation or workspace catalog content. No service/model
was started, no inference submitted, no container exec used, no live SQLite
database opened or migrated, no settings applied and no job cleared. Actual
loaded-model state remains unknown and was not queried.

All **38 prior acceptance-summary top-level values are preserved exactly**;
only `offline_joint_policy_20261120` is added. Historical readiness timestamps
and gate records are unchanged. Native receipts are retained in the new
worktree's ignored `.state\offline-joint-policy-20261120` directory, including
verified copies of the Linux evidence. These receipts and private state are
outside the committed patch.

Commit/push identity, draft PR, exact branch readbacks and hosted-CI evidence are
recorded in [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2) and
the final local publication receipt. Local deterministic tests do not substitute
for hosted CI or live model acceptance. No PR is merged by this slice.

## Next task

Implement the offline isolated-pilot constructor and guarded factory-qualification
harness: explicit saved-to-inline schema translation, owned resource and
source-derived task manifests, and refusal/effective-readback tests. That work
can progress without old private catalogs, legacy job cleanup, application
startup, model load, inference or request submission. Any later live pilot
must qualify its own runtime and task boundary before activation.
