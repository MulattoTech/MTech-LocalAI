# SAT-B01m2f-f-d — trusted POSIX directory and UID separation qualification

## Decision and exact result

**In an isolated, owned Docker named-volume fixture, a lease-owning controller running as Linux UID/GID 10001 created a 0700 directory hierarchy and successfully claimed a real installed-source-bound strict native lease. A separate UID/GID 10002 container was denied directory access, lease reads, lock writes, child creation, protected-root rename and lease stat.** A third container, running under the *same* UID 10001 as the controller, was able to replace the synthetic lock inode after the controller process exited, despite the same 0700 directory checks.

This qualifies **different-UID POSIX directory access control in this exact three-container fixture**. It **does not** qualify hostile same-UID writers, cross-host filesystems, simultaneous two-AgentServerApp instances, or production controller/tool isolation. The earlier SAT-B01m2f-f-c native trial had already demonstrated a *simultaneous* flock inode split when a noncooperating writer could replace the lock path. This milestone separately proves that a static directory preflight alone does not remove that same-UID capability.

**Architecture decision:** An untrusted tool/shell execution role must not have the lease controller's filesystem UID or write access to the controller's directory. This isolation is not yet implemented in the live Satelligence deployment. The live installed OpenHands malformed-lease parser and fixed temporary-file writer remain unrepaired. The milestone is **not** a release and was intentionally stopped before running two full AgentServerApp instances while this prerequisite remained unmet.

Parent commit: \`f47c7f3bcbb2bbca91f902428f6c04aee6a2a989\` (draft [PR #30](https://github.com/MulattoTech/MTech-LocalAI/pull/30)). Dedicated worktree \`C:\Tools\Dev\MTech-LocalAI-TrustedDirectory-20261120\`, branch \`satelligence/trusted-lease-directory-20261120\`. Main and existing worktrees, Docker/Cloudflare applications, private files and model state were not changed.

[Sanitized public fixed-field result](../agent-canvas/trusted-lease-uid-boundary-qualification-20261120.json), SHA-256 **4dda8fb4a0d37edcdeedc75878fcb96126d0c3fad1cbee2b442e2dff6890180f**. [Operator guide](../agent-canvas/TRUSTED-LEASE-UID-BOUNDARY.md).

## Actual native experiment

A new, collision-checked Docker named volume mounted at \`/tmp\` was shared sequentially by exactly three new no-network, read-only-root containers in the pinned image \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\`. All three used nonroot users, no-new-privileges, dropped capabilities, bounded CPU/memory/PIDs, and read-only mounts of five fixed synthetic public source/contract files. No host home, project checkout, Docker socket, user session, public listener, model, GPU or SDK tool was mounted or invoked.

The controller role (UID 10001) created only \`/tmp/sat-b01m2f-f-d/controller/owned-conversation\`, with all three directory levels mode 0700 and controller-owned. The parent \`/tmp\` was verified to be root-owned with sticky mode 01777. A test-only \`trusted_lease_boundary.py\` checked each directory's \`lstat\` and no-follow directory descriptor identity, plus the eventual lock file's mode 0600, UID, link count and inode. A genuine \`StrictNativeLockConversationLease\` claimed generation 1 and passed guarded_write(1).

The outsider role ran separately under UID 10002, with access to the *same* named volume but without controller directory ownership. All six attempted operations received a POSIX permission denial:

| Attempt from separate UID 10002 | Result |
|---|---|
| Open protected directory | Denied |
| Read synthetic lease file | Denied |
| Write synthetic lock file | Denied |
| Create child inside private root | Denied |
| Rename protected root in root-owned sticky \`/tmp\` | Denied |
| Stat the private lease file | Denied |

A third role ran in its own container as UID 10001, after the controller process exited. It opened the same protected tree, replaced the synthetic \`.owner_lease.lock\` with another valid 0600 file of a different inode, and verified the previous lease JSON still existed. The *one-time static directory preflight passed again*, showing why permissions and static preflight do **not** exclude another same-UID writer or guarantee future inode identity. The concurrently-held-lock split remains separately evidenced by SAT-B01m2f-f-c.

**All three native containers and the successful attempt's named volume were removed.** The runtime produced zero agent runs, model requests or SDK tool actions.

## Source pins and retained refusal

The source contract \`satelligence/trusted-directory-source-contract-20261120.json\` has SHA-256 **e899d1f4869c3d120ad49add02a23f1976e1b67dcbf97405b3bce3efa7405bd3** and pins:

| Source | SHA-256 |
|---|---|
| Fixture-only directory preflight | \`e53a9123154464629ba4c1fa80c4c730d0d890f66ad2d748bebe31361a89d026\` |
| Three-role worker | \`f760dbafeca3848043922d2d534ea6e2c6a4d39063385cbd05c198414e1196e7\` |
| Previous strict native lock candidate (unchanged) | \`d22a98b79905e65a446da8e1d330f8ae1fd1e8022a4fb6f0ea52e2c3b7f7d3fb\` |
| Previous atomic lease candidate (unchanged) | \`2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2\` |

**Attempt 1 refused:** the controller passed, but the outsider worker's final assertion improperly tried to inspect a file inside a directory that access control correctly made inaccessible. The refusal was correctly retained; no run was reclassified as passed. This was a fixture assertion error, not a lease or permission-policy failure. Both test containers and that attempt's named volume were removed. The worker assertion was changed to expect the \`PermissionError\`, and the next controller-UID step independently verified the record persisted.

**Attempt 2 passed all three roles** with exact source and log hashes. Passing native receipt \`.state/b01m2f-f-d-native/attempt-02.json\` SHA-256 **a89b254027a21d4a32afc10a7eaf6c8c54bfd947da715bd051cde38a1341f845**. Retained refused attempt 1 receipt SHA-256 **89883c3070b3a48243d711a0faff2f0563ccf42b11c3baeb4f6954e21dd6f977**. Both named volumes and **all five** owned native containers from the two attempts were confirmed absent by the independent validator.

No candidate was deployed. The static directory verifier is **a test-only policy**, not a persistent lease lock, an admission token or a production filesystem sandbox. It does not prove protection against untrusted same-UID processes, privileged host root, bind mounts, hostile path replacement, NFS or another distributed filesystem.

## Independent regression and preservation

The final ignored validator receipt \`.state/b01m2f-f-d-final/final-validation.json\` has SHA-256 **ae547cc67ae13940b0c958df48190c60386d13812c37cb0c0a7d1b5e18f2d2c1**. It verified the two native attempt receipts, each role's original raw log, the exact source hashes, and absence of the two named test volumes/five containers before rerunning complete offline regression suites.

| Verification | Result |
|---|---|
| Linux complete offline suite | **797/797 passed**, zero skips/failures/errors |
| Windows complete offline suite | **758 passed plus 39 explicit POSIX/platform skips** |
| Python syntax | **107 AST-parsed Python files** |
| New focused boundary regression tests | **23 total**, four POSIX-only Windows skips |
| Prior ignored synthetic fixtures | 35 directories / 274 files SHA-256 verified |
| Disposable Linux test container | Removed |

## Blocked full application gate and next boundary

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.**

**SAT-B01m2f-f-e** requires source-pinned identity separation between the lease-owning controller and untrusted SDK terminal/tool execution. Only once that threat-model prerequisite is implemented and verified should two actual independent \`AgentServerApp\` instances contend over a shared trusted lease state. Do not bypass prior baseline inventory, ownership or no-inference guards to manufacture a pass.

Additional release blockers remain: installed lease parser/write bugs, noncooperating same-UID and cross-host fencing, retained-session-key revocation, nonempty real-user plugins and hooks, per-tool approvals, cumulative all-attempt inference accounting, normal SDK-only tmux cleanup, normal interpreter shutdown, exact model-instance release, compiled Canvas, and public TLS/browser behavior.

**No live inference, SDK tool actions, other project work, production deployment or unattended coding was enabled.**
