# Satelligence engineering checkpoint — runtime diagnostics

**November 19, 2026 (America/Chicago). SAT-A02 is implemented, independently
reviewed and verified; integration remains pending.**

The live observation window began at `2026-11-20T05:46:56.278663+00:00`
(November 19, 23:46:56 CST). Publication receipts, including the exact commit
and focused PR, are recorded in [GitHub issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2).
The [prior checkpoint](ENGINEERING-CHECKPOINT-2026-11-19.md) remains the
historical SAT-A01 controller-status record.

## Repository and scope

| Item | Value |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Development branch | `satelligence/runtime-readiness-20261119` |
| Worktree | `C:\Tools\Dev\MTech-LocalAI-Readiness-20261119` |
| Published implementation parent | `6dabe31c665aa954134e6f664d11322a4e8f9305` |
| Main HEAD | `6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463` |
| Recovery HEAD | `e8e552c2a9f424eda4f6cee58b185704aa01529b` |
| Parent status change | [Draft PR #3](https://github.com/MulattoTech/MTech-LocalAI/pull/3), unmerged |
| Recovery restriction | [PR #1](https://github.com/MulattoTech/MTech-LocalAI/pull/1) remains draft and unmerged |

The isolated worktree began clean at the published SAT-A01 commit. Existing
primary-checkout untracked files, the recovery/status checkouts, the separate
MTerm salvage commit, and all 12 dirty MTerm fleet entries were preserved.
No launcher, model configuration, controller, relay, isolation code or existing
task record was changed by this iteration.

## Delivered diagnostic

```powershell
python -B satelligence/runtime_status.py
python -B satelligence/runtime_status.py --json
```

The standalone standard-library CLI reads the bounded tracked deployment
configuration and performs five fixed unauthenticated loopback GETs. It never
imports a launcher or the controller. It separates native LM Studio model
inventory/loaded-instance evidence, the supervised HTML route, and server
health/startup signals. The [operator guide](RUNTIME-STATUS.md) specifies the
schema, endpoints, outcome meanings, safe next steps and primary API references.

The default network deadlines are two seconds per probe and ten seconds across
the collection, with finite positive options capped at five and thirty seconds.
Every underlying socket read observes the absolute monotonic deadline, including
headers and chunk trailers. Accepted limits are 128 KiB of wire data, 64 KiB of
transfer-decoded body and 16 KiB of configuration, with one overflow sentinel
byte where needed. There are no retries, redirects, inherited proxies,
credential discovery, subprocesses, model loads, inference requests or state
writes. Ordinary server access logs may record a GET.

Model-loaded evidence requires the configured model key, LLM type and instance
alias together. Catalog-only responses cannot prove loading. Missing instance
context or parallel settings remain unknown; model capability limits and
historical defaults are not substituted. Errors do not print response bodies,
headers, redirect targets, private model metadata or raw exception text.

Exit 0 means a report was produced, including unavailable components. A valid
HTTP 503 initialization response is an understood observation, not readiness.
Inference, browser flow, sandbox isolation and autonomous coding always remain
`NOT_TESTED` in this diagnostic. HTTP signals do not attest service identity.

## Verification and corrections

Run from the repository root:

```text
python -B -m unittest discover -s satelligence -p test_runtime_status.py -v
```

| Check | Result |
| --- | --- |
| Windows final fixture suite | 28/28 passed, no failures/errors/skips, exit 0; 3.310 seconds |
| Linux final fixture suite | 28/28 passed, no failures/errors/skips, exit 0; 3.877 seconds |
| Independent review | Approved exact source/test hashes; independent 28/28 pass and additional real-socket malformed-input cases |
| Python syntax | All 38 source files compiled in memory on Windows and Linux, without execution or bytecode writes |
| PowerShell syntax | All 7 tracked scripts parsed, zero errors; PowerShell 7.6.10 |
| Live diagnostic | Exit 0; all five probes attempted; 10,000 ms collection, 10.092 seconds including process overhead |
| Preservation | All 32 protected files byte-identical; four container state records unchanged |

Windows used Python 3.12.10 and Linux used Python 3.12.14. These are host
diagnostic fixtures, not a pinned worker sandbox qualification. The narrow
`HTTPResponse` chunk hooks depend on Python 3.12 behavior and should be
requalified when that runtime changes. The previous iteration's 216 controller
tests remain historical SAT-A01 evidence; this standalone addition does not
relabel them as a fresh run.

Fixtures exercise real socket refusal, stalled responses, continuously
progressing headers/bodies, shared-budget exhaustion, redirect/proxy traps,
authentication failures, malformed/truncated/oversized framing and JSON,
identity collisions, missing instance configuration, and forbidden side
effects. Independent timing probes stopped progressing data at about 0.151
seconds against a 0.150-second deadline. Deadlines bound network waits;
scheduling and process/configuration/output overhead are not hard real-time
guarantees.

The first 25 fixtures passed, but review identified additional acceptance gaps.
Three new regression tests produced eight failure entries including subtests:
overflowing JSON exponents, disagreement between normalized Transfer-Encoding
and the standard parser, and incomplete/invalid chunk boundaries. The final
implementation rejects nonfinite floats, requires framing agreement, and
validates plain chunk sizes, CRLF separators and complete trailers. Chunk
extensions and compressed bodies are unsupported and rejected. All 28 final
tests passed on both platforms; no test was skipped or weakened.

| Artifact | SHA-256 |
| --- | --- |
| `runtime_status.py` | `05ac90a5b63fd55b7c77fdd3e80a5357c44c0c38899ffb7d4812a3edc3919725` |
| `test_runtime_status.py` | `e767587232ca79844fd87ac96fa49739c17a27a72dca68589820955761f52d94` |
| Final Windows fixture log | `7081fe995daafb9a6a56512939b964348f88329b602f2c9e46009f886605bba7` |
| Final Linux fixture log | `d1b10fd1a33175d38d338f4a73ca34293e138b25d558c2526184644f7737a579` |
| Regression RED log | `193801784cc060e16d1c70aa90056a11ed6c1fff6d8514e06e9ee97bc46a4ee7` |
| Live JSON report | `b9b2bf77745e31ed8bbdb830297ef5ece6ad65f150da626742c90957097ab9b1` |

The RED run used source hash
`55584ccc7cf4b53b69adda5a6c94cb73d455361d31c3248303652dd24b50b96c`.
The exact final source/test bytes matched independently between the reviewed
Linux copy and the Windows worktree before testing or live probing. Evidence
is retained in the worktree's ignored `.state/readiness-validation-20261119/`;
raw private task state and conversations are not included in Git.

## Live observations and acceptance

| Probe | Outcome | Reported signal / model |
| --- | --- | --- |
| LM Studio `1234/api/v1/models` | Timeout | Unknown; loaded state, active context and parallelism unknown |
| Supervised Canvas `18330/canvas` | Timeout | Unknown; browser flow untested |
| Supervised readiness `18330/ready` | Timeout | Unknown |
| Hardened health `18331/health` | Timeout | Unknown |
| Hardened readiness `18331/ready` | Timeout | Unknown |

These five bounded timeouts are the actual diagnostic results. They are not
connection-refused classifications and do not prove that the model is unloaded.
All probes were attempted, so `collection` is `complete`; this is not a readiness
PASS. The ten-second shared budget shortened the last probe's available wait.

A separate Docker inspection confirmed that supervised Canvas, inference relay
and management ingress remained stopped with exit code 255, and the model worker
remained stopped with exit code 0. Their start/finish times and restart counts
were unchanged. A stopped on-demand service alone does not identify a crash
cause or establish a launcher defect.

The preserved files comprise the controller database, controller ownership lock
and 30 existing relay files. The diagnostic did not read these files; the host
verification hashed them separately before and after. Existing Gate 0/1 records
and historical independent Gate 2 continuity acceptance remain intact. The
original Gate 3 task remains `blocked_isolation`, with no new sandbox attestation,
model inference, task requeue, runtime startup, merge or deployment.
`ready_for_unattended_coding=false`.

## Next continuation

Take **SAT-B01: supervised workflow preflight**. First verify the published HEAD
and a clean isolated worktree. Inspect the on-demand launch/stop flow, exact
mount scope, model/alias/profile expectations and resource prerequisites without
starting it. A later bounded supervised workload needs its approved GPU window,
one explicit task, manual tool approvals and preserved conversations. Use this
diagnostic for observations; do not treat an HTTP success as workload acceptance.
Keep every historical blocked task terminal and keep PR #1 draft/unmerged.
