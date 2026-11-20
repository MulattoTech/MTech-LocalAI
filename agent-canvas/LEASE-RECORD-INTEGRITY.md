# SAT-B01m2f-f-a — malformed lease-record investigation

The [public result](lease-record-integrity-qualification-20261120.json) and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LEASE-INTEGRITY.md) document a bounded native security finding in the installed OpenHands ConversationLease parser.

**Observed issue:** when an active lease record was corrupted in isolated synthetic state, the installed source caught its JSON parsing failure, treated it as an absent lease, and let another owner claim generation 1. This is a fail-open behavior, **not a demonstrated live-user exploit**.

An **opt-in undeployed candidate** \`FailClosedConversationLease\` was added at \`satelligence/fail_closed_lease.py\`. It rejects 15 malformed/suspicious cases rather than equating them with a nonexistent record, while preserving the installed valid claim/renew/guard/release path in the native fixture. It does not replace OpenHands's runtime class or update the live app.

## Native boundaries

The native original-vs-candidate test used fixed, source-hash-pinned public files, nonroot UID 10001, a private tmpfs, read-only root, network none, no-privileges/capabilities, and no host Docker socket or user workspace. All manipulated lease records were synthetic and confined to \`/tmp\` inside the disposable container. Both native trials were successful; the latest exercised 15 test cases and supersedes the earlier 13-case variant. Original raw receipts remain ignored in \`.state\`.

Run the complete source-only regressions from the separate worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-LeaseFailure-20261120'
python -B satelligence/test_lease_record_integrity.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Final offline suites: **725/725 Linux passed**; **698 Windows passes and 27 POSIX/platform skips**, zero failures. Detailed fixed hashes are in the checkpoint.

## Decision

**This is a blocker-discovery and undeployed hardening candidate, not a production repair.** The candidate's integration into full AgentServerApp, handling of external noncooperative file replacement, atomic temporary-file writes, cross-host fencing, two full-app process ownership and normal shutdown all remain unqualified.

Do not activate a model, run tools, touch production leases or enable unattended coding on the basis of these tests. The next bounded gate is two genuine full-app processes with fail-closed corrupt-record enforcement and exact cleanup, still without model inference.
