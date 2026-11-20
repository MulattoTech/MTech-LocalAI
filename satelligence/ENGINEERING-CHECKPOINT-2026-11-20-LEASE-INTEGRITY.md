# SAT-B01m2f-f-a — malformed lease fail-open finding and undeployed parser candidate

## Security finding

**Confirmed in the installed OpenHands v1.62.0 lease implementation:** an existing active synthetic lease with malformed JSON is treated as if its record were absent. The original \`ConversationLease._read_payload()\` catches parsing exceptions and returns \`None\`; \`claim()\` then initializes generation 1 for a different owner. A native trial reproduced the overwrite while the original lease owner's process was still alive.

**This is a synthetic reproduction of an unsafe failure mode, not a demonstration against production data.** No user's real lease, existing host process, repository, or session was modified. The issue must remain a release blocker until a safe change is integrated and qualified.

The [public fixed-field evidence](../agent-canvas/lease-record-integrity-qualification-20261120.json) has SHA-256 \`779ff3c965f48d088057632ab5273f9fff2433ef005904a9881cef189f16ac38\`. The [operator guide](../agent-canvas/LEASE-RECORD-INTEGRITY.md) distinguishes the installed bug and test-only candidate.

Parent commit: \`b7c3b4bf5f41fd67f6c30725c51cb2fa19eaffdd\` ([draft PR #27](https://github.com/MulattoTech/MTech-LocalAI/pull/27)). Isolated worktree \`C:\Tools\Dev\MTech-LocalAI-LeaseFailure-20261120\` on branch \`satelligence/lease-failure-20261120\`. Other Satelligence worktrees, main, live Docker/Cloudflare/model state and unrelated development remained unchanged.

## Undeployed fail-closed candidate

The new \`satelligence/fail_closed_lease.py\` provides an **opt-in**, fixture-scoped \`FailClosedConversationLease\` subclass of the actual installed \`ConversationLease\`. It does not patch \`sys.modules\`, replace the SDK package, alter installed services, modify active application configuration or deploy any live change.

The candidate retains the existing installed \`FileLock\` for claim, renewal, guarded write and release. Its record reader now distinguishes an *absent* lease file from a *present but malformed/unsafe* one. For an existing file, it checks regular-file identity, UID, inode/device, link count, a bounded file length and no-follow descriptor; rejects malformed UTF-8/JSON, duplicate JSON keys, nonfinite or nonpositive expiry, invalid generation, invalid owner/pid/host fields, unexpected keys and symlinks; and raises a typed \`UnsafeLeaseRecordError\` without replacing or deleting the suspicious record.

**Observed native attempt 2:** the original installed parser reproduced the malformed-record takeover, while the new candidate rejected **15/15** synthetic malformed or unsafe record cases with no mutation of those bytes. A normal valid synthetic claim, renewal, guarded-write, release and successor claim still passed.

The candidate does **not** claim complete production hardening. Additional issues require review: noncooperative external writers that ignore \`FileLock\`, atomic-write \`.tmp\` path replacement safety, source integration into the actual \`AgentServerApp\`, filesystem semantics, cross-host fencing and clock skew. The actual installed runtime still contains the original fail-open code.

## Exact source and native evidence

Immutable image: \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\`. Installed \`conversation_lease.py\` SHA-256: \`df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43\`.

The [lease-integrity source contract](lease-integrity-source-contract-20261120.json), SHA-256 \`3fba76b81aa2250002b7596e677e6e48fb847f0d98eda96baeb338cb107e5d08\`, pins the installed source, candidate, native probe, parent commit, exact image and prohibited runtime effects.

| Artifact | SHA-256 |
|---|---|
| Candidate \`fail_closed_lease.py\` | \`c4e51c46afe6f5937eb8f3bbaa579ef11d257516d6d1e41670d7e23170f587d3\` |
| Latest native probe \`lease_malformed_probe.py\` | \`7957e2f30f683840fbe1e159d41da21cbea52291a012f0407943e93628ca2251\` |
| Latest native receipt \`attempt-02.json\` | \`685077f8b37cafbc0d367f03c2c9dcaae580f6e4c41f1bcbce93b83a59e61cb8\` |
| Final independent validation receipt | \`2608dd6375a4143215346083d8b907c4c3deb5995c23da5e22242e3612a8606e\` |

Native attempt **1** was a successful earlier 13-case test with an older candidate source, and is retained; **attempt 2** is the 15-case passing source-matched record. Neither run is mislabeled as a refused attempt. Both disposable containers were removed, and all raw receipts/logs remain ignored under \`.state\`.

The native runner used fixed public, read-only inputs, a fresh \`--network none\`, \`--read-only\`, nonroot \`10001:10001\`, capability-dropped, no-new-privileges container with a private tmpfs, bounded memory/CPU/PIDs and no host Docker socket. No public listener, model call, agent step, SDK tool action, user Git checkout or private saved conversation was accessed.

## Independent offline validation

Ignored \`.state/b01m2f-f-final/final-validation.json\`, SHA-256 \`2608dd6375a4143215346083d8b907c4c3deb5995c23da5e22242e3612a8606e\`, rechecked the installed source, both native receipts, exact latest source and log hashes, previous source contracts and blocked admission flags.

| Check | Final result |
|---|---|
| Linux full offline suite | **725/725 passed**, zero skips/failures/errors |
| Windows full offline suite | **698 passed + 27 platform skips**, zero errors/failures |
| Python source parse | **98 AST-parsed files** |
| New focused record-security regressions | **27 total**; four POSIX-specific Windows skips |
| Native active-lease fail-open finding | Reproduced in synthetic state |
| Undeployed candidate negative cases | **15/15 refused**, malformed bytes preserved |
| Native and Linux test containers | All removed |

The original SAT-B01m2f-e cross-process renewal, expiration and owner-death evidence remains unchanged. The source-only candidate is **not** a proven production fix or a completed full-app two-process qualification.

## Release blocker and next bounded gate

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.**

**Next SAT-B01m2f-f-b:** source-bind the candidate or an equivalent fail-closed upstream patch into two independent **full AgentServerApp** processes in new synthetic state. Verify corrupt-record refusal with no takeover, original-owner release, unrelated service preservation, crash/lease fencing and safe cleanup before any production deployment. Also separately review \`.tmp\` path handling and noncooperative filesystem races.

Other outstanding gates: cookie deletion/retained-session-key revocation, real-user nonempty plugins/skills/hooks, per-action approvals, cumulative all-attempt inference accounting, normal SDK-only terminal shutdown, exact model-instance release, compiled Canvas, cross-host coordination and standard interpreter shutdown. **No live inference, tool execution, deployment or unattended coding was authorized.**
