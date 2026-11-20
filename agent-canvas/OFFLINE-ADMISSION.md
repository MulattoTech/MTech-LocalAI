# Offline saved-state admission evidence

SAT-B01d adds a bounded host-side diagnostic for the stopped Canvas deployment.
It produces a partial report and **always reports startup admission as BLOCKED**.
The report is evidence for a later release review; it cannot start Canvas, load
a model, approve an action, or satisfy the live qualification gates by itself.

The implementation is in [offline_admission.py](../satelligence/offline_admission.py),
the independent snapshot projection is in
[offline_admission_state.py](../satelligence/offline_admission_state.py), and the
Windows HEAD transport is in
[Get-DockerArchiveMetadata.ps1](../satelligence/Get-DockerArchiveMetadata.ps1).
The [qualification plan](LIVE-QUALIFICATION.md) remains unreleased for execution.

## What the collector establishes

The first supported target is the captured Canvas container
`ec79b8baf06a9a93fee3a4323b4097b5a64bbcfb96755b10814e9f6908eeed23`,
with image ID
`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`.
The target, image, local Docker context, Engine version, named volume, source
fingerprints and helper fingerprint are reviewed code/contract pins. An image
upgrade, recreated container or changed source fails the check and requires a
new review. There is no arbitrary-container CLI override.
The helper source pin normalizes only CRLF to LF to accommodate the repository's
PowerShell checkout rule; all other bytes must match. No file is rewritten to
make the fingerprint pass.

Before copying private state, the collector checks the `desktop-linux` context,
the local Docker Desktop Linux named pipe, Engine API 1.56 / Engine 29.9.3,
daemon identity, captured container identity, configured state paths, and the
local named volume. It inventories up to 256 containers, reads only their
identity/state/mount metadata, and requires every observed container sharing
that volume or an overlapping source path to be stopped. Target configuration
is read separately; environment values are used internally and are not printed.
Nested mounts over the state path, unsupported volume options, a changed
inventory, or uncertainty about any required observation blocks capture.

Installed public source files must match the pinned source contract before the
first private read. They are checked again after the private reads. The collector
uses two complete captures of the five known files below, with metadata checks
around each copied file and repeated container/daemon/inventory observations.
Both file bytes and metadata must match. A Docker copy error is never treated
as an absent file.

This is evidence of two matching captures under observed quiescence. It is not
a filesystem lock, an atomic volume snapshot, or proof that an unknown host
process could never write directly to the volume. Those limitations remain
visible in the release decision.

## Exact private reads and limits

Only these paths beneath `/home/openhands/.openhands` may be copied:

| Relative path | Maximum content size | Purpose |
| --- | ---: | --- |
| `settings.json` | 1 MiB | Conditional projection of selected saved policy fields |
| `automation/automations.db` | 32 MiB | Conditional projection of selected automation tables |
| `automation/automations.db-wal` | 16 MiB | Include committed WAL data in the owned working copy |
| `automation/automations.db-shm` | 1 MiB | Preserve the captured WAL coordination evidence |
| `automation/automations.db-journal` | 16 MiB | Detect unsupported rollback-recovery state |

These are content reads: the private files are transferred to a new private
host snapshot. They must not be described as metadata-only inspection. No
conversation directory, separate prompt/event file, arbitrary path or recursive
archive is requested. Whole settings/database files may contain private prompts,
event payloads or credentials, which are not emitted by the projection. Keep the
complete snapshot private.

The PowerShell helper sends HEAD for exact allowlisted paths and reads at most
16 KiB of HTTP headers. It reads one byte at a time until the header terminator,
without reading a response body. It uses one configured cancellation deadline
of at most ten seconds. The collector validates the canonical base64 stat envelope,
expected basename, ordinary Go file-mode permission bits, empty link target,
typed size and timestamp. A 404 supports absence only together with the stable
captured-container and daemon observations for the complete capture.

Each Docker copy is bounded by its file cap plus archive overhead. The decoder
accepts one exact regular-file member in plain USTAR format with valid checksum,
size, padding and termination. It rejects GNU/PAX extensions, extra members,
links, special files, traversal, truncation and trailing nonzero data. It extracts
bytes in memory rather than asking a general archive extractor to write paths.

Every subprocess uses an argument list without a shell, closed stdin, separate
bounded stdout/stderr readers, and a fixed deadline. Failure terminates only the
owned child process. Raw child output and exception strings are never placed
in the public report. The default shared subprocess budget is 120 seconds,
with an explicit maximum of 300 seconds; no invocation can exceed 256 commands.
OS process creation/cancellation and host filesystem operations have scheduling
or syscall overhead. This is not a hard real-time guarantee for a stalled OS.

## Snapshot and projection contract

A fresh output directory contains `capture.json` and only the five known members
that were observed present. The manifest records exact size/hash pairs,
presence/absence, capture coherence claims and the reviewed source-contract
fingerprint. It is private evidence, not a signed attestation. The standalone
parser explicitly treats it as caller-supplied evidence and does not attest to
the source container.

The parser rejects extra files, symlinks, hard links, reparse points, changed
members, mismatched hashes/sizes, incomplete capture claims, duplicate JSON
keys, unsupported types, excessive nesting and non-finite numbers. Missing
settings or a missing database remain unknown; empty or absent files do not
establish safe application defaults.

SQLite is opened only against a disposable, owned copy of the captured main
database and sidecars. The application is never imported. The parser does not
run migrations or SQL against the live source. It uses `mode=ro`, `query_only`,
disabled trusted schema/extension loading, a restricted authorizer, bounded row
counts and a progress deadline. It does not use `immutable=1` to bypass WAL.
Before SQLite opens, a nonempty WAL must pass header, page-size, complete-frame,
salt and rolling-checksum validation. Corrupt, truncated or stale/reset tails
remain unsupported rather than being silently ignored. The temporary SHM copy
is discarded so SQLite rebuilds its index from the validated WAL; the captured
original SHM is preserved. Any SQLite coordination stays in the disposable copy.
Unknown sidecars or a nonempty rollback journal prevent automation counts.

Standalone projection has a five-second default budget and a thirty-second
maximum. Checks between bounded file/checksum operations and SQLite VM callbacks
make this a cooperative budget; it cannot interrupt a stalled filesystem syscall.
This is separate from the collector's shared subprocess budget.

Supported application projection requires the exact source-contract fingerprint
and explicit saved schema checks. Selected automation table signatures and the
Alembic revision must match before queries run. Counts include PENDING/RUNNING
runs independently of their definition's enabled flag. Unknown enums, malformed
selected data or unexpected schema produce an unknown result, not a partial
success disguised as zero.

The saved settings are only a conditional projection of persisted fields.
Saved confirmation flags do not prove actual all-action confirmation. Saved
tools do not prove the effective tool list after runtime additions. An absent
serialized fallback field does not prove that transport fallbacks are disabled.
The active agent server is a compiled executable; matching separately installed
Python files does not attest to that binary's behavior.

## Run the diagnostic

Use the published, reviewed admission worktree recorded in the current
engineering checkpoint. Create a new private evidence parent if necessary;
the collector itself requires an existing parent and a previously unused
snapshot name. Keep this directory under the checkout's ignored `.state`.

```powershell
$SatelligenceAdmissionRoot = 'C:\Tools\Dev\MTech-LocalAI-Admission-20261120'
$SatelligenceOfflineParent = Join-Path $SatelligenceAdmissionRoot '.state\offline-admission-manual'
New-Item -ItemType Directory -Path $SatelligenceOfflineParent -ErrorAction Stop | Out-Null
python -B (Join-Path $SatelligenceAdmissionRoot 'satelligence\offline_admission.py') `
  --output (Join-Path $SatelligenceOfflineParent 'snapshot') --json
```

To re-project an already captured private snapshot without contacting Docker:

```powershell
python -B (Join-Path $SatelligenceAdmissionRoot 'satelligence\offline_admission_state.py') `
  --snapshot (Join-Path $SatelligenceOfflineParent 'snapshot') --json
```

Exit zero means a diagnostic report was produced, including a report with
capture errors. Invalid CLI options exit two. Neither exit code is a readiness
gate. Read `capture_complete`, `errors`, the component observations, and the
explicit `admission: BLOCKED` value. Only the fixed public report is suitable
for publication; do not attach the snapshot or raw settings/database files.

## Gates that this work cannot close

- Conversation catalog, interrupted-conversation and pending-action association
  evidence: the qualified archive interface does not enumerate unknown child
  paths without transferring directory contents.
- Complete retention/workspace effects and effective background activity:
  selected database counts cannot establish all effective service configuration
  or file-expiry candidates.
- Active compiled-server behavior and effective per-conversation policy.
- Cumulative steps and all underlying inference requests across continuations,
  retries, fallback and auxiliary calls.
- Supported exact-instance model cleanup and passive same-conversation recovery.
- Fresh resource availability, model/profile readback, actual approvals and the
  authorized live workload window.

These remaining gates prevent startup release. No settings are rewritten, jobs
cleared, databases migrated, services started, or old acceptance records replaced
to turn an unknown observation into a pass.

## Deterministic verification

```powershell
Set-Location $SatelligenceAdmissionRoot
python -B -m unittest discover -s satelligence -p 'test_offline_*.py' -v
pwsh -NoProfile -File satelligence\Test-DockerArchiveMetadata.ps1
```

The fixtures use synthetic private markers, owned Python child processes,
ordinary tar archives, real temporary SQLite/WAL databases, and a strict fake
Docker command ledger. They require no model, network service or live database.
The checkpoint separately records native PowerShell qualification and the actual
stopped-container observation; fixture passes are not live task acceptance.
