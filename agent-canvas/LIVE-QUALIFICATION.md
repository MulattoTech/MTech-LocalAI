# Bounded supervised qualification plan

**SAT-B01c, prepared November 20, 2026. Status: `PREPARED_NOT_RELEASED_FOR_EXECUTION`.**
This runbook prepares one supervised, local, read-only development review. It
does not authorize activation. No model was loaded, request generated, private
setting or conversation read, container started, or task performed while
preparing it. The companion [machine-readable plan](qualification-plan.json)
records the source hashes, proposed limits and unresolved release gates.

The intended result is a single **unapplied** README link proposal, followed by
browser reattachment to that same completed conversation and verified scoped
cleanup. Full source-editing acceptance, server-restart recovery and unattended
coding remain pending. The existing terminal Gate 3 task is preserved.

## 1. Pin the source, workspace and authority

| Item | Required identity |
| --- | --- |
| Executable repository | `MulattoTech/MTech-LocalAI` |
| Executable commit | `8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0` |
| Executable tree | `47bb3fa79e97b5eedd834f38c29de2cfe1e05fcf` |
| Executable Windows checkout | `C:\Tools\Dev\MTech-LocalAI-Verification-20261120` |
| Plan publication checkout | `C:\Tools\Dev\MTech-LocalAI-Qualification-20261120`; record its eventual published plan commit separately |
| Supervised repository | `MulattoTech/MTerm-CLI`, clean `main` at `15dd5de8387507774f6471e4b34d108a492393dc` |
| Supervised Windows workspace | `C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI` |
| Container workspace | `/projects/MTerm-CLI` |
| Dedicated Canvas | `mtech-qwen-agent-canvas`, with its full immutable container ID captured for this window |
| State volume | `mtech-qwen-agent-state`; preserve its contents and identity |
| UI | `http://127.0.0.1:18330/canvas` |
| Local inference | Native key `qwen3.8-27b`, unique instance `mtech-local`, OpenHands model `openai/mtech-local` |

The execution checkout must retain the exact commit, clean tracked/untracked
state and working-file hashes in the JSON plan. Git blob hashes and Windows
working hashes differ where line endings differ; both are recorded. Do not
rewrite files to force a match. The new runbook and prompt belong to the plan
publication branch; their publication does not change the executable pin.

An operator owns the live window, every external tool approval, evidence and
cleanup. An independent reviewer evaluates the receipts. The local model may
only perform the read/proposal task. The existing desktop shortcuts point to
older source and are not entry points for this plan. Do not use the primary
checkout, recovery branch, hardened worker or old blocked task as substitutes.

## 2. Release gates before activation

Preparation is complete only as a reviewable plan. Live release remains blocked
until the following evidence exists. A missing, incompatible or unknown value
does not count as a safe empty state.

| Gate | Evidence required | Current disposition |
| --- | --- | --- |
| R01 — identities and preservation | Fresh source/hash match; clean pinned MTerm workspace; reviewed image, mounts, volumes, ports and stopped container IDs; host preservation baseline | Recheck at the approved window |
| R02 — inert persisted startup | Qualified offline projection of automation, retention, integration and conversation state; no runnable or queued work, no background Git synchronization, and no unapproved startup recovery/pruning | Blocked; no private state has been inspected and no collector is qualified |
| R03 — actual conversation policy | A supported method to create one idle conversation with the proposed policy, then read back its effective local routing and **every-action** confirmation before sending a prompt | Blocked; defaults and a Boolean confirmation flag are insufficient |
| R04 — cumulative accounting | Defined, observable cumulative steps and all inference attempts, including hidden fallback calls; an interruption procedure that can be used before exceeding the approved allowance | Blocked; no accounting mechanism is qualified |
| R05 — resource and workload release | Explicit approval of this concrete plan/window; at least 8 GiB free host RAM; suitable fresh GPU headroom; no competing inference session and **no preloaded LLMs** | Pending a fresh approved window |
| R06 — loaded identity and profile | After the one authorized load, exact native key/type/unique instance; reported context 24,576 and parallel capacity 1; expected runtime/template preserved | Pending live readback; an absent `parallel` field remains a refusal |
| R07 — scoped cleanup | Installed support for releasing only one captured model instance, ownership of any API service started by the run, and a verified captured-ID stop/readback procedure | Blocked until the installed interface and evidence path are qualified |
| R08 — passive reattachment | Qualified evidence that opening the completed conversation only reads existing metadata/events, cannot trigger work, and has no unmatched pending action | Pending before recovery observation |

R01–R05 and R07 need a feasible, reviewed pre-start procedure before invoking
Start. R03's actual new-conversation readback and R06 occur after controlled
startup, before the first inference request. Failure at that point enters
cleanup; it does not permit a test prompt to discover whether the settings work.

No release is implied by a passing offline test, a previous stopped metadata
receipt, a model name in `/v1/models`, or a successful readiness response.

## 3. Qualify offline state reconciliation first

The pinned Canvas entrypoint starts its automation service as part of startup.
Public source shows scheduler, dispatcher, watchdog and Git-sync loops begin
before the service becomes available. A disabled automation definition can
still have a manually triggered **PENDING** run eligible for dispatch. The
watchdog can also prune expired integration events and old terminal/orphan
workspaces. Starting the UI to inspect these settings would already permit
those effects. See the immutable [entrypoint][canvas-entrypoint],
[automation app][automation-app], [dispatcher][automation-dispatcher],
[watchdog][automation-watchdog] and [Git-sync loop][automation-git-loop].

The following is a **specification for a separate, approved collector**, not a
collector implemented or run by this plan:

| Source-resolved location under `/home/openhands/.openhands` | Minimum private processing and safe projection |
| --- | --- |
| `settings.json` | Confirm the installed schema and project only allowed routing-match booleans, policy kinds, numeric limits, tool names and disabled auxiliary-model/skill settings. The referenced SDK schema is 7. Never emit API keys, prompts, unrestricted settings or opaque miscellaneous data. |
| `automation/automations.db` and every present `-wal`, `-shm`, `-journal` sidecar | Confirm installed package/schema/Alembic revision, then report aggregate eligibility counts. Require no enabled/due definitions and zero `PENDING`/`RUNNING` rows in `automation_runs`, including manual triggers. Validate definition state/deletion consistency. |
| `automation_git_sync_org_config` within that database | Evaluate the private override object only for effective configuration/enabled state and nonnegative interval. Require background Git synchronization inactive; omit repository locations, tokens and raw overrides. |
| `integration_events` within that database | Count expiration candidates from timestamps without reading or emitting event payloads. Require no unapproved startup-pruning candidates. |
| `workspaces/automation-runs/<UUID>` | Compare bounded directory metadata to terminal-run completion/orphan retention rules; no workspace-file contents. Require no unapproved retention candidates. |
| `agent-canvas/conversations/<uuidhex>/meta.json` and `base_state.json` | Project known execution status through a separately approved bounded read. These files may contain private data. Unknown or interrupted/running records block this clean pilot. Do not infer goal, pending-action or lease state from an unverified scalar. |
| Conversation event associations and separately qualified lease metadata | Pending actions are derived from unmatched action/observation events; goal state is event-derived too. Execution status alone cannot establish either. Qualify a narrow type/ID association and goal-state projection that omits bodies, and verify the lease source separately, or leave the checks blocked. |
| Effective installed configuration | Confirm stream-supervisor/integration activation is absent, no other background model consumer exists, and the installed package/startup semantics match the reviewed sources. Emit booleans or counts, not environment values. |

The SDK resolves settings through `OH_PERSISTENCE_DIR`; the pinned entrypoint
sets that base to `/home/openhands/.openhands`. Its [settings store][sdk-store]
defaults to `settings.json`. Profile loading can decrypt secrets and application
startup can migrate or rewrite data, so the collector must not import or run
the application's persistence code. The source references establish expected
paths and behavior; they do not attest to the private installed contents.

For automation, the reviewed sources are release 1.32.1 at commit
`1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e`. Local workspace retention defaults to
seven days and integration-event retention to fourteen days; actual effective
installed values and overrides must be reconciled. A zero runnable-job count
does not waive retention or Git-sync checks. Preserve affected evidence through
a separately reviewed remedy if needed; do not delete data or change settings
to make this plan pass.

The SDK source at `504a88cab0fb48ee5226238ad7b8f1d865fa84a8` loads lightweight
conversation catalog entries and hydrates persisted RUNNING entries on startup.
Its recovery path can mark stale execution interrupted/error and append recovery
events. This path is **not** evidence that every saved conversation automatically
runs inference. It still can change saved evidence, so unresolved interrupted
state blocks this pilot. See [conversation service][sdk-conversation-service]
and [event recovery][sdk-event-service].

Before any copy, establish the same stable stopped container ID, exact state
volume and absence of other writers sharing it. Use fixed allowlisted paths,
safe regular members, bounded total bytes/member count/time and a fresh private
destination. Docker documents [copying from a stopped container][docker-cp], but
the exact path/mount behavior still needs qualification. Copy the database and
all present sidecars as one stable set; query only that private coherent copy.
Do not ignore WAL, open/migrate/checkpoint the live database, or use `immutable`
as a way to overlook committed sidecar data. Any required recovery must be
confined to a disposable private copy under a separately reviewed procedure.

A directory tar stream can transport private bodies even when a projector
discards them. Do not call such access metadata-only. Conversation enumeration,
strict byte limits and pending-action projection remain collector design gates.
No key files, `secrets.json`, bulk conversation/event exports, app settings
backups or model binaries enter Git or tool output. Failure stays blocked;
there is no startup or container-exec fallback for offline inspection.

## 4. Proposed limits and effective policy

These are **operator-supervised ceilings requiring qualification**, not new
runtime enforcement implemented by this document. Record the exact plan revision
and all accepted values before releasing the window.

| Quantity | Proposed ceiling or requirement |
| --- | --- |
| Task attempts / conversations | One / one; no automatic retry or replacement conversation |
| Inference concurrency | One slot, native reported `parallel=1` |
| Cumulative agent work | Eight observed agent steps across the entire task, with a qualified step definition and ledger |
| All inference attempts | Ten total, including retries, condensation, analyzer/classifier calls and other fallback requests |
| Per-request output | 4,096 tokens; confirm the actual outgoing setting and observed usage |
| Input/native context | 24,576, preserving the tracked model/runtime/template/quantization |
| External reads | Three planned, at most one optional verification read; failures consume their allowance |
| All manual tool approvals | At most six, including any interface Finish/control action requiring approval; this does not expand the four-read allowlist |
| Active window | 15 minutes from the first activation action; includes startup, checking, task and browser reattachment |
| Cleanup reserve | Five additional minutes; 20 minutes overall is an operator deadline, not a certified hard process lifetime |
| Task retries / regeneration | Zero; a new attempt requires a separately reviewed release |

The SDK's `max_iterations=8` is a **per-run** guard. Its local execution loop
resets the iteration counter when a run/confirmation continuation begins.
Waiting for confirmation returns before the normal limit check. It cannot be
reported as a cumulative eight-step bound for this conversation. The separate
cumulative counter in R04 must cover all continuations. See the pinned
[local conversation loop][sdk-local-conversation].

Likewise, zero configured retries does not prove there are no extra model calls.
The LLM implementation has conditional cache/key-refresh fallbacks outside that
normal retry allowance. A condenser or an LLM risk analyzer can also consume
requests. There is no certified aggregate generated-token ceiling; do not
multiply iterations by output tokens and report the result as measured usage.
Missing, delayed or ambiguous request/step accounting blocks release. See the
pinned [LLM implementation][sdk-llm].

Proposed **new-conversation-only** settings are: local model/base URL, chat API,
24,576 input / 4,096 output, zero configured retries, concurrency one,
condenser disabled, classifier/switch tool disabled, no LLM security analyzer,
terminal tool only, no user/public/project skills, no memory, and an effective
`AlwaysConfirm` policy. These overrides have not been applied or qualified.
Do not PATCH global defaults, run `apply_profile.py`, or alter existing
conversations to obtain them. If the supported interface cannot create and
read back this idle configuration without inference, leave R03/R04 blocked.

The distinction between confirmation settings matters: in the pinned SDK,
`confirmation_mode=true` with analyzer `llm` selects `ConfirmRisky`; every-action
confirmation requires the effective `AlwaysConfirm` policy. Check the actual
new conversation, not just a saved Boolean or Compose environment. Disabling
the LLM analyzer here is proposed only together with mandatory approval of
every action and no expansion of tool authority. See [settings mapping][sdk-settings]
and [confirmation policies][sdk-confirmation].

The existing scripts bound selected operations, not the complete run. Start's
readiness phase has a 120-second monotonic budget with a configured per-request
timeout of at most three seconds. Verify configures three seconds for its one
readiness request and eight seconds for other host GETs. Normal cancellation
and scheduling overhead applies. Its in-container curl uses three/eight-second connect/total
limits. Python's model-load call has a 240-second subprocess timeout, while its
cold-start retry loop, individual API calls and GUI process have different
lifetime behavior. Docker/Git/native command execution has no new whole-program
deadline. Terminating a launcher alone does not prove the model, container or
server stopped. At a ceiling, stop granting actions and begin captured-identity
cleanup. If cleanup cannot be confirmed, record `CLEANUP_UNCONFIRMED` visibly.

## 5. Execute only in the separately approved live window

### P0 — Finish release preparation without startup

Record the concrete operator approval, source and plan commits, evidence
directory, resource window, cleanup method and all resolved pre-start gates.
Capture source/workspace hashes, HEAD/index/worktree state, baseline loaded-model
inventory, API ownership, container IDs/configuration and protected-state hashes.
Use host Git with optional locks and filesystem monitoring disabled. Qualify a
complete scoped workspace-preservation manifest; checking only the four prompt
input hashes is insufficient to prove that no other file changed.

This pilot requires no loaded LLM and no competing session before it begins.
The production launcher can reuse a correctly loaded instance, but this plan
deliberately avoids claiming ownership of a pre-existing instance. If an API
is unavailable, do not convert that into proof of an unloaded model. Obtain
an installed, qualified non-loading inventory observation or remain blocked.

### P1 — Start once, then reconcile the running state without inference

After P0 release, use the exact pinned entry point, without `-OpenBrowser`:

```powershell
pwsh -NoProfile -File 'C:\Tools\Dev\MTech-LocalAI-Verification-20261120\agent-canvas\Start-Qwen-Agent.ps1'
```

This action can open LM Studio, start its local API, load the model and start
Canvas. It also writes normal launcher/application state. It is not a read-only
operation. Start validates desired Compose and the existing stopped runtime or
state volume first, invokes the managed Python launcher once, then uses
`docker compose ... up -d --no-build --pull never`. It captures and guards the
running container and waits for `/ready`.

Record native exit/output, the captured Canvas ID and the **newly owned** loaded
instance identity. Obtain native inventory readback for R06; key/type/alias,
context and parallel values must be present and exact. Preserve model binary,
native template, quantization, Vulkan runtime and tracked load parameters.
Do not infer active engine version from the manifest alone.

Run the scoped verifier once after startup:

```powershell
pwsh -NoProfile -File 'C:\Tools\Dev\MTech-LocalAI-Verification-20261120\agent-canvas\Verify-Qwen-Agent.ps1'
```

It checks runtime metadata before captured-ID container operations, then exact
Git root/status, local inventory routes, HTML and initialization. Require exit
zero and `SUPERVISED_PROMPT_STUDIO_VERIFICATION_PASS`. This is route/configuration
evidence. `/v1/models` is not loaded-instance proof; `/ready` is not inference
proof. Browser rendering and conversation policy are separate observations.

Only then open `http://127.0.0.1:18330/canvas`. Do not select Run/Resume or approve
an old action. Using the prequalified method, create the one new idle
conversation, read back its exact workspace, routing and policy, record its ID,
and arm the qualified request/step ledger before submitting anything. Any
unexpected old work, missing setting, accounting gap or model mismatch aborts
to P4. Do not fix profiles, reload the model or retry Start within this attempt.

Start's special cleanup applies only to a post-up runtime-guard rejection and
uses its captured owned ID. Other failures, including readiness or post-load
readback failure, can leave the model resident or Canvas running. Inspect and
clean up explicitly regardless of the exit code.

### P2 — One supervised read-only proposal

Submit the exact published [qualification prompt](prompts/SUPERVISED_QUALIFICATION_READONLY.md)
once, together with the nonsecret fresh preflight receipt it requires. Retain
its hash in the evidence. Follow its exact terminal-only bounded read commands;
do not improvise commands from repository guidance.

The three planned approvals read `AGENTS.md`, read
`docs/OWNER_AUTHORIZATION.md`, then bounded-read README, emit only lines 80–90
and check only the
regular/non-symlink link-target metadata of `docs/TESTING.md`. The prompt permits
one optional bounded README read emitting only line 85. The separate guidance
reads fit the configured per-message allowance; truncated output causes a
block, never a claimed full read. Any exact command not covered by the prompt,
write, network request, test, package action, Git command or extra path is denied.

Review each proposed external action and its full arguments before approving
it. Approve exactly one reviewed action at a time; reject a pending multi-action
batch. The fixed compound reads inside one approved prompt command remain one
external action with every contained read explicitly allowlisted. Count failed
actions as well as successful ones. A Finish control can return
the handoff but cannot grant another filesystem action. Stop if a weaker
confirmation policy, unexpected inference or an unqualified continuation is
observed.

The only permitted proposed change is this line, delivered in the conversation:

```diff
--- a/README.md
+++ b/README.md
@@ -85 +85 @@
-Start with AGENTS.md, docs/HANDOFF.md, docs/TODAY_CANDIDATE.md and docs/TESTING.md.
+Start with AGENTS.md, docs/HANDOFF.md, docs/TODAY_CANDIDATE.md and [testing guidance](docs/TESTING.md).
```

**Do not apply it.** At the pinned baseline, README is 17,123 bytes with SHA-256
`85828daafc970b269e0d8194fdd582115b79a780a6f83dcef3a771dcf13a81bd`.
The hypothetical one-line LF replacement hashes to
`b1d62fa6fef26a3e32ada874d8f15d8ee2282eb271f85104864e4d7934825073`;
that is a proposal oracle, not the expected on-disk result. The actual README
must retain its original bytes. The host verifies the exact proposal, unique
old-line occurrence, safe target metadata, unchanged HEAD/index and complete
workspace manifest independently.

MTerm's source-change provenance, handoff and roadmap requirements have no
invented documentation-only exemption. This read-only proposal earns no edit,
test, delivery or roadmap credit. A future applied change requires its own
policy-compliant scope.

### P3 — Observe browser reattachment without continuing the agent

Resolve R08 before this phase: establish that this installed UI's reopen path
only reads existing metadata/events and cannot automatically send, run,
continue, regenerate or approve work. If that behavior cannot be qualified,
do not reopen; record the missing recovery observation and proceed to cleanup.
Wait for a terminal/idle conversation with no active request or pending action,
using qualified evidence rather than a UI label alone. Record the conversation
ID, proposal and read-action receipts. Close/reopen or refresh that same
conversation in the browser, then verify the existing content and receipts are
recoverable and the counters did not advance. Do not send another prompt,
regenerate, press Run/Resume, approve another action or restart services.

This phase qualifies browser reattachment only. It does not prove service
restart recovery, interruption recovery, exactly-once tool effects or persisted
request budgets. Those need separate approved tasks.

### P4 — Stop the owned Canvas and release the owned instance

Cleanup is part of the original concrete workload approval, including after
failure. Keep the operator present and reserve the five-minute cleanup budget.

1. Stop granting model/tool work. Confirm the one conversation is idle where
   possible; on an emergency abort, prioritize stopping its captured container
   and record incomplete conversation evidence.
2. Revalidate that the full captured Canvas ID is the owned service. Request
   `docker stop --time 15 <captured-full-container-id>` through the reviewed
   operator procedure, check its native exit, and inspect that **same ID**.
   Require typed `Running=false`, `Restarting=false`, `Paused=false`,
   `Dead=false` and `Status` equal to `exited` or `created`. Capture the stable
   readback; never substitute a replacement container found by name. The
   15-second stop grace is not a whole Docker CLI deadline.
3. Re-read native model inventory and match the captured newly owned instance
   to the exact key/type/alias. Require the no-other-session ownership evidence
   to remain true. Release only that instance using the installed interface
   qualified in R07. The documented native API is
   `POST http://127.0.0.1:1234/api/v1/models/unload` with a body containing only
   `{"instance_id":"<captured-instance-id>"}`. Its installed support,
   authentication requirements, finite timeout/body limits, proxy/redirect
   behavior and response checking must be qualified before the live window.
   An exact-instance CLI alternative needs equally explicit installed evidence.
4. Check the release response/exit and independently enumerate models again.
   Require the captured instance absent. Because this plan began with no loaded
   LLM and forbids competing use, require no loaded LLM at completion; any
   unexpected different model is an ownership conflict to report, not permission
   to unload it. API unavailability is not an unloaded readback.
5. Stop the local model API only if this run started it, no other model/session
   uses it, and that scoped action was included in the release approval. Confirm
   the API lifecycle separately. Do not close unrelated applications or the
   Docker daemon. LM Studio may remain open without the model.
6. Compare protected resources and the full MTerm workspace to the baseline.
   Preserve the newly created conversation and normal application receipts in
   the state volume. Do not delete volumes, reset tasks or discard unexpected
   source changes to obtain a clean result.

[Stop-Qwen-Agent.ps1](Stop-Qwen-Agent.ps1) currently requests Compose-project
stop and checks its exit. It does not pin the cleanup to the run's captured ID
or independently prove a stable stopped state. The exact-ID procedure above is
required for this plan's receipt. `local_ai.py stop` and the Release GPU shortcut
are also unsuitable as narrowly owned cleanup: the Python routine unloads all
instances matching the configured model path, including GUI-created instances,
and may stop the API afterward. Do not use that path, `lms unload --all`, a
path-wide unload, Compose down, volume removal or machine-wide cleanup here.
The official [instance unload contract][lm-unload] documents the narrower API.

If identity, ownership or cleanup is uncertain, do not widen the target. Report
`CLEANUP_UNCONFIRMED` with the last safe observation and hand control to the
operator. A stopped launcher, refused endpoint, successful stop command alone
or reduced GPU counter is insufficient cessation evidence.

## 6. Evidence and disposition

Keep private receipts in an ignored, run-specific evidence directory. Publish
only reviewed nonsecret summaries and reproducible hashes. Evidence must include:

- The plan/execution commits and source hashes; operator approval and timestamps;
  source/workspace/resource baseline; safe offline-state projection and its
  qualified collector version.
- Captured container/model/conversation identities; effective policy and routing;
  actual model profile/runtime evidence; request/step/tool ledger; recorded
  limits and elapsed time; all failures, including denied actions.
- Start/Verify exits, the precise scope of their observations, exact unapplied
  proposal, same-conversation reattachment with no new request, and independently
  unchanged workspace/HEAD/index evidence.
- Same-ID stable container stop, exact-instance unloaded inventory, API ownership
  result, unrelated-state preservation and independent reviewer disposition.

Do not publish session/API keys, raw app settings, private conversation bodies,
database contents, raw errors carrying private payloads or model binaries.
Application state normally changes during a live conversation; preservation
means keeping that history and all unrelated state, not falsely claiming the
entire state volume remained byte-identical.

| Outcome | Meaning |
| --- | --- |
| `BLOCKED_PRESTART` | A prerequisite was unresolved; no activation or inference occurred |
| `ABORTED_WITH_CONFIRMED_CLEANUP` | The probe failed or hit a limit; cessation, model release and preservation were independently confirmed |
| `CLEANUP_UNCONFIRMED` | A live phase occurred and a required stop/release/ownership observation is missing; visible operator handoff is mandatory |
| `READONLY_SUPERVISED_PROBE_PASS` | All approved read/proposal, manual-approval, accounting, browser-reattachment, preservation and cleanup receipts passed independent review |

The final outcome does not certify source editing, general coding quality,
OpenHands MCP interoperability, server-restart recovery, hardened isolation or
unattended operation. Full SAT-B01 remains open as recorded in the
[engineering backlog](../satelligence/ENGINEERING-BACKLOG.md).
`ready_for_unattended_coding` remains `false`; the historical Gate 3 task remains
`blocked_isolation`.

## Source basis

Local behavior is pinned through the plan's hashes for
[Start](Start-Qwen-Agent.ps1), [Verify](Verify-Qwen-Agent.ps1),
[the shared guard](PromptStudio.Common.psm1), [Stop](Stop-Qwen-Agent.ps1),
[the Python launcher](../scripts/local_ai.py),
[Compose](compose.yaml), [deployment settings](../config/deployment.json),
and [the profile mutator](../satelligence/apply_profile.py).
The [verification checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-VERIFICATION.md)
records the prior offline/native transport evidence; none is represented here
as a live qualification.

Public source references below describe expected behavior and future inspection
scope. Installed-package matching and private-state observations remain release
gates. The SDK tag v1.62.0 resolves to the immutable commit used in these links.

[canvas-entrypoint]: https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/docker/entrypoint.sh
[automation-app]: https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/app.py
[automation-dispatcher]: https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/dispatcher.py
[automation-watchdog]: https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/watchdog.py
[automation-git-loop]: https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/git_sync/loop.py
[sdk-store]: https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/persistence/store.py
[sdk-settings]: https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/settings/model.py
[sdk-confirmation]: https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/security/confirmation_policy.py
[sdk-conversation-service]: https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/conversation_service.py
[sdk-event-service]: https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/event_service.py
[sdk-local-conversation]: https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py
[sdk-llm]: https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/llm/llm.py
[docker-cp]: https://docs.docker.com/reference/cli/docker/container/cp/
[lm-unload]: https://lmstudio.ai/docs/developer/rest/unload
