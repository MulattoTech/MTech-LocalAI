# Satelligence engineering checkpoint — live qualification plan

**November 20, 2026 (America/Chicago), SAT-B01c.** This iteration prepares a
bounded live qualification plan. It changes documentation and plan data only.
It does not activate Satelligence, load a model, submit inference, inspect
private settings/conversation content, or complete live acceptance.

## Publication and execution identities

| Role | Exact identity |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Plan branch | `satelligence/supervised-qualification-plan-20261120` |
| Published parent / executable source | `8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0` |
| Parent tree | `47bb3fa79e97b5eedd834f38c29de2cfe1e05fcf` |
| Plan Windows checkout | `C:\Tools\Dev\MTech-LocalAI-Qualification-20261120` |
| Exact future execution checkout | `C:\Tools\Dev\MTech-LocalAI-Verification-20261120` |
| Supervised MTerm checkout | `C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI` |
| Supervised MTerm baseline | clean `main` at `15dd5de8387507774f6471e4b34d108a492393dc` |

The focused draft targets `satelligence/supervised-verification-20261120`
(PR #6). The plan's exact published HEAD/tree, PR and observed CI state are
recorded after publication in [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2).
Scratch snapshot commits are not published source identity.

Main remains `6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463`; recovery remains
`e8e552c2a9f424eda4f6cee58b185704aa01529b`. Existing PRs #1, #3, #4, #5 and #6
were read back as open drafts with no merge. Publication of this plan does
not move the executable-source pin or retarget desktop shortcuts.

## Deliverables and exact task

- [Operational runbook](../agent-canvas/LIVE-QUALIFICATION.md): release gates,
  phase ordering, exact future launch path, ownership-sensitive abort/cleanup,
  evidence and separate outcomes.
- [Machine-readable plan](../agent-canvas/qualification-plan.json): immutable
  execution/source/task identities, eleven source fingerprints and four MTerm
  file fingerprints, proposed settings, finite ceilings and unresolved gates.
  It is plan data; no runner or admission authority consumes it.
- [Read-only qualification prompt](../agent-canvas/prompts/SUPERVISED_QUALIFICATION_READONLY.md):
  three exact bounded terminal reads, plus one optional verification read.
  Each action needs its own manual approval.

The proposed task reads `AGENTS.md` and `docs/OWNER_AUTHORIZATION.md`,
emits README lines 80–90, checks that `docs/TESTING.md` is a regular non-symlink
file without reading its contents, and proposes making the existing testing
reference clickable. The host independently checks the exact proposal and an
unchanged checkout. No edit, Git operation, test, install, external request,
commit, publication or roadmap credit is allowed to the model.

A README-only write was considered and rejected from this small probe because
the pinned MTerm contributor policy has no documented exemption from its
provenance, handoff and roadmap review requirements. The read-only proposal
does not claim that the broader prerequisites for a future edit were satisfied.

## Budgets and acceptance boundaries

| Budget | Proposed ceiling and qualification |
| --- | --- |
| Attempts / conversations | One each; no automatic task retry |
| Agent steps | Eight cumulative operator-counted steps across all continuations |
| Inference requests | Ten total, including retries, fallbacks and auxiliary calls |
| Response output | 4,096 tokens per request; no aggregate generated-token claim |
| External actions / approvals | Four external read actions maximum, one exact action per approval; six approvals overall including any Finish/control approval |
| Live window | Twenty minutes total; active work stops by fifteen minutes, reserving five for cleanup |
| Model profile | Existing local model/quantization, 24,576 context, parallel one; no substitute or download |

These are proposed supervised ceilings. Cumulative step definitions, request
observability, interruption and installed profile controls are not qualified.
The source's 120-second readiness polling budget does not bound every native
command or the whole run. The optional fourth read is subordinate to all
cumulative ceilings, including the steps required to finish the report.

The examined SDK resets its internal iteration counter for each run/approval
continuation. A setting of eight iterations is therefore not a conversation-wide
eight-step guarantee. Zero ordinary retries also does not prove one underlying
request because fallback paths exist. The plan requires an independently
qualified cumulative ledger before the first request.

A future successful outcome is `READONLY_SUPERVISED_PROBE_PASS` only after
actual request/action evidence, exact proposal, passive same-conversation
reopening, unchanged source and confirmed captured-identity cleanup. Unresolved
pre-start state yields `BLOCKED_PRESTART`; uncertainty after activation requires
an abort and a truthful cleanup disposition, including `CLEANUP_UNCONFIRMED` when needed.
This first probe does not qualify source editing, full SAT-B01, MCP integration,
fresh hardened isolation or Gate 3.

## Material source findings and unresolved release gates

The runbook links immutable public sources for Canvas commit
`5095273deaddd77b3cf4ab252d6bdea3ec03ff6c`, SDK commit
`504a88cab0fb48ee5226238ad7b8f1d865fa84a8` and automation commit
`1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e`. Build defaults identify SDK 1.62.0
and automation 1.32.1, but installed component versions and state remain
unattested. These findings define prerequisites, not a live audit result.

1. **Pre-start persisted state:** Canvas launches its automation service before
   the UI can be inspected. The examined scheduler/dispatcher start immediately;
   a manual PENDING run can execute under a disabled automation definition.
   Git-sync/stream configuration, database migrations and watchdog retention
   also matter. Zero enabled definitions alone is insufficient.
2. **Conversation preservation:** Startup can hydrate saved RUNNING conversations
   and mark them interrupted/error; this is not the same as automatically
   resuming model inference. Pending-action absence requires event-association
   evidence, not a single status field. A qualified offline collector must
   account for recovery and maintenance effects before any Start.
3. **Actual confirmations:** `confirmation_mode=true` plus the LLM security
   analyzer can produce risk-based confirmation. The probe requires an effective
   all-action policy and actual per-action pauses; the Boolean alone is no proof.
4. **Request accounting and passive recovery:** Per-run iteration settings,
   ordinary retry flags and reopening a browser are insufficient evidence.
   Supported no-run conversation creation, cumulative all-request accounting,
   and passive reattachment must be qualified before the respective actions.
5. **Cleanup ownership:** The tracked Stop script checks Compose exit success
   without a captured-ID stopped readback. `local_ai.py stop` unloads every
   matching model-path instance. The plan requires stopped readback of the captured
   owned container and a qualified exact-instance unload. Official LM Studio
   documentation describes `POST /api/v1/models/unload` with `instance_id`;
   installed support, identity and absence readback remain prerequisites.
6. **Resources and native model contract:** Obtain a fresh available GPU/workload
   window and concrete authorization. No preloaded LLM may be displaced.
   Native model alias/context/parallel fields must match; missing native
   `parallel` reporting still blocks managed startup.

No offline collector or request observer was implemented in this planning
iteration. No state was marked safe based on file absence, a stale report, a
closed UI, a disabled-definition flag or an assumed default.

## Read-only preservation and document validation

At `2026-11-20T07:01:39.284102+00:00` (01:01:39 CST), the fresh Windows
baseline matched the prior checkpoint:

- All 32 protected files: controller database, ownership lock and thirty relay
  files, compared by SHA-256 without printing their contents.
- Four captured containers: Canvas, relay and ingress remained stopped with
  exit 255; the hardened worker remained stopped with exit 0.
- Nine existing checkouts retained their exact HEAD, branch and status. The
  primary checkout's two untracked entries and MTerm fleet's twelve dirty
  entries remained intact.
- All fifteen B01b published working files matched their recorded hashes.
  A separate read recorded eleven execution/configuration hashes and four
  MTerm file hashes. The README target line was unique at line 85, and the
  proposed replacement's hash was computed in memory without a file edit.

The final preservation read at `2026-11-20T07:16:54.867986+00:00` (01:16:54 CST)
again confirmed all **32 protected-file hashes**, **four stopped container
records**, and **nine existing checkout HEAD/branch/status records** unchanged.
The eight completed guide/plan/prompt files transferred to the new Windows
worktree matched their reviewed working-byte hashes. The final checkpoint and
acceptance record are checked again with the complete publication manifest.

Document validation at `2026-11-20T07:17:59.344777+00:00` confirmed valid plan JSON,
all **33 prior acceptance entries** unchanged (34 total after this entry),
**eleven execution-source Git blob hashes**, and **103 existing local Markdown
targets**. All **four fixed Python read-command bodies parsed** without being
executed. Staged/working whitespace checks passed. The first link scan counted
Markdown inside fenced proposed-diff examples as document links; the collector
was corrected to exclude code fences, with no product/link change to obtain a
pass.

Independent source/plan and documentation/policy reviews approved the exact
core artifacts:

| Artifact | Reviewed SHA-256 |
| --- | --- |
| `agent-canvas/LIVE-QUALIFICATION.md` | `24cd73e57c2db837e090d075229a1ab563a3a62e05fc7dcb3c853ba63833da21` |
| `agent-canvas/qualification-plan.json` | `91e795958189e0fef90c5a8352f072ce4ce6c3fc5ce9031734c03a1c7404894a` |
| `agent-canvas/prompts/SUPERVISED_QUALIFICATION_READONLY.md` | `705122d6d43769c89a25bf0f4daa6120ddec44a51685d2122437b2e234bdf8bd` |

Private receipt hashes:

- Document validation: `d89b2704838a09500c73ecc877d77bf5cf67ccbdab73506d7353bbe28db05ef2`.
- Post-plan preservation: `f57eecde26508ae87f74a5ebada6a89787430b319fffc93a3770c6aa47a1281f`.

No production code/configuration changed, no new tests were written, and no
production suite was rerun for this documentation/data iteration. B01b's tests
remain historical evidence. No application endpoint, container exec, live
browser or inference was used. GitHub CI is reported separately after
publication; these local checks do not establish a hosted CI pass.

## Next engineering task

**SAT-B01d: implement and independently qualify read-only offline admission
evidence.** Match installed startup code and schemas, design bounded exact-file
reads with coherent SQLite sidecars, and emit only whitelisted aggregate,
status and profile fields. Handle pending manual jobs, effective Git-sync/stream
settings, expiry/recovery candidates and action associations explicitly.
Reject unknown schemas and incoherent/missing evidence.

Docker's stopped-container copy support is a possible primitive, not a
qualified collector. A directory tar can transport private bodies even when a
later filter discards them; it must not be described as metadata-only access.
Do not boot, run migrations, change settings or clear jobs to obtain a pass.
Request/step accounting and exact-instance cleanup also need qualification
before proposing a live release.

Gate 0/1 remain historical records. Gate 2 retains its historical independent
read-only continuity acceptance. The original Gate 3 task remains
`blocked_isolation`, and `ready_for_unattended_coding=false`.
All prior acceptance-summary entries are preserved; full SAT-B01 remains pending.
