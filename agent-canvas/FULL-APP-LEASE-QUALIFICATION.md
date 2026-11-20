# SAT-B01m2f-d — source-pinned full-app lease and competing-owner checks

The [public result](full-app-lease-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FULL-APP-LEASE.md) cover the real installed AgentServerApp running with **lease_ttl_seconds=60** in a fresh isolated CPU-only container.

This is **not** a live configuration change. The former full-app HTTP fixture used lease_ttl_seconds=0. Its verified source, evidence, and original history were preserved. Only this new, separately reviewed test source opts into a nonzero lease.

## What passed

The true ConversationService/EventService created an owned generation-one lease and the central renewal task was alive. A different synthetic same-process owner received ConversationLeaseHeldError when trying to claim and ConversationOwnershipLostError when trying to write under that lease. The competitor could not delete the original lease. The first owner retained its guarded-write capability before and after a real in-process authenticated run=false message.

After full application shutdown, the original lease and central renewal task were gone. The competitor then claimed and released its own lease, leaving no lease file.

The real EventService and ConversationService delivered one authenticated synthetic message through the true AgentServerApp ASGI route. The missing/wrong-header and cookie-only request cases returned 401; the correct synthetic header returned 200, and an independent on-disk EventLog confirmed exactly one user event. There were zero model requests, agent runs or SDK tool actions.

## Isolation, denials and source pins

The pinned image is used with --network none, read-only root, nonroot user, no-new-privileges, dropped capabilities, bounded CPU/memory/PIDs and private tmpfs directories. Only publicly pinned test sources and a synthetic, read-only MTerm-CLI corpus were mounted. The [five-source lease manifest](../satelligence/full-app-lease-source-contract-20261120.json) pins the exact installed lease and application implementations.

The first native attempt was refused because lease source called socket.gethostname. The second allowed that call **only** from the exact source-pinned local lease helper, with a finite budget and three calls observed. No general network permission was added. Both owned containers were removed; the first refusal remains in ignored test evidence.

The tmux backend still required test-only exact-owned recovery. Do not apply the fixture cleanup logic to shared user tmux sessions, containers or workspaces.

## Offline verification

From the dedicated worktree, without loading a model:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-FullAppLease-20261120'
python -B satelligence/test_full_app_nonzero_lease.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Final evidence: **671/671 Linux tests passed** and **648 Windows passes with 23 explicit platform skips**. The passing native source, raw log and receipt hashes are recorded in the checkpoint.

## Release decision

**application_admission=BLOCKED.** A competing owner was verified in the **same isolated process and owned state**. Cross-process/cross-host fencing, lease expiry/crash takeover, session key revocation, approvals, cumulative inference accounting, normal SDK-only terminal shutdown, model release and production browser/network behavior remain separate gates.

Next: SAT-B01m2f-e — separately qualified multi-process owner-loss and takeover/failure behavior, with all inference and agent tool actions still prohibited.
