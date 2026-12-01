# Satelligence engineering checkpoint — partial offline admission evidence

**November 20, 2026 (America/Chicago), SAT-B01d.** This iteration implements a
bounded stopped-container collector and conditional projection of known saved
settings and automation state. **Startup admission remains BLOCKED.** Complete
conversation/action evidence, retention effects, effective runtime policy,
cumulative inference accounting and exact-instance cleanup remain unqualified.

This is a development diagnostic and partial admission evidence, not full
SAT-B01d or SAT-B01 acceptance. No live qualification workload was released.

## Publication and execution identities

| Role | Identity |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Development branch | `satelligence/offline-admission-20261120` |
| Published parent | `932ba9b10046deb2940dc1679d44dbbed60342e0` |
| Parent tree | `448e06bf13448f7b0ed336acabf4e4cce2476ca3` |
| Windows worktree | `C:\Tools\Dev\MTech-LocalAI-Admission-20261120` |
| Draft base | `satelligence/supervised-qualification-plan-20261120` (PR #7) |
| Existing executable-source pin | `8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0` |
| Existing execution checkout | `C:\Tools\Dev\MTech-LocalAI-Verification-20261120` |
| Publication/readback tracker | [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2) |

The exact new published commit/tree, draft PR, remote readback and observed CI
state are recorded in issue #2 after publication. Scratch verification commits
are not published identity. Main and recovery remain pinned to
`6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463` and
`e8e552c2a9f424eda4f6cee58b185704aa01529b`. Desktop shortcuts are unchanged,
and PR #1 remains draft and unmerged.

## Implementation and interpretation

The [operator guide](../agent-canvas/OFFLINE-ADMISSION.md) documents the exact
scope, invocation, limits and unresolved release gates.

- [Collector](offline_admission.py): one pinned stopped container/image, fixed
  local Docker context/pipe/version, complete bounded container inventory,
  observed shared-volume quiescence, state-path checks, installed public-source
  verification, and two matching exact-file captures with repeated guards.
- [Windows metadata helper](Get-DockerArchiveMetadata.ps1): exact-path HEAD
  requests over the local Engine named pipe, a bounded header parser and shared
  cancellation deadline. It reads no response body.
- [Snapshot projection](offline_admission_state.py): strict manifest/member
  integrity, private JSON validation, conditional saved-profile checks, and
  selected automation-table counts through an owned disposable SQLite/WAL copy.
- [Installed-source contract](offline-source-contract.json): eleven exact public
  file fingerprints. Its canonical SHA-256 is
  `884785b87149ea473bcaa30ef7032bc94a49273a27297eb08a8ceb65ee40a097`.

Only `settings.json`, `automation/automations.db` and its `-wal`, `-shm` and
`-journal` sidecars may be copied from the state root. These are private content
reads, not metadata-only access. The complete files may contain prompts,
credentials or event payloads; only fixed aggregate/Boolean observations and
reason codes are emitted. No conversation directory or separate event file is
requested. No application module is imported, no migration is run, and SQLite
never opens the live source. Evidence copies remain in ignored private storage.

The collector rejects source drift, unsupported metadata, uncertain absence,
running shared-volume users, shadow mounts, unexpected inventory changes,
unsafe archives, oversized data, detected malformed or unsupported sidecars,
and changed captures.
Two matching copies and repeated stopped observations are not an atomic
filesystem snapshot or proof about unknown host writers. The standalone parser
treats capture provenance as caller-supplied, not a signed runtime attestation.

Exit zero means a report was produced, including a blocked or incomplete
report. Every report retains `admission: BLOCKED`; no exit code or component
count grants startup permission.

## Installed public source evidence

The captured Canvas image remains
`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`,
with OCI version 1.40.0 and source revision
`5095273deaddd77b3cf4ab252d6bdea3ec03ff6c`. Installed package metadata
independently reports agent-server **1.62.0**, SDK **1.62.0**, and automation
**1.32.1**. Build defaults alone were not used as installed-version evidence.

The installed startup script byte-matches the immutable
[Canvas entrypoint](https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/docker/entrypoint.sh).
Five installed Python files byte-match their immutable upstream Git blobs:

| Installed component | Immutable reference |
| --- | --- |
| Automation models, database initialization and application startup | [automation commit `1b571fd2…`](https://github.com/OpenHands/automation/tree/1b571fd2b93c4c6ea4a58eb237fc718a8f158e4e/openhands/automation) |
| Persisted settings envelope | [SDK persistence models](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/persistence/models.py) |
| Saved settings model | [SDK settings model](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/settings/model.py) |

The successful public discovery ran from `2026-11-20T07:43:40.160685+00:00`
to `2026-11-20T07:43:50.010636+00:00` (01:43 CST). Captured container identity,
stopped state, image, Docker context/endpoint, API version and daemon identity
matched before and after. The discovery inspected ten exact public paths; nine
small bodies were copied, and the executable was inspected only by HEAD.
The entrypoint/defaults had been copied separately with the same bounded
regular-file transport.

The active `/usr/local/bin/openhands-agent-server` is a **139,536,384-byte compiled
executable**. Its body was neither copied nor hashed. The
[SDK Dockerfile](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/docker/Dockerfile)
describes the binary build, and the matching Canvas entrypoint prefers it.
Installed Python source therefore supports a conditional serialization/schema
projection; it does **not** attest to active compiled-server behavior. The
automation launcher is a separate 299-byte `uvicorn` script with shebang
`#!/usr/local/bin/python`.

Supported projections require envelope version 7, agent-settings schema 10,
conversation-settings schema 1, or the exact selected-table signatures and
Alembic revision 037 respectively. Missing and unsupported state stays unknown.
The automation adapter counts PENDING/RUNNING rows independently of definition
activation, including manual PENDING runs under inactive definitions. It counts
cleanup/override/event applicability without selecting secret-bearing override
text or event payloads. Effective integration settings and complete retention
remain unresolved even when selected counts are zero.

## Evidence and qualification boundaries

The first baseline at `2026-11-20T07:27:55.165606+00:00` (01:27:55 CST) retained
all 32 protected controller/lock/relay file hashes, four captured stopped
container records, and ten existing checkout HEAD/branch/status records. The
primary checkout's two untracked entries and MTerm fleet's twelve dirty entries
were preserved. All ten B01c published working files matched their manifest.

The native helper qualification found a real serialization defect before any
private state was read: async return values entered the PowerShell pipeline and
produced an array instead of the required JSON object. Explicit `[void]`
suppression fixed the three affected calls, followed by independent review,
native parse validation, 28 passing header/options fixtures and successful real
public HEAD/copy discovery. The final helper canonical LF SHA-256 is
`517f554802712d66ab57ccd516b0eacd70e7952b27788afbe7bcabbf394a8e98`.

Transport fixtures also exposed unintended GNU-tar acceptance. The decoder was
corrected to require the exact USTAR magic and version. Real SQLite fixtures
exposed COUNT(*) authorizer callbacks that identify an empty column with no
database name; the narrow correction admits that callback while retaining
write, ATTACH, extension and view restrictions. Another fixture showed that
SQLite can silently ignore a malformed WAL and report zero rows from the main
database. The parser now checks the WAL header, frame alignment, salts and
rolling checksums before opening SQLite, and rebuilds only the disposable SHM
index. Corrupt or stale/reset tails remain unknown. These failures are retained
as development evidence rather than hidden by a final pass count.

Private native receipts include:

- Installed public-code discovery: SHA-256
  `eaaa2fd2b11bf269b391cc86ac5a2ddc1a608eff5c2773636945cd60070bba72`.
- Final helper protocol qualification: SHA-256
  `08f3b25f9405b5f852ff9d608ced171611b44bc8b26dae7c5062be609be31b25`.
- Shipped [PowerShell fixture](Test-DockerArchiveMetadata.ps1), 28/28 native
  cases at `2026-11-20T07:50:27.6155646Z`, 74.1721 ms on PowerShell 7.6.10:
  receipt SHA-256 `2eaba871a88c22864598004c26b6c9c23dea75102dc1f1e870c968b3a7773eae`.
  Its reviewed LF source SHA-256 is
  `e10d7a660ec23b666ffabc8db3257d3916ff87991df7a3e47bfd3501ec6504b2`.
  The fixture checks both LF and CRLF helper representations against the same
  canonical source pin without changing any source file.

## Actual stopped-container capture and findings

The qualified capture ran from `2026-11-20T08:02:36.816043+00:00` to
`2026-11-20T08:03:11.742704+00:00` (02:02:36–02:03:11 CST), taking **34.922
seconds** and **160 bounded read commands**. All four guards observed the same
174-container inventory, one shared-state user, stopped captured target and
matching daemon/image/mount/configuration. All eleven public source pins matched
twice. Both private captures matched in bytes and validated metadata.

The settings, main database, WAL and SHM were present; the rollback journal was
absent under the stable captured-container checks. The snapshot manifest/member
integrity, supported source contract, selected schema checks and WAL validation
passed. The collector and parser reported no operational errors. Their overall
admission result remained **BLOCKED**.

**Saved settings:** 45 selected checks produced **37 matches, 8 mismatches and
zero unverified selected fields**. The eight failed pilot comparisons were:

| Saved-field comparison | Observation |
| --- | --- |
| Ordinary retries disabled | Does not match the proposed zero-retry setting |
| Request timeout | Does not match the proposed 180-second value |
| Prompt caching disabled | Does not match the proposed setting |
| Exact terminal-only tool specification | Does not match the proposed specification |
| Condenser has no LLM under the reference mapping | Check did not pass |
| Always-confirm behavior under the reference mapping | Check did not pass |
| No active-profile indirection | An indirection is present |
| No agent-profile-ID indirection | An indirection is present |

These are observations about the saved fields, not the effective running
conversation or model. The report emits fixed comparison results rather than
private profile names, identifiers, URLs, keys or arbitrary stored values. No
saved setting was changed to align it with the proposed pilot.

**Selected automation tables:** zero definition rows; zero run rows, including
PENDING, RUNNING and manual pending work; zero scheduled cleanup rows; zero
integration-event rows. There is **one Git-sync configuration row with nonempty
override text**, with no active lease timestamp. The override contents were not
selected. Its presence leaves effective background configuration unqualified;
the report does not infer disabled activity from the empty job tables.

Conversation catalog and pending-action associations, complete retention,
effective policy and runtime features, active compiled-server semantics,
all-request accounting and scoped cleanup remain unknown. Full SAT-B01d and the
live qualification gates remain unmet. The actual result gives concrete saved
policy differences to address in a separate reviewable change proposal.

The safe capture-report receipt SHA-256 is
`4a3c5738fb17c22fc539d9a1e4866c87e7bcfa6272e420c485a98df24e5f1747`.
Raw private snapshot members and their per-file hashes are retained only in the
private evidence directory; they are not committed or attached to the PR.

The final preservation read at `2026-11-20T08:04:32.898563+00:00` (02:04:32 CST)
confirmed all **32 protected-file hashes**, **four captured stopped-container
records**, and **ten existing checkout HEAD/branch/status records** unchanged.
Its receipt SHA-256 is
`e9d0337f5e65158bde073bf19ce55ec905bf1321e43105fcea63fd31ef9d2df2`.
The first preservation formatter removed the leading Git status-column space
from one already-dirty checkout; the reader was corrected to strip only line
terminators, and the exact comparison then passed. No repository state was
changed to obtain that pass.

No runtime/API service or model was started, no container exec or inference was
submitted, no saved setting or live database was changed, and no job was cleared.
Actual LM Studio loaded-model/profile state was not queried and remains unknown.

## Final deterministic and native qualification

| Check | Result |
| --- | --- |
| Independent Linux Python suite | **97/97 passed**, no skips, exit 0, 1.064 seconds |
| Windows Python 3.12.10 suite | **95 passed, 2 skipped**, no failures/errors, exit 0; 97 discovered cases, 2.937 seconds |
| Native PowerShell header/options fixture | **28/28 passed**, exit 0 |
| Repository Python syntax | **43 files parsed** on Windows |
| Repository PowerShell syntax | **12 scripts/modules parsed**, zero errors |
| Transferred source/data fingerprints | **7/7 matched**; actual helper/source contract validation passed |

The final Windows suite ran at `2026-11-20T08:02:27.572276+00:00` (02:02:27 CST).
The two skips are real symlink-creation fixtures: this Windows session lacks the
needed privilege. They pass on Linux. Windows reparse-attribute rejection,
hard-link rejection, path/handle replacement checks and existing-output rejection
remain separately exercised; the skips are not reported as passes.

Native validation also exposed a Python 3.12.10 Windows timestamp discrepancy:
path `ctime` reported creation time while handle `ctime` reported change time.
The parser now compares shared identity fields across those APIs on Windows,
while retaining full before/after checks within each API. Six real-file-backed
regressions reproduced the old rejection and verified replacement/change
protection. The observed native RED and hash-verified synthetic RED are retained.

The first complete Windows test run then found fixture portability issues:
an unclosed fixture SQLite connection and attempts to read a locked transient
SHM during a deliberate live-writer test. Those fixtures now close their handles
and construct controlled main/WAL snapshots without the volatile SHM. This did
not weaken production checks or suppress arbitrary read errors. The original
seven-error/two-skip run is preserved separately from the final GREEN result.

The first collector attempt stopped at its inventory bound before public-source
or private-file copies. A separately bounded ID-only observation found 174
containers and 11,310 listing bytes. The reviewed limit is now 256 containers
and 32 KiB for the ID listing, retaining 16-container metadata batches and all
other command/time/data limits. Independent boundary tests verify complete
inspection of 256 containers in each of four guards and rejection of 257 before
any file read. A native metadata-only guard then inspected all 174 containers
and found one shared-state user: the stopped target itself.

| Frozen implementation/test file | SHA-256 of reviewed LF working bytes |
| --- | --- |
| `offline_admission.py` | `6fb0b2b42b15961d0bb8d4566768551540df854157d0be09ea1c5c9abbe498bc` |
| `offline_admission_state.py` | `c971694e5b3f2e64bc7f573263a05084d3db53f493413b880deec1bab20419c5` |
| `test_offline_admission.py` | `93c06257b8588a89e0bd2cda4a6b696d25edcbf9a2c2fc6a9bdd5446236997ad` |
| `test_offline_state.py` | `f419d6ca4990ac5e01b82e24db1632363aad85c0ddde0e51ef6d500383c0aa55` |

The final Linux GREEN log SHA-256 is
`2367dcd40f4ee3a11cdfe19579e857baa82d245a064d6eeedd759aff1c25db26`.
The final Windows validation receipt SHA-256 is
`a9e50d9bfe273cde9f924a65698a33b983bcdd8a06910f6e686ac95be5a8b4a6`;
its raw test log is
`729d7512129b752b0e88bbd784662bd3ffb42bb6c5f99b0477f720d43f31aa90`.
Native PowerShell parse receipt:
`4897ca832280f3613f5cc4d78c27185c400a48434390a2f27a00f269e338f257`.
These are local qualification results. Hosted CI status is a separate observed
publication record and is not inferred from these passes.

All 34 prior top-level acceptance entries remain unchanged; the new observation
is appended as the 35th entry. Document validation checked 95 existing local
Markdown targets in the changed guides, with no missing targets, and rechecked
the canonical source-contract fingerprint. Historical observations and the
original unreleased live plan are preserved.

## Remaining engineering scope

The documented archive interface exposes metadata for a known exact path and
content archives for GET/copy; it does not supply a qualified child-name
enumeration mechanism here. A directory archive would transfer private file
bodies. Conversation catalog, interrupted-state and action-association evidence,
and workspace retention candidates therefore remain uninspected.

The saved-policy projection cannot establish effective tools, plugins, hooks,
confirmation behavior, runtime fallback, or cumulative inference accounting.
Matching serialized values does not close R03/R04. Exact-instance model cleanup,
passive same-conversation recovery and a fresh model/resource window also remain
prerequisites. Continue those bounded qualification tasks before proposing the
live read-only probe. Do not boot services or alter saved state to make an
inspection pass.

Historical Gates 0/1 remain recorded. Gate 2 retains its historical independent
read-only continuity PASS. The original Gate 3 task remains `blocked_isolation`,
and `ready_for_unattended_coding=false`.
