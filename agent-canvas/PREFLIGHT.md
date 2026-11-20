# Supervised Prompt Studio preflight

**November 20, 2026 (America/Chicago).** This covers the model-start and
verification repairs, with stopped-configuration observations kept separate
from live acceptance. Full SAT-B01 remains open. See the
[verification checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-VERIFICATION.md)
for exact source, test and publication receipts, and the
[earlier preflight](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-PREFLIGHT.md)
for the model-start repair. No live startup or inference was performed here.

## Read-only inspection

From the reviewed `C:\Tools\Dev\MTech-LocalAI-Verification-20261120` checkout,
after checking its published commit against the checkpoint:

```powershell
python -B satelligence/runtime_status.py --json
git --no-optional-locks -c core.fsmonitor=false -C C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI status --short --branch
git --no-optional-locks -c core.fsmonitor=false -C C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI rev-parse HEAD
```

The [runtime report](../satelligence/RUNTIME-STATUS.md) observes fixed local GET
endpoints without startup. Exit 0 means it produced a report, not that the model
or UI is ready. Inspect Docker configuration and local image/volume metadata
separately; do not execute inside a stopped container or read conversation data.

## Stopped configuration observed at 00:03:27 CST

| Item | November 20 observation |
| --- | --- |
| Supervised checkout | `C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI`, clean `main` at `15dd5de8387507774f6471e4b34d108a492393dc` |
| Sole host bind | That exact checkout, writable at `/projects/MTerm-CLI` |
| State volume | `mtech-qwen-agent-state` at `/home/openhands/.openhands`; contents not inspected |
| Scratch | Docker-managed anonymous `/projects` volume; no parent Windows bind |
| Image | Local digest-pinned Canvas 1.40.0 image matched [Compose](compose.yaml) |
| Browser publication | One binding: `127.0.0.1:18330` to container port 8000 |
| Resource/security configuration | 4 GiB RAM, 2 CPUs, 256 PIDs, `openhands` user, all capabilities dropped, no-new-privileges, not privileged, no Docker socket |
| Lifecycle/network | Stopped, exit 255; restart policy `no`; regular Docker bridge egress |
| Other Satelligence containers | Relay and ingress stopped, exit 255; hardened worker stopped, exit 0 |

These are observations of stopped configuration, not fresh runtime isolation
or conversation acceptance. The supervised workspace is separate from the
hardened task checkout, controller database, and relay credentials.

The host had **34.944 GiB free physical RAM** at that instant. GPU counters were
only a snapshot, not approval or qualification for inference. The model file
existed and matched the manifest's **16,810,714,336-byte size**; its full digest
was not recomputed. LM Studio application and CLI files existed; the active
inference runtime version was not observed.

At **00:38:17 CST** (`2026-11-20T06:38:17Z`), the revised shared helper also
accepted the actual Compose, pinned local image, named volume and stopped
runtime metadata. This used read-only Docker inspection, with no Start,
container execution, endpoint request or model action. It does not refresh the
earlier RAM/model observations or establish running readiness.

## Exact startup and runtime checks

[Start](Start-Qwen-Agent.ps1) checks the supported Compose fields and existing
pinned local image before the model launcher. If the dedicated container exists,
its configuration must pass first; an unsafe existing container is left unchanged.
For a fresh create, an existing named state volume must pass its metadata checks;
absence must come from a successful exact-name query. Only then does Start call
the managed Python launcher once and run Compose with `--no-build --pull never`.

The [shared guard](PromptStudio.Common.psm1) requires all of these:

- Exactly three runtime mounts: the full allowed writable Windows checkout at `/projects/MTerm-CLI`, the named state volume, and a 64-hex-named anonymous `/projects` scratch volume. Only the documented Windows/Docker Desktop spellings of that full host path are accepted. Both volumes must use the local driver, no driver options, and their exact Docker mountpoints.
- The pinned reference's inspected image ID must equal the container's actual image ID; `openhands` user, default entrypoint, no command override, and environment equal to the image defaults plus the eight tracked local overrides.
- Exactly one publication, `127.0.0.1:18330` to `8000/tcp`; ordinary bridge only, private IPC, restart `no`, and the reviewed writable root filesystem. Empty active-port metadata is allowed only for a stopped pre-start inspection.
- The configured 4 GiB memory limit, Docker `MemorySwap` value of 8 GiB, two CPUs, 256 PIDs, dropped `ALL` capabilities, no added capabilities/devices/namespace overrides, no-new-privileges, and JSON log rotation of `10m` × `3`.

After Compose, Start captures and validates the owned container ID again. A
runtime-policy rejection attempts to stop that ID and reports success only
after a stable stopped readback. Failed cleanup is explicitly unconfirmed;
it never stops a replacement by name. This cleanup is limited to that guard
failure: initialization failure can leave Canvas running and does not unload
the model. Inspect the service and explicitly stop/release it when appropriate.
Metadata checks do not attest to a hostile container or hardened isolation.

## Required model and profile expectations

| Layer | Tracked expectation |
| --- | --- |
| Native model | `qwen3.8-27b`, type `llm`, unique instance alias `mtech-local` |
| Active load settings | Reported context 24,576 and parallel capacity 1 |
| Deployment runtime | LM Studio 0.4.28+2; tested Windows Vulkan engine 2.73.0; active version unverified |
| Resource policy | One inference slot; at least 8 GiB free host RAM before a new load; maximum GPU offload; no idle unload TTL |
| OpenHands routing | `openai/mtech-local` at `http://host.docker.internal:1234/v1`; nonsecret local placeholder; no cloud fallback |
| Corrected OpenHands profile | 8 iterations, confirmations enabled, 24,576 input / 4,096 output, 12,000-token condenser threshold, one tool at a time |
| Desktop LM preset | Separate 3,072 output / 1,024 thinking limits; not proof of active OpenHands request settings |

Supervised startup now delegates once to the managed Python launcher before
Docker Compose starts Canvas. Its `managed_model_ready` check requires one
expected model record of type `llm`, exactly one instance under that key, a
globally unique expected alias, and positive integer context/parallel values
matching tracked settings. Malformed inventory, duplicate identities, an extra
managed instance, or missing/mismatched managed settings stop startup.
Although the native API may omit `parallel`, startup deliberately refuses missing reported values; compatibility with the installed API/profile still needs live qualification.

An already matching instance can be reused while separately identified models
remain loaded. A new load is refused if any other LLM is active. Otherwise a
well-formed inventory with no loaded LLM permits loading after the RAM guard, followed
by the same native readback; an unconfirmed load does not allow Canvas startup.
No existing model is automatically unloaded or reconfigured. Explicit Start
can still open LM Studio and start its API before validation, so it is not a
read-only check. If readback fails after loading, that model may remain resident;
inspect LM Studio and explicitly release or correct it. Stop/unload behavior is
unchanged; no model was loaded to validate this repair.

Configuration files describe intent. This preflight did not read private Canvas
settings or conversations. Before a later task, review the selected conversation's
model, endpoint, confirmations and limits through the operator workflow.
`apply_profile.py` changes settings and reads credentials; it is not a preflight
check and should not run merely to resume an existing conversation.

## Verification and readiness limits

For an **already running** approved service, run:

```powershell
pwsh -NoProfile -File .\agent-canvas\Verify-Qwen-Agent.ps1
```

[Verify](Verify-Qwen-Agent.ps1) performs read-only inspection and refuses a
missing, stopped or mismatched container before HTTP or container commands. Its
separate Git root/status and curl commands target the captured container ID;
every exit is checked. Git disables optional locks and filesystem monitoring.
The host `/v1/models` response must be HTTP 200 JSON with a `data` array; the
container route must independently return HTTP 200. Curl disables its config,
proxies and redirects, uses HTTP only, configured 3-second connect and 8-second
total transfer timeouts, and a 64 KiB maximum file size. Inventory is not
loaded-model proof.

Host GETs disable proxies, redirects and cookies, with 16 KiB response headers
and a 64 KiB buffered body limit. Canvas and inventory GETs have a configured
8-second request timeout. Canvas must return nonempty HTML; this does not render
a browser. Verify makes one `/ready` request with a configured 3-second timeout.
Start instead uses a shared monotonic **120-second readiness polling budget**,
configuring each request timeout to the smaller of 3 seconds or the remaining
budget, including the body. HTTP 503 with `status: "initializing"` and
transport unavailability can retry; unexpected statuses or malformed readiness
JSON fail. Success requires HTTP 200 JSON with exactly one string `status`
equal to `ready`. Browser launch follows this check. Cancellation and scheduling
add ordinary overhead; this is not a hard real-time or whole-command guarantee.
Docker, Git and Python execution are outside the HTTP polling budget and have
no new whole-command deadline.

The sole PASS marker is `SUPERVISED_PROMPT_STUDIO_VERIFICATION_PASS`. It covers
the checked runtime configuration, exact repository root/readable status,
inventory HTTP routes, Canvas HTML route and backend initialization. It does
not establish loaded-model identity, saved conversation settings, inference,
browser interaction, model tool use or hardened isolation. The pinned
[SDK readiness router](https://github.com/OpenHands/software-agent-sdk/blob/v1.62.0/openhands-agent-server/openhands/agent_server/server_details_router.py)
defines `/ready` as initialization and `/alive` as liveness; the pinned
[Canvas entrypoint](https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/docker/entrypoint.sh)
proxies `/ready` to that backend. Source evidence is not a fresh live response.

## Reproduce the scoped validation

Run these from the repository root with Python and PowerShell 7 available.
The recorded results below are from Windows; exact hashes and timings are in
the verification checkpoint.

| Command | Recorded Windows result and scope |
| --- | --- |
| `pwsh -NoProfile -File agent-canvas/test_startup_guards.ps1` | 142/142 behavioral cases passed, with service/process/HTTP boundaries intercepted |
| `python -B agent-canvas/tests/test_prompt_studio_policy.py` | 4/4 passed, including the PowerShell fixture suite |
| `python -B agent-canvas/tests/test_prompt_studio_http.py` | 6/6 passed using real .NET transport against temporary ephemeral loopback fixtures only |

The transport suite checks HTTP 200, redirect refusal without a follow-up
request, header/body caps, and timeout cancellation for delayed headers and a
trickled body. It does not contact Satelligence endpoints or start its services.
This Linux environment lacked `pwsh`; direct transport execution exited 77 and
is **not qualified** there. Windows evidence must not be reported as a Linux
transport pass. These suites do not qualify an actual model or supervised task.

## Shortcuts, later startup, stop and recovery

The inspected **Satelligence - Prompt Studio** shortcut still points to
`C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114\agent-canvas\Start-Qwen-Agent.ps1`.
**M-TechLabs Local AI** and **Local AI - Release GPU** still invoke the primary
`C:\Tools\Dev\MTech-LocalAI\scripts\local_ai.py`. Therefore the repair in the
isolated development branch is **not active through these existing shortcuts**.
No shortcut was retargeted and no real startup was exercised this iteration.

Prepare a precise, bounded qualification task before an approved GPU/workload
window. Its reviewed launch path is the worktree above, using
`pwsh -NoProfile -File .\agent-canvas\Start-Qwen-Agent.ps1 -OpenBrowser`.
Startup can load the managed model and start Canvas; it is not a read-only
diagnostic. Retain manual tool approvals and review the real diff and test
receipts before any commit decision. Live execution is a later qualification.

Stop Prompt Studio only stops its Compose container; model release is a separate
**Local AI - Release GPU** action. Preserve `mtech-qwen-agent-state` and the
workspace. Resume a saved conversation only after reviewing its current pending
action and source state; do not reset settings, delete volumes, or replay an old
blocked hardened task to make recovery appear successful.

## Remaining supervised workflow gates

1. **Activate only reviewed code:** Confirm the published commit and exact launch path; existing shortcuts still invoke older scripts. Do not treat fixture passes or stopped metadata as live startup acceptance.
2. **Qualify the real model and UI:** In an approved workload window, obtain actual managed-model/profile readback, review the selected conversation's local routing and limits, and complete one bounded supervised task with browser and manual tool-action receipts.
3. **Prove recovery and release:** Preserve the conversation and source state through recovery, then record clean Canvas stop and explicit model/GPU release. No settings reset, volume deletion or old blocked-task replay substitutes for those receipts.

Gate 2's historical scope is retained. Gate 3 remains blocked and unattended
coding remains unqualified. Follow the [engineering backlog](../satelligence/ENGINEERING-BACKLOG.md)
for the next bounded qualification plan. These repairs do not complete the coding loop.
