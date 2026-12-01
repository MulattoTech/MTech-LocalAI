# Satelligence engineering checkpoint — saved LLM profile

**November 20, 2026 (America/Chicago), SAT-B01f.** A bounded observer now reads
one LLM profile selected by the verified settings snapshot at the captured
state-volume reference root. The actual file was present and produced
**7 matching, 6 mismatching and 4 unverified selected comparisons**.
**Startup admission remains BLOCKED.** No settings were applied and no runtime
or model was activated.

## Publication identities

| Role | Identity |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Development branch | `satelligence/offline-llm-profile-20261120` |
| Published parent | `3cf94faa1786102c47143a5715d98d76219724c3` |
| Parent tree | `7d5eb66e4dbb4a77550bb4b262cf83b8bbef4029` |
| Windows worktree | `C:\Tools\Dev\MTech-LocalAI-Profile-20261120` |
| Draft base | `satelligence/offline-policy-proposal-20261120` (PR #9) |
| Existing executable-source pin | `8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0` |
| Publication/readback tracker | [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2) |

The exact new commit/tree, draft PR and hosted-CI readback are recorded in
issue #2 after publication. Scratch baseline commits are not publication
identities. Main and recovery remain at
`6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463` and
`e8e552c2a9f424eda4f6cee58b185704aa01529b`; the existing stack remains
draft and unmerged. Desktop shortcut targets were not changed.

The [operator guide](../agent-canvas/LLM-PROFILE-OBSERVATION.md) documents the
observation-only CLI, schema subset and result interpretation. The previous
[policy/background checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-POLICY-PROPOSAL.md),
[offline capture](ENGINEERING-CHECKPOINT-2026-11-20-OFFLINE-ADMISSION.md) and
[unreleased live plan](../agent-canvas/LIVE-QUALIFICATION.md) remain intact.

## Actual stopped observation

The reviewed [adapter](offline_llm_profile.py) ran from
**03:09:01 to 03:09:38 CST**, or
`2026-11-20T09:09:01.013145+00:00` through
`2026-11-20T09:09:38.316100+00:00`.
It completed in **37.297 seconds**, made **174 bounded read commands**, and
returned no operational errors.

All four guards matched the same **174-container inventory** and **one
shared-state container**, the stopped target. All **19 public source files**
matched twice. The two settings reads matched the existing B01d snapshot, and
the two selected-profile reads matched each other in bytes and metadata.
Parent-directory observations also matched before/after and between rounds.
The final input-snapshot integrity/identity check passed.

The safe command ledger recorded:

| Read category | Count |
| --- | ---: |
| Public source bodies | 38 |
| Public source HEAD calls | 44 |
| Settings bodies | 2 |
| Settings HEAD calls | 6 |
| State-root directory HEAD calls | 4 |
| Profiles-directory HEAD calls | 4 |
| Selected-profile HEAD calls | 4 |
| Selected-profile bodies | 2 |
| Docker identity/inventory/configuration/volume reads | 70 |

Exactly one canonical profile name was used. The profile directory and selected
file were present. No database member was freshly read, no SQLite connection
was opened by the observation, and no profile body was persisted. Existing
snapshot database/sidecar members were integrity-checked as local input.

The safe observation receipt SHA-256 is
`1f08a4568c4b3bf2a86d8ff0d63d67eba2983fd190166fe626c77e71cca6b509`.
This receipt contains bounded public results and source identities, not the
private profile name, JSON, credentials or per-private-file hashes.

### Selected saved-field findings

The file supports the adapter's strict flat schema-1 subset. Its 17 direct
comparisons produced the following results:

| Comparison | Observed comparison |
| --- | --- |
| Local model matches fixed pilot target | Match |
| Local base URL matches fixed pilot target | Match |
| API mode explicitly equals chat | Mismatch |
| Direct API-key authentication selector | Match |
| Subscription disabled | Match |
| Input-token limit equals pilot target | Unverified |
| Output-token limit equals pilot target | Mismatch |
| Message-character limit equals pilot target | Mismatch |
| Ordinary retries disabled | Mismatch |
| Request timeout equals pilot target | Mismatch |
| Streaming disabled | Match |
| Prompt caching disabled | Mismatch |
| Native tool calling enabled | Match |
| Provider reference explicitly null | Unverified |
| Subscription vendor explicitly null | Unverified |
| Extra headers explicitly null or empty | Unverified |
| Extra request body empty | Match |

The six adverse comparisons are API mode, output/message limits, ordinary
retries, timeout and prompt caching. Their current private values are not
published. The fixed pilot targets and expected types are in the guide.

An unverified comparison is not converted to a match or a guessed default.
The reference serializer normally omits nullable fields, but the adapter does
not fill omitted selected values from class defaults or current inline settings.
Only the separate provider-field absence was explicitly established below;
the other unverified comparisons are left as reported.

These are comparisons against a **separate stored LLM profile**. They do not
replace the earlier 45-field settings proposal, which analytically changed
37 matches / 8 mismatches into 43 / 2 while preserving both profile references.
The newly observed profile's different controls confirm why matching inline
global settings alone could not establish future-conversation policy.
Neither artifact has been applied.

### Provider, credential and root findings

The selected profile had no `provider_connection_id` key. The report
therefore uses `PROVIDER_REFERENCE_ABSENT_FROM_SAVED_FILE`, with
`reference_field_present: false`, while the direct explicit-null comparison
remains unknown. No provider-connection file was read or resolved. The pinned
loader normally skips lookup for a falsey reference; this observation still
does not qualify an effective endpoint, credential or whole-profile load.

Configured `HOME` and `OH_PERSISTENCE_DIR` were both absent.
`configured_base_matches_reference_root` remains `null`, and
`effective_runtime_base_attested` remains false. The file was observed
under the fixed captured state-volume reference root; no alternate root was
searched and no running process's home directory was inferred.

Credentials remain undecrypted and unvalidated. The agent-profile UUID,
effective new-conversation policy, active compiled-server semantics and other
runtime consumers remain unqualified. The absence of an additional explicit
fallback mismatch does not establish that runtime fallback is disabled.

## Source qualification and acquisition boundary

The [new contract](offline-llm-profile-contract.json) adds eight SDK/server
Python sources totaling **243,264 bytes** to the original eleven-file contract.
Its canonical SHA-256 is
`54604bf09e119e50d85410d1dc6c21598b3db5502b2bb38e30fd24eeb6879c5d`.
The eight public reference bodies also match immutable Git blobs at SDK commit
`504a88cab0fb48ee5226238ad7b8f1d865fa84a8`.

Those sources cover the store factory, path resolver, LLM profile store,
flat LLM serialization, provider connections, secret serialization/cipher
boundaries and provider-specific normalization. The eight background-control
pins and earlier background observations remain in B01e; they are not substituted
for this slice's profile-source evidence.

The new [profile HEAD helper](Get-DockerProfileMetadata.ps1) permits only the
fixed state root, its profiles directory and a single validated profile leaf.
The original B01d helper, source contract and parsers are unchanged. The
canonical name comes only from the verified saved pointer: one lowercase
`.json` suffix may be removed, then a full-string 1–64-character ASCII
grammar is required. The helper never removes a second suffix.

Before accepting the profile body, the adapter validates ordinary-directory
metadata for both fixed ancestors and ordinary-file metadata for the leaf.
It accepts at most **64 KiB of profile content**, with separately bounded tar
transport overhead, one exact regular USTAR member and strict bounded JSON.
There is no extraction, catalog enumeration, application import, secret
decryption, caller-selected root, arbitrary-file option or apply operation.

Upstream Docker's [path-stat implementation](https://github.com/moby/moby/blob/e4a1cf166e421bb6e05ff64b674681dfcf527bb0/daemon/containerfs_linux.go)
uses `Lstat` on the requested path; ancestor checks therefore use separate
HEAD requests without trailing slashes. That upstream source explains the
metadata contract, not exact installed-build attestation. The adapter's
evidence remains two matching stopped observations, not an atomic snapshot,
filesystem lock or proof against every possible host writer.

## Deterministic and native validation

| Check | Final result |
| --- | --- |
| Complete independent Linux offline suite, Python 3.12.14 | **176/176 passed**, zero skips/failures/errors; 2.091 seconds; exit 0 |
| Complete Windows offline suite, Python 3.12.10 | **174 passed, 2 skipped**, zero failures/errors; 176 cases; 6.625 seconds; exit 0 |
| New Python profile cases included in both suites | **30** |
| PowerShell 7.6.10 fixtures | **85/85 passed**: 28 existing + 57 new profile cases |
| PowerShell parse | **14 scripts/modules**, zero errors |
| Python syntax | **49 files parsed** |
| Local Markdown targets | **114 checked**, none missing |
| Independent implementation and operator-guide reviews | Approved for this bounded scope |

Linux ran at `2026-11-20T09:07:05.158117+00:00` through
`2026-11-20T09:07:07.513550+00:00`; Windows ran at
`2026-11-20T09:08:02.867720+00:00` through
`2026-11-20T09:08:09.493471+00:00`. The two Windows skips are existing
real-symlink fixtures whose creation privilege was unavailable. They pass on
Linux; skips are not counted as passes.

New fixtures exercise canonical names, strict schema/JSON, private-value
canaries, missing-field/type uncertainty, provider dependencies, source/helper
pins, parent directories, hostile archives, stable absence, pointer/content/stat
drift, identity/environment changes, final snapshot replacement, deadlines and
CLI restrictions. The command ledger rejects unexpected operations, profile
retargeting, fresh database copies, database opens and real process/network
fallback. Native PowerShell fixtures exercise pure paths/header parsing and
invalid options without opening the Docker pipe.

An initial independent provider test asserted that an omitted field must make
the separate dependency result unknown. Pinned-source review rejected that
expectation: raw-field comparison uncertainty and explicitly labelled saved-file
absence are different claims. The final tests verify both without promoting
endpoint or runtime readiness. The initial log is retained as a **test
expectation correction**, not a validated production defect or production RED.
No historical production failure is fabricated for this new feature.

| Evidence | SHA-256 |
| --- | --- |
| Linux validation receipt | `d33a3be564ead49dd688905ebf6465146d085d2dda1899779f292edc1261285b` |
| Linux complete-suite log | `15594b854ca58757baa6dc9cb459db98fbb0271bd3236756bbeb76e3b5e9baa1` |
| Windows validation receipt | `35d0f730cc8a75bf3bf455e50a39f736b9b435b59b57857ee3f969f57ff887d8` |
| Windows complete-suite log | `44e820792623d61fbb05e95ab721505b09449b1941f792341601a9d243acedd6` |
| PowerShell validation receipt | `95f79e9dea2e503c30c365bed7cc43d335254c60591fe1591f361207b52686cc` |
| Provider expectation review | `6eb5cbaab6599d2d946d79187353ebecc50a8117692446ebfd0320ae53cff5f9` |

Hosted CI is separately recorded against the published commit in issue #2.
Local/native deterministic passes are not a live workload acceptance.

## Frozen implementation identities

| File | SHA-256 |
| --- | --- |
| `offline_llm_profile.py` | `19e38544063c0bae5bebd231a6174ad1c8a6d130c1b6e288a10db1e48a6eefea` |
| `test_offline_llm_profile.py` | `3e0f7c0eb99ede0c388b3f7c9166f23eaa12ead12f7ccbfff1b36d3f4d3b666f` |
| `offline-llm-profile-contract.json` | `a2433be57250026d7d6232cbf42ab1c2f6eec01958564ecd1070ec2e1f4afa4b` |
| `Get-DockerProfileMetadata.ps1`, canonical LF | `d206241a3145c9162a150b92b9cc88623d0b60908315b79975924c4a3774798c` |
| `Test-DockerProfileMetadata.ps1`, canonical LF | `c77b1c63fe85513e07900aafa3be4885dce62d5c95e0b416290d66056519f6bf` |

## Preservation and remaining work

The baseline timestamp is
`2026-11-20T08:53:36.739985+00:00` (**02:53:36 CST**).
The final preservation observation was **03:10:22 CST**
(`2026-11-20T09:10:22.526536+00:00`). All **32 protected file hashes**,
**12 pre-existing checkout HEAD/branch/status records**, and **four stopped
container records** matched. Existing untracked and dirty work was preserved.
The original private snapshot passed its final unchanged check. All 36 prior
acceptance entries remain intact; this checkpoint adds entry 37.

The baseline receipt SHA-256 is
`edab29d80ea44506ddb55acab557ca388278dee5aabfe72ef70cf7e1d7ec0555`;
the final preservation receipt SHA-256 is
`1d1f4e26848809b095e6ca9e8496b9c59795a8a62425379671a6c43a5881028a`.

No service or model was started, no container exec or inference was submitted,
no live setting or database was changed, and no job was cleared. Actual LM
Studio loaded-model state was not queried. Profile bytes remained in memory;
no provider connection, agent-profile catalog, conversation or workspace catalog
was acquired.

The next engineering dependency is resolving the saved **agent-profile UUID**.
It is embedded in a renameable profile file, so it must not be treated as a
filename. Qualify a bounded catalog-content mechanism and the pinned agent-profile
schema before any new private acquisition. That next scope must preserve
unknown runtime-root selection and account for duplicate IDs, unknown schemas,
nonregular members, byte/count limits and missing references. No catalog
mechanism or helper container was implemented or started by this slice.

The newly observed LLM mismatches must feed a reviewable effective pilot policy
after selection dependencies are resolved. They are not an instruction to
rewrite a live profile or clear a reference. Conversation/pending-action
associations, workspace retention candidates, startup migrations/background
effects, active compiled-server behavior, runtime tools/hooks/fallbacks,
cumulative all-request accounting and exact-instance cleanup remain open.
Full SAT-B01 remains pending, Gate 3 remains unqualified, and
`ready_for_unattended_coding=false`.
