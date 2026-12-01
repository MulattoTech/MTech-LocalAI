# SAT-B01m2f-e — genuine installed lease across separate local OS processes

## Result and strict scope

**The real installed OpenHands ConversationLease coordinated five independent Linux child processes in one network-disabled, read-only, nonroot Docker container.** Two bounded scenarios passed: (1) a live owner renewed twice, excluded competitors beyond the original TTL, then was killed and reaped before its renewed expiry; a successor took generation 2 and stale generation 1 could no longer write, renew or release; and (2) a still-live owner stopped renewing, its lease expired, a separate process took generation 2, and that still-live old owner was fenced out of writes and renewal.

This milestone qualifies the **installed lease class and same-host independent-process behavior**. It does **not** run multiple complete AgentServerApp instances, exercise cross-host or distributed-filesystem fencing, simulate a full-application crash, or establish safety under clock skew/corrupt lease records. The prior SAT-B01m2f-d full application **same-process** competing-owner test remains separate.

Parent: commit 59e9d23f6df0ce128323e683115a4ecbdc197e8d (draft PR #26). Dedicated worktree C:/Tools/Dev/MTech-LocalAI-MultiprocessLease-20261120 and branch satelligence/multiprocess-lease-20261120. No existing worktree, main, model, Docker workload, Cloudflare resource, production credential or host repository was changed.

[Public fixed-field qualification](../agent-canvas/multiprocess-lease-qualification-20261120.json), SHA-256 **123410d72dcda54f1df57c11dd3aea1d88a6215f701855c6cdd63b743ca47dd2**. [Operator guide](../agent-canvas/MULTIPROCESS-LEASE-QUALIFICATION.md).

## Native scenario A — renewal and dead-owner takeover

- Process A claimed the synthetic renew-crash lease, generation 1. Separate process B tried to claim and received the installed ConversationLeaseHeldError.
- Process A called the genuine installed renew method twice; both updates extended its recorded expiry. After the **original** TTL had elapsed, process B still could not claim because the renewed owner was alive and its newer expiry remained in the future.
- A passed guarded_write(1), then the test terminated **exactly A's owned Popen child** and reaped it. Only that PID inside the new disposable container was signaled; no host/system/broad PID termination occurred.
- Before the renewed expiry elapsed, process B acquired the **dead-owner takeover** with generation 2. This exercised the installed source's same-host owner PID liveness check, not mere TTL expiration.
- A new, separate process using A's *stale owner identity* failed guarded_write(1) and renew(1). Its release(1) did not alter B's lease bytes. B passed guarded_write(2) and released generation 2, leaving no lease file.

## Native scenario B — expiry takeover while old owner is still alive

- Process D claimed a different synthetic lease with short TTL, generation 1. Separate process E was initially refused.
- D remained **alive** without renewal until the lease expiry; E then acquired generation 2 with takeover=True.
- D, still alive, was denied guarded_write(1) and renew(1). Its stale release(1) did not change or remove the current owner's lease record.
- E's guarded_write(2) and release(2) passed, leaving no lease file. Both child processes exited cleanly.

In total **five distinct OS child PIDs**, **one intentionally killed and reaped owned child**, zero remaining live owned child processes, zero remaining lease files, and no shell, model or agent calls. The native probe's fixed-field result is REAL_INSTALLED_CONVERSATION_LEASE_INDEPENDENT_PROCESS_RENEWAL_CRASH_AND_EXPIRY_QUALIFIED.

## Exact source, boundaries and attempt history

The installed source is the original OpenHands v1.62.0 ConversationLease implementation in immutable image **sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1**. Exact installed conversation_lease.py SHA-256 **df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43**. The [source contract](multiprocess-lease-source-contract-20261120.json), SHA-256 **a0136bec19ab54f9b997e0364c033f6a4557a226e49e9e511cf45efa6515b88f**, pins the child script, original installed implementation, parent commit, valid roles/commands, five-process maximum, two bounded TTLs and 65-second probe budget.

The native test launched only an exact Python 3.13 binary with the pinned child script. Command messages were strict JSON with claim, renew, guard, release or stop; child replies and timings were bounded. The parent reaped all child processes and could kill **only an owned Popen child**. All child state lived under owned /tmp/sat-b01m2f-e; the container had network none, read-only root, nonroot 10001, dropped capabilities, no-new-privileges, CPU/memory/PID limits and read-only mounts of three fixed public files. No other child programs, user shell commands, SDK tool actions, model requests, public listener or access to the host Docker socket were permitted.

**Attempt 1 refused** at child exit because the test harness mistakenly caught normal Python SystemExit as an error. The error was correctly reported as CHILD_EXIT_UNQUALIFIED, and the owned container was removed. The child harness was corrected to catch Exception but not SystemExit, and its finite overall budget was adjusted for five separate SDK imports. No installed lease implementation or security policy was changed.

**Attempt 2 passed**, with all three fixed sources SHA-verified, all five PIDs reaped, and the native container removed. Current exact hashes:

| Evidence | SHA-256 |
|---|---|
| Passing native probe | e52cff95b2e7975b9711521814864a1ed17e16402f910cb9678af4635889f1f2 |
| Passing child source | ca9bd3fd35e6f626a36b556de18c954036cf4cce785c5583f96ab09b90d851d2 |
| Passing native receipt | 41c15396acd53daa4c56eb5e50e65da0fdd4d1c38ba911ab1cd614451e9b0573 |
| Passing native raw log | 8a71a8461120b6825bb85433e706e55d77c00e9b14c9f6f606a0ad263777e13b |

Original and corrected native inputs and both raw receipts/logs remain **ignored** in .state. The public result contains only fixed synthetic predicates, not child PIDs, host identity, private project content or credentials.

## Independent regression and preservation

Final ignored receipt: .state/b01m2f-e-final/final-validation.json, SHA-256 **6831adc7224bffecb59e32555012b3120661ac96c71dc8d963ad35aee5b105d4**. It rechecked native source/receipt/log hashes, the first refusal, the exact installed source, the previous full-app lease contract and blocked-admission flags, then reran complete offline suites.

| Verification | Result |
|---|---|
| Linux offline | **698/698 passed**, zero skips/failures/errors |
| Windows offline | **675 passed, 23 explicit platform skips**, zero failures/errors |
| Python AST | **95 Python files parsed** |
| New focused regressions | **27/27 passed** |
| Owned Linux test container | Removed after verification |
| Previous synthetic evidence | 23 directories, 208 files independently copied/hash-verified |

An initial independent final Windows pass encountered the previously seen unrelated 120-ms network-budget test timing assertion. That failure log is preserved at .state/b01m2f-e-final/windows-final-timing-failure-retained.log, SHA-256 **aab92e4e7dc37b648f77cdebdb0c42640eeb37928eb39670d7fd2e8cfc8c10b8**. The unchanged complete Windows rerun passed. No unrelated source/test was modified or skipped.

## Remaining gates and source risk

This milestone does **not** qualify multi-process full AgentServerApp service instances, cross-host clocks/ownership, crash recovery of the *whole application*, reactivation of user workloads, real credentials, normal SDK-only tmux shutdown or model release. The installed lease's malformed-payload handler catches parse failures and treats the record as absent; that source behavior is a **separate fail-closed security question** requiring explicit testing before production use. No claim of malformed-record safety is made here.

**SAT-B01m2f-f** should test genuinely independent full-app instances and lease lifecycle under an owned service policy, including fault injection and malformed-record refusal. Other blockers: retained-session-key revocation, nonempty saved-user plugins/skills/hooks, per-tool-action approvals, cumulative all-attempt inference accounting, exact instance teardown, compiled Canvas and Gate 3.

**application_admission=BLOCKED; ready_for_unattended_coding=false. No live inference, deployed runtime change, tool execution or unattended coding is authorized.**
