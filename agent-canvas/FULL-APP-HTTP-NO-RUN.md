# SAT-B01m2f-c — real full-app HTTP no-run qualification

The [public evidence](full-app-http-no-run-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FULL-APP-HTTP.md) cover an actual, source-pinned OpenHands AgentServerApp ASGI lifespan and genuine ConversationService-backed POST /api/conversations/{id}/events using in-process ASGI requests. This is **not** a synthetic FastAPI wrapper and is **not** a public listener or browser deployment.

## What passed

Five synthetic credential cases ran against the installed app:

| Header/cookie | HTTP | Message persisted |
|---|---:|---|
| Missing session-key header | 401 | No |
| Wrong session-key header | 401 | No |
| Correct workspace cookie only | 401 | No |
| Wrong header and correct cookie | 401 | No |
| Correct synthetic X-Session-API-Key header | 200 | One user event |

One MessageEvent was independently reloaded by a new EventLog/LocalFileStore from the owned disk, and the actual initialized tool map contained finish and terminal. The run branch was trapped and never entered. The tmux fixture used source-bound, ownership-checked explicit recovery; no user shell command, SDK action or model request occurred.

All ten native application stages passed in attempt 8, with no unexpected guard denial. The new qualification flag is true only when the whole application, message persistence, prohibited-effect and cleanup checks succeed.

## Strict operating scope

The application fixture used the original **lease-disabled** configuration. Do not claim this passed a competing-owner lease or full-app lease renewal. The previous isolated lease tests are separate. The older workspace cookie deletion/retained-server-key security limitation also remains open.

Test state was synthetic, nonroot, no network, read-only, capability-dropped and bounded by a disposable Docker container. No real user profile, host project checkout, local model, GPU, public listener or Cloudflare tunnel was involved. All prior native attempts and raw receipts remain in ignored .state; source/receipt hashes are recorded in the checkpoint.

Offline checks from the dedicated worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-FullHTTP-20261120'
python -B satelligence/test_full_app_http_no_run.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Final offline results: Linux **645/645 passed**; Windows **622 passed with 23 explicit platform skips**. This does not replace the native source-pinned run.

## Release decision

**application_admission=BLOCKED, ready_for_unattended_coding=false.** No live inference, tool execution, deployment, compiled Canvas qualification, ordinary SDK-only terminal shutdown or model-instance release was approved. Next: a separately reviewed full-app nonzero lease policy and competing-owner test, then per-action approvals and all-attempt inference accounting.
