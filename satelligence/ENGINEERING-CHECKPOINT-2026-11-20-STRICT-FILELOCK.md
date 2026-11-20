# SAT-B01m2f-f-c — strict native FileLock source audit and lock-inode replacement finding

## Qualified result and important limitation

The installed Unix FileLock and OpenHands ConversationLease were inspected and tested in a **fresh synthetic, nonroot, network-disabled Docker container**. The pinned FileLock already uses \`O_NOFOLLOW\` when available and normally retains its lock file after release. However, its default options allow a fallback to a soft/existence lock if \`flock\` reports ENOSYS, and its kernel lock protects an **inode**, not a pathname that arbitrary processes cannot replace.

A **separate, opt-in, undeployed** \`StrictNativeLockConversationLease\` candidate was tested. It uses an explicit \`UnixFileLock\` with \`fallback_to_soft=False\`, \`preserve_lock_file=True\`, explicit 0600 lock-file mode, a bounded acquisition wait, private directory checks, and a source-pinned descriptor/inode identity check while the lock is held. Normal synthetic claim, renewal, guarded-write, release, stable lock-file inode and competitor refusal passed. A planted symlink lock path was refused. Injecting an ENOSYS error into the native flock acquisition led to refusal rather than a silent soft-lock downgrade. An existing malformed lease record was still refused through the earlier atomic-write parser.

**Critical remaining boundary:** An uncooperative process can replace the lock pathname with a *new inode* while the original process holds a valid lock on the *old inode*. The native fixture deliberately replaced only a synthetic \`.owner_lease.lock\`, then proved a different owned child PID could acquire the replacement inode. The strict candidate observed and refused the changed identity on exit, but it **cannot prevent the second lock acquisition**, nor an instantaneous replacement between checks. This is a demonstrated same-host pathname-replacement weakness, not cross-host safety.

The new candidate is **not integrated into the live Satelligence runtime** or the full AgentServerApp. No full two-app-instance qualification is claimed. The current installed malformed lease and fixed \`owner_lease.tmp\` write findings from the earlier PRs remain unresolved in production.

Parent commit \`e94676f5813ef919e6a1a6721b8f2e185d8c0ada\`, draft [PR #29](https://github.com/MulattoTech/MTech-LocalAI/pull/29). Separate worktree \`C:\Tools\Dev\MTech-LocalAI-LockSafety-20261120\`, branch \`satelligence/lease-lock-safety-20261120\`. All old worktrees, main, existing containers, Cloudflare resources and loaded-model state were left alone.

[Public fixed-field result](../agent-canvas/strict-filelock-qualification-20261120.json), SHA-256 **3f371cd4553b6a308504108d85676d50a5d8b753eb01be947516cbac3b1221ff**. [Operator guide](../agent-canvas/STRICT-FILELOCK-QUALIFICATION.md).

## Installed source pins

The test pins the installed SDK image \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\`. The exact source manifest \`satelligence/strict-lock-source-contract-20261120.json\`, SHA-256 **4d1c0c110ac00ee9f5716a717557d8987da8d3d5bb8c3ca07d13edf88c1934fe**, records these unchanged installed sources:

| Source | SHA-256 |
|---|---|
| OpenHands conversation lease | \`df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43\` |
| filelock Unix backend | \`5bde6028b8d88af35960b4f7eb7e28ee5d2941fbd4f127415bfd82ddba3794bc\` |
| filelock main API | \`2ecb7338958fe65bb4263d4314b63e9a1d08f93a326d861625e00b6fbd53c39b\` |
| filelock soft backend | \`c9da56d79af78065b6901687863f05be7013430e7e91f5e7496c9885b11034a0\` |
| filelock package initializer | \`644857d02a33bd1c45430b26f1861ceae88bbee2187be6a80f6d0009f8f28b38\` |

Exact new sources: \`satelligence/strict_native_lease_lock.py\` SHA-256 **d22a98b79905e65a446da8e1d330f8ae1fd1e8022a4fb6f0ea52e2c3b7f7d3fb**; \`satelligence/strict_lock_native_probe.py\` SHA-256 **67c96c7c0bb1367fb56476da0a016d4a12e319561dab0609309526a7d072338b**.

The previous \`satelligence/fail_closed_atomic_lease.py\` remains byte-for-byte unchanged at SHA-256 \`2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2\`; the older parser-only candidate remains untouched.

## Exact native observations and negative history

**Native attempt 3 passed:** \`STRICT_FILELOCK_CANDIDATE_TESTED_NONCOOPERATING_PATH_REPLACEMENT_REMAINS_UNSAFE\`. The fixture exercised the installed Unix FileLock, a source-bounded strict-lock candidate and a second owned child process launched only with a fixed Python 3.13 path and public test script. It observed successful cooperative claims, renewal, guarded writes and releases; one stable lock inode through cooperative ownership transitions; a rejected planted symlink; refusal of forced ENOSYS without soft-lock downgrade; and continued fail-closed malformed-record behavior.

In the adversarial **synthetic pathname replacement** check, while the holder owned a flock on an inode, the test atomically replaced its lock pathname and confirmed a separate child PID acquired the new inode. The strict candidate detected the altered inode at context exit. **This finding blocks unqualified claims of hostile-filesystem protection.**

Attempts **1 and 2** refused on a native test-manifest key mismatch (\`allow_model_requests\` versus the manifest's real \`model_requests_allowed\` field). Their distinct log/receipt and container cleanup are retained. The native probe's preflight was fixed to match the unchanged no-inference manifest contract, without relaxing any security policy. The successful third attempt has passing receipt SHA-256 **ff5541740b4ca20dfde7075296fadb0f17794f60a5992422c9955a736012774d**. All native attempts used unique containers, \`--network none\`, read-only root, nonroot UID/GID 10001, dropped capabilities, no-new-privileges, bounded CPU/memory/PIDs, fresh tmpfs state and read-only public source inputs; all were removed. No real user, live model, other host PID, SDK tool or deployment was touched.

The test is limited to an owned single Linux container and cooperative/one noncooperative same-host file-path manipulation. It is not an actual two-AgentServerApp process test and not a distributed-filesystem or clock-skew qualification.

## Independent validation and preservation

Final ignored validator receipt \`.state/b01m2f-f-c-final/final-validation.json\`, SHA-256 **82fab6046e6c375efaaf093fcc324ce00e232a087c9ba69d67d854b3a179223e**. It checked all native receipts/logs, installed filelock source pins, the unchanged earlier atomic candidate and blocked release flags, then ran the complete offline suite.

| Verification | Result |
|---|---|
| Linux full suite | **774/774 passed**, zero skips/errors/failures |
| Windows full suite | **739 passed + 35 explicit platform skips** |
| Python source parsing | **104 Python files AST parsed** |
| New focused tests | **26 total**; four POSIX tests skipped on Windows |
| Source and native history | Passing attempt 3, two earlier refusals retained |
| Disposable test container | Removed |

A separate earlier final-validation Windows run encountered the recurring, unrelated 120-ms network-budget assertion failure. Its unchanged failing log was preserved under ignored evidence, SHA-256 **2ed8597985fa546db81f47e354ce177c7ff8e51385e2780c4b194bee0b83e273**. The subsequent complete Windows and Linux final runs passed; no unrelated test was modified or skipped.

## Release decision and next milestone

**application_admission=BLOCKED, ready_for_unattended_coding=false, Gate 3 unqualified.**

Before full application integration, a trusted private directory and lock-path ownership boundary must be established and verified across processes. A malicious same-UID or other uncooperative writer that can replace the lock pathname is outside the candidate's guarantee. A cooperating file-lock protocol alone cannot promise hostile-writer exclusion or cross-host consensus.

**Next SAT-B01m2f-f-d:** source-bind a trusted directory/UID boundary and independently running full AgentServerApp instances; qualify fail-closed lease behavior, with specific checks for lock-path replacement, app ownership loss, shutdown, and crash, without model inference or SDK tool actions. Do not bypass baseline inventory or deadlines to manufacture a pass.

Further open blockers: retained-session-key revocation, real-user plugins/hooks, action approvals, all-attempt inference accounting, ordinary SDK-only tmux shutdown, model instance release, compiled Canvas, full normal interpreter shutdown and public TLS/browser behavior.

**No live inference, agent tool execution, model-loading, production deployment or unattended coding authorized.**
