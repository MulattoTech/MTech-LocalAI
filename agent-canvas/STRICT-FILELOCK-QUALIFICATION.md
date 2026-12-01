# SAT-B01m2f-f-c — strict native FileLock candidate

The [public result](strict-filelock-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-STRICT-FILELOCK.md) document an isolated source-pinned security qualification against the installed OpenHands \`ConversationLease\` and Unix FileLock.

The existing installed FileLock already uses \`O_NOFOLLOW\` on Unix and normally leaves its lock file in place. Its default settings permit a soft-lock fallback when native flock is unavailable. The opt-in, undeployed \`StrictNativeLockConversationLease\` disables this fallback, requires a private owned directory and stable lock-file identity, and checks the held descriptor's inode before and after cooperative operations. It uses the separately tested \`FailClosedConversationLease\` atomic-write parser candidate, without installing either into the live runtime.

**Observed native evidence:** cooperative claim, renew, guarded write and release passed; competitor refusal and planted lock symlink refusal passed; synthetic ENOSYS forced a refusal rather than soft fallback; malformed lease remained denied. When a noncooperating same-host process replaced the lock pathname, a separate child could acquire a new inode while the old holder still owned its previous flock. The strict candidate detected the replacement on exit, **but did not prevent the second acquisition**.

## Safe reproduction

The native test and its receipts are ignored under \`.state/b01m2f-f-c-native\` in the separate worktree \`C:\Tools\Dev\MTech-LocalAI-LockSafety-20261120\`. The native test is deliberately confined to a single new Docker container with network disabled, nonroot UID 10001, read-only root, private tmpfs, dropped capabilities, no-new-privileges, read-only public source mounts and one fixed child Python process.

Source-only/offline regressions:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-LockSafety-20261120'
python -B satelligence/test_strict_native_lease_lock.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```


Final results: Linux **774/774 passed**, Windows **739 passed + 35 platform skips**. The exact final source hashes and blocked/refused history are recorded in the checkpoint.

## Security boundary

**The candidate is undeployed.** This test does not qualify full AgentServerApp two-process behavior, replacement by hostile noncooperating writers, distributed/cross-host filesystem fencing, production malformed-record remediation or application release. A private trusted lock-file directory is a prerequisite, not an optional enhancement. The owner may inspect or merge only after those boundaries are independently established.

**application_admission=BLOCKED; ready_for_unattended_coding=false.** No model inference, agent run, SDK tool action or live deployment change occurred.
