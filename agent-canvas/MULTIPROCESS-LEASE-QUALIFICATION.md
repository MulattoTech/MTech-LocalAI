# SAT-B01m2f-e — installed lease across independent owned processes

The [public result](multiprocess-lease-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-MULTIPROCESS-LEASE.md) document two genuine installed ConversationLease tests involving **five distinct Linux child PIDs** inside a single disposable no-network Docker container.

This is not a second running AgentServerApp, cross-host test, public service, or production release.

## Verified outcomes

The live owner renewed twice. A separate contender was refused after the original TTL but before the renewed expiry. After the exact owned child process was killed and reaped, the contender took generation 2 even though the renewed TTL had not expired. A stale owner identity could not write or renew generation 1; stale release did not delete the successor lease.

Separately, a live process stopped renewing, its short TTL elapsed, and a second process took generation 2. The still-live old process was refused guarded writes and renewals, and its stale release did not alter the new owner record. Both scenarios ended with no lease file and no live child process.

All roles, source hashes and child command operations are fixed in the [multiprocess source contract](../satelligence/multiprocess-lease-source-contract-20261120.json). Only the exact owned child Popen object can be terminated; never use this harness against host or shared processes.

## Isolation and validation

Native testing mounts only the pinned public coordinator, child, and manifest read-only. The container uses network none, read-only root, nonroot UID/GID 10001, dropped capabilities, no-new-privileges, bounded CPU/memory/PIDs and a private tmpfs. No SDK tool, LLM, user conversation, host repository, Docker socket, browser or public listener is touched.

Offline tests from the dedicated checkout:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-MultiprocessLease-20261120'
python -B satelligence/test_multiprocess_lease_probe.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Final Linux: **698/698 passed**; Windows: **675 passed plus 23 platform skips**. Native attempt 1 refused on a test-harness exit-handling defect, retained. Attempt 2 passed with all owned children and its container removed. Source/log/receipt checksums are in the checkpoint.

## Release boundary

**Application admission remains BLOCKED.** This qualifies the standalone installed lease across same-host OS processes, not multiple full application instances, malformed lease records, cross-host fencing, real-user session revocation, action approvals, cumulative inference budgets, ordinary SDK shutdown or production model release. These remain independent gates.

Next SAT-B01m2f-f: full-app multi-process leases/failures and malformed-record policy under owned no-inference fixtures.
