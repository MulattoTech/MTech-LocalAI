# Satelligence engineering checkpoint — policy proposal and background controls

**November 20, 2026 (America/Chicago), SAT-B01e.** The new policy checker produces
a reviewable proposal for a future conversation, and the background diagnostic
resolves selected saved/configured controls against the stopped deployment.
**Startup admission remains BLOCKED.** The proposal was not applied, and no
runtime or model was activated.

## Publication identities

| Role | Identity |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Development branch | `satelligence/offline-policy-proposal-20261120` |
| Published parent | `ddff863efd979da78796749c4bdedeb61f542257` |
| Parent tree | `aaeb14099cdcbdd7437371d84adf081e7a8a6b43` |
| Windows worktree | `C:\Tools\Dev\MTech-LocalAI-Policy-20261120` |
| Draft base | `satelligence/offline-admission-20261120` (PR #8) |
| Existing executable-source pin | `8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0` |
| Publication/readback tracker | [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2) |

The exact new commit/tree, draft PR, remote readback and observed CI state are
recorded in issue #2 after publication. Scratch verification commits are not
publication identities. Main and recovery remain at
`6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463` and
`e8e552c2a9f424eda4f6cee58b185704aa01529b`. PR #1 remains draft and
unmerged. Desktop shortcuts still point to their prior checkouts.

The [operator guide](../agent-canvas/POLICY-PROPOSAL.md) documents both commands,
their limits and interpretation. The original
[offline admission checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-OFFLINE-ADMISSION.md)
and [unreleased live plan](../agent-canvas/LIVE-QUALIFICATION.md) remain intact.

## Actual policy proposal

The [proposal generator](offline_policy_proposal.py) ran against the existing
private B01d snapshot at **02:28:36 CST**
(`2026-11-20T08:28:36.134812+00:00`). It reported no errors and
preserved the snapshot, both profile references and all untargeted fields.

| Selected saved-field comparisons | Matches | Mismatches | Unverified |
| --- | ---: | ---: | ---: |
| Original captured settings | 37 | 8 | 0 |
| In-memory analytical copy | 43 | 2 | 0 |

The six groups use seven fixed assignments:

| Proposed control | Reference target |
| --- | --- |
| Ordinary retries | `num_retries = 0` |
| Request timeout | `timeout = 180` seconds |
| Prompt caching | `caching_prompt = false` |
| Tool specification | Exactly one `terminal` specification with empty parameters |
| Condenser | `enabled = false`; retain its kind and other fields |
| Confirmation mapping | `confirmation_mode = true` plus `security_analyzer = "none"` |

These targets belong to a **future new-conversation proposal**. The generator
does not produce a settings replacement, JSON Patch or executable launch
request, and has no apply/output-file option. The analytical copy is never
returned or written. Database members are integrity-checked but this command
opens no SQLite connection.

The two remaining comparisons are the saved `active_profile` and
`active_agent_profile_id` references. They remain present and unchanged.
They are not harmless labels: the pinned Canvas path performs default-profile
migration when needed and selects stored profiles. Some profile API helpers can
seed or select profiles and write pointers. Matching global fields therefore
cannot establish the policy of a new Canvas conversation. The SDK's explicit
agent-settings request is a separate request shape, mutually exclusive with
profile selection; the ordinary Canvas local path requires a profile ID.
See the guide's immutable source references.

The safe proposal receipt SHA-256 is
`5a8bfa6ed46ee6e4d31a21ee82463e54c991509f2547fd4f40a6abf24a6159b0`. No private values, profile
names/IDs, credentials or individual private-file hashes were published.

## Actual stopped background observation

The final observation ran **02:37:08–02:37:45 CST**, from
`2026-11-20T08:37:08.488826+00:00` to
`2026-11-20T08:37:45.296241+00:00`: **36.797 seconds,
178 bounded read commands**, no operational errors.

All four guards observed the same **174-container inventory**, the captured
stopped target and **one shared-state user**. All **19 public files** matched in
both source passes. Two fresh reads of the five known private paths matched the
original snapshot, including the present database/WAL/SHM and absent rollback
journal. Target configuration readbacks matched the guarded configuration.

The [new source contract](offline-background-contract.json) adds eight
automation files, totaling 175,905 bytes, to the existing eleven-file contract.
It covers configuration, Git-sync override/loop/secret-store behavior,
watchdog retention, stream supervision/Slack and workspace utilities. Its
canonical SHA-256 is
`48f44a658bd248fc8873d5d2ea3a824f2690cb2d4900745a351a6659fc347633`.
All eight public bodies also match immutable upstream Git blobs at automation
commit `1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e`.

### Selected control findings

| Component | Actual result | Qualification limit |
| --- | --- | --- |
| Automatic Git sync | One configuration row; zero eligible, one ineligible, zero unknown; zero resolved positive intervals | Selected controls only; loop absence and due-time/secret behavior are not qualified |
| Git-sync interval | The one row resolves to interval zero under the reference mapping | Does not authorize a manual sync |
| Manual Git-sync controls | Zero eligible and zero unknown rows | No manual operation or connectivity test was performed |
| Stored Git-sync secret overrides / lease timestamps | Zero nonempty secret-override rows and zero lease-timestamp rows | No secrets were decrypted |
| Stream supervisor | Zero configured apps; selected controls do not request the supervisor | Does not establish absence of all integrations or other consumers |
| Selected retention-related tables | Zero integration-event, run and scheduled-cleanup rows | Filesystem orphan/workspace candidates remain uninspected |
| Retention settings | Workspace 604800 seconds; events 14 days; sandbox delay 0 seconds | Settings projection does not qualify complete retention effects |
| Derived workspace path | Unknown (`null`) | Configured HOME and explicit workspace override were absent |

The three retention quantities have different semantics. Workspace zero would
skip that local purge; event-retention zero would still prune older events; a
sandbox cleanup delay of zero means immediate eligible cleanup. The actual
projected values above were not changed. The workspace catalog remains unknown.

The Git-sync loop, scheduler, dispatcher and watchdog still start under the
reference application mapping, and SQLite startup runs migrations. Local
Git-sync row creation, secret resolution and Canvas profile migration can also
have stateful effects. Inactive selected controls do not establish an inert
startup. No application code was imported or executed by these diagnostics.

The safe final observation receipt SHA-256 is
`f569e094c469c01d2e7e29e654e258ff07b3295a3d586045d907514943def20a`.
Two matching reads under stopped observations are not an atomic filesystem
snapshot, a lock against unknown host writers, or attestation of the active
compiled server. The report's scope remains conditional on reaching the
reviewed startup mapping.

## Native HOME finding and correction

The first observed attempt ran from
`2026-11-20T08:32:25.499079+00:00` to
`2026-11-20T08:33:06.794649+00:00`. After
**178 commands / 41.281 seconds**, its final projection returned
`BACKGROUND_HOME_UNQUALIFIED`; it did not produce a completed observation.
That receipt is retained at SHA-256
`6676c910f59d147f7888c47e57f57e0a1433ad535739caf805f889d4f8c723f6`.

A separately bounded, metadata-only diagnostic used 35 commands and two matching
guards to confirm that configured HOME and an explicit workspace override were
both absent. It emitted only presence/comparison Booleans, with receipt SHA-256
`43c48ae540f7cf3e5217ded46336107ff02eeac35cc8003fa610c9011a3ae6b0`.

The first implementation coupled that path uncertainty to every control
projection. The correction preserves the uncertainty on the path field:
an explicit workspace path is compared directly; otherwise an observed HOME
supports the derived comparison, and absent configured HOME yields `null`.
Independent Git-sync, stream and numeric-retention controls remain reportable.
Neither effective runtime HOME nor successful startup is inferred. The pinned
entrypoint uses `set -u`; genuinely unset process HOME could prevent it
from reaching automation. No configuration value was set to obtain a pass.

Two focused methods reproduced the prior behavior against exact source
`e64ee29e46d4274aa7b1b2487d282082d65c956c78288d0f7a06fd6e2e6054f6`:
one assertion failure and six subtest errors. The corrected expectations pass.
The RED log SHA-256 is
`688553d084d1077349827e603a8343d040dd0069606ef5b6afc27c9222cac82d`.
The initial failed receipt remains distinct from the successful later one.

## Deterministic and native verification

| Check | Final result |
| --- | --- |
| Complete independent Linux offline suite | **146/146 passed**, no skips, exit 0; 1.594 seconds |
| Complete Windows Python 3.12.10 offline suite | **144 passed, 2 skipped**, zero failures/errors; 146 cases, exit 0; 5.563 seconds |
| New policy/background cases within those totals | **49**: 20 proposal and 29 background cases |
| PowerShell 7.6.10 header/options fixture | **28/28 passed**, exit 0; LF/CRLF variants checked |
| Python syntax | **47 files parsed** |
| PowerShell syntax | **12 scripts/modules parsed**, zero errors |
| Independent source and operator-guide review | Approved for this bounded offline scope |

The two Windows skips are the existing real-symlink creation fixtures that lack
the required OS privilege. They pass on Linux. Other Windows reparse, hard-link,
replacement and identity guards remain separately exercised. Skips are not
reported as passes.

The final Windows suite was recorded at
`2026-11-20T08:37:08.488310+00:00`. Linux used Python 3.12.14.
No model, service, installed private database or external endpoint is used by
the fixtures. They exercise real synthetic SQLite/WAL files, private-content
canaries and a command ledger that rejects unexpected operations.

| Evidence receipt | SHA-256 |
| --- | --- |
| Final Linux validation | `efb1297d9f5cea8587c3e3f63176c465150fe78edf15f3829b9c06c3c0b8f358` |
| Final Linux complete-suite log | `9e46f6e9c4364c4c5d9ca9fc794d174ddfdbfe54c57e186c7459f4c2c424f1dd` |
| Final Windows validation | `cf9e8fc5838c582659794cdffbbd50fb6e47da5c3e92139e865ccda1ae4019fc` |
| Final Windows complete-suite log | `053265a096138ea790346277f1e7591325895ad8f83bd92858a66788d17215f1` |
| Native PowerShell validation | `b56171387e549556fcd0a664f903462a9a5237fe287f3181f23aff5dc282bb75` |

| Frozen new implementation/test/contract | SHA-256 |
| --- | --- |
| `offline_policy_proposal.py` | `673a1edb9499ad3993a662d69c002040e251c39fc26fb1947cf0c5b50090cad3` |
| `test_offline_policy.py` | `a8ba0e45afe13675dbed3d8a83af82d4d338dc72877a011ef402ecb7608ef549` |
| `offline_background.py` | `02dbc05d30234dbf64ccf57c08e4324f795d2ac460b5d62cb4766f7ade8409c4` |
| `test_offline_background.py` | `b6a94291a113e4f9ee1eb5c592571882b25fb1081a837aee6b7dca69a433500a` |
| `offline-background-contract.json` | `79985c84015cd888fc16ce789ffd4b929e27a924a4cc889fb8bd0b9eecbd9d58` |

Hosted CI is a separate publication readback in issue #2. These local results
do not establish a hosted CI pass or live task acceptance.

## Preservation and remaining work

The before/after records retained all **32 protected controller/lock/relay file
hashes**, **eleven existing checkout HEAD/branch/status records**, and **four
captured stopped-container records**. The final read was at **02:38:09 CST**
(`2026-11-20T08:38:09.304176+00:00`), receipt SHA-256
`101a2c029c03e5bbcbbbd47984fb990d361e21c905be3c310d0833a9cc94f5d6`. The primary checkout's two
untracked entries and MTerm fleet's twelve dirty entries were preserved.
All 35 prior acceptance entries remain unchanged; this observation is entry 36.

No service or model was started, no container exec or inference was submitted,
no live setting or database was changed, and no job was cleared. Actual LM
Studio loaded-model state was not queried. Raw private files, override JSON,
environment values and secret-bearing profiles were not published.

The conversation/workspace catalog and pending-action associations remain
unqualified. The archive interface stats known paths but does not enumerate
children without content transfer. Docker documents direct access to
daemon-managed volume storage as unsupported, while WSL UNC access can
auto-start a distribution; neither is a qualified substitute here. See
[Docker storage](https://docs.docker.com/engine/storage/#volume-mounts) and
[Microsoft WSL interop](https://learn.microsoft.com/en-us/windows/dev-environment/wsl-interop#access-linux-files-from-windows).

The most direct next engineering task is a bounded saved-profile adapter,
starting with the named LLM profile: it resolves to a separate JSON file and
can support selected nonsecret comparisons without decrypting credentials.
The current snapshot contains the reference and current inline settings, not
that authoritative profile file. A provider-connection reference introduces
another unresolved dependency. The adapter must qualify its exact additional
source/file read before acquisition. See the pinned
[LLM profile store](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/llm/llm_profile_store.py).

The agent-profile UUID is embedded in a renameable JSON file; resolving it
requires bounded content inspection of the profile catalog, not only child
names. See the pinned
[agent-profile store](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/profiles/agent_profile_store.py).
Conversation/workspace inspection also needs a qualified catalog mechanism. A finite,
networkless metadata helper with this volume mounted read-only is a possible
separately reviewed execution mechanism; no helper container was implemented
or started by this slice. Referenced profile JSON also requires selected
content projection, not only child-name metadata. Do not guess a filename
from the active agent-profile UUID or import a profile store to inspect it.

Effective new-conversation policy, active compiled-server semantics, runtime
hooks/tools/fallbacks, cumulative all-request accounting, exact-instance cleanup
and a fresh workload window remain release prerequisites. Full SAT-B01 remains
pending. Historical Gates 0–2 remain recorded, Gate 3 remains unqualified,
and `ready_for_unattended_coding=false`.
