# SAT-B01m2e — real server-method no-run message and durable event readback

## Qualification result

**The actual installed OpenHands `EventService.send_message(message, run=False)` method completed with a genuine initialized `LocalConversation` in fresh, network-disabled, nonroot, CPU-only state.** One synthetic user `MessageEvent` was added and independently reloaded from the owned on-disk event log. The run branch was trapped and observed **zero calls**. No agent run, SDK tool action or model request occurred. The effective initialized tool map remained exactly `finish` and `terminal`, and owned terminal/conversation cleanup completed.

This qualification is deliberately narrower than a full agent-server deployment: the test instantiated a real `EventService` dataclass with synthetic `StoredConversation` metadata and attached the real `LocalConversation`, **without calling `EventService.start()`, starting ASGI, using HTTP authorization or enabling leases**. No browser, compiled Canvas or real-user saved profile was tested. The result does not qualify the live application's message endpoint, authentication or concurrent request ownership.

Parent: `ea5429931e8a33388bbeb426ae012e043566bd2d` ([SAT-B01m2d draft PR #21](https://github.com/MulattoTech/MTech-LocalAI/pull/21)). Dedicated worktree: `C:\Tools\Dev\MTech-LocalAI-ServerMessage-20261120`, branch `satelligence/server-message-no-run-20261120`.

[Sanitized public result](../agent-canvas/server-no-run-message-qualification-20261120.json) SHA-256 `07ce8e9b62f32f28f54c0c02edd8befb5ae8a64c778468351e93618b7f6c488f`. [Operator guide](../agent-canvas/SERVER-NO-RUN-QUALIFICATION.md) records the reproduction and release boundary. All raw receipts, event files, logs, and public source snapshots stay in ignored `.state`; no synthetic message bodies are committed.

## Source and runtime boundary

The source contract [`server-message-source-contract-20261120.json`](server-message-source-contract-20261120.json), SHA-256 `fb9aebed2ce6cdebce4e75a60c7ff8b0de7f79029d4b88b07bffcda004738e61`, pins six additional public installed files: agent-server event service and models, SDK conversation state and persistent EventLog, LocalConversation and message models. Two installed Python 3.13 event-loop sources (`asyncio/selector_events.py` and `socket.py`) are also pinned to exact hashes. The previous eight-file agent-source contract, ten-file terminal contract, owned tmux cleanup policy, source-pinned audit guard and `/usr/bin/tmux` binary remain unchanged.

Inside the immutable image `sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`, the probe uses an owned, read-only public-input mount, `--network none`, `--read-only`, nonroot `10001:10001`, dropped Linux capabilities, `no-new-privileges`, 2 CPUs, 3 GiB memory, 128 PIDs and a fresh `/tmp` tmpfs, with `--init` for tmux child reaping. No private saved settings, host project, Docker socket, external listener or cloud fallback is available.

The real SDK's lazy initializer ran, discovering an empty plugin/file-agent set in synthetic HOME/workspace and constructing the two expected tools. The real `EventService.send_message` method delegated into `LocalConversation.send_message` using `asyncio.run` and its executor. A test-only `EventService.run` guard remained uncalled. Four source-verified `AF_UNIX` socket objects were created for two asyncio self-pipe pairs and **all four were verified closed**. No general network socket allowance was added.

The user event's ID and role were verified in the in-memory state. A **new `EventLog` instance backed by a new `LocalFileStore`** scanned the actual synthetic persisted event files and found exactly one user message with the same event ID and role. This is stronger than merely counting an in-memory callback. The synthetic text was not emitted in public evidence. The owned tmux policy subsequently killed only its fixture-owned server and verified zero residual tmux/shell processes and sockets; `EventService.close()` completed and detached the conversation.

## Native attempt history

| Trial | Result | Cleanup |
|---|---|---|
| 1 | Blocked at dispatch setup; old milestone label prevented a normal machine-readable receipt | Test container removed |
| 2 | Blocked at dispatch setup; fixed a fixture-local variable reference | Test container removed |
| 3 | Blocked because existing strict guard denied the asyncio self-pipe Unix socketpair | Test container removed |
| 4 | **`REAL_SERVER_NO_RUN_USER_EVENT_DURABLY_PERSISTED`**: real server method `run=False`, one on-disk user event independently reloaded, zero server-run calls, two-tool map, exact cleanup | Test container removed |

The original unsuccessful attempts remain separately retained in ignored `.state/b01m2e-native`. No failure was reclassified as success. The final passing native receipt is SHA-256 `5603c07a7c1fce475349c32e3fe05db58088c6977667101fbb829330073fff6f` and matches the exact published probe source SHA-256 `91232458de9308eda14c9eb3811f621c5078b99ba965dc369f1261a0d5cbefbc`.

## Independent regression and preservation

Final ignored cross-platform validation receipt: `.state/b01m2e-final/final-validation.json`, SHA-256 `1a97b6e8e18d7033c0a1a0ca7ae22c1d93eab33d8f379b13e024fe8ada1d98f2`. It independently rechecks the passing and three blocked native receipts, raw-log hashes, six installed/ two stdlib source hashes, blocked gates and unchanged tracked source bytes.

| Validation | Result |
|---|---|
| Linux full Python suite | **589/589 passed**, no skips/failures/errors |
| Windows full Python suite | **567 passed**, 22 explicit platform skips of 589 total, zero failures/errors |
| Python syntax | 84 files parsed |
| New native first-message cases | 17 focused tests; four Windows AF_UNIX platform skips |
| Native owned-container cleanup | Confirmed on all four attempts |
| Synthetic first-message persistence | One EventLog event independently reloaded from disk |
| Model/tool execution | Zero requests, agent runs and SDK tool actions |

All prior worktrees, main/earlier PR heads, model state, saved user profiles, original stopped containers, desktop shortcuts and tunnels were preserved. The current LM Studio model-loaded state was **not queried**. The inherited SDK-only tmux cleanup defect remains: successful cleanup here required the separately qualified **fixture-scoped** recovery policy, which has **not** been deployed.

## Acceptance limitations and next milestone

**SAT-B01m2e qualifies a real server method using synthetic in-process state, not the complete server or HTTP request lifecycle.** Real `EventService.start()`/leases, first-message authentication, HTTP persistence, concurrent session ownership, nonempty real-user ambient plugins/hooks, tool approvals, cumulative all-attempt LLM accounting, abort/recovery, normal SDK/interpreter shutdown, exact model-instance release and compiled Canvas all remain unqualified. The SAT-B01l cookie-deletion/retained-session-key security limitation remains unresolved.

**Next bounded task: SAT-B01m2f** — qualify actual started `EventService` ownership and authenticated application-level no-run message delivery, using a new synthetic workload with finite budgets, clean persistence and owned cleanup; keep `run=True`, tool actions and model inference disabled. `application_admission=BLOCKED`, Gate 3 unqualified and `ready_for_unattended_coding=false` remain unchanged.
