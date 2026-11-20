# Observe the saved agent-profile selection

[offline_agent_profile.py](../satelligence/offline_agent_profile.py) observes the
agent profile selected by an existing, integrity-checked settings snapshot. It
reads a bounded catalog from the pinned stopped deployment, resolves the saved
UUID, and reports selected saved controls. **Startup admission always remains
`BLOCKED`.**

The catalog is a separate private-content scope from the
[single LLM-profile observation](LLM-PROFILE-OBSERVATION.md). The observer does
not apply the [policy proposal](POLICY-PROPOSAL.md), edit a profile, start the
application, execute a container, load a model, or run inference. It has no
target-name override, arbitrary directory, apply operation, or private
output-file option.

## Run the observation

Keep the reviewed code checkout separate from the existing B01d snapshot:

```powershell
$SatelligenceAgentProfileRoot = 'C:\Tools\Dev\MTech-LocalAI-AgentProfile-20261120'
$SatelligenceCapturedSnapshot = 'C:\Tools\Dev\MTech-LocalAI-Admission-20261120\.state\offline-admission-20261120\snapshot-v2'

python -B (Join-Path $SatelligenceAgentProfileRoot 'satelligence\offline_agent_profile.py') `
  --snapshot $SatelligenceCapturedSnapshot `
  --observe-stopped-container --json
```

The explicit `--observe-stopped-container` flag is required. The default shared
time budget is 120 seconds; `--timeout-seconds` accepts a finite positive value
no greater than 300 seconds. There is no snapshot-only catalog acquisition mode.
The snapshot selects and binds the references; the fresh catalog comes from
the stopped container.

| Exit code | Meaning |
| --- | --- |
| `0` | A report completed without operational errors; selected components can still be blocked or unknown, or the catalog/profile can be absent. |
| `2` | Invalid CLI input, including a missing explicit observation flag. |
| `3` | The report contains an acquisition, provenance, integrity, schema or other observation error. |

The JSON report separates `agent_catalog`, `saved_agent_profile`,
`llm_selection`, and `skills` within `components`. Read these results and
`errors`, together with `stopped_observation_complete`,
`settings_binding_verified`, `effective_profile_verified`, and `admission`.
Without `--json`, the CLI prints component statuses and fixed codes. Completion
of the observation is not approval to start a conversation. Dated test receipts
and actual observations belong in the engineering checkpoint; this guide
describes the supported operation and its limits.

## Fixed root and selection

The input must satisfy the original B01d manifest, member-integrity, source
contract, coherent-capture and supported-settings checks. The supported saved
settings envelope is version 7, with agent schema 10 and conversation schema 1.
Selection comes from its top-level `active_agent_profile_id`. The top-level
`active_profile` is used only for the separate saved LLM-reference comparison.

The sole catalog directory is:

```text
/home/openhands/.openhands/agent-profiles
```

An agent-profile UUID is stored inside a renameable JSON file. It is not an
ID-derived filename. The observer does not guess `<UUID>.json`, assume
`default.json`, search other roots, or ask the application to select or seed a
profile. The pinned [agent-profile store](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/profiles/agent_profile_store.py)
and [server router](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/agent_profiles_router.py)
define that lookup.

The factory normally resolves its profile base from a nonempty
`OH_PERSISTENCE_DIR`, otherwise from the user's home plus `.openhands`. Empty
override strings are ignored; a nonempty relative override uses the SDK's
import-time working directory. The observer compares captured configuration
with the fixed reference root and does not run that resolver. When both `HOME`
and `OH_PERSISTENCE_DIR` are absent from captured configuration, the base
comparison remains unknown. Absence from Docker configuration does not establish
the home a launched process would resolve. Even a matching configured-base
comparison leaves effective runtime path and compiled-server behavior
unqualified. Sources: [store factory](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/persistence/store.py)
and [path utility](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/utils/path.py).

## What the catalog read covers

This operation requests the **whole bounded directory tar stream** from the
stopped container. Docker directory copying is recursive. Unexpected private
members can therefore enter the transport before the decoder rejects them;
JSON-only acceptance does not mean that only JSON bytes were read at the
source. This is neither a metadata-only request nor a selected-file-only read.
Docker documents stopped-container copying and tar output in
[docker container cp](https://docs.docker.com/reference/cli/docker/container/cp/).

The observer accepts a deliberately small, uncompressed USTAR subset:

| Boundary | Accepted limit or form |
| --- | --- |
| JSON profiles | At most 50 immediate leaves |
| One JSON body | At most 128 KiB |
| Aggregate JSON bodies | At most 2 MiB per round |
| Raw archive | At most 3 MiB per round |
| Directory layout | One fixed root directory header and immediate ordinary file leaves |
| Store lock | Optional ordinary, zero-byte `.agent-profiles.lock` at the root |
| Names | Strict ASCII profile names; case is preserved |

These are accepted-content limits. Bounded readers can consume overflow
detection bytes and transport overhead before rejecting a response. The raw
archive cap is separate from the sum of accepted JSON bodies.

The decoder rejects PAX/GNU extensions, links, special files, nested directories,
absolute/traversing paths, duplicate member paths, temporary files, unexpected
members, invalid framing, and content beyond the supported limits. It never
extracts the archive. The optional fixed empty lock is an accepted store
artifact; it does not prove lock ownership or that the store has no writer.
The SDK uses temporary files during atomic saves, but this observer rejects
them instead of ignoring a potentially interrupted update.

The router's normal creation cap is 50 profiles. That does not guarantee that
the directory contains no more files. Overflow makes the observation
unqualified; it cannot yield a partial successful catalog.

## Repeated acquisition and preservation

Before fresh private container content is requested, the observer requires the
existing captured-container, image, daemon/context, volume/path and stopped
shared-writer checks. It also qualifies its fixed-path metadata helper and the
public source contracts. Uncertainty does not trigger application startup,
container exec, a helper container, or a fallback root search.

Two source passes check **25 pinned files**: the original 11 B01d files, eight
LLM-profile sources, and six agent-profile sources totaling **89,131 new bytes**.
The added files cover the agent store, schema, composition helpers, server
selection router, tool specification and canonical tool defaults. Exact
installed paths, sizes, hashes and immutable references are in
[offline-agent-profile-contract.json](../satelligence/offline-agent-profile-contract.json).
It binds both the original [state contract](../satelligence/offline-source-contract.json)
and the [LLM-profile contract](../satelligence/offline-llm-profile-contract.json).
Matching installed Python sources does not attest to the compiled active
agent-server binary.

The private acquisition uses two rounds. Each round checks ordinary-directory
metadata for the fixed state root and `agent-profiles` directory before and
after the reads, freshly reads the known settings file, requires its bytes to
match the existing snapshot, and reads the bounded catalog. The two rounds
must agree on settings, catalog presence, validated member maps, body bytes and
metadata. Archive member order itself is not a selection rule. Four Docker
guard passes and repeated configured-environment observations bracket the work;
the original snapshot must also remain unchanged.

Stable absence is reported as an observation at the reference root, not an
empty safe profile. Copy failures, unknown metadata, inconsistent rounds and
unsupported content cannot establish a complete catalog. These repeated
observations are not an atomic snapshot or a filesystem lock against every
possible host writer.

Settings and catalog bodies stay in bounded memory. No private catalog file,
extracted member, replacement settings file or new snapshot is created. Public
output contains fixed codes, counts and selected Boolean observations; it does
not print UUIDs, profile names, persona/suffix text, reference names, private
URLs, file hashes, body fragments or raw exception messages. Existing database
and sidecar members are integrity-checked as part of the input snapshot but are
not opened as SQLite databases or freshly copied from the container. This
operation does not request LLM-profile,
provider-connection, conversation, event or workspace-catalog bodies.

The native runner caps both output streams and enforces a shared deadline.
It allows at most 256 commands; directory HEAD calls request eight-second
timeouts within the shared remaining budget.
Parsing checks are cooperative; process creation/cancellation and filesystem
operations retain ordinary operating-system overhead. The configured timeout
is not a hard real-time guarantee for a stalled syscall.

## Complete identity before selected controls

Every accepted JSON profile must have a supported explicit **schema 4** identity,
an `agent_kind` of `openhands` or `acp`, a canonical UUID string, a nonnegative
integer revision, and a valid name matching its filename stem. Boolean values
do not stand in for schema/revision integers. The observer requires the complete
supported identity set; it does not skip corrupt or unrelated members to find
a favorable selected record.

An OpenHands identity must carry a canonicalizable nonempty `llm_profile_ref`.
An ACP identity must omit that field. An unrelated supported ACP identity can
be counted, but selecting ACP does not qualify the OpenHands pilot controls.
The adapter does not claim complete application validation of every unselected
profile.

UUIDs are compared exactly after requiring their canonical representation.
Duplicate UUIDs are rejected. The SDK's summary lookup would return the first
matching string; this observer refuses the ambiguity instead of choosing one.
Distinct case-sensitive names remain distinct; names and UUIDs are not
case-folded or Unicode-normalized.

For a leaf `<stem>.json`, the stem must match
`[A-Za-z0-9][A-Za-z0-9._-]{0,63}` in full, and the saved `name` must equal that
stem. A stem ending in the case-sensitive suffix `.json` is rejected. The
source lookup returns a file's stem and then passes it to a loader that removes
one `.json` suffix: `a.json.json` could therefore be found by UUID but cause a
subsequent load of `a.json`. The diagnostic requires the selected filename
mapping to round-trip without changing its target.

No SDK store or model is imported. Store constructors create directories and
locks; loads acquire locks and invoke migrations/validators. Router selection
helpers can seed/select a profile and persist a new pointer. The offline
observer performs none of those operations, generates no IDs, and does not
repair names or insert application defaults. See the pinned
[schema and migrations](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/profiles/agent_profile.py)
and store/router references above.

## Fifteen saved-control comparisons

For the uniquely selected OpenHands profile, the report compares explicit saved
values with the pilot's fixed targets:

| Comparison | Saved evidence required |
| --- | --- |
| `openhands_agent` | `agent_kind` is `openhands` |
| `expected_agent_class` | `agent` is `CodeActAgent` |
| `terminal_spec_only` | Exactly one tool: `{"name":"terminal","params":{}}` |
| `one_tool_at_a_time` | Integer `tool_concurrency_limit` is `1` |
| `classifier_disabled` | Boolean `enable_classify_and_switch_llm_tool` is `false` |
| `meta_profile_reference_absent` | Explicit `meta_profile_ref: null` |
| `mcp_server_selection_empty` | Explicit `mcp_server_refs: []` |
| `secret_selection_empty` | Explicit `secret_refs: []` |
| `integration_selection_empty` | Explicit `integration_refs: []` |
| `persona_override_absent` | Explicit `persona: null` |
| `system_suffix_absent` | Explicit `system_message_suffix: null` |
| `condenser_has_no_llm_under_reference_mapping` | Supported condenser settings explicitly disable it or select the no-op implementation |
| `critic_disabled` | Boolean `verification.critic_enabled` is `false` |
| `iterative_refinement_disabled` | Boolean `verification.enable_iterative_refinement` is `false` |
| `public_skill_selection_empty` | Explicit `public_skills: []` |

Missing selected fields remain unknown; the observer does not supply defaults
or coerce value types. Explicit null-target comparisons distinguish a present
non-null value from a missing field. An explicit resource selector `null` does
not match an empty-list target: null permits all resources
supplied through that channel, `[]` selects none, and a nonempty name list
selects a subset. No secret values are resolved. A known mismatch blocks the
saved-control component; otherwise unknown comparisons keep it unknown.
Matching the fifteen selected controls is still only a saved-field observation.

The null meta-profile reference is considered alongside the separate disabled
classifier comparison. In the reference schema, an enabled routing tool with a
null meta-profile reference can fall back to the runtime's first meta-profile;
null alone is not evidence that model routing is disabled.

`tools: null` invokes the reference default selection, which includes terminal,
file editor, task tracker and the LLM-switching tool, with browser selection
dependent on the runtime. `tools: []` is an explicitly bare agent. Neither
matches the explicit terminal-only target. The observer does not merge
duplicates, translate class-name aliases, or normalize parameters into a
favorable result. Sources: [tool specification](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/tool/spec.py)
and [tool defaults](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/tool/defaults.py).

The pinned settings schema distinguishes `llm_summarizing` and `no_op`
condensers. The comparison requires one of those explicit kinds and a Boolean
`enabled` field. Explicit `enabled: false` disables supported condenser
construction; an enabled `no_op` condenser leaves views unchanged. A missing
discriminator or enable flag remains unknown. Critic and
iterative-refinement controls are separate saved Booleans; their private model
and URL fields are not emitted. Source: [settings model](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/settings/model.py).

## LLM reference and skills remain separate

`llm_selection` compares the selected agent profile's `llm_profile_ref` with the
saved `active_profile` using the reviewed one-suffix LLM-name mapping. The
comparison concerns their saved lookup target only. This run does not read an
LLM-profile body, reuse an old LLM observation as fresh evidence, follow a
provider connection, or establish the effective model/endpoint a conversation
would use. Canvas launch overrides and profile migration remain outside this
saved-pointer comparison.

`skills` remains unknown even when `public_skill_selection_empty` matches.
`disabled_skills` is a deny-list: an empty list excludes nothing, and a nonempty
list cannot prove that every discovered skill is excluded. `public_skills: []`
only excludes the public tier. The reference composition helper sets
`load_project_skills: true`; user and project discovery are not established by
these saved selectors. The report keeps
`all_skill_loading_disabled_verified: false`. Source:
[profile composition and skill selection](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/profiles/resolver.py).

This schema has no conversation confirmation mode, security-analyzer selection,
agent iteration ceiling, request retry policy or token limit. Those controls
belong to other settings and launch inputs. A selected profile also does not
establish runtime hook/plugin discovery, all-request accounting, retained-state
effects or scoped cleanup.

## Use the result without activating the application

The observation can identify whether the saved UUID resolves uniquely, whether
the selected saved agent controls match the pilot, and whether its saved LLM
reference agrees with the separately selected name. That evidence helps locate
the correct policy object before proposing a future change. It does not apply
the new-conversation-only policy, change global defaults, or revise existing
conversations.

Continue to use the release gates in [LIVE-QUALIFICATION.md](LIVE-QUALIFICATION.md).
Effective profile behavior, skills, compiled runtime semantics, inference,
browser/task acceptance, telemetry and cleanup qualification remain unresolved
unless separately demonstrated. No matching count or process exit code grants
startup admission.
