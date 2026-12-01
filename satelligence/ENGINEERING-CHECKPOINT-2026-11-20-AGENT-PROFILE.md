# Satelligence engineering checkpoint — saved agent profile

**November 20, 2026 (America/Chicago), SAT-B01g.** The bounded stopped-container
observer found one supported catalog profile and one unique match for the saved
agent-profile UUID. Its canonical saved LLM reference agrees with the settings
reference. The selected agent controls produced **9 matches, 5 mismatches and
1 unknown out of 15**. **Startup admission remains BLOCKED.** No profile or
settings policy was applied, and no runtime, model or conversation was activated.

## Publication and scope

| Role | Identity |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Development branch | `satelligence/offline-agent-profile-20261120` |
| Published parent | `5adfecbc708e53a04553a56960ab619e1a4d6f66` |
| Parent tree | `4390a6ddffb35f605c4f98d800e3b38d884abbae` |
| Windows code checkout | `C:\Tools\Dev\MTech-LocalAI-AgentProfile-20261120` |
| Existing snapshot | B01d `snapshot-v2`; exact separate path in the operator guide |
| Publication/readback tracker | [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2) |

New commit/tree, PR and hosted-CI results require later readback in issue #2.
Synthetic scratch commits are not publication identities. This slice does not
authorize merging, shortcut changes or activation of the
[live qualification plan](../agent-canvas/LIVE-QUALIFICATION.md).

See the [operator guide](../agent-canvas/AGENT-PROFILE-OBSERVATION.md), prior
[LLM-profile findings](ENGINEERING-CHECKPOINT-2026-11-20-LLM-PROFILE.md) and
[policy proposal](../agent-canvas/POLICY-PROPOSAL.md). All 37 prior acceptance
values were preserved and a separate observer-only 38th entry was added. These
results promote no runtime, inference, skills or task-acceptance gate.

## Actual stopped observation

The reviewed [observer](offline_agent_profile.py) ran from **03:36:49 to
03:37:29 CST**, precisely `2026-11-20T09:36:49.520847+00:00` through
`2026-11-20T09:37:29.708653+00:00`. It completed in **40.187 seconds**, made
**182 bounded read commands**, and reported no operational errors.

Four guards agreed on the **174-container inventory** and **one shared-state
container**, the stopped target. All **25 public pins matched twice**. Both
settings reads matched the snapshot; catalog member maps, bodies and metadata
agreed across rounds. Parent-directory and final snapshot-integrity checks
passed. Repeated observations are not an atomic snapshot or universal writer lock.

| Read category | Commands |
| --- | ---: |
| Public source bodies | 50 |
| Public source HEAD calls | 44 |
| Settings bodies / HEAD calls | 2 / 6 |
| State-root / agent-profiles directory HEAD calls | 4 / 4 |
| Catalog directory bodies | 2 |
| Docker identity, inventory, configuration and volume reads | 70 |

Complete supported identity validation found **one JSON profile and one unique
selected UUID match**. A lock file was present; ownership remained unverified.
Neither the UUID nor the filename is published here.

Fresh private content was the settings file and bounded recursive catalog
streams. Catalog bodies stayed in memory without extraction or persistence.
No LLM-profile, credential-store, conversation, event or workspace-catalog body
was requested. Old snapshot database/sidecar files were read as byte streams for
integrity, not opened as SQLite databases or freshly copied from the container.

### Selected saved-control findings

| Comparison | Result |
| --- | --- |
| OpenHands agent kind | Match |
| Expected `CodeActAgent` class | Match |
| Explicit terminal-only tool specification | **Unknown** |
| One tool at a time | Match |
| Classifier disabled | Match |
| Meta-profile reference explicitly absent | Match |
| MCP selection explicitly empty | **Mismatch** |
| Secret selection explicitly empty | **Mismatch** |
| Integration selection explicitly empty | **Mismatch** |
| Persona override explicitly absent | Match |
| System suffix explicitly absent | Match |
| Condenser has no LLM under the reference mapping | **Mismatch** |
| Critic disabled | Match |
| Iterative refinement disabled | Match |
| Public-skill selection explicitly empty | **Mismatch** |

The Boolean results do not reveal null versus a particular nonempty selector,
and the unknown terminal-only result does not establish a tools representation.
No raw value is inferred. The component is
`SAVED_AGENT_FIELDS_DIFFER_FROM_PILOT`, with exact counts **9 / 5 / 1**.

The separate LLM comparison is
`SAVED_AGENT_LLM_REFERENCE_MATCHES_SETTINGS`. It establishes equality of the
canonical saved lookup targets only. This run did not refresh the earlier
LLM-profile body, validate an effective endpoint, decrypt credentials or observe
the model selected by a running conversation.

### Skills, root and remaining uncertainty

Skill observations were `no_discovered_skill_exclusions: true`,
`public_catalog_disabled: false`, and `reference_mapping_loads_project_skills:
true`. No exclusions does not disable discovery; project loading is a reference
mapping, not live evidence. The skill catalog was not read and
`all_skill_loading_disabled_verified` stayed false.

Neither `HOME` nor `OH_PERSISTENCE_DIR` was captured; the configured-base
comparison remained null and runtime-base attestation false. Only the fixed
reference root was observed, without an alternate search or runtime-home claim.

Credentials remain `CREDENTIAL_STORES_UNINSPECTED`; no store was requested or
secret decrypted. Opaque catalog fields can contain credential-like bytes.
Secret validity, whole-profile loadability, effective policy, compiled behavior
and startup effects remain unqualified. `effective_profile_verified` is false.

## Qualified boundary and implementation

The [new contract](offline-agent-profile-contract.json) adds **six sources /
89,131 bytes** to the original eleven B01d and eight B01f pins. The added files
are the agent-profile store/schema, composition helpers, server selection
router, tool specification and tool defaults. Their reference bodies match Git
blobs at SDK commit `504a88cab0fb48ee5226238ad7b8f1d865fa84a8`; the actual stopped
deployment copies matched the contract twice. Its canonical SHA-256 is
`0e3eb8eadf30b5aacc64c733f1345fba10cae5d6d94a8bdbb7c009ce200e001a`.
Matching these Python sources does not attest to the active compiled server.

The [metadata helper](Get-DockerAgentProfileMetadata.ps1) permits two fixed
directories. Strict USTAR accepts the ordinary root, immediate JSON leaves and
optional empty fixed lock; links, nesting, duplicates, extensions, unexpected
files and malformed framing fail closed. Case is preserved; nothing is extracted.

Accepted limits are **50 JSON files, 128 KiB per file, 2 MiB aggregate JSON and
3 MiB raw tar per round**. The shared deadline defaults to 120 seconds, allows
at most 300 seconds, and has a 256-command ceiling. Eight-second directory HEAD
requests share the remaining budget. Cancellation/filesystem overhead means
this is not a hard real-time guarantee for stalled operating-system calls.

Directory copying is recursive: unexpected private bytes can enter the bounded
transport before rejection. This is catalog-content scope, not metadata-only or
selected-file-only access.

All members require supported schema4 identities before selection. Duplicate
UUIDs and suffix round-trip ambiguity fail closed. Whole-schema validity and
loadability remain unqualified; application imports and invented defaults are absent.

## Validation and the genuine selector regression

| Check | Final result |
| --- | --- |
| Complete Linux offline suite, Python 3.12.14 | **220/220 passed**, no skips/failures/errors; 3.164 seconds |
| Complete Windows offline suite, Python 3.12.10 | **218 passed, 2 skipped / 220**, no failures/errors; 8.735 seconds; exit 0 |
| New Python observer cases included above | **44** |
| PowerShell 7.6.10 fixtures | **131/131 passed**: 28 existing archive + 57 existing profile + 46 agent-profile cases |
| PowerShell parse | **16 scripts/modules**, zero errors |
| Python syntax | **51 files parsed** |
| Local Markdown targets | **123 checked**, zero missing |
| Independent implementation and operator-guide reviews | Approved for this observation scope |

The two Windows skips were existing real-symlink fixtures lacking creation
privilege; both passed on Linux. They are not counted as Windows passes.
Synthetic fixtures covered archive limits/framing, identity/selectors, privacy,
pins, drift, deadlines, CLI restrictions and allowed command ledgers without
native containers, application endpoints or private state.

The initial native PowerShell helper failed **`reject_nul`: 45/46 passed** at
`2026-11-20T09:28:59.3472442Z`. Culture-sensitive comparisons accepted an actual
NUL-suffixed fixed directory-kind selector. This demonstrated noncanonical
selector acceptance, not arbitrary-path access. Explicit ordinal comparison
repaired the defect; the **46 assertions were preserved and all passed**.

The retained pre-fix helper SHA-256 is
`8c0c5d2effe90f20a85871b518e445be430032a2346891cde27161f84bcbdc2d`;
the pre-fix fixture is
`426f136bd899862f1bcfd4fc2c191f48543f46b9727cf50f14bc0f0a579c6b95`.
Final helper/fixture identities appear below. This is the iteration's genuine
RED-to-GREEN evidence. No Python production defect was observed in the new
fixtures; no historical failure or test-expectation correction is relabelled RED.

### Frozen source and evidence identities

| File | SHA-256 |
| --- | --- |
| `offline_agent_profile.py` | `4d0941a3615adabc95d643921223736785b0bcb96123f4692e77790efb6c0807` |
| `test_offline_agent_profile.py` | `2bb1dca689b9f4fdda81cea98b819bf4c70619f133e54f5c61689c07780fb360` |
| Contract raw file | `470066f163920d2e8c402b272dac9dc53c678f94cc546e06ce2857ed5b2439a1` |
| `Get-DockerAgentProfileMetadata.ps1` | `4c5c50ec4d95d02a197202d94f49ae862fda79d9b9763f30af42d5d53a792319` |
| `Test-DockerAgentProfileMetadata.ps1` | `5744dd8666debf09b4ef35e326356a504d8ccdfa848afbaddcf87a566bac36e6` |

| Safe receipt | SHA-256 |
| --- | --- |
| Actual stopped observation | `72e4eff629ff71412c3aac3c47a9de4a894fe61f67bf69a96c96ed9ebda3d58c` |
| Linux validation | `527b51d5262896f215b59766e964e6ece364e281dadeff91f743f43df059d97d` |
| Windows validation | `cbac936f0aa2fa1c75f59ad8dac7ed00653d3b632c32a9ac37d303fd4082f12c` |
| PowerShell validation | `ee4a2dfae77a9db5f88a67ae1dfb352090042ef0d3aedb062fdb39736caf0f0e` |
| Selector regression | `e2d184ded741acc6cebe23873228a5e0538b56403d0ef7a3d6ee41299fe13cb9` |
| Final preservation | `e0f5e2223efaf6927a517d769df4b2d47e4fe7758cd0599964b32b960099320a` |

These are safe receipt hashes, not private-body hashes. Hosted CI requires
published-commit readback in issue #2; local passes are not workload acceptance.

## Preservation and next bounded task

The baseline was recorded at **03:25:40 CST**
(`2026-11-20T09:25:40.521959+00:00`). The final preservation observation at
**03:38:10 CST** (`2026-11-20T09:38:10.843199+00:00`) matched all **32 protected
files, 13 pre-existing checkout records and four stopped-container records**.
Existing dirty/untracked work was preserved. No model load/inference, container
start/stop/exec, policy application or conversation submission occurred.

Next is a proposed **non-executing joint LLM/agent policy preview and isolated
pilot construction plan**, including resource and skill/plugin dependencies.
Inline settings can avoid profile selection without isolating ambient state: the
[conversation service](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/conversation_service.py)
reads persisted preferences and passes stored memory settings into launch;
[LocalConversation](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py)
discovers ambient user/project plugins and file agents during conversation
initialization. Empty plugin lists/false skill flags do not prove those sources
absent. The plan needs isolated HOME/state/workspace construction and binding.

These additional sources are reference-only, outside the 25 installed pins;
installed binding and qualification remain pending. No pilot construction or
startup is authorized by this checkpoint. Global defaults/profiles/conversations
remain unchanged. Startup admission remains BLOCKED; accounting, task/recovery
and scoped cleanup remain unqualified.
