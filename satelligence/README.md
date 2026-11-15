# Satelligence operations

This deployment keeps local Qwen inference, the model worker, the management endpoint and the host controller separate. Read [the recovery evidence](RECOVERY-2026-11-15.md), [the controller contract](controller/README.md) and [the isolation contract](isolation/README.md) before changing its limits.

## Current deployment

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

Docker Desktop and the already configured local LM Studio model must be available. No cloud API fallback is configured.

```powershell
$SatelligenceRoot = 'C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114'
$SatelligenceEvidence = 'C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery'
$SatelligenceCompose = Join-Path $SatelligenceRoot 'satelligence\isolation\compose.isolated.yaml'
$SatelligenceEnv = Join-Path $SatelligenceEvidence 'isolated.env'
docker compose --env-file $SatelligenceEnv -f $SatelligenceCompose up -d
```

Wait for `http://127.0.0.1:18331/health` to return `{"status":"ok"}` before applying a profile or creating a conversation. A container being listed as running is insufficient.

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
python $SatelligenceController --state $SatelligenceState status
```

The controller uses a single-worker OS lock; a second controller must not run concurrently against the same state directory.

For a supervised task, omit `--unattended`. For the already authorized isolated pilot, a fresh trusted sandbox attestation and its host-only signing key are required:

```powershell
python $SatelligenceController --state $SatelligenceState run npm12-bootstrap-v1 --unattended --attestation "$SatelligenceEvidence\controller\sandbox-attestation.json" --attestation-key "$SatelligenceEvidence\controller\attestation.key" --relay-state "$SatelligenceEvidence\relay\satelligence-npm12-bootstrap-v1.json"
```

An expired or mismatched attestation is a stop condition. Run actual probes again and use the trusted external attestation procedure; do not edit timestamps, set passing booleans, or disable the gate.

After a controller process interruption, the same command reattaches to the saved conversation. It does not create a duplicate conversation or reset the task deadline. A paused conversation can resume through the supported Canvas endpoint when the task state allows it. Uncertain verification, failed mutations, exhausted budgets and completed attempts remain explicit blocked states for reconciliation.

The live pilot tested controller termination and reattachment with the same UUID, three already-counted attempts and the same deadline. The legacy Canvas restart test required one supervised checkpoint message after blocking a duplicate tool proposal. Neither test proves automatic Windows reboot recovery or exactly-once execution of every model tool.

## Task ownership and budgets

Queue a reviewed JSON task with an exact file allowlist, fixed validators and at most three materially different strategies:

```powershell
python $SatelligenceController --state $SatelligenceState queue "$SatelligenceRoot\satelligence\controller\first-task.example.json"
```

Do not queue the same ID twice. A new relay run ID is for a genuinely new approved task, not a way to extend an expired or failed task. Preserve the old JSON budget and SQLite history.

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
python -m unittest test_controller.py
Pop-Location
Push-Location "$SatelligenceRoot\satelligence\isolation"
python -m unittest test_relay.py test_boundaries.py
Pop-Location
```

These deterministic tests exercise safety and compatibility behavior. They complement actual Qwen tool/FINISHED acceptance and repository tests; they are not substitutes for either.

## Current acceptance and trusted attestation

The qualification task `npm12-bootstrap-v1` is blocked after its third and final counted attempt. It executed ten real read-only tools but made no source changes and reached the eight-iteration limit. Do not rerun it, extend its deadline or issue a replacement relay run ID to evade those limits. The dedicated model worker has been stopped; its state and the blocked ledger remain preserved.

Before an authorized future task, run the trusted host attestor while the controller is idle and all three isolated services are running:

```powershell
python "$SatelligenceRoot\satelligence\isolation\attest_boundaries.py" --state-root $SatelligenceEvidence --workspace-source 'C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI-Satelligence-20261114'
```

This performs real negative-access probes, validates both gateways and exact network membership, checks the reviewed source manifest, and writes a fresh short-lived proof. It neither starts a task nor disables confirmation settings. Modified gateway code/configuration requires restarting only the affected owned gateway before reattestation. Review source changes before updating `reviewed-code.json`; a hash mismatch is not fixed by blindly regenerating the manifest.

The current coding release gate remains closed. The next infrastructure task is to preserve completed inspection milestones through actual model condensation and stop semantically repeated inspection before exhausting the task. The follow-up MTerm helper task is prepared as a gated draft, not queued.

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
