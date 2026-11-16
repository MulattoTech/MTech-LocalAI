# Satelligence generated-test contract recovery — 2026-11-16 UTC

**Satelligence remains NOT READY FOR UNATTENDED CODING.** This continuation repairs the controller's generated-test acceptance boundary. It does not revive either blocked coding task or award a new MTerm coding handoff. The live model endpoint was unavailable during preflight; no Qwen qualification or coding task was started.

The observations below continue configuration branch `satelligence/recovery-20261114` from `8d190bc705c81969439bfc856c4ec0f0113e18a9` and the existing [draft PR #1](https://github.com/MulattoTech/MTech-LocalAI/pull/1). Times in this report use UTC; the work began on November 15 in America/Chicago.

## Checkpoint integrity

Independent GitHub and Windows inspections agreed on the configuration HEAD and unchanged main `6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463`. The configuration worktree was clean. The isolated MTerm checkout remained on `satelligence/npm-metadata-helper-v1` at `15dd5de8387507774f6471e4b34d108a492393dc`, with no source, staged or untracked changes. Its previously documented launcher executable-bit discrepancy remained unstaged; launcher blob `4b7d1d3ee388cc60350d56f5a66de95fdcb0fffe` still matched HEAD.

Read-only SQLite inspection returned `integrity_check=ok`. `PRAGMA user_version` is 0; the existing schema uses JSON task records and the `tasks`, `events` and `journal` tables rather than a separate version table. No controller process owned the state. The dedicated worker remained stopped at its recorded ID `05d9727bc74f49b2dee7ed5da1391f23fe17fbf5ed7d288f7bc2ff7637ed97d6`, exit 0 at `2026-11-15T03:21:07.274400241Z`. The existing relay and ingress were running.

| Preserved item | SHA-256 |
|---|---|
| Complete SQLite file | `83330ea227ed4bedffa0aa5fc919983a8692f0395ea5b8c316d65a05963e6b14` |
| Bootstrap task value | `ffc12123cd299cdee3ff2e077ea872f679946025b43c242cf12f07e8917b5a17` |
| Bootstrap relay record | `c855ffe4e78fe2a66c4396d714c0b5d8926c09bfdb5ee0633cbb2627c9ab8afe` |
| Helper task value | `421edef276d3d89b15f302cf8a326d50b13aa787260e7ca1b7d2311b62078b2f` |
| Helper relay record | `3c6278ab911ee0b21c7abd08db2e0cb126c24f1b92cb3fcf60ebd5a873b39467` |
| Historical progress qualification task | `07d75367393710a716a08ce19c8cce6b4ed43561e25fb7b7b29bcdc7b9771f3d` |

`npm12-bootstrap-v1` retains three attempts, eight relay reservations and deadline `1794707515.7440808`. `npm-metadata-helper-v1` retains two attempts, nine relay reservations and deadline `1794713157.215336`. Both deadlines are expired. No identities, classifications, counters, relay budgets, milestones or raw evidence were reset or rewritten.

At `2026-11-16T00:57:14Z`, a request from **MulattoTechBox** to `http://127.0.0.1:1234/api/v0/models` failed with connection refusal. This was a host-loopback observation, not a request from the conversation's Linux workspace. The selected model and a live inference response could therefore not be verified. About 231.7 GB of free C: space was observed; disk headroom was not the blocker.

## Root cause established from the actual released contract

The original released task's canonical JSON SHA-256 is `9f097d8f82efc3f58c2ba21bb8ebe43cc03cfcc4bb97b50afc7dac87380f0d49`, matching its release manifest. The original task requires a flat metadata object with own `name` and `version` fields, name `npm`, and a complete stable version whose numeric components are safe integers. Zero and `Number.MAX_SAFE_INTEGER` are valid boundaries. It prohibits leading zeros, whitespace or suffixes, missing or inherited fields, and arbitrary metadata disclosure in errors. Ordinary unrelated own package-metadata properties are not prohibited.

The archived generated suite instead used `{npm: {version}}`. It also put an object with duplicate identical `version` keys into its invalid list. At JavaScript runtime this object was equivalent to an earlier valid case. No pure helper could satisfy both expectations under that generated nested contract.

The exact archived suite is retained as a losslessly encoded regression fixture with decoded SHA-256 `a67b3e30b7183b42346215c4b1210649d03b0458e25c3187de4c17d729f4a4fe`. Encoding preserves its original final blank line and prevents Git newline conversion from changing historical evidence. The three baseline source/test snapshots have scoped LF attributes. Only these small non-secret code artifacts were copied into regression fixtures. Private conversations, settings, credentials and full task records remain outside Git.

The old `test_edit` gate checked append-only content and the presence of the helper name. The old RED check accepted aggregate failures mentioning the missing helper. Neither checked whether the new assertions matched the contract or could all pass a correct implementation. The independent implementation oracle ran only at final verification, after RED/GREEN, so it could not prevent this failure.

| Historical command | Actual preserved result |
|---|---|
| `node --test --test-concurrency=1 --test-reporter=tap tests/npm-runtime.test.mjs` — RED | Exit 1; 4 tests, 2 passed, 2 failed, 0 skipped/cancelled/todo |
| Same command — GREEN | Exit 1; 4 tests, 3 passed, 1 failed, 0 skipped/cancelled/todo |

RED action/observation: `15449ced-0816-4178-93e8-b2ac6033e183` / `189bffce-eaba-456b-bd0e-ab00422c17ad`. GREEN action/observation: `1eded810-be35-4f5a-9403-492f3d709c10` / `38447b7d-4b07-487d-95d8-fb5ef0bddc41`. Both observations had `is_error=false`; their nonzero exit codes establish the failures.

## Implemented correction

The helper sequence now includes a separate durable **contract_review** milestone after `test_edit` and before RED. Receipt of generated test bytes records a quarantined proposal. The worker cannot execute tests, edit implementation, finish successfully or supply an approval while that review is pending.

`controller/contract_gate.py` accepts only JSON fixture data inside an exact, host-owned JavaScript scaffold. It independently checks each claimed return value or exception against a Python reference of the reviewed flat metadata contract. Arbitrary JavaScript, changed assertions, duplicate JSON keys, contradictory equivalent inputs and incomplete required boundary coverage are rejected. JSON decoding preserves `__proto__` as data; fixture size, depth, strings, integers and collection counts are bounded.

The current example has 32 fixtures: seven positives and 25 negatives. The independent review also requires isolated negative witnesses so a test cannot claim to cover unsafe integers while failing only because of an unrelated leading zero. Additional consistent fixtures are permitted within the bound.

The host commits its review separately from receipt of the quarantined bytes. Rejected proposals and reasons persist before the task stops. A transaction failure leaves the proposal quarantined. Approval binds the full released task-specification digest, reviewed source Git SHA, original source/test hashes, complete proposed-test hash, proposal contents, immutable contract identity and exact checker-file hash. The checker and authoritative SQLite state remain outside worker mounts. There is no worker-supplied approval or exception mechanism.

RED now requires the exact two original controls to pass and the exact two generated tests to fail at their missing-helper assertion. A syntax/import error, unrelated failure, missing control, skipped test or inaccurate aggregate result cannot count as RED. GREEN requires all four named tests to pass, an actual implementation change and unchanged approved test bytes. The existing final frozen-candidate validators and independent implementation oracle remain required. Raw prefix hashes also preserve the original source/test bytes, including line endings.

This is a deliberately restricted test language. The gate establishes fixture consistency and required examples for that language. It does not prove arbitrary JavaScript semantically correct, validate every possible input, or provide a general defense against hostile implementation code. Independent final validation and diff review remain necessary.

## Deterministic verification

Validation completed at `2026-11-16T01:20:56.740171+00:00` on MulattoTechBox. All runs exited 0, with no failures, errors or skips.

| Execution environment | Actual result | Private log SHA-256 |
|---|---|---|
| Windows Python 3.12.10, Node 27.0.0 alpha | 172 controller tests passed | `b87ada545d9fef9e28b137b7fa0dce71f002be3194fd986586a94625452ca661` |
| Windows isolation regressions | 38 passed: relay 22, boundary 9, attestor 7 | `cf82bdf54a665eefe1c17889688eb1d77ee7dae1e18e5cd32e694bc0806be39b` |
| Pinned offline verifier, Python 3.13.15, Node 24.22.2 | 172 controller tests passed | `4d97094a388dd4299aa11ea749c4c6627f30418340e4c02a3e5e2710859415f4` |

The controller command was `python -B -m unittest -v test_controller test_progress_actions test_progress test_qualify_progress test_contract_gate test_contract_progress`. The isolation command was `python -B -m unittest -v test_relay test_boundaries test_attestation`. Python syntax compilation of all 11 controller/test modules and `git diff --check` also passed. No PowerShell source was changed.

The verifier used the existing immutable image `sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`, a read-only configuration-code bind, network `none`, UID 10001, read-only root, dropped capabilities, no-new-privileges, 1 GiB RAM, one CPU and 128 PIDs. Actual probes rejected code/root writes and inference-relay access and found no Docker socket, task checkout or conversation state. Container `79ea5a24e207620520d174f592d544d9ec42cfc5eb4f7312109e208d31f5d18e` exited 0 and was removed under its exact ownership label. This is verification of the separate offline verifier, **not fresh live attestation of the stopped model worker**.

The log retains 15 actual Node control invocations with command, exit code, full output, implementation/test identities and derived output hashes. The correct reference with the valid proposal passed 4/4; the missing helper produced exactly 2 passes/2 expected failures; the exact historical suite failed the correct reference with 3 passes/1 failure. A deliberately confounded unsafe-integer suite passed a defective range-check-free implementation, demonstrating the review finding; the repaired checker rejects that suite before acceptance. The final canonical proposal's complete test-file hash is `50027089f88950094e5768667ac53f6ddaa997da4a62188e036c8a4b1d513d06`.

Contract digest: `26456b2bacb5c6c276f4a2527e31f45177397ed9e849a7a0ad4c6ae3762038f6`. Checker-source SHA-256: `d012a5a04309afedd266d519fea88cf5d91bc6578d854729613f6246fd91db6b`.

Validation commands, exact counts, output hashes and runtime/container evidence are recorded in `acceptance-summary.json` and the private `contract-gate-recovery-20261116` evidence directory. The controller suite includes the original 122 regressions, the contract checker controls and durable quarantine/admission regressions. Real Node reference and negative controls run against disposable copies of the exact baseline snapshots, never against the blocked task checkout.

The correct independent implementation must pass the valid proposal and original controls. The absent helper must fail only the two missing-helper assertions. The exact historical suite must fail a correct implementation. Defective nested-schema, constant-return, accept-all, inherited-field, leading-zero, unsafe-integer and leaking/overlong-error implementations must be detected. These are executable deterministic controls, not Qwen-generated results or a live OpenHands qualification.

## Historical recovery evidence reverified

Read-only event inspection and in-memory execution of the actual existing progress paths confirmed the earlier qualification's four inspection receipts, two real condensations and controller interruption/resume. The qualification conversation is `e4461064-a04d-4fd7-ab70-f9c07851f741`.

- Condensation `0d4cd419-5e09-4707-9bb7-12e628e92553` forgot the first two completed inspection receipts; two later receipts advanced afterward.
- Condensation `89c9993e-4290-4302-980c-eebc1d75f5a5` forgot the remaining inspection evidence.
- The harness killed its owned controller PID `55180` and resumed PID `59880`, retaining attempt 2, conversation UUID, deadline `1794712431.5888805`, and the receipt prefix. The next unfinished path remained `tests/npm-runtime.test.mjs`.
- A completed `file_editor view` was rejected before execution. Equivalent supported shell forms are covered by deterministic parser tests, not by an invented new live challenge.
- Normal finish action `faf63b02-f5e6-49cd-9ce4-295a1214af28`, finish observation `927d3d59-1b81-4460-9f08-c2429a978cf4`, and status event `1598feed-1f78-4cb5-a3c4-68e2a5abdac7` are present.

That historical FINISHED outcome required the already documented supervisor corrections. It is not an unattended first-run pass. Actual `progress_prompt()` skips retained inspections; actual condensation-link code retains links from earlier conversations. The blocked helper's already-empty historical link arrays were not retroactively repaired in SQLite. The reconstruction was only an in-memory verification.

The original 1,570-pass/12-skip MTerm baseline remains historical. This controller-only change did not rerun the full MTerm repository suite. No fresh live Qwen condensation, interruption, terminal finish or limit-exhaustion scenario was attempted.

## Remaining release gates and next action

Fresh live Gate 2 remains blocked by the unavailable LM Studio endpoint, rechecked from MulattoTechBox at `2026-11-16T01:22:14.545810+00:00` with Windows error 10061 (connection refused). The previous model-worker attestation expired at `2026-11-15T03:50:25.719618+00:00`; it was not renewed without actual live probes. No new qualification budget or task ID was consumed. No new MTerm coding iteration was scheduled, no MTerm commit was made, and no MTerm code was pushed.

Post-validation replay of the newly deployed progress code against the real saved qualification events passed again. The full SQLite hash and all three task-value hashes remained identical. The exact model worker remained stopped; only the separately owned temporary verifier was started and removed.

The active instruction is to preserve both blocked tasks permanently and choose a **genuinely distinct** MTerm objective only after Gates 0–2 pass. Renaming, lightly rephrasing or re-releasing either failed objective is prohibited. The current controller still supports only `inspection_probe` and `npm_metadata_helper`; a distinct coding behavior needs a narrowly reviewed compatible task-plan extension before scheduling. That extension was not made while the live prerequisite was unavailable.

The next action is to restore the existing LM Studio local service with `mtech-local` loaded, then resume this same recovery from the contract-gate checkpoint. Recheck the host endpoint and obtain fresh real worker-isolation evidence before using the single authorized new qualification. Existing task budgets and failed histories remain binding. Keep `ready_for_unattended_coding=false` until a genuinely new coding iteration passes Gate 3 with independent acceptance and a verified local development commit.
