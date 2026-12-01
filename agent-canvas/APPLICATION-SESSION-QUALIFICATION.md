# SAT-B01l — application startup and session authentication (owned fixture)

The command below qualifies actual installed **in-process ASGI application startup and selected session/workspace authentication paths**. It does not expose a public port, activate the existing Canvas deployment, submit a model prompt or execute an agent tool. It creates one new, labeled, disposable CPU-only test container and an owned fresh workspace. Admission remains **BLOCKED**.

## Published result

[Fixed-field public receipt](application-session-qualification-20261120.json) records a successful **seventh** native attempt (`APPLICATION_SESSION_ASGI_QUALIFIED`), all nine stages and 22 route checks passing in **47.203 seconds**. Six earlier failed/blocked attempts remain in the ignored local evidence directory, not rewritten as passing. The [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-APPLICATION-SESSION.md) records source and evidence hashes, full qualification limits, and outstanding gates.

The Linux offline suite passed 456/456 tests; the Windows suite passed 443 with 13 platform skips. Exact hash verification of 236 transferred Linux evidence files also passed. These do not substitute for real browser, TLS, model, tool, compiled-server or unattended behavior.

## Reproduce on the authorized Windows engineering machine

Use the existing isolated Satelligence worktree only, with the exact pinned local Docker image available and an unmodified host environment:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-ApplicationSession-20261120'
python -B satelligence/test_application_session.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q

# Separate explicit qualification — only when you intend to create a
# disposable CPU-only Docker test container; do not use as a live launcher.
python -B satelligence/application_session.py --json
```

The qualification CLI is *not* a live start, deployment or inference command. A process exit of zero should be interpreted only alongside `completed=true`, exact cleanup confirmation, `qualification_result`, all mandatory stage/case flags and the immutable source contract. The report must keep `admission=BLOCKED` and `activation_released=false`. A failed, incomplete, timed-out or partially cleaned-up run does not qualify.

The host enforces a finite command budget and exact container ownership; the native child has a 60-second cooperative probe deadline. The test uses fresh synthetic session credentials, owned tmpfs persistence, network `none`, nonroot identity, a read-only root, zero published ports, dropped capabilities, 2 CPU cores, 4 GiB and 256 PIDs. No existing personal state or shared volume should be mounted. Do not substitute a different image, settings file or execution path without a new qualification.

## What was and was not established

- Real FastAPI/ASGI lifespan start/shutdown and service construction succeeded.
- Twenty-two fixed HTTP cases checked readiness, missing/wrong/valid session headers, cookie-only restrictions, workspace access and retained credentials after cookie deletion.
- The workspace cookie has observed `HttpOnly`, `Secure`, `SameSite=None`, `Partitioned` flags and a configured 315,360,000-second max age. Browser/TLS behavior was **not** tested.
- Cookie deletion does **not** establish server-side revocation: retained credentials were still accepted. Treat this as a security follow-up, not a revocation pass.
- Tool initialization, an actual first message, lease lifecycle, cumulative inference accounting, per-action approval, model-instance release and ordinary SDK shutdown are unqualified.
- No actual model request, SDK tool execution, live listener, service activation, deployment change, or model load/unload occurred.

The existing [SAT-B01k server factory](SERVER-WORKSPACE-QUALIFICATION.md), earlier [installed-runtime qualification](INSTALLED-RUNTIME-QUALIFICATION.md), saved-state safeguards and [live qualification runbook](LIVE-QUALIFICATION.md) remain separate, unchanged gates.

## Operator decision

**Do not enable live automatic coding from this result.** Continue with SAT-B01m (effective initialized-tool map and initial-message discovery), then qualify cumulative all-attempt request counts, real approvals, interruption and exact-instance cleanup. Revisit cookie/key revocation before relying on UI logout or long-term credentials. Keep the original evidence and the draft PR stack reviewable; hosted CI remains unverified until checked for the exact published head.
