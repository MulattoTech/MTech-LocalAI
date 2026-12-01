# SAT-B01m2e — real server-method no-run message persistence

The [public result](server-no-run-message-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-SERVER-NO-RUN.md) document a bounded real `EventService.send_message(run=False)` call on a synthetic, owned `LocalConversation`.

The method delegated to the installed SDK, which first initialized the exactly observed `finish` and `terminal` tool definitions. The synthetic user message was appended once to the durable EventLog; a separate fresh EventLog and LocalFileStore reloaded the event from the owned filesystem. The server run branch was trapped and observed zero calls. No agent run, model request or SDK tool action occurred.

**This is a method-level test, not a full server-startup or HTTP endpoint test.** The `EventService` used synthetic `StoredConversation` metadata and a directly attached real conversation. It did not execute `EventService.start()`, ASGI startup, session leases, API authentication or a browser/client. Those remain separate gates.

## Operating boundary

Native attempts use a pinned, existing Docker image, fresh public-input-only read-only mount, `--network none`, nonroot UID/GID 10001, no-new-privileges, dropped capabilities, private tmpfs state, bounded CPU/memory/PIDs, and Docker `--init`. The guard permits only previously pinned tmux operations, the earlier pinned single IPv6 loopback capability check and two source-verified asyncio Unix self-pipe pairs that must be closed. Arbitrary network access, terminal actions, user tools and model inference are disallowed.

The reusable, fixture-scoped tmux recovery policy removes only the exact owned server/socket and verifies no residual processes. It is not a general cleanup utility and is **not integrated into live Satelligence**. SDK-only cleanup remains unqualified.

## Offline verification

From the dedicated worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-ServerMessage-20261120'
python -B satelligence/test_server_no_run_message.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Final evidence: 589/589 Linux offline tests passed; Windows 567 passes plus 22 explicit platform-specific skips. All native raw receipts and earlier blocked attempts remain ignored in `.state/b01m2e-native`; public reports never include synthetic message text or unrelated private data.

**Decision:** `application_admission=BLOCKED` and unattended coding is not approved. Next qualify actual started event service, ownership/lease and authenticated application route before any real-user first message, then approvals, budgets, normal shutdown and exact model release.
