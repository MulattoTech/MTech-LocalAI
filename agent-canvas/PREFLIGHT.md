# Supervised Prompt Studio preflight

**November 20, 2026 (America/Chicago).** This records a read-only preflight and
the scoped model-start repair. It does not complete SAT-B01, certify inference,
or authorize an unattended task. See the
[dated checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-PREFLIGHT.md)
for exact source, verification and publication receipts.

## Read-only inspection

From the reviewed repository checkout:

```powershell
python -B satelligence/runtime_status.py --json
git -C C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI status --short --branch
git -C C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI rev-parse HEAD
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
valid unloaded inventory permits loading after the existing RAM guard, followed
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

## Shortcuts, later startup, stop and recovery

The inspected **Satelligence - Prompt Studio** shortcut still points to
`C:\Tools\Dev\MTech-LocalAI-Satelligence-20261114\agent-canvas\Start-Qwen-Agent.ps1`.
**M-TechLabs Local AI** and **Local AI - Release GPU** still invoke the primary
`C:\Tools\Dev\MTech-LocalAI\scripts\local_ai.py`. Therefore the repair in the
isolated development branch is **not active through these existing shortcuts**.
No shortcut was retargeted and no startup behavior was exercised this iteration.

After the remaining preflight defects are addressed and a workload/GPU window
is approved, launch from the exact reviewed checkout identified in the current
checkpoint. Startup can load the managed model and start Canvas; it is not a
read-only diagnostic. Select one small task, retain manual tool approvals, and
review the real diff and test receipts before any commit decision.

Stop Prompt Studio only stops its Compose container; model release is a separate
**Local AI - Release GPU** action. Preserve `mtech-qwen-agent-state` and the
workspace. Resume a saved conversation only after reviewing its current pending
action and source state; do not reset settings, delete volumes, or replay an old
blocked hardened task to make recovery appear successful.

## Remaining supervised workflow gates

1. **Verifier truthfulness:** `Verify-Qwen-Agent.ps1` can reach PASS strings despite earlier command failures or an unsuccessful HTTP status. `/v1/models` is inventory, not loaded-instance proof. Repair its exit/status handling and evidence checks before relying on it.
2. **Exact runtime guard:** Start/verify mount guards use a path suffix rather than the exact allowed host path and do not enforce every configured resource/volume property. The stopped preflight matched the intended values; automated enforcement still needs focused work.
3. **Initialization readiness:** Startup polls `/alive`, which proves liveness rather than `/ready` initialization. HTTP readiness still cannot qualify browser interaction, model inference, or tool behavior.
4. **Live supervised acceptance:** Actual model/profile readback, a browser task, preserved conversation recovery, clean stop and GPU release remain untested in this iteration. They need a bounded authorized workload after the preceding defects are reviewed.

Gate 2's historical scope is retained. Gate 3 remains blocked and unattended
coding remains unqualified. Follow the [engineering backlog](../satelligence/ENGINEERING-BACKLOG.md)
for the next small repair rather than treating preflight as a completed coding loop.
