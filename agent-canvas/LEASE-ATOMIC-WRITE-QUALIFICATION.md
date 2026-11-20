# SAT-B01m2f-f-b — native lease atomic-write candidate

The [public result](lease-atomic-write-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LEASE-ATOMIC-WRITE.md) document the original installed temporary-file symlink hazard and a **separate undeployed** hardening candidate.

The original installed OpenHands ConversationLease writes to a predictable \`owner_lease.tmp\` path without a no-follow guard. In a private synthetic test that path was a symlink, and its target was overwritten. The new \`fail_closed_atomic_lease.py\` candidate uses unpredictable exclusive, no-follow, 0600 temporary-file creation and atomic same-directory replacement with file/directory fsync. It rejects invalid existing target records, symlinks and unsafe parent permissions. It is POSIX-only and intentionally refuses unsupported filesystem safety primitives.

The old \`fail_closed_lease.py\` parser-only candidate remains byte-identical to PR #28. Neither candidate is installed in the live agent server.

## Regression reproduction

From the dedicated worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-FullAppFailClosed-20261120'
python -B satelligence/test_lease_atomic_write.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```


Final suites: **748/748 Linux passed**, **717 Windows passed plus 31 POSIX/platform skips**. The final native attempt, exact source hashes, earlier native variants and failed full-app source-inventory/deadline attempts are retained under ignored \`.state\`. All new native workloads used their own network-disabled, read-only, nonroot containers and were removed.

## Important limitations

The test has **not** qualified FileLock symlink races, outside processes that ignore the lock, noncooperating file replacement, cross-host synchronization, or two actual AgentServerApp instances. The full-app integration source was deliberately *not published* because its baseline source-inventory and deadline checks failed.

**application_admission=BLOCKED**. Do not merge this draft as a deployed security fix or activate model inference, tool actions, public listeners, or unattended operation. Next: a separately qualified FileLock/race hardening review and strict full-app integration.
