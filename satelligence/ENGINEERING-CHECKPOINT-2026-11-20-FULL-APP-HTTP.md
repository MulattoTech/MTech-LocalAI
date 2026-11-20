# SAT-B01m2f-c — actual AgentServerApp authenticated no-run HTTP message

## Qualification and scope

**The real installed OpenHands AgentServerApp completed its ASGI lifespan and, through its genuine ConversationService and event router, accepted an authenticated synthetic HTTP POST with run=false.** Four unauthorized variants were denied with HTTP 401 and no user-event mutation; the synthetic valid X-Session-API-Key header returned 200 and durably recorded **exactly one** user MessageEvent. A new EventLog on a separate LocalFileStore independently recovered the event ID and user role from the owned filesystem.

The initialized tool map contained exactly finish and terminal. No run branch, agent step, user shell command, SDK tool action or model request was invoked. The fixture-bound terminal's one tmux session was closed; its exact owned server/socket was cleaned by the separate recovery policy. The full application lifespan and event loop shut down, and the disposable container was removed.

**Important:** This qualifies the *in-process actual application*, not public networking, TLS/Cloudflare, browser behavior, or production credentials. The inherited full application configuration explicitly set **lease_ttl_seconds=0**, so this milestone does **not** qualify a conversation lease in the full application. Earlier isolated started-service and competing-owner lease tests remain separate evidence. General interpreter/SDK shutdown and normal SDK-only terminal close are still unqualified. Application admission, Gate 3 and unattended coding remain BLOCKED.

Parent: ceca7cbb78c6dff1b3445c6384fcfa338c05e957, draft PR #24. Dedicated branch satelligence/full-app-http-no-run-20261120, isolated worktree C:/Tools/Dev/MTech-LocalAI-FullHTTP-20261120.

[Sanitized public evidence](../agent-canvas/full-app-http-no-run-qualification-20261120.json), SHA-256 26b9d4d5fe441fb0f60766bd0c11173d966e11416a60353480a63b7cbbe4346b. [Operator guide](../agent-canvas/FULL-APP-HTTP-NO-RUN.md) documents the safe boundary.

## Exact HTTP test

The actual AgentServerApp was started under the original source-pinned application fixture. Its configured ConversationService created one conversation with no initial message and an AlwaysConfirm policy. The test then sent five bounded ASGI POST requests to /api/conversations/{id}/events via the **real installed event router** and **real ConversationService lookup**. This is not the synthetic FastAPI wrapper qualified in SAT-B01m2f-b.

| Request credentials, synthetic only | HTTP | User event |
|---|---:|---|
| Missing X-Session-API-Key | 401 | No |
| Wrong header key | 401 | No |
| Correct workspace cookie without header | 401 | No |
| Wrong header plus correct workspace cookie | 401 | No |
| Correct synthetic header key | 200 | Exactly one |

The real SDK's lazy agent initialization ran only in response to the accepted no-run message, discovered the fresh synthetic state, initialized finish and terminal definitions, and did not invoke either tool. An explicit EventService.run tripwire was never called. A cold EventLog readback matched the persisted user event's exact ID and role without publishing its text or any session secret.

The existing SAT-B01l cookie-deletion flaw is **not repaired**: a deleted workspace cookie may leave the retained server key valid. This test merely confirms that the event API requires its header key and does not accept that workspace cookie alone.

## Safety, source integrity, and native history

Immutable image: sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1. The inherited application-source contract still pins 73 files (SHA-256 b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad). Three unchanged additional contracts verify 23 exact installed public source files: HTTP event/router (7), first-message/server state (6), terminal backend (10). Four public read-only MTerm-CLI fixture corpus files were recovered from the exact original source revision and hash matched. The user's private MTerm-CLI checkout was not mounted.

The original no-message AgentServerApp baseline was reproduced unchanged in owned state: the first run refused when a container-init difference prevented expected display-discovery callbacks; a corrected baseline matched all nine stages. The full-app message probe was staged under the historical fixture entry name solely because the unchanged source-origin guard binds that exact filename; its source content remained hash pinned.

Native attempts 1–8 were retained as distinct ignored files. Attempt 2 qualified the no-message application baseline; attempts 1, 3–6 were blocked/refused; attempt 7 completed the actual message/lifecycle path but left its *new summary qualification* false; **attempt 8 passed all ten stages with that qualification explicitly true**. No refused attempt was reclassified as success.

The full message method, tmux constructor, and SDK agent initialization were allowed only from exact pinned installed source identities during the authorized message stage. All model, agent-run, hook execution and arbitrary tool commands remained blocked. The observed native message tmux subprocess family included **one new-session, one kill-session, one kill-server, and 41 low-level audited posix_spawn calls**. No send-keys, run-shell, user terminal pane action or unrelated process was authorized. The fixture used additional **explicit exact-owned server/socket recovery**: normal SDK-only terminal shutdown did not qualify.

The native probe used an exclusively owned, nonroot 10001 container with no network, read-only root, dropped capabilities, no-new-privileges, bounded memory/CPU/PIDs, fixed public input-only mounts and private tmpfs state. It created no public listener, did not access LM Studio, GPUs, private profiles, external APIs or host repositories, and removed the owned container. Its Python source was hash verified. The source file was not deployed to the user's live configuration.

Passing native attempt 8: REAL_FULL_AGENTSERVERAPP_AUTH_NO_RUN_MESSAGE_QUALIFIED; source SHA-256 726be465e45b6f02f29f088e132a1525dc2d3be17b78b832400d4689f3c5f3d9, native receipt SHA-256 a780f1892429c720631e46ac9e59a477166bb34b2a61d9c8498800225f31e049, raw log SHA-256 31ee4e892056ad5db6891918d41d951463fa79047a95dcd7d48a5789e636605d. All raw logs and corpus source artifacts remain ignored in .state, not committed.

## Independent regression and acceptance record

Final ignored validator receipt .state/b01m2f-c-final/final-validation.json: SHA-256 31f32c1082b0d4db689e8f5f2252392a0a0a7bd2ce21d119c31f36d948d25dd6. It independently verified full-app stage outcomes, message/count/guard state, all preceding native attempts, source contracts and public source hashes, then reran the entire offline suite on Windows and Linux.

| Verification | Final |
|---|---|
| Linux | **645/645 passed**, 0 skips/failures/errors |
| Windows | **622 passed, 23 explicit platform skips**, 0 failures/errors |
| Python syntax | **90 Python files** parsed |
| New focused qualification tests | **21 passed** |
| Full-app native | Attempt 8; **10/10 stages passed**, 0 unexpected guard denials |
| Disposable Linux test container | Removed |
| Existing worktrees/services | Preserved |

## Remaining blockers

Full-App conversation lease expiry/ownership is **not qualified** because the test preserved the existing lease-disabled setting. Also outstanding: actual listener/TLS/proxy/browser behavior; real-user credential, plugins, skills and hooks; cookie and retained-session-key revocation; normal SDK-only tmux shutdown; individual per-action approvals; cumulative all-attempt inference accounting; interruption/stop safety; exact loaded-model release; normal interpreter shutdown; compiled Canvas and Gate 3.

**Next SAT-B01m2f-d:** qualify full AgentServerApp with source-reviewed nonzero lease policy, competing-owner refusal and eventual release *inside the full app*, without any LLM requests or user tool actions. Retained-key revocation, approval/accounting, and normal runtime cleanup are separate gates.

**No live inference, deployment changes, or unattended coding are authorized.**
