# Satelligence engineering checkpoint — November 19, 2026

**Iteration: source repair, deterministic verification, and live read-only reconciliation.**
User-facing date: America/Chicago. Saved-state inspection completed at
`2026-11-20T05:25:32Z` (November 19, 23:25:32 CST).
The canonical continuation tracker is [GitHub issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2).
It records the verified delivery commit and focused PR after publication;
the source hashes below identify the exact reviewed and tested code.

## Repository and preserved work

| Item | Verified value |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Main HEAD | `6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463` |
| Recovery branch | `satelligence/recovery-20261114` |
| Recovery HEAD / implementation parent | `e8e552c2a9f424eda4f6cee58b185704aa01529b` |
| Development branch | `satelligence/readonly-status-20261119` |
| Development worktree | `C:\Tools\Dev\MTech-LocalAI-Status-20261119` |
| Recovery PR | [#1](https://github.com/MulattoTech/MTech-LocalAI/pull/1), open, draft, unmerged; explicit no-merge restriction retained |
| CI on recovery HEAD | No commit statuses, check runs, or Actions runs; not a CI pass |

The recovery checkout was clean. The primary checkout still had the two
untracked entries `agent-canvas/Configure-Qwen-Agent.ps1` and
`agent-canvas/scripts/`; both were preserved. The separate MTerm fleet worktree
still contained 12 modified/untracked files and was not edited. The dedicated
MTerm salvage checkout was clean at local commit
`6df495494a6f7b3ef6cfec5093f9d3344e86b9e7`.

The supplied handoff ZIP was read as reference only: all 14 files inspected,
ZIP CRC valid, all 13 manifest checksums matched. Its separate referenced MTerm
source-evidence ZIP was not supplied in that attachment and was not inspected
in this iteration. No claim is made about that separate package's contents.

## What changed

The original controller CLI entered `single_worker()` and initialized writable
`Store` state before dispatching `status`. A mistyped state path created a
directory, lock and database and then reported an empty queue. Inspection also
competed with a running controller for its ownership lock.

The repair dispatches `status` before either writer interface. It opens the
existing database using an escaped SQLite `mode=ro` URI and `query_only`, reads
one ordered committed snapshot, closes the connection, and preserves the JSON
summary contract. It does not create missing state, initialize or migrate
schema, contact Docker/Canvas, resume tasks, or acquire the controller lock.
Missing, corrupt, incompatible or malformed state returns bounded JSON errors
and no partial summary. Mutating command paths retain their existing locking.

Fifteen regression tests cover those behaviors, including a real held ownership
lock, committed WAL updates with a concurrent uncommitted writer, terminal task
and evidence preservation, and URI-reserved/non-ASCII paths. An independent
reviewer approved the final controller and corrected Windows lock fixture.

Documentation now distinguishes current observations from historical delivery,
records the later host-salvaged MTerm commit accurately, and provides the
[ordered backlog](ENGINEERING-BACKLOG.md). Historical acceptance records retain
their dates and scope; a new reconciliation entry in `acceptance-summary.json`
points here without promoting any autonomy gate.

## Verification and failures

From `satelligence/controller`:

```text
python -B -m unittest -v test_status
python -B -m unittest discover -v -p 'test_*.py'
```

| Check | Result |
| --- | --- |
| New regressions against original source | RED: 15 tests, 20 failure entries including subtests, exit 1 |
| Final Windows controller suite | 216 passed; no failures, errors or skips; exit 0; 19.426 seconds |
| Final Linux controller suite | 216 passed; no failures, errors or skips; exit 0; 6.895 seconds |
| Independent focused status review | 15 passed; corrected lock fixture separately reviewed and exercised |
| Python syntax | 36 source files compiled in memory on Windows, without executing them |
| PowerShell syntax | All 7 tracked scripts parsed; zero errors; PowerShell 7.6.10 |
| Diff whitespace | `git diff --check` passed |
| Real saved-state status | Exit 0, ten tasks reported; existing protected files preserved |

Windows used Python 3.12.10 / Node 27.0.0 alpha; the Linux development test
environment used Python 3.12.14 / Node 24.22.3. The Linux run was deterministic
development validation, not a fresh pinned-worker sandbox qualification.

Two pre-acceptance Windows runs failed with one fixture error: hashing the lock
file while Windows held its mandatory byte-range lock. The second run still had
the original fixture because its replacement had failed to transfer. Neither
run passed. The corrected fixture avoids reading the locked byte, requires a
second native lock acquisition to fail while held, verifies status succeeds,
and checks all bytes plus reacquisition after release. No production locking
was changed and no test was skipped or relaxed.

Final SHA-256 receipts:

| Artifact | SHA-256 |
| --- | --- |
| `controller/satelligence_controller.py` | `647e096fdc3bdf320ab4339aa1bf4eb9871e0dac0b7fbeabe37fe7606e769a66` |
| `controller/test_status.py` | `4f90b21b8549f43cb8d38e6fd5d35fc0cbddb89514226a6c9906a4c549e79c2a` |
| Final Windows controller log | `3fcdcac50670dfb61440eb66b5ae99642ce07be258681889a6f55d12a562b5c3` |
| Final Linux controller log | `d6a161cdc8126b20fc7957b0e09335f22ec2d1f555f92cf2cf597d52743acdc5` |
| Original RED log | `1e67a9e69dcb4b9c8a25cc11ea215c6537a46dd170af93c0c5e0ab7f345aa047` |

Windows validation and the private preservation receipt are under this
development worktree's ignored `.state/status-validation-20261119/` directory.
Raw controller state, conversations, credentials and relay contents are not
included in Git.

## Live state and acceptance

| Component / capability | Observation or accepted scope |
| --- | --- |
| LM Studio API, `127.0.0.1:1234` | Connection refused; loaded-model state and fresh inference readiness unverified |
| Supervised Canvas, `127.0.0.1:18330` | Connection refused; `mtech-qwen-agent-canvas` stopped, exit 255 |
| Hardened management, `127.0.0.1:18331` | Connection refused; ingress and inference relay stopped, exit 255 |
| Model worker | `satelligence-worker` stopped, exit 0 |
| Gates 0–1 | Historical configuration/isolation foundation; no new runtime attestation |
| Gate 2 | Historical independent bounded read-only continuity PASS retained; saved qualification task still complete |
| Gate 3 | Original pilot still `blocked_isolation`, one attempt; complete automatic coding/verification/commit loop not accepted |
| Direct model-driven MCP | Not freshly verified in this iteration |
| Unattended coding | `ready_for_unattended_coding=false` |

The saved database contains two completed qualification tasks and eight blocked
tasks. These are historical task outcomes, not a project completion percentage.
The main database and controller lock retained their SHA-256 values, and all
30 existing relay files were byte-identical before and after status inspection.
SQLite created `tasks.sqlite3-wal` and `tasks.sqlite3-shm` coordination files;
these were retained. Read-only status guarantees no authoritative task/schema/
budget writes, not an invariant directory listing or unchanged live sidecars.

This iteration ran no model inference, loaded no model, started no services,
requeued no tasks, and made no main merge or deployment. The stopped components
use on-demand startup; their stopped state alone does not establish a crash
cause or startup defect. Historical model, context and one-slot settings were
not changed.

## Next continuation

Read issue #2, verify the published branch HEAD and local worktree cleanliness,
then take **SAT-A02: bounded runtime readiness diagnostics**. Reuse the existing
launcher/verification interfaces; report refusal, timeout, malformed responses,
and component readiness separately without loading the model or starting a
worker. Keep actual inference and a new distinct Gate 3 pilot as separately
scoped workload acceptance steps. Keep PR #1 draft and unmerged.
