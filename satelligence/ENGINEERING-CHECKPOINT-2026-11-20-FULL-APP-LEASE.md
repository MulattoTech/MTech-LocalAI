# SAT-B01m2f-d — real full AgentServerApp nonzero lease and competing-owner fencing

## Verdict and exact scope

**A genuine pinned OpenHands AgentServerApp completed its in-process ASGI lifecycle with an actual 60-second conversation lease, a source-verified competing-owner rejection, a durable authenticated run=false user event, and complete lease release at shutdown.** The installed ConversationService created and owned the event service, the application handled header-authenticated HTTP requests, and its central lease-renewal task was present and live during the test.

One independent **same-process** competing ConversationLease was refused while the original owner held the generation-one lease. The competing owner could neither acquire the lease nor perform a guarded write or delete the original owner's lease. After full application close, that competitor was able to claim and release a new lease, leaving no lease file.

This is *single-container, same-process competing-object* fencing and an observed live central renewal task. **It is not a cross-process, cross-host, crash-recovery, timed lease renewal, or network/TLS/browser test.** The fixture uses synthetic session credentials, a read-only synthetic public corpus, no actual listener and no model requests or tool actions. Application admission, Gate 3 and unattended coding remain BLOCKED.

Parent commit: b490e0612cc9794299d60514a806be0af536f480 (SAT-B01m2f-c, draft PR #25). Separate worktree C:/Tools/Dev/MTech-LocalAI-FullAppLease-20261120 on branch satelligence/full-app-lease-20261120; main and other existing worktrees are untouched.

[Sanitized public result](../agent-canvas/full-app-lease-qualification-20261120.json), SHA-256 ebdce6ce45ffda2cdcdcd450a28b03e172771ceb7b672dc5d99bd594a506a872. [Operator guide](../agent-canvas/FULL-APP-LEASE-QUALIFICATION.md) describes reproduction and the release boundary.

## Real native observation

Successful native attempt **2** in the original pinned image sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1:

- The installed AgentServerApp completed all ten ASGI and validation stages. It used genuine ConversationService and EventService instances, not a synthetic lookup adapter.
- The fixture's previously lease-disabled configuration was changed **only inside this new source-pinned test** to lease_ttl_seconds=60. A lease file was created for the new owned conversation, with generation 1, the exact owner identity, an expiry within the fixed TTL and no unrelated files or credentials.
- The centrally managed lease-renewal task was alive, and EventService used the external renewal mode with no separate per-conversation renewal task.
- A second ConversationLease object with a distinct explicit synthetic owner tried to claim the same conversation. The actual installed ConversationLeaseHeldError was raised; the original lease's bytes and generation were unchanged.
- A guarded write under the wrong owner raised the actual ConversationOwnershipLostError. A wrong-owner release was a no-op. Original-owner guarded writes were verified both before and after the authenticated message.
- The full application's actual in-process POST /api/conversations/{id}/events still returned 401 for each missing, wrong-header and cookie-only variant, and 200 for the correct synthetic X-Session-API-Key header. Exactly one synthetic user event was durably written and independently recovered through a fresh EventLog/LocalFileStore.
- The effective tool names were exactly **finish and terminal**. The EventService.run tripwire had zero calls, with **zero agent runs, SDK tool actions or model requests**.
- After explicit fixture-owned tmux recovery, full ASGI lifespan shutdown released the original lease and cancelled the central renewal task. The competing owner then successfully claimed a fresh generation-one lease and released it; the final lease file was absent. Zero unexpected audited effects occurred, and the owned Docker container was removed.

**Native pass:** full application error code null, ten stages PASS, both explicit full-app HTTP and nonzero-lease qualifications true. Probe source SHA-256 **4bbb5ae32de2edfbc30935a627dfa0dc8af68185218c16ddac934a74c36d11e4**. Native receipt SHA-256 **09773a9e6294da35d2e7412c41687cff5d8b1e6d3891dbfa6138513d7d7fae82**. All raw logs and test-only inputs remain under ignored .state.

## First refusal and guard refinement

Native attempt **1** refused during real lease startup because the existing source-bound Python guard denied socket.gethostname. The installed, pinned conversation_lease._current_host helper uses this call to label its **local ownership file**, not to communicate over the network. This first attempt was not qualified; the application cleanup gate also failed after the latched refusal, but its disposable container was removed.

The second attempt added a strict, counted allowance **only** for the exact installed conversation_lease._current_host caller at source line 40 and only in the relevant owned application stages. The test observed **3** such calls, below a hard limit of 12. It did not permit getaddrinfo, network bind/listen/connect, arbitrary socket operations or outgoing HTTP; Docker networking remained none. All previous network/process/model/tool denials remained in place. The earlier refusal and its raw log remain preserved.

## Source identity and isolation

The [additional lease source contract](full-app-lease-source-contract-20261120.json), SHA-256 **68fb4c5d743369a942fabca4c6797a3c7052f46a9509c01f60633cd4d328e423**, pins **five installed public files**: conversation lease, ConversationService, EventService, AgentServerApp API and server config, including exact SHA-256 values and file lengths.

The previous 73-file application contract (SHA-256 b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad) remains unchanged; additional earlier event-router, persistence, terminal, Git and asyncio source contracts remain unchanged. The four synthetic public corpus files were copied into the new ignored worktree and matched against the original pinned hashes; no private checkout was accessed or mounted.

Native execution used a unique owned Docker container with --network none, --read-only, nonroot UID/GID 10001, --cap-drop ALL, no-new-privileges, 2 CPUs, 4 GiB memory limit, 256 PIDs, private tmpfs and an exact read-only public input mount. It did not start a public listener, invoke a local model, access a user's saved profile, or change the existing desktop/deployment containers.

The terminal executor's **SDK-only shutdown remains insufficient**. The passing fixture used the separately qualified, exact-owned tmux server/socket recovery and did not activate that recovery in the production Satelligence stack. The ordinary installed SDK/Python interpreter shutdown and model-instance release are not yet qualified.

## Independent regression verification

Final ignored receipt: .state/b01m2f-d-final/final-validation.json, SHA-256 **ba50dd0e4172f585f0a258452fdeef400939ea712efa8d33642e91f8376a8674**. The independent validator rechecked both native receipts and logs, all five new source hashes, original 73-source contract, blocked admission flags and unchanged tested-source bytes, then reran the full offline suite.

| Verification | Result |
|---|---|
| Linux complete offline suite | **671/671 passed**, no skips/failures/errors |
| Windows complete offline suite | **648 passed + 23 explicit platform skips**, no errors/failures |
| Python source syntax | **92 Python source/test files AST-parsed** |
| New focused lease regressions | **26 passed** |
| Native lease trials | Attempt 2 passed; attempt 1 refused and retained |
| Linux test container | New owned network-none, read-only, nonroot container removed |
| Original projects and services | Previous worktrees/main/PR heads and existing Docker/Cloudflare/model state unchanged |

These source and test results do **not** establish full OS-side effect attestation, cross-host or crash ownership guarantees, or correctness under network/clock failures. Only the specified fixture was exercised.

## Next bounded gate

**SAT-B01m2f-e** should qualify lease-loss, owner-takeover, renewal, and crash-recovery behavior across separately owned processes/instances before allowing live runtime use. Other blockers remain: the longstanding cookie deletion/retained-server-key revocation flaw, real-user plugin/skill/hook loading, per-action approvals, cumulative all-attempt inference accounting, normal SDK-only terminal shutdown, exact model-instance release, compiled Canvas and Gate 3.

**application_admission=BLOCKED, ready_for_unattended_coding=false. No live inference, tool execution or autonomous engineering release.**
