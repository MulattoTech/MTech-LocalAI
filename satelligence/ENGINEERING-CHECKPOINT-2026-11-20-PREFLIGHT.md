# Satelligence engineering checkpoint — supervised startup preflight

**November 20, 2026 (America/Chicago). SAT-B01a is implemented, independently
reviewed and verified; full SAT-B01 supervised acceptance remains pending.**

This continuation began November 19 before midnight Central; its branch and
worktree retain that creation date. The stopped-container preflight was recorded
at `2026-11-20T06:03:27.4404419Z` (00:03:27 CST), and post-test preservation at
`2026-11-20T06:13:57.7915651Z`. The canonical publication receipt in
[issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2) records the exact
published commit, tree, focused PR and CI observations after publication.

## Repository and implemented scope

| Item | Verified value |
| --- | --- |
| Repository | `MulattoTech/MTech-LocalAI` |
| Development branch | `satelligence/supervised-preflight-20261119` |
| Worktree | `C:\Tools\Dev\MTech-LocalAI-Preflight-20261119` |
| Published parent | `2be0cc470949e00dea45935a3138f4d50069b347`, runtime-diagnostics PR #4 |
| Parent tree | `cb869d9776d71f490030ce1d0e599ffc5bf44816` |
| Main HEAD | `6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463` |
| Recovery HEAD | `e8e552c2a9f424eda4f6cee58b185704aa01529b` |
| Recovery restriction | PR #1 remains draft and unmerged |

The original Python launcher accepted either the expected alias on any LLM or
any loaded instance of the expected model. PowerShell independently accepted
the expected key with any loaded instance. A wrong alias/model pairing could
therefore proceed without validating the managed instance. A successful load
CLI exit also had no native post-load verification, and missing inventory was
silently converted to an empty list.

The shared Python check now validates native inventory before deciding whether
to reuse or load. Reuse requires the exact configured key, LLM type, one managed
instance, globally unique instance ID, and reported positive integer context
and parallel settings matching the tracked profile. Duplicate identities,
ambiguous managed instances, missing settings, mismatched profiles and malformed
inventory block progression. Semantic inventory failures do not enter the
cold-start transport retry loop.

A uniquely matching managed instance may still be reused alongside a separately
identified unrelated LLM. Without that matching instance, any loaded LLM blocks
a new load. A valid unloaded inventory still passes through the existing RAM
guard before one load attempt, followed by the same strict native readback.
PowerShell calls the managed launcher once and propagates failure before
`compose up`; the duplicated predicate is removed.

Stop/unload logic and the native Windows lock statements are unchanged. Moving
the `msvcrt` import inside `__main__` permits offline Linux test imports without
changing Windows lock behavior. Load arguments now use the existing tracked
GPU/parallel values, currently `max` and `1`; configuration, model, runtime and
templates were not changed.

**Explicit Start is still a mutating command:** it can open LM Studio and start
its API before model validation. A failed post-load readback may leave the newly
loaded model resident for operator inspection/release. The repair never
automatically unloads, reloads or reconfigures an existing model. See the
[operator guide](../agent-canvas/PREFLIGHT.md) for these boundaries.

## Verification and failures

```text
python -B scripts/test_launcher.py
pwsh -NoProfile -File agent-canvas/test_startup_guards.ps1
```

| Check | Result |
| --- | --- |
| Windows Python 3.12.10 | 30/30 tests passed; exit 0; 0.117 seconds; no skips |
| Linux Python 3.12.14 | 30/30 tests passed; exit 0; 0.039 seconds; no skips |
| PowerShell 7.6.10 startup guards | 2/2 offline cases passed; exit 0 |
| Independent source review | Approved exact Python/startup/fixture hashes; independent 30/30 Python pass |
| Python syntax | All 38 source files compiled in memory on Windows and Linux |
| PowerShell syntax | All 8 tracked/new scripts parsed with zero errors |
| Compose configuration | `docker compose ... config --quiet` exited 0; no up/pull/recreate |
| Preserved runtime evidence | 32 protected files and all four container state/configuration records unchanged |

Python fixtures mock the GUI process, CLI, HTTP and memory boundaries, with
guards that fail on an unmocked process or request. They cover wrong keys/types/
aliases, identity collisions, missing/invalid/mismatched settings, valid reuse
with another LLM, RAM refusal, and unsuccessful post-load readback. They do not
exercise real model loading or establish inference reliability.

Before repair, 29 Python tests produced **41 failures and 3 errors**, including
parameterized subcases. Only the Windows import had been relocated at that
point; the permissive logic was intact. The final thirtieth test additionally
proves a malformed response at the mocked HTTP boundary causes one server-start
attempt without retry or model loading. No expectations were weakened.

The PowerShell fixture runs the actual startup script inside a fresh child with
all Docker, Python, HTTP, browser and sleep calls intercepted. The first native
run exposed a harness scope error before startup; its null-state failures are
retained and **are not production RED evidence**. Shared mock state was corrected
to uniquely named variables confined to that child, keeping the assertions and
interception guards unchanged.

The corrected harness then reproduced valid **0/2 RED, exit 1** against the
original script: both cases reached fake Compose with zero managed Python calls.
The candidate passed **2/2 GREEN, exit 0**. Failure stopped after the fake Python
call with no Compose start; success called Python exactly once before Compose.
All of these were offline calls, not real service operations.

| Artifact | SHA-256 |
| --- | --- |
| `scripts/local_ai.py` | `47e44a55eb4792c94df112c7c1caeda9a29b0dfdf6a5cf80ffee45b358584bc1` |
| `scripts/test_launcher.py` | `156f343c642ab78e9c4b901d5b4089852ac0408aa121b4667aeb48cacc08c259` |
| `agent-canvas/Start-Qwen-Agent.ps1` | `4bfead774f3d23a0b409ef7346acb4041abf97821adf1dd441d07b79839f09bc` |
| `agent-canvas/test_startup_guards.ps1` | `2f0adf2a6fb4f3ea0af8a09f2578c58ab44dae8d6ad7a9f6b50b6016a936c9cf` |
| Windows final Python log | `8199a9adc90f85836820d815234ecafa3913c4be765531a1b3886d9fd1c07444` |
| Linux final Python log | `512bef4cd92081ecd9755e81c9d42eca3265867944ad29e024a1f8499e32badc` |
| Python RED log | `6c01291c9a25f1583379aafef1d7761fd604585539b0c430b1206a0c6239d245` |
| Corrected PowerShell RED log | `281d4be0895167a68e6e3abefd35958976bb5fa37ba75bf85ce94c5cfb291d2f` |
| PowerShell GREEN log | `52dada01f563bdb280bcbb4e87317d36133d0566a051825fe3b4ae61c20a50ef` |
| Fresh runtime-status JSON | `205f41e91e80408c43154bd512d0c777abd6ecc5cd5c33e02409af616be0c5cf` |

The Python RED source hash was
`3f3d00e29e6a7a098d9646e948edeef5080ad2e6dd927258f82217c55b592fe8`;
the original PowerShell startup hash was
`c087e815b2f6e4af17216a2c6f59d0f7e2fc6eea7c3b650f8b38f2cd93e040fa`.
The initial harness-error log is separately retained at hash
`471f247f645ca41550d5682ae4018cd5ebc6ab462097f8929a2a8e03d6e3abdd`.
Receipts and the original PowerShell source copy remain in the new worktree's
ignored `.state/preflight-validation-20261119/` directory. No private controller
contents, conversation data or credentials were published.

## Fresh preflight observations

The supervised MTerm checkout is clean `main` at
`15dd5de8387507774f6471e4b34d108a492393dc`. The stopped Canvas configuration
matched eight inspected constraint groups: exact sole writable host bind,
named conversation volume, complete single loopback port set, local pinned
image, user/privilege controls, resource bounds, disabled restart and the
documented bridge network. The image was already present; nothing was pulled.
These are stopped-configuration observations, not a running isolation attestation.

The bind is exactly `C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI` at
`/projects/MTerm-CLI`. State remains in `mtech-qwen-agent-state`; the additional
`/projects` volume is Docker-managed scratch, not a Windows parent-directory
bind. The user is `openhands`, capabilities are dropped, no-new-privileges is
set, and configured limits are 4 GiB, 2 CPUs and 256 PIDs. Port publication is
only `127.0.0.1:18330` to container port 8000. Ordinary bridge egress remains;
this supervised interface is separate from hardened Gate 2/3 admission.

Host free physical RAM was **34.944 GiB** at the observation. GPU counters were
read as a point-in-time snapshot; they do not qualify or reserve a workload
window. The model file existed with the expected **16,810,714,336-byte size**;
its full digest was not recomputed. LM Studio application metadata reported
`0.4.28.0`; the tracked deployment expects `0.4.28+2`, and the active inference
engine/version remains unverified. No profile settings or credentials were read.

The fresh SAT-A02 diagnostic completed at `2026-11-20T06:06:35.3510130Z`, exit 0,
with all five probes attempted and timed out in a 10,000 ms collection. Model
load, active context and parallelism remain unknown. All four Satelligence
containers remain stopped: supervised Canvas, relay and ingress exit 255;
worker exit 0. Stopped state alone does not establish a crash cause.

The Prompt Studio shortcuts still target the recovery checkout; the Local AI
start/release shortcuts still target the primary checkout. **This development
repair is not active through those shortcuts.** None was retargeted. The exact
paths and the distinction between the corrected tracked eight-iteration
OpenHands profile and uninspected saved settings are in the operator guide.

## Preservation, readiness and next task

The controller database, ownership lock and all 30 existing relay files retained
their hashes. All four inspected container IDs, state records and configuration
were unchanged after the tests. Main/recovery/status/readiness checkouts,
supervised and salvaged MTerm checkouts, primary untracked files and the 12 dirty
MTerm fleet entries were preserved. All 31 existing acceptance-summary entries
remain unchanged; this iteration adds one distinct preflight record.

Historical Gate 0/1 records and Gate 2 continuity acceptance are retained. The
original Gate 3 task remains blocked; `ready_for_unattended_coding=false`.
This iteration started no runtime, loaded no model, ran no inference, submitted
no task, changed no shortcut, and made no main merge or deployment.

Next is **SAT-B01b: truthful supervised startup and verification checks**.
Fix verification's command/HTTP failure propagation and inventory-only model
claims; replace suffix-only mount checks with exact runtime constraints; and
distinguish `/ready` initialization from `/alive` liveness. Current stopped
configuration matched the intended values, but automated enforcement remains
incomplete. After those focused repairs, a separately scoped approved GPU
workload must qualify browser operation, a supervised task, conversation
recovery, clean stop and model release. Keep PR #1 draft and unmerged.
