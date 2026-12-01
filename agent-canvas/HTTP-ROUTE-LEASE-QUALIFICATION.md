# SAT-B01m2f-b — synthetic ASGI event authentication and competing lease

The [public qualification result](http-event-route-lease-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-HTTP-LEASE.md) document the installed event-router and lease findings in isolated synthetic state.

The test uses the real OpenHands event router, real X-Session-API-Key authentication dependency, real event-service lookup dependency and an actual started EventService, but assembles them within a small synthetic in-process FastAPI application. Its conversation-service lookup adapter is synthetic. This is not a full AgentServerApp startup or browser test.

| POST request credential | Status |
|---|---:|
| Missing header | 401 |
| Wrong header | 401 |
| Workspace cookie only | 401 |
| Wrong header plus valid workspace cookie | 401 |
| Valid synthetic session header | 200 |

Only the last request persisted a user message; a fresh on-disk EventLog read it back independently. The original service retained its lease against a different owner. After the original service released the lease, the competitor claimed and released it. The event-service run branch remained uncalled and zero model/tool requests occurred.

## Reproduce offline regressions

From C:/Tools/Dev/MTech-LocalAI-HTTPNoRun-20261120:

    python -B satelligence/test_started_http_route.py -q
    python -B -m unittest discover -s satelligence -p test_*.py -q

Final results: Linux 624/624 passed; Windows 601 passed plus 23 explicit platform skips. Raw native logs, test inputs and final evidence are retained under ignored .state directories. Test-only cleanup can touch only the newly owned synthetic tmux resources, never shared or host sessions.

## Operating decision

**Application admission remains BLOCKED.** This is a source-bound synthetic ASGI integration, not a full live-server qualification. Do not enable run=true, agent shell commands, model inference, live credential use, deployment or unattended coding. The next gate is the actual AgentServerApp + ConversationService HTTP lifecycle, followed by approvals, total inference accounting, exact model release and normal shutdown.