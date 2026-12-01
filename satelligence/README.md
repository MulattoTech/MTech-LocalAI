# Satelligence operations

## Latest engineering checkpoint

The [server-workspace checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-SERVER-WORKSPACE.md)
records SAT-B01k's first guarded native trial: the actual installed
`ConversationService` entered, created one fresh conversation without a message,
and completed explicit service, executor and event-loop cleanup in 35.781
seconds. The [guide](../agent-canvas/SERVER-WORKSPACE-QUALIFICATION.md) explains
the owned four-file workspace, minimal real Git repository, 80 pins, one checked
Git subprocess and bounded Unix socketpair. The
[native report](../agent-canvas/server-workspace-qualification-20261120.json)
records zero model requests, SDK tool executions or unexpected guard denials and
confirmed owned-container/input cleanup. The full offline suite passed 364/364
on Linux; Windows recorded 352 passes and 12 explicit platform skips.

This direct dataclass factory does not qualify `get_instance`, FastAPI, HTTP
authentication, lease lifecycle, lazy tool initialization, first-message
behavior, inference, compiled Canvas or normal SDK shutdown. Application
admission remains **BLOCKED**.

The following explicit command creates a disposable test container; it is not
a status query:

```powershell
python -B satelligence/server_workspace.py --json
```

The earlier [installed-runtime checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-INSTALLED-RUNTIME.md)
retains SAT-B01j's actual SDK imports, full request validation, launch resolution,
Agent construction and direct empty-conversation construction/close in an owned
CPU-only container. The [guide](../agent-canvas/INSTALLED-RUNTIME-QUALIFICATION.md)
describes the fixed image, 67 source/metadata pins, real container boundaries,
source-bound import capability checks and exact cleanup. The
[native report](../agent-canvas/installed-runtime-qualification-20261120.json)
separates those passing stages from its unrun server stage, lazy tools and
inference. Its historical regression suite passed 336/336 on Linux and 332 with
four platform-specific skips on Windows. Application admission remains **BLOCKED**.

That independent default command preserves the original direct-conversation
qualification scope and also creates a disposable test container:

```powershell
python -B satelligence/installed_runtime.py --json
```

The [pilot-builder checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-PILOT-BUILDER.md)
records SAT-B01i's deterministic public candidate, exact four-file corpus and
guarded execution of selected upstream factory functions. The
[operator guide](../agent-canvas/OFFLINE-PILOT-BUILDER.md) explains the fixed
candidate validator, fresh child process, source provenance, intentional
synthetic boundaries and the installed-runtime work that followed. The tools
do not submit a conversation or start a model. Admission remains **BLOCKED**.

```powershell
python -B satelligence/offline_pilot_builder.py --json
python -B satelligence/offline_pilot_harness.py --json
```

The [joint-policy checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-JOINT-POLICY.md)
records SAT-B01h's reproducible public-evidence preview and isolated pilot
construction specification. The [preview guide](../agent-canvas/JOINT-POLICY-PREVIEW.md)
explains the 17 LLM and 15 agent comparisons, their original timestamps,
fixed proposed values and five retained unknowns. The
[isolated plan](../agent-canvas/ISOLATED-PILOT-PLAN.md) separates future inline
settings from ambient memory/plugin/hook construction. No private observation
is refreshed, no candidate document is validated, and startup remains **BLOCKED**.

```powershell
python -B satelligence/offline_joint_policy.py --json
```

The [saved agent-profile checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-AGENT-PROFILE.md)
records SAT-B01g's bounded catalog observation and saved-UUID resolution.
The [operator guide](../agent-canvas/AGENT-PROFILE-OBSERVATION.md) covers strict
archive framing, complete catalog identity checks, fifteen saved controls and
comparison with the top-level LLM reference. Catalog bytes stay in memory;
missing fields remain unknown and no application defaults are inserted.
Skills and effective conversation policy require separate evidence. Startup
admission remains **BLOCKED**.

The [saved LLM-profile checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-LLM-PROFILE.md)
records SAT-B01f's observation of a single selected profile at the captured
reference root. The [operator guide](../agent-canvas/LLM-PROFILE-OBSERVATION.md)
covers strict filename handling, parent-directory checks, the flat saved schema
and conditional nonsecret comparisons. Missing selected fields remain unknown;
provider/credential resolution and effective runtime policy are not established.
No private profile artifact is written, and startup admission remains **BLOCKED**.

The [policy-proposal checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-POLICY-PROPOSAL.md)
records SAT-B01e's six-group policy review and selected background-control
qualification. The [operator guide](../agent-canvas/POLICY-PROPOSAL.md) covers
the pure snapshot commands and optional bounded stopped-container observation.
The policy artifact preserves profile indirection, applies no setting, and
authorizes no launch. Selected inactive controls do not establish that startup
has no effects; full admission remains **BLOCKED**.

The [offline admission checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-OFFLINE-ADMISSION.md)
records SAT-B01d's bounded collector and conditional settings/automation
projection. It checks installed public code, observed shared-volume writers,
two matching private captures and SQLite sidecars without starting the service.
Its [operator guide](../agent-canvas/OFFLINE-ADMISSION.md) explains the private
snapshot boundary and remaining unknowns. The report always keeps startup
admission blocked; complete offline reconciliation and the accounting/cleanup
prerequisites remain open.

The [qualification-plan checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-QUALIFICATION-PLAN.md)
records SAT-B01c's preparation of one bounded, supervised, read-only development
probe. Its [runbook](../agent-canvas/LIVE-QUALIFICATION.md),
[structured plan](../agent-canvas/qualification-plan.json), and
[task prompt](../agent-canvas/prompts/SUPERVISED_QUALIFICATION_READONLY.md)
pin execution to published verification commit
`8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0`. They grant no live release or source-editing
acceptance. The partial SAT-B01d evidence does not release activation.

The [supervised verification checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-VERIFICATION.md)
records SAT-B01b's shared runtime guard, checked command results and initialization
readiness. All 142 offline cases passed on Windows; actual stopped metadata
matched the guard and the real verifier refused a stopped service. The
[managed-model preflight checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-PREFLIGHT.md)
retains SAT-B01a's model/profile repair. The
[operator preflight guide](../agent-canvas/PREFLIGHT.md) separates verified
development code from unchanged desktop shortcut targets, HTTP readiness from
inference, and remaining live task/recovery/release acceptance. The
[runtime diagnostics checkpoint](ENGINEERING-CHECKPOINT-2026-11-19-READINESS.md)
retains SAT-A02's verification. The
[previous controller-status checkpoint](ENGINEERING-CHECKPOINT-2026-11-19.md)
retains SAT-A01's saved-state evidence, and the
[engineering backlog](ENGINEERING-BACKLOG.md) orders the remaining work.
Historical Gate 2 continuity acceptance is retained. Gate 3 remains
`blocked_isolation`, and unattended coding remains unqualified. Runtime
observations are dated snapshots, not a standing readiness guarantee.

For an independent read-only runtime report from the repository root:

```powershell
python -B satelligence/runtime_status.py
python -B satelligence/runtime_status.py --json
```

This checks five fixed loopback GET endpoints with per-probe and shared network
deadlines. It separates native LM Studio loaded-instance evidence from Canvas
route availability and OpenHands startup signals. It does not inspect or modify
controller state, launch services, load models, submit inference or perform a
browser workflow. Exit 0 means reporting completed, including unavailable or
unknown components. See [report fields, limits and interpretation](RUNTIME-STATUS.md).

This deployment keeps local Qwen inference, the model worker, the management endpoint and the host controller separate. Read [the first Gate 3 fixed coding preflight](GATE3-FIRST-CODING-PREFLIGHT-2026-11-16.md), [the independently verified Gate 2 PASS](GATE2-RELEASE-EVIDENCE-PASS-2026-11-16.md), [the CPU-only Gate 2 tool-selection repair](GATE2-CPU-ONLY-TOOL-SELECTION-2026-11-16.md), [the gated Qwen chat-template compatibility repair](GATE2-SYSTEM-TEMPLATE-COMPATIBILITY-2026-11-16.md), [the gated attestor compatibility repair](GATED-ATTESTATION-2026-11-16.md), [the offline-verified checkpoint-barrier implementation](CHECKPOINT-BARRIER-2026-11-16.md), [the post-observation API blocker](GATE2-POST-OBSERVATION-API-BLOCKER-2026-11-16.md), [the latest failed live Gate 2 qualification](GATE2-LIVE-QUALIFICATION-2026-11-16.md), [the Gate 2 successor-feedback repair](PROGRESS-SUCCESSOR-RECOVERY-2026-11-16.md), [the current contract-gate recovery evidence](CONTRACT-GATE-RECOVERY-2026-11-16.md), [the previous progress recovery](PROGRESS-RECOVERY-2026-11-15.md), [historical recovery](RECOVERY-2026-11-15.md), [the controller contract](controller/README.md) and [the isolation contract](isolation/README.md) before changing its limits. **Status: NOT READY for unattended coding.** The original npm coding tasks and the later Gate 3 pilot remain blocked; leave the worker stopped while inspecting their saved status.

The 2026-11-16 UTC repair adds independent host review of quarantined generated tests before RED. It does not release a new coding task. LM Studio's Windows-host endpoint `127.0.0.1:1234` refused connections during the inspection, so no new task, live qualification or model worker was started. Current deterministic results and the remaining live gates are recorded in the linked contract-gate recovery report; the earlier 122-test result belongs to the 2026-11-15 UTC checkpoint.

## Local prompt-driven improvement (supervised)

For hands-on Qwen software improvements, the separate local OpenHands UI is
configured at http://127.0.0.1:18330/canvas. The historical
**Satelligence - Prompt Studio** shortcut still invokes the older recovery
checkout. For the first repaired-workflow qualification, resolve the gates and
use the exact source/startup procedure in the
[qualification runbook](../agent-canvas/LIVE-QUALIFICATION.md), then submit its
[read-only qualification prompt](../agent-canvas/prompts/SUPERVISED_QUALIFICATION_READONLY.md)
once during the released workload window. The
[general local iteration prompt](../agent-canvas/prompts/SATELLIGENCE_LOCAL_ITERATION.md)
remains for later separately scoped work after applicable editing prerequisites
are satisfied; it is not the first probe's prompt. The supervised workspace is
a separate MTerm-CLI clone and does not contain the hardened controller state. See
[Canvas operations](../agent-canvas/README.md) and [Prompt Studio delivery evidence](../agent-canvas/PROMPT-STUDIO-DELIVERY-2026-11-16.md).

Gate 2's bounded read-only progress test is PASS. The first Gate 3 coding
task is still persisted as `blocked_isolation`: Qwen produced the exact
reviewed one-line change and it passed independent GREEN, but automatic
verifier handoff failed. That change was separately salvaged as a host-reviewed
local MTerm commit `6df495494a6f7b3ef6cfec5093f9d3344e86b9e7`
on `satelligence/gate3-credential-env-v1`, without changing the failed
task record. Unattended coding and autonomous publishing remain unqualified.

## Configured deployment

| Component | Address / location |
|---|---|
| LM Studio | `http://127.0.0.1:1234/v1`; alias `mtech-local` |
| Legacy supervised Canvas | `http://127.0.0.1:18330/canvas`; container `mtech-qwen-agent-canvas` |
| Isolated management API | `http://127.0.0.1:18331`; REST only |
| Model worker | `satelligence-worker`; one dedicated task clone |
| Restricted inference relay | `satelligence-inference-relay` |
| Management ingress | `satelligence-api-ingress` |
| Task checkout | `C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI-Satelligence-20261114` |
| Configuration worktree | `C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114` |
| Durable recovery evidence | `C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery` |
| Task database | evidence directory plus `controller\state\tasks.sqlite3` |

The isolated port intentionally does not expose a browser UI, WebSocket terminal or general host command API. Use the legacy Canvas UI for the preserved historical conversation. Do not switch its global confirmation setting to unattended.

## Startup

Use startup only for an authorized new task or recovery of an eligible nonterminal task. Reading saved status does not require a running worker. Docker Desktop and the already configured local LM Studio model must be available. No cloud API fallback is configured.

```powershell
$SatelligenceRoot = 'C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114'
$SatelligenceEvidence = 'C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery'
$SatelligenceCompose = Join-Path $SatelligenceRoot 'satelligence\isolation\compose.isolated.yaml'
$SatelligenceEnv = Join-Path $SatelligenceEvidence 'isolated.env'
docker compose --env-file $SatelligenceEnv -f $SatelligenceCompose up -d
```

Wait for `http://127.0.0.1:18331/health` to return `{"status":"ok"}` before applying a profile or creating a conversation. A container being listed as running is insufficient; an observed startup race returned HTTP 502 before the API was ready.

```powershell
$SatelligenceReady = $false
$SatelligenceWait = [Diagnostics.Stopwatch]::StartNew()
while ($SatelligenceWait.Elapsed.TotalSeconds -lt 60) {
    try {
        $SatelligenceHealth = Invoke-RestMethod 'http://127.0.0.1:18331/health' -TimeoutSec 2
        if ($SatelligenceHealth.status -eq 'ok') { $SatelligenceReady = $true; break }
    } catch { }
    Start-Sleep -Milliseconds 500
}
if (-not $SatelligenceReady) { throw 'Isolated Canvas API did not become ready; inspect its logs before proceeding.' }
```

Establish the verified profile during initial setup or an explicitly reviewed configuration correction. Do not overwrite settings simply to resume a saved conversation:

```powershell
python "$SatelligenceRoot\satelligence\apply_profile.py" isolated --evidence $SatelligenceEvidence
python "$SatelligenceRoot\satelligence\isolation\verify_boundaries.py" --output "$SatelligenceEvidence\sandbox-boundaries.json"
```

The profile keeps persistent confirmations enabled. The boundary script produces an unsigned report and returns nonzero if a required observation fails. It never grants unattended permission.

For the initial migration from image-created anonymous volumes, use the documented scoped recreation in [isolation/README.md](isolation/README.md). Do not routinely recreate containers merely to resume a conversation. Do not delete named volumes or reset relay-budget files.

## Inspect and resume a queued task

The queue exists outside the model conversation. A completed task returns its stored completion without starting a model worker.

```powershell
$SatelligenceController = Join-Path $SatelligenceRoot 'satelligence\controller\satelligence_controller.py'
$SatelligenceState = Join-Path $SatelligenceEvidence 'controller\state'
$SatelligenceStatusController = 'C:\Tools\Dev\MTech-LocalAI-Status-20261119\satelligence\controller\satelligence_controller.py'
python $SatelligenceStatusController --state $SatelligenceState status
```

Mutating controller commands use a single-worker OS lock; a second writer must
not run concurrently against the same state directory. The repaired `status`
command reads the existing database without taking that controller lock or
initializing state. It fails explicitly for missing or invalid state. See the
[status contract](controller/README.md#queue-status-and-supervised-execution)
for SQLite WAL coordination limits. Use the repaired development checkout until
the change is integrated; the older recovery checkout retains its original CLI.

For a supervised task, omit `--unattended`. Automatic routine approval also requires an explicit supported progress plan, a fresh trusted sandbox attestation and its host-only signing key. `AlwaysConfirm` remains enabled; the host reviews each exact action batch against the next milestone. The following is a placeholder invocation for an already reviewed nonterminal task, not either blocked coding task:

```powershell
python $SatelligenceController --state $SatelligenceState run '<reviewed-nonterminal-task-id>' --unattended --attestation "$SatelligenceEvidence\controller\sandbox-attestation.json" --attestation-key "$SatelligenceEvidence\controller\attestation.key" --relay-state '<existing-relay-record-from-that-task>'
```

An expired or mismatched attestation is a stop condition. Run actual probes again and use the trusted external attestation procedure; do not edit timestamps, set passing booleans, or disable the gate.

After a controller process interruption, the same command reattaches to the saved conversation. It does not create a duplicate conversation or reset the task deadline. A paused conversation can resume through the supported Canvas endpoint when the task state allows it. Uncertain verification, failed mutations, exhausted budgets and completed attempts remain explicit blocked states for reconciliation.

The live progress qualification killed and restarted the controller after a durable inspection receipt. The resumed process retained the same UUID, attempt 2, original deadline and receipt prefix. Four inspection receipts also survived two actual condensations and later milestones advanced. Recorded configuration/controller corrections were required before the final FINISHED handoff. This is not automatic Windows reboot qualification or a guarantee of exactly-once execution of every arbitrary tool.

## Task ownership and budgets

Queue only a separately released JSON task with an exact file allowlist, supported progress plan, reviewed base/file hashes, fixed validators and at most three materially different strategies:

```powershell
python $SatelligenceController --state $SatelligenceState queue '<new-reviewed-task-specification.json>'
```

Do not queue the same ID twice. A new relay run ID is for a genuinely new approved task, not a way to extend an expired or failed task. Preserve the old JSON budget and SQLite history.

`first-task.example.json` and `next-task.draft.json` now describe already attempted scopes. They are historical records and must not be re-enqueued. The smaller helper's repeat breaker remains binding even though it used only two of the maximum three permitted attempts. The current scope also prohibits renaming or lightly rephrasing either blocked objective as a new task. Only a genuinely distinct objective may be considered after the required live gates pass, under a separately reviewed supported contract and its own finite limits.

The first task's original limits are eight agent iterations per attempt, sixteen relay requests, 4,096 maximum output tokens per request, 262,144 observed total tokens, and a 900-second task deadline. Infrastructure fixes consumed counted attempts and did not reset those limits.

Local commits are made only after the model worker is stopped and a separate network-disabled verifier passes the fixed validators against the frozen candidate tree. No push, merge or deployment is performed by the controller.

## Stop and recover safely

To stop only this deployment:

```powershell
docker compose --env-file $SatelligenceEnv -f $SatelligenceCompose stop worker inference ingress
```

Preserve the task clone, named `satelligence-worker-state` volume, host SQLite files and private evidence. If a verifier was interrupted, rerun the controller's reconciliation path; it targets only its recorded verifier ID and ownership label and blocks uncertain mutations.

If the worker was intentionally stopped after completion, leave it stopped until the next authorized task. Do not restart it simply to display a completed task's stored status.

No Windows startup task is installed. Startup after a reboot currently requires the explicit procedure above and fresh runtime verification. A real Windows reboot test remains outstanding.

## Routine verification

```powershell
Push-Location "$SatelligenceRoot\satelligence\controller"
python -m unittest discover -s . -p "test_*.py"
Pop-Location
Push-Location "$SatelligenceRoot\satelligence\isolation"
python -m unittest discover -s . -p "test_*.py"
Pop-Location
```

These deterministic tests exercise safety and compatibility behavior. The contract modules include real Node reference and incorrect-implementation controls; these use deterministic fixtures without Qwen or OpenHands inference. They complement actual Qwen tool/FINISHED acceptance and repository tests; they are not substitutes for either. Refer to [the current recovery evidence](CONTRACT-GATE-RECOVERY-2026-11-16.md) for executed commands, platform, counts and any skipped Node-dependent checks.

## Generated-test review before RED

The controller records an appended test proposal as `quarantined`, preserving the original test file as an exact byte prefix. A separate host-only `contract_review` phase evaluates canonical JSON fixtures inside a fixed reviewed JavaScript scaffold. No worker tool is admitted during review. The checker compares every claimed outcome and required positive, negative and boundary case with the reviewed flat-metadata contract; arbitrary code, nested-versus-flat schema confusion, contradictory outcomes and valid-as-invalid fixtures are rejected before RED.

The accepted review is committed atomically to host SQLite with a journal entry. It binds the full task-specification digest, source baseline, original and proposed test hashes, fixture data, contract identity and checker source hash. The worker cannot approve the proposal or edit this authoritative state. RED and GREEN then require the exact two original test names and two scaffold test names: RED is four tests with two passes/two expected missing-helper failures; GREEN is the same four tests passing after a relevant implementation change. Skips, cancellations and todos are not accepted. The implementation must remain at baseline for RED and the accepted tests must remain unchanged for GREEN.

This checker deliberately supports a finite data contract, not arbitrary JavaScript semantics. It does not replace actual tool observations, the independent final oracle, relevant regressions, frozen-candidate verification or final review. The retained helper contract and its regression fixture are infrastructure evidence; neither authorizes another helper attempt. See [the controller contract](controller/README.md#independent-generated-test-contract-gate) for exact test names, receipt fields and limits.

## Current acceptance and trusted attestation

`npm12-bootstrap-v1` is blocked after its third and final counted attempt; its exact stored task and relay hashes remain unchanged. `progress-condensation-v1` is COMPLETE/FINISHED after the documented supervised repairs, with four real inspections and two condensations. `npm-metadata-helper-v1` is `blocked_progress_repeated` after two attempts: failed GREEN on inconsistent new tests, followed by a repeated completed-inspection proposal. Those two historical coding tasks retain their original deadlines, counters, conversations and private evidence. The later `gate3-credential-env-v1` task also remains `blocked_isolation`, despite its independently verified source salvage. Do not rerun them, extend their deadlines or issue replacement relay IDs to evade those limits. The exact dedicated model worker is stopped.

Before an authorized future task, run the trusted host attestor while the controller is idle and all three isolated services are running:

```powershell
python "$SatelligenceRoot\satelligence\isolation\attest_boundaries.py" --state-root $SatelligenceEvidence --workspace-source 'C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI-Satelligence-20261114'
```

This performs real negative-access probes, validates both gateways and exact network membership, checks the reviewed source manifest, and writes a fresh short-lived proof. It neither starts a task nor disables confirmation settings. Modified gateway code/configuration requires restarting only the affected owned gateway before reattestation. Review source changes before updating `reviewed-code.json`; a hash mismatch is not fixed by blindly regenerating the manifest.

The coding release gate remains closed. Neither `npm12-bootstrap-v1` nor `npm-metadata-helper-v1`, including renamed or lightly rephrased versions, is an eligible next task. Gate 2 already demonstrated bounded read-only condensation, interruption/resume, duplicate-inspection protection and normal FINISHED behavior in its dated independent qualification. Verify the local model and obtain fresh sandbox evidence before releasing one genuinely distinct MTerm coding task with a separately reviewed functional contract, source baseline, file/command allowlist, ordered milestones and finite budget. The controller supports `inspection_probe`, the retained `npm_metadata_helper`, and the fixed `gate3_env_pilot` plan. Their presence does not authorize replaying blocked tasks. A new coding behavior requires a separately reviewed, narrowly tested contract before queueing. No free-form bypass is authorized.

The contract-gate repair started no task or worker and produced no new live coding acceptance. A complete, genuinely distinct MTerm iteration with independent acceptance and a verified local development commit is still required before changing `ready_for_unattended_coding` to true.

For controller rollback, keep the worker stopped, preserve the SQLite database, conversation volume, relay records and failed-patch archives, and revert only reviewed code through the infrastructure development branch. Never point the older controller at a progress-gated task: it lacks the admission/receipt contract. Do not downgrade by clearing progress fields or restoring an older database. An ambiguous approval or commit needs evidence reconciliation rather than replay.

## Restore the legacy profile if rollback is required

The following restores the measured pre-repair legacy Canvas settings from the preserved private backup. It intentionally returns to the prior condenser/context behavior; the corrected profile remains the preferred configuration. It targets only the legacy container/API and uses a nonsecret local-model placeholder.

```powershell
@'
import json, pathlib, sys
root = pathlib.Path(r'C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114')
sys.path.insert(0, str(root / 'agent-canvas/tests'))
from satelligence_probe import BASE, req
backup = pathlib.Path(r'C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\settings-before.private.json')
before = json.loads(backup.read_text(encoding='utf-8-sig'))
agent = before['agent_settings']
assert agent['llm']['model'] == 'openai/mtech-local'
assert agent['llm']['base_url'] == 'http://host.docker.internal:1234/v1'
agent['llm']['api_key'] = 'local-llm'
if agent.get('condenser', {}).get('llm'):
    agent['condenser']['llm']['api_key'] = 'local-llm'
req(BASE, '/api/settings', {'agent_settings_diff': agent,
    'conversation_settings_diff': before['conversation_settings']}, auth=True)
print('Legacy profile restored; private settings were not printed.')
'@ | python -
```

To return to the tested corrected settings, run `apply_profile.py legacy --evidence` with the existing evidence directory. Restoring a profile does not remove conversations, reset task budgets, change repository branches or restart LM Studio.
