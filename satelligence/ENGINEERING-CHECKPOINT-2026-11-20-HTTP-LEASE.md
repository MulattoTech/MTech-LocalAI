# SAT-B01m2f-b — installed HTTP event router and competing lease

## Verified outcome and scope

The real installed OpenHands event router accepted one synthetic POST to /api/conversations/{id}/events with run=false through a **synthetic in-process FastAPI application**, using the installed session-header authentication and event-service dependency functions. The API returned 401 for missing, incorrect, cookie-only, and incorrect-header-plus-cookie credentials. A correct synthetic X-Session-API-Key header returned 200 and wrote exactly one user event, independently recovered from an owned on-disk EventLog.

The same native trial proved genuine competing-owner lease refusal while the original EventService owned the lease, with no mutation of the lease file. After the original service closed and released ownership, the competitor successfully claimed and released its own lease. Both owners and all workspace state were synthetic.

**This is not a full AgentServerApp qualification.** The fixture attached the real event router and real authentication dependencies to a separate synthetic FastAPI app, using an explicit synthetic conversation-service lookup adapter. It did not execute the production AgentServerApp ASGI lifespan, the real ConversationService lookup path, TLS, a browser or a public listener. No live application deployment or model was activated.

Parent commit: 326458a8b4ef0f1dbf6c716b8c33d494f2c408f5 (draft PR #23). Dedicated development branch: satelligence/http-no-run-20261120. Worktree: C:/Tools/Dev/MTech-LocalAI-HTTPNoRun-20261120.

[Public fixed-field result](../agent-canvas/http-event-route-lease-qualification-20261120.json), SHA-256 4e855ecc0b7523a87a835c6cf598bb3ddf4b4595e8784a20420c647adc7507d8. [Operator guide](../agent-canvas/HTTP-ROUTE-LEASE-QUALIFICATION.md) describes reproducible offline checks.

## Actual request and authentication matrix

| Synthetic in-process request | HTTP status | Persisted event |
|---|---:|---|
| No session header | 401 | None |
| Incorrect session header | 401 | None |
| Valid workspace cookie, no header | 401 | None |
| Incorrect session header plus valid workspace cookie | 401 | None |
| Correct X-Session-API-Key header | 200 | Exactly one |

The actual installed functions from event_router, dependencies and the Pydantic SendMessageRequest were used without FastAPI dependency overrides. This installed FastAPI version records included routers as deferred _IncludedRouter entries, so the test checked the correct nested composition and then verified real ASGI request behavior rather than assuming a flattened app.routes list.

A narrow synthetic service-lookup adapter returned an already started real EventService for exactly one synthetic conversation ID. This adapter is **not** the complete installed ConversationService. The session key, ID, message and workspace cookie were synthetic public-fixture values. No credential or message body was emitted to the public result.

The authorized request added one user MessageEvent with the correct role. A freshly constructed EventLog backed by a separate LocalFileStore reloaded the exact event ID from the owned filesystem. The EventService.run guard was never invoked: zero agent runs, SDK tool actions, LLM requests or shell commands were submitted.

## Lease ownership and cleanup

A real EventService.start() claimed a generation-one, 60-second lease. A different ConversationLease owner attempted to claim the same directory and received the installed ConversationLeaseHeldError. The recorded owner and lease bytes were unchanged. An actual lease-guarded write remained valid while the original service held ownership.

The server method persisted its synthetic message without starting an agent run. The existing fixture-owned tmux cleanup policy removed the exact synthetic server/socket and observed zero residual tmux/shell processes or sockets. EventService.close() released its renewal task and lease. Only afterward did the competing owner successfully claim and release a new lease. The final lease file was absent.

This does not prove cross-host fencing, crash recovery, simultaneous independent OS process contention or real-user session ownership. The previous SDK-only tmux shutdown limitation remains unresolved; this passing test used the previously qualified fixture-scoped recovery, which is not installed in the live runtime.

## Source pins and native attempt history

The [additional source contract](../satelligence/http-route-source-contract-20261120.json), SHA-256 23c233d7429c28bb30aca367b3659e4b07212c7a8a3f7618e6363559ddb4d57f, identifies seven public installed files: API router composition, conversation router, event router, session authentication dependencies, conversation registry, SDK conversation request, and SDK message request.

The inherited first-message, terminal backend and started-service contracts remain unchanged. Immutable image ID: sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1.

All native trials used new collision-checked Docker containers, network none, read-only root, nonroot UID/GID 10001, dropped capabilities, no-new-privileges, 2 CPUs, 3 GiB memory, 128 PIDs, Docker init and private tmpfs. Only fixed public inputs were mounted read-only; no Docker socket, private user repository, saved conversation, external API or model was accessible.

Attempts 1–6 refused before any user event was accepted. Early attempts pinned an incorrect handler/decorator line, and subsequent attempts exposed the nested _IncludedRouter representation used by this FastAPI version. The final attempt verified behavior through actual in-process requests and passed. All six failed attempts are retained as separate ignored receipts and raw logs, with every owned container removed.

**Passing native attempt 7:** REAL_EVENT_ROUTER_AUTH_AND_COMPETING_LEASE_IN_OWNED_ASGI_FIXTURE_QUALIFIED. Native receipt SHA-256 4696b3098895f426a583a7bf15797015d1a444520094bf74ed6710b1f0688f64. Exact passing probe-source SHA-256 ef0080d05546dd96b60463bc5afe4594fce28a6e67d1f041961dc4bd30af2ddf.

## Independent regression and preservation

Final ignored validation receipt: .state/b01m2f-http-validation/final-validation.json, SHA-256 d4e0d5637828f53b2a69f133c1d7e72fcf9d79cb3614967ab7da16aa9239f7af.

| Verification | Final result |
|---|---|
| Linux full suite | 624/624 passed, zero skips or failures |
| Windows full suite | 601 passed, 23 platform-specific skips, zero failures on captured rerun |
| Python source parsing | 88 files parsed |
| Focused HTTP/lease regression | 17 passed |
| Native successful/blocked trials | 1 passed, 6 refused and retained |
| Disposable final Linux test container | Removed |

The first full Windows run observed the previously documented intermittent 120-millisecond network-budget assertion failure in an unrelated existing test. That first invocation was not independently captured to a new file. A complete Windows rerun passed and was captured, SHA-256 66448d033b1ea75df46f6a9e7422fc90b7f279bfe1a1185734430a630ec3c19b. No unrelated test was modified or skipped to obtain this result. The final Linux output was also captured and verified.

The prior main branch, draft PR heads, source worktrees, existing Docker workloads, model state, MTerm, Cloudflare resources and private files were preserved. Current model-loaded state was not queried.

## Remaining blockers

**Application admission remains BLOCKED; Gate 3 and unattended coding are not qualified.** The full AgentServerApp lifespan and real ConversationService HTTP dependency, browser/TLS/proxy behavior, nonempty real-user plugins and hooks, credential/session-key revocation, ordinary SDK-only terminal cleanup, per-action approvals, cumulative inference accounting, exact-instance model release, normal SDK/interpreter shutdown and compiled Canvas all remain unqualified.

Next: SAT-B01m2f-c should exercise authenticated POST /api/conversations/{id}/events through the genuine AgentServerApp ASGI lifespan and real ConversationService, with no model request or tool execution. The older finding that deleting the workspace cookie does not revoke a retained session key remains open.