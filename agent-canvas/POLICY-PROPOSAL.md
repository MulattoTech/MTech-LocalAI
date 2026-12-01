# Offline policy proposal and background controls

These tools prepare evidence for the unreleased
[live qualification plan](LIVE-QUALIFICATION.md). Both always report
`admission: BLOCKED`. They do not approve a conversation, load a model, start a
service, change global settings, or modify an existing conversation.

The [policy proposal](../satelligence/offline_policy_proposal.py) produces a
**non-executable review artifact for a future new conversation**. It compares
six fixed policy groups in memory and emits public targets plus Boolean
comparisons. It has no apply command, output-file option, arbitrary target
override, settings replacement, or conversation-creation request.

The [background diagnostic](../satelligence/offline_background.py) separately
projects selected Git-sync, stream and retention controls. Its ordinary mode
uses an existing private snapshot only. Its optional stopped-container mode
also checks configured environment and installed public sources against the
pinned stopped deployment. Neither mode establishes effective running policy.

## Six policy groups, seven assignments

The paths below describe fields in the reviewed saved-schema envelope. They are
comparison targets, not a JSON Patch or instructions to PATCH global defaults.
The supported envelope, agent and conversation schema versions are 7, 10 and 1.

| Comparison group | Reference-schema path | Fixed proposed value |
| --- | --- | --- |
| Ordinary retries disabled | `/agent_settings/llm/num_retries` | Integer `0` |
| Request timeout | `/agent_settings/llm/timeout` | Integer `180` seconds |
| Prompt caching disabled | `/agent_settings/llm/caching_prompt` | Boolean `false` |
| Exact terminal tool specification | `/agent_settings/tools` | `[{"name":"terminal","params":{}}]` |
| Condenser disabled | `/agent_settings/condenser/enabled` | Boolean `false` |
| Always-confirm reference mapping | `/conversation_settings/confirmation_mode` and `/conversation_settings/security_analyzer` | Boolean `true` and string `"none"` |

The final group uses two assignments. The generator retains the condenser kind
and its other fields, both profile references, and every field outside these
seven assignments. It does not change model routing, context limits, saved
credentials, private context, or other settings to make the comparisons pass.
Unknown selected fields or unsupported target shapes prevent simulation.

For a supported snapshot with six fixable comparison failures and both profile
references present, a result can show **37 matches / 8 mismatches before** and
**43 matches / 2 mismatches in the analytical copy**. This describes selected
serialized fields only. The two remaining comparisons concern profile
indirection; the generator leaves both references unchanged. If a different
supported input already has null references, even 45 matching selected fields
does not qualify its effective policy or release startup.

`status: review_only` means the in-memory comparison completed. It does not mean
the proposal was applied. `simulation_completed`, the before/after counts,
preservation flags and `errors` must be read together. A final snapshot-change
or budget failure invalidates the simulated result. The public output never
contains a full settings object, previous private values, profile names/IDs,
credentials, or private-file hashes.

The generator checks the exact reviewed B01d inspector source before executing
those bytes in memory. It reuses that inspector's bounded manifest/member and
strict JSON checks, and checks the snapshot again after projection. Database
members are integrity-checked but the policy generator opens no SQLite
connection. Manifest source/coherence claims remain caller-supplied evidence;
this pure mode does not re-attest the deployment. The original snapshot is
never rewritten.

## Why profile selection remains unresolved

`active_profile` and `active_agent_profile_id` are separate dependencies. The
reference SDK's agent-profile activation changes a pointer rather than copying
the selected profile into `agent_settings`. Profile-list/current helpers can
select or seed a profile when a pointer is absent or invalid. Clearing a pointer
in an analytical document would therefore not establish effective policy.
See the pinned [agent-profile router](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/agent_profiles_router.py).

The pinned Canvas launch path first performs default-agent-profile migration
when needed, then uses an agent-profile ID. That migration can persist tools,
condenser and verification settings into a default profile. An active LLM
profile can also affect model resolution for the default profile or an
unresolved profile LLM reference. These are additional stateful effects; opening
the application is not an approved way to inspect them for this offline task.
See [launch resolution](https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/src/hooks/mutation/resolve-conversation-launch.ts)
and [default-profile migration](https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/src/hooks/use-migrate-default-agent-profile.ts).

The reference SDK accepts a distinct request shape with explicit agent settings
and no profile ID. It rejects supplying a profile ID together with an explicit
agent or agent settings. This is not a verified alternative through the normal
Canvas UI, and this tool emits no such request. See the pinned
[request schema](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/conversation/request.py)
and [launch mapping](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/launch.py).
These mappings are conditional reference evidence; the active compiled agent
server remains unqualified.

## Run against the existing private snapshot

Keep the code checkout and evidence location separate. The commands below use
the policy checkout and the existing B01d `snapshot-v2`; they do not copy the
snapshot into the new checkout or replace it.

```powershell
$SatelligencePolicyRoot = 'C:\Tools\Dev\MTech-LocalAI-Policy-20261120'
$SatelligenceCapturedSnapshot = 'C:\Tools\Dev\MTech-LocalAI-Admission-20261120\.state\offline-admission-20261120\snapshot-v2'

python -B (Join-Path $SatelligencePolicyRoot 'satelligence\offline_policy_proposal.py') `
  --snapshot $SatelligenceCapturedSnapshot --json

python -B (Join-Path $SatelligencePolicyRoot 'satelligence\offline_background.py') `
  --snapshot $SatelligenceCapturedSnapshot --json
```

The proposal always writes safe JSON to stdout. The background diagnostic uses
`--json` for its safe structured report. Both commands use a five-second default
cooperative parsing budget and accept `--timeout-seconds` greater than zero and
at most thirty seconds. This is not a hard deadline for a stalled filesystem
syscall. The background parser uses the B01d disposable SQLite working-copy
procedure, including WAL validation and temporary SHM reconstruction; the
captured source files remain unchanged.

Safe receipts may be retained in the policy checkout's ignored
`.state\offline-policy-20261120` evidence directory by the operator. The proposal
has no receipt writer or private-candidate output option. Keep the original
snapshot and any private application data out of commits and public reports.

### Optional stopped-container observation

This separate mode contacts the local Docker daemon and reads the fixed stopped
target. It requires the same captured identity, reviewed image, local context,
volume/path checks and quiescent shared-state inventory as B01d. It never falls
back to starting or executing the container when evidence is unavailable.

```powershell
python -B (Join-Path $SatelligencePolicyRoot 'satelligence\offline_background.py') `
  --snapshot $SatelligenceCapturedSnapshot `
  --observe-stopped-container --timeout-seconds 120 --json
```

The observation requires two matching public-source passes over **19 pinned
files: the 11 B01d files plus eight background sources**. The additional pins
cover automation configuration, Git-sync override/loop/secret-store behavior,
watchdog retention, stream supervisor/Slack behavior, and workspace utilities.
The exact paths, sizes, hashes and immutable references are in
[offline-background-contract.json](../satelligence/offline-background-contract.json),
which is tied to the original
[source contract](../satelligence/offline-source-contract.json). The compiled
agent-server binary is not among these source attestations.

It re-reads the same five known private files in two rounds: `settings.json`,
`automations.db`, and the database's `-wal`, `-shm` and `-journal` sidecars when
present. Each round must match the existing snapshot, and the rounds' metadata
must agree. Four matching Docker guards and repeated configured-environment
observations bracket the reads. No new snapshot or raw override report is
written. These are bounded private content reads, not metadata-only access.
The [B01d guide](OFFLINE-ADMISSION.md) specifies member sizes, exact archive
handling and the remaining capture limitations.

The default stopped-observation budget is 120 seconds, with a maximum of 300
seconds and the B01d limit of 256 native commands. Native children use bounded
output and configured deadlines. OS creation/cancellation and filesystem
operations retain their ordinary overhead; the evidence is not an atomic
snapshot, a filesystem lock, or a whole-runtime guarantee.

## Interpreting background results

Ordinary snapshot mode has no observed configured environment. It can still
resolve some controls from explicit database overrides, or establish that an
automatic interval is zero, but it leaves unresolved environment-dependent
observations unknown. Stopped observation can supply selected configuration
through the reviewed startup mapping. Neither mode observes a running service.
Selected environment-name aliases or collisions, and unsupported value
coercions, remain unknown. The workspace-path comparison uses an explicit,
nonempty `AUTOMATION_WORKSPACE_BASE` directly. Otherwise it derives the fallback
only from an explicitly observed `HOME`: `/home/openhands` matches the reference
path, an empty or different value does not, and an unobserved value leaves the
comparison `null` (unknown).

Independent Git-sync, stream and numeric retention controls can still be
reported conditionally on reaching the reviewed startup mapping. The pinned
[entrypoint](https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/docker/entrypoint.sh)
uses `set -u`; an absent `HOME` in captured Docker configuration does not prove
what the launched process would receive or that startup would succeed. An
unknown workspace path remains a retention blocker, and the workspace catalog
remains uninspected.

The parser reads the secret-bearing Git-sync override JSON only in the owned
SQLite working copy, after the B01d schema and WAL checks. It accepts at most
1,024 rows, 64 KiB per override and 1 MiB in total. It rejects unsupported types
for the selected controls, unknown override fields and malformed JSON instead
of coercing them into favorable defaults.
It emits fixed codes, counts and selected Boolean/numeric observations, without
raw JSON, repository URLs, tokens, identifiers or secret decryption.

### Git-sync controls

Under the pinned reference mapping, automatic eligibility requires effective
enabled=true, a nonempty repository configuration and a positive per-row
interval. Database overrides take precedence over the selected environment
defaults; the interval is a saved override rather than an environment setting.
An interval of zero removes automatic eligibility, while manual controls can
still be eligible. Credential resolution, due times, actual connectivity and
manual authorization are not established. See
[override resolution](https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/git_sync/config_override.py)
and the [Git-sync loop](https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/git_sync/loop.py).

`SELECTED_AUTOMATIC_SYNC_CONTROLS_INELIGIBLE` is a narrow control observation.
The reference application still starts the Git-sync loop, scheduler, dispatcher
and watchdog, runs database startup work, and may create a local Git-sync row.
It does not follow that background startup is inert or that Git sync is absent.
See the pinned [application startup](https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/app.py).

### Stream supervisor

The selected supervisor gate is the conjunction of streams-enabled and a
nonempty configured Slack-app list. Reference defaults are enabled=true and an
empty list. The report distinguishes whether those controls request the
supervisor; it does not prove that all integrations are absent. No external
connection is attempted by the diagnostic. See
[configuration](https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/config.py)
and the [stream supervisor](https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/streams/supervisor.py).

### Retention and cleanup

The reference values have different meanings; zero is not a universal disable
switch:

| Setting | Reference default | Meaning of zero |
| --- | ---: | --- |
| Local workspace retention | 604800 seconds (7 days) | Skips the local workspace purger |
| Integration-event retention | 14 days | Sets the cutoff to now; pruning still selects older events |
| Cloud sandbox cleanup delay | 0 seconds | Eligible cleanup is immediate; a positive value defers it |

These semantics come from the pinned
[configuration](https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/config.py)
and [watchdog](https://github.com/OpenHands/automation/blob/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation/watchdog.py).
The deferred sandbox sweep is cloud-only. Local workspace purging can discover
orphan UUID directories that have no run row, so zero selected event/run counts
cannot establish an empty filesystem catalog or the absence of retention
effects. The diagnostic always leaves complete workspace retention unqualified.

## Release remains separate

Exit zero means a report was produced, including reports with errors or unknown
components. Invalid options exit two. Read the fixed error codes and evidence
flags; neither exit code authorizes startup. A `verified` background component
describes only the named selected controls.

Effective per-conversation profile/tool/confirmation behavior, active compiled
server semantics, runtime hooks and fallbacks, the conversation/workspace
catalog, all-request accounting, scoped cleanup, and the approved live workload
window still require their own evidence. Global settings and existing profiles
or conversations remain unchanged. Use the qualification plan's release gates
for any later activation; this guide adds no activation or policy-application
permission.
