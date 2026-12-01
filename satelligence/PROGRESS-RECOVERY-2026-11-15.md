# Satelligence progress recovery — 2026-11-15 UTC

**Later continuation:** [the November 16 UTC contract-gate recovery](CONTRACT-GATE-RECOVERY-2026-11-16.md) preserves this historical record and both blocked tasks, adds independent test-proposal quarantine/review, and records the unavailable live inference prerequisite. Its active release instructions supersede the older recommendation below to revisit the helper. Neither failed objective may be reissued under another ID.

## Result and release status

**The live progress probe reached COMPLETE with a normal OpenHands FINISHED handoff. Satelligence remains NOT READY for unattended coding until the separate coding acceptance passes.**

This is a supervised development qualification of the repaired controller. It required configuration and controller corrections during the probe; it is not evidence of a successful unattended first run. Four completed inspections survived actual conversation condensation and a real controller-process interruption. The exhausted original coding task remained blocked and unchanged.

This record continues configuration branch `satelligence/recovery-20261114` from `6e5205dbd0d80ea5aac0abfa8914482fbd3b1d3b`, with existing draft PR <https://github.com/MulattoTech/MTech-LocalAI/pull/1>. The working configuration checkout is `C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114`; the dedicated task clone is `C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI-Satelligence-20261114`.

## Failure corrected

The earlier controller persisted raw events but did not maintain enforceable development milestones. Its retrospective detector compared exact action/output pairs; equivalent rereads and renewed investigation after condensation escaped that comparison. With `NeverConfirm`, polling could observe an unnecessary operation only after execution.

The correction uses the supported OpenHands confirmation API to check proposed actions before execution. Guarded conversations retain `AlwaysConfirm`. The host automatically handles only actions admitted by the current reviewed milestone and the existing independently verified sandbox. Disabling confirmations is not the security boundary.

## Implemented mechanism

- `satelligence/controller/progress_actions.py` classifies a small command grammar into normalized operations. It supports bounded file views, simple `cat`/`head`/single-file `sed` inspection, scoped file-editor mutations, the fixed focused test command, and the exact roadmap sequence. General shell programs, substitution, redirection, arbitrary compounds, interactive input, resets and undo are rejected.
- `satelligence/controller/progress.py` owns the ordered milestone plan, source hashes, inspected line coverage, approval decisions and evidence receipts. A different spelling of a completed unchanged inspection does not authorize another execution. Model-authored claims cannot complete a milestone.
- `satelligence/controller/satelligence_controller.py` persists state in host-only SQLite. It stores observations idempotently, then commits progress advancement and its evidence linkage atomically. Receipts bind action/observation IDs, base revision, attempt, original deadline and relevant file hashes. Interrupted in-memory updates roll back.
- Approval intent is durable before dispatch. The controller reconciles observations before resuming, checks the exact pending batch, and revalidates source hashes, scope, branch, sandbox and budget before confirmation. Ambiguous mutations are not blindly retried.
- Compact host checkpoints identify completed work and the next permitted milestone. One equivalent-read correction and one final-stage refusal batch are bounded separately; repeated proposals beyond those allowances stop safely. Primary-generation accounting persists across confirmation resumes, while the independent relay also counts condenser requests.
- `satelligence/controller/qualify_progress.py` launches only the reviewed sibling controller, kills its own child once after a durable receipt, and resumes the same invocation. It does not queue tasks, rewrite task records, reset budgets or operate Docker containers.

The new helpers do not broaden host command access. Existing filesystem/network isolation, resource limits, local-only inference, protected refs, exact edit scopes and the single-worker lock remain in force.

## Live progress qualification

| Check | Observed result |
|---|---|
| Task | `progress-condensation-v1` |
| Successful conversation | `e4461064-a04d-4fd7-ab70-f9c07851f741` |
| Controller / OpenHands terminal state | COMPLETE / FINISHED |
| Executed tool observations | 4; all four were authorized inspections |
| Durable inspection receipts | 4 |
| Actual condensation events | 2 |
| Intentional equivalent reread | 1 proposal rejected before execution |
| Research proposed after all milestones | 2 extra actions rejected together as one final-stage batch |
| Model usage | 7 primary generations + 2 condenser calls = 9 requests; 60,364 tokens |
| Actual interruption | Owned controller PID 55180 terminated; PID 59880 resumed |
| Resume invariants | Same conversation, attempt 2, original deadline and existing receipt prefix |
| Source changes / model worker after qualification | No source changes; worker stopped |

Condensation evidence links forgotten action/observation IDs to completed receipts and links later receipts to subsequent progress. The interruption harness checks the durable receipt prefix and unchanged task identity; the final state retains those results outside the conversation.

### Development failures and reconciliation

The probe has **two counted attempts**. Its first creation request returned HTTP 422 because Canvas requires condenser `max_size >= 20`, although the SDK-level condenser accepted the proposed value of 8. That attempt made no model request. The known rejection and subsequent 404 were reconciled explicitly; the next strategy used supported `max_size=20`, `max_tokens=7000`, and `keep_first=2` to trigger actual condensation within the unchanged local model context.

The second conversation completed its inspections and survived the deliberate process interruption, but then proposed more research after the host had already completed every milestone. The controller initially blocked. A bounded final-stage refusal was implemented and the operator reconciled the same conversation and budget. This further controller correction did not create another conversation or a new attempt. The resumed controller rejected the two pending actions and obtained the normal final handoff.

The live outcome therefore demonstrates persistent progress and safe rejection with supervised development corrections. It does not demonstrate that the original implementation completed this scenario unattended without intervention.

API validation diagnostics now retain only bounded, sanitized error location, type and message. Pydantic `input` objects can contain full request settings and credentials; those objects are not copied into diagnostic output.

## Preservation of the exhausted task

`npm12-bootstrap-v1` remains blocked with three attempts. Its original conversations, deadline, counters and relay budget were neither reset nor reused. Terminal blocked tasks now return without changing their stored result merely because the worker is stopped.

| Preserved item | SHA-256, unchanged across qualification |
|---|---|
| Original task's complete stored SQLite value | `ffc12123cd299cdee3ff2e077ea872f679946025b43c242cf12f07e8917b5a17` |
| Original relay state file | `c855ffe4e78fe2a66c4396d714c0b5d8926c09bfdb5ee0633cbb2627c9ab8afe` |

These are hashes of the original task value and relay file, respectively; the SQLite database itself legitimately changes as new tasks and evidence are recorded. Private evidence remains below `C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery`, including `controller\state\tasks.sqlite3` and `relay\satelligence-npm12-bootstrap-v1.json`. Full settings, secrets, conversations and raw logs remain outside Git.

## Coding release and acceptance outcome

The genuinely smaller task `npm-metadata-helper-v1` was released after the progress qualification, at the same source baseline with fresh reviewed hashes and actual sandbox attestation. Its own budget was 900 seconds, 16 relay admissions, 262,144 observed tokens and eight primary generations per conversation. This was not a fourth attempt of the exhausted bootstrap task. Both helper attempts retained deadline `1794713157.215336` (2026-11-15 03:25:57 UTC) and relay run `satelligence-npm-metadata-helper-v1`.

The host gates the sequence: inspect the two task files once, append focused tests, observe RED, append the pure helper, observe GREEN, complete required metadata, run the exact roadmap review sequence, and finish normally. The fixed command is `node --test --test-concurrency=1 --test-reporter=tap tests/npm-runtime.test.mjs`. RED must show the original controls passing and failures attributable to the missing helper, with implementation bytes unchanged. GREEN must pass the exact unchanged RED tests. Change-record test claims must match the external receipts.

Before a local commit, the controller stops the model worker, rechecks progress against the quiesced bytes, and starts the existing network-disabled verifier. It freezes the candidate and runs fixed validators, including an independent helper-contract oracle, while checking scope, protected refs and unchanged tested bytes. A normal handoff alone cannot authorize a commit. There is no automatic push, main merge or production deployment.

| Coding acceptance | Actual result |
|---|---|
| Development branch | `satelligence/npm-metadata-helper-v1`, still at `15dd5de8387507774f6471e4b34d108a492393dc` |
| Attempt 1 | `46006bd0-a272-423b-b117-8ef32437cb1e`; five genuine observations, one actual condensation |
| RED | Expected exit 1; 4 tests, 2 passed, 2 failed, 0 skipped, 0 cancelled; original source unchanged |
| GREEN | FAIL: exit 1; 4 tests, 3 passed, 1 failed, 0 skipped, 0 cancelled |
| Attempt 2 | `9608892d-d158-4e19-a571-44d76b44aed9`; two completed-inspection proposals, zero executed tools |
| Final task state | BLOCKED: `blocked_progress_repeated`; worker stopped |
| Completed Canvas usage | 8 requests, 77,741 observed tokens across both attempts |
| Relay budget | 9 reserved admissions of 16; reservation count is distinct from completed Canvas usage |
| Normal coding FINISHED handoff | NOT ACHIEVED |
| Final independent oracle, frozen-candidate validation and commit | NOT REACHED / NOT TESTED live |
| MTerm local commit / PR | None |

Attempt 1 appended tests against the nested shape `{npm: {version}}`, while the intended contract is the flat package-metadata shape `{name: 'npm', version}`. One supposedly invalid test object declared the same `version` key twice with the same value, making it semantically identical to a valid case. A pure helper could not satisfy both assertions. The implementation reached an actual failing GREEN run and the guard stopped it. RED verified a missing helper, not the semantic consistency of the new assertions; this is a remaining coding-quality gate.

RED action/observation: `15449ced-0816-4178-93e8-b2ac6033e183` / `189bffce-eaba-456b-bd0e-ab00422c17ad`. GREEN action/observation: `1eded810-be35-4f5a-9403-492f3d709c10` / `38447b7d-4b07-487d-95d8-fb5ef0bddc41`. The RED test bytes had SHA-256 `a67b3e30b7183b42346215c4b1210649d03b0458e25c3187de4c17d729f4a4fe`.

Before the materially different second strategy, the operator stopped the exact worker, checked owned-file hashes, archived the failed patch and complete before-state, and restored only this task's two generated files to baseline. The invalidated coding receipts remain in `superseded_progress`; the two baseline inspection receipts, global generation history, rejection count, original start/deadline and relay budget were retained. The amended strategy explicitly described the flat contract and the contradictory fixture. This was an audited intervention, not an unattended self-repair or a fresh budget.

Attempt 2 proposed the already completed source inspections again. Since an equivalent completed read had already been rejected during attempt 1, the persistent guard blocked these proposals before either executed. The repeat breaker was not cleared, and no third helper attempt was started. Unused nominal attempts do not override the repeated-action stop.

The final delivered prompt removes a contradictory original directive that still requested ordered inspections despite retained receipts. Historical condensation links also now survive reconciliation of a later conversation. Both fixes have deterministic regression coverage; their effect on a new live coding acceptance is **NOT TESTED**. No further model call was made to claim a pass after the repeated-action stop.

The helper's final complete SQLite task value is SHA-256 `421edef276d3d89b15f302cf8a326d50b13aa787260e7ca1b7d2311b62078b2f`. Final independent read-only review found no staged files, untracked entries or source-content changes in the task clone. Source and tests equal their baseline hashes `5e3566bc7c160816b855d860b675ea9752a52de302e125b727c3d199258b4dca` and `09a1a191a7b38dc7435f5d0b323398b5f2d1e519528d06e212cb0ad91b8915a3`. Package files, both lockfiles, handoff, roadmap review/progress and capability register also match HEAD. Windows Git reports only the existing launcher executable-bit discrepancy; its bytes match HEAD. No file-mode change was staged.

**Satelligence remains NOT READY for unattended coding.** The next MTerm scope remains this pure metadata helper, with no post-create wiring. Before another separately authorized release, validate a consistent flat-contract fixture and qualify the revised checkpoint behavior. Do not reset or re-enqueue either blocked task.

## Validation and limits

| Validation | Final observed status |
|---|---|
| Linux controller regression suite | PASS: 122 tests — 55 existing, 26 parser, 34 progress, 7 interruption-harness tests |
| First final Windows run | FAIL: 120 tests, 5 cleanup errors from open SQLite handles in the qualification harness/tests; preserved log |
| Corrected Windows regression run | PASS: 122 tests, 0 failures/errors; Python compilation also passed |
| Fresh actual isolation qualification | PASS; existing boundaries retained |
| Live progress / condensation / process interruption | PASS with the supervised corrections described above |
| Autonomous helper coding acceptance | BLOCKED: failed GREEN, then repeated completed inspections |
| Windows reboot and automatic startup recovery | NOT TESTED |
| Hard disk quota | NOT IMPLEMENTED; existing disk watchdog is monitoring, not a quota |

The earlier Phase 01 baseline remains historical evidence: 1,570 tests passed, zero failed and 12 skipped. This read-only progress probe did not rerun that full repository suite. The live coding-commit path remains unqualified until the separate helper acceptance actually reaches it.

The Windows cleanup failure revealed that a SQLite connection context manager ends a transaction but does not close its handle. The harness and tests now close handles explicitly. A separate review correction caps evidence reads themselves at 2 MiB plus one sentinel byte, preventing an unbounded allocation when a worker-owned file grows after `stat`. The regression suite exercises both cases. Path validation still does not prove resistance to hostile concurrent symlink/junction substitution; this remains a cooperative bounded pilot.

Private evidence paths below the recovery root include:

- `progress-condensation-v1-live/` and `progress-condensation-v1-attempt2-live/`: original failed qualification summaries and interruption/resumption receipts; retained without rewriting their FAIL results.
- `progress-condensation-v1-final-summary.json`: reconciled `PASS_AFTER_RECORDED_REPAIRS`; SHA-256 `4ea52036f9a53103ba352d17dcddff472b0c9ee88843cd10a28d72e789fa7112`.
- `npm-metadata-helper-v1-release.json`, `npm-metadata-helper-v1-attempt1-review/`, and `npm-metadata-helper-v1-repair2.task.json`: release, full failed patch/before-state, and reviewed second strategy.
- `npm-metadata-helper-v1-run.private.log`, `npm-metadata-helper-v1-ready-run.private.log`, and `npm-metadata-helper-v1-repair2.private.log`: API-readiness failure and both counted coding attempts.
- `controller-progress-final-tests.private.log`: initial Windows failure; SHA-256 `082e392712121a5ce3bb39af8dceb6f4190f36eeaa74ef4c28b02aae1a458519`.
- `controller-progress-final-v2-tests.private.log`: 122 passing Windows tests; SHA-256 `650de1ad0d7b234fc06e177a8c50b00792dd302cf590c93ced1694951ecf348b`.

Fresh actual host attestation passed immediately before the second helper strategy at `20261115T032024Z-3cf7d183`. The worker subsequently exited normally at `2026-11-15T03:21:07.274400241Z`; the legacy Canvas remains running. Infrastructure tests and documentation work did not restart the worker.

## Startup, recovery and rollback

Use the existing `satelligence/README.md` startup procedure and exact isolated Compose deployment, then obtain fresh attestation before a newly released task. Inspect controller status first. Resume an interrupted nonterminal task against the same host state directory and relay record; retain its conversation, deadline, attempt count and receipts. Never enqueue or resume the exhausted original bootstrap task.

Keep the worker stopped while changing controller code. Revert reviewed code on the infrastructure development branch if needed, but retain the task database, private before-images, conversation volume, relay state and evidence. Do not run an older controller against a progress-gated task: it does not implement the new approval/progress contract. An ambiguous approval or verification state requires explicit evidence reconciliation, not deletion of rows or a budget reset.

Delivery stays on `satelligence/recovery-20261114` and the existing [draft PR #1](https://github.com/MulattoTech/MTech-LocalAI/pull/1). The implementation commit and verified pushed head are recorded in the [delivery receipt](DELIVERY-2026-11-15.md) and PR; main is not merged. This report intentionally retains `ready_for_unattended_coding: false`.
