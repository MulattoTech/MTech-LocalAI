# SAT-B01m2f-f-b — atomic lease-write security finding and undeployed candidate

## Verdict and boundary

The **installed OpenHands v1.62.0 ConversationLease has an additional unsafe file-write path**. It uses the predictable file name \`owner_lease.tmp\`, calls Path.write_text on it, and then replaces the lease file. In a disposable synthetic Linux fixture, a pre-planted symbolic link at that temporary-file name redirected the installed writer into a synthetic sentinel, which was overwritten. The resulting synthetic lease record was a symlink. This is a demonstrated *local filesystem failure mode*, **not** a demonstrated exploit against production users.

The original installed malformed-record fail-open from [SAT-B01m2f-f-a](ENGINEERING-CHECKPOINT-2026-11-20-LEASE-INTEGRITY.md) is also still present. Neither installed behavior was patched or deployed.

The new, **separate and undeployed** \`satelligence/fail_closed_atomic_lease.py\` extends the earlier parser-only candidate with a POSIX-only source-bound atomic writer: private owned directory checks, an unpredictable temporary filename, \`O_CREAT | O_EXCL | O_NOFOLLOW\`, 0600 file mode, fsync of the temporary file and directory, replacement-target identity checks and same-directory \`os.replace\`. Its reader now requires POSIX no-follow support and checks ownership and directory permissions rather than silently using an unsupported fallback.

**Native attempt 3 passed:** the candidate did not follow the planted fixed temporary-file symlink, preserved the synthetic sentinel, created a regular lease, renewed without altering the sentinel, rejected an active-record symlink and world-writable parent, and supported valid claim/renew/guard/release and successor ownership. No native temporary-file leftovers were observed.

This is **not a production security fix**. The candidate is not integrated into AgentServerApp; FileLock lock-path symlink and noncooperative external writers, file replacement races, cross-host filesystem behavior and actual multi-process full-app ownership are unqualified. Application admission and unattended coding remain BLOCKED.

Parent commit \`30302d28dcdd01354a5ce1e5726b820f0cf093e5\`, draft [PR #28](https://github.com/MulattoTech/MTech-LocalAI/pull/28). Dedicated worktree \`C:\Tools\Dev\MTech-LocalAI-FullAppFailClosed-20261120\` on branch \`satelligence/full-app-fail-closed-20261120\`; main and old worktrees untouched.

[Sanitized public result](../agent-canvas/lease-atomic-write-qualification-20261120.json), SHA-256 **b73a387006e10d1dc4b1c9b35705d7daadd61f371c0a97e97d098e04aa845d67**. [Operator guide](../agent-canvas/LEASE-ATOMIC-WRITE-QUALIFICATION.md).

## Source identities and tested alternatives

Original installed \`conversation_lease.py\`, image \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\`, SHA-256 **df62403589068dee7d1a13a5cb8ea6fed9b41d13fc212aac14d48ed2783fcb43**.

The historical parser-only candidate \`satelligence/fail_closed_lease.py\` remains **byte-for-byte unchanged**, SHA-256 **c4e51c46afe6f5937eb8f3bbaa579ef11d257516d6d1e41670d7e23170f587d3**. The separate new candidate \`satelligence/fail_closed_atomic_lease.py\` SHA-256 **2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2**. The exact test program \`satelligence/lease_write_probe.py\` SHA-256 **8c745d2374d25c04d9a61fb7ab0d03e674020897e6c584c664772dfa9a2cac37**.

[Additional source/policy contract](lease-write-source-contract-20261120.json), SHA-256 **6ffa1cc0b6c93822f169cc68a81f78a8e8aa692b87ab580e94cdbf606d581660**, pins the immutable image, both candidate identities, native test source and blocked release policy.

The native test used fresh, independently named, collision-checked Docker containers with \`--network none\`, read-only root, nonroot \`10001:10001\`, dropped capabilities, no-new-privileges, resource limits, private tmpfs state and three read-only public input files. No host Docker socket, private repo, production conversation, public listener, model or SDK tool was touched. All three native variants' containers were removed.

### Attempt history

| Attempt | Evidence outcome |
|---|---|
| 1 | Earlier atomic writer candidate passed original targeted native cases |
| 2 | Candidate moved to a distinct file, preserving old parser source; targeted native cases passed |
| 3 | Final POSIX-only reader hardening plus atomic writer passed; **the only source-qualified current result** |

All previous native attempts remain separate ignored receipts/logs. Current passing native receipt SHA-256 **9d25bff2a50a5dd0d94629d36eb2916a01a111fdf6d7be9b4dca40e1e99e3c50**.

## Explicitly blocked full-app integration

Two test-only attempts were made to apply the candidate inside the **actual full AgentServerApp fixture**, not to a live deployment. Both were refused by the inherited strict baseline before any full-app lease or HTTP integration was accepted:

- Attempt 1: \`ADDITIONAL_MODULE_ORIGIN_INVALID\` at the earlier baseline inventory.
- Attempt 2: \`PROBE_DEADLINE\` at the earlier baseline source-inventory stage, with overall application gate \`BASELINE_QUALIFICATION_REQUIRED\`.

Both disposable containers were removed; neither test qualified a full-app lease, a malformed-record HTTP request or a second AgentServerApp process. Both receipts/logs and the exact unqualified integration-probe source remain **ignored** under \`.state/b01m2f-f-b-app\`. No unqualified app-integration source is committed. The previously qualified SAT-B01m2f-c and -d full-app results remain separate historical evidence.

## Final independent verification

Ignored final receipt: \`.state/b01m2f-f-b-final/final-validation.json\`, SHA-256 **a35d268994346b0b6be0ca05d353085bf99a939dd39772cc398eef620a8605b0**. It independently rechecked all native records, the two app baseline refusals, unchanged original candidate/installed source and tested hashes, then ran the entire offline suite.

| Verification | Result |
|---|---|
| Linux complete offline suite | **748/748 passed**; zero skips, failures or errors |
| Windows complete offline suite | **717 passed, 31 explicit platform skips**; zero failures/errors |
| Source parsing | **101 Python files AST-parsed** |
| New atomic-write regression tests | 23 total; four POSIX tests skipped on Windows |
| Native original-vs-candidate | Attempt 3 passed, prior variants retained |
| Full-app integration | **Not qualified; two refused attempts retained** |
| Disposable Linux test container | Removed |

## Next safety gate

**SAT-B01m2f-f-c:** Review the inherited FileLock path and source-level noncooperative writer/race handling before any integration. Then source-bind the candidate or equivalent upstream fix to the real AgentServerApp with two independent full-app processes in an owned, no-inference fixture. Verify corrupt-record refusal, lease fencing, shutdown and crash handling, and no unsafe temporary-file paths. Do not bypass a source-integrity or baseline admission gate.

Still blocked: production session-key revocation, real-user ambient plugins/hooks, per-tool approvals, cumulative inference accounting, normal SDK-only tmux cleanup, exact model-instance release, browser/TLS/public listener, compiled Canvas, and Gate 3. **application_admission=BLOCKED; ready_for_unattended_coding=false.**
