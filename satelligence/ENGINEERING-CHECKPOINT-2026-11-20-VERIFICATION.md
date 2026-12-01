# Satelligence engineering checkpoint — supervised verification

**November 20, 2026 (America/Chicago), SAT-B01b.** Source changes, independent
review, native Windows fixtures and read-only deployment checks are complete.
Full SAT-B01 and Gate 3 remain unaccepted. No Satelligence startup, model load,
inference, browser task, task reset or deployment occurred.

## Source and publication

- Repository: `MulattoTech/MTech-LocalAI`.
- Development branch: `satelligence/supervised-verification-20261120`.
- Exact published parent: `936909f64af1dc86bc38cf47176cdc3622ab2ed2` (draft PR #5).
- Parent tree: `50b47ea9806db4c2cbc4feaa6919a2050b475044`.
- Windows worktree: `C:\Tools\Dev\MTech-LocalAI-Verification-20261120`.
- The focused draft targets the parent branch `satelligence/supervised-preflight-20261119`.
  Its exact published HEAD/tree, PR and observed CI state are recorded after
  publication in [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2).
  Local scratch snapshot commits are not published source identity.
- Main remains `6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463`; recovery remains
  `e8e552c2a9f424eda4f6cee58b185704aa01529b`. PR #1 stays draft and unmerged.

SHA-256 values below identify the tested working-file bytes. The source approvals
normalize only UTF-8 CRLF to LF, so the fixtures also work after Git applies the
repository's PowerShell line-ending policy. Publication verifies the canonical
Git tree across reviewed Linux staging, Windows and GitHub.

| File | Tested SHA-256 |
| --- | --- |
| `agent-canvas/PromptStudio.Common.psm1` | `a695a288b63afb643ed68fb3bafc74dd78a2c8c532f4d613578e1621c4dad2a0` |
| `agent-canvas/Start-Qwen-Agent.ps1` | `92a924c99cde436af044afb76ce655ca6dfecffdc1b71f238377e4b23b0d2784` |
| `agent-canvas/Verify-Qwen-Agent.ps1` | `ea6b1d2d0cb26e0b679eb234f76737b4215879d5981dd7c58ee0efbb216b6bf2` |
| `agent-canvas/test_startup_guards.ps1` | `f47ca2b787e30465527cceff2004d5f4fe39d26f31ec630056e263f83263d9b5` |
| `agent-canvas/tests/PromptStudio-Fixture.ps1` | `ef0b021a3ffac2310fee2bcab88cfd1c22d986007200f2f91df316cb5630aea9` |
| `agent-canvas/tests/prompt_studio_fixture.json` | `b7349774eb3f36959ae2922889d5d21e01b0cd8266b5e30dfc1d7e913c3dacae` |
| `agent-canvas/tests/test_prompt_studio_policy.py` | `a10d8ebcfa23b5b9630d92ef1a52ff876315c11e01585ad049cbd413c8844131` |
| `agent-canvas/tests/test_prompt_studio_http.py` | `dbfc6a6458df8764f86e6f3a49420a2a771d0563e76f08c80a5f84b80ae96d5d` |

All eight source/test files received independent review. Root separately reviewed
the added native HTTP fixture before Windows execution. Python model startup and
Stop behavior, Compose configuration, model/runtime parameters and trusted
controller/isolation code are unchanged.

## Repair

The old Start/Verify guards accepted any host path with the expected suffix,
checked only part of the configured container constraints, and inspected too
late. Verify chained Git and curl with semicolons, allowing a successful final
command to hide an earlier failure; curl HTTP errors could also reach PASS.
Start used liveness rather than initialization readiness.

The shared `PromptStudio.Common.psm1` now enforces the complete allowed project
path (including explicit Docker Desktop equivalents), exactly the project/state/
scratch mounts, local volume metadata without driver options, exact loopback
ports, inspected pinned image ID, expected user/entrypoint, effective environment,
resource/restart/logging limits, capabilities, security and network settings.
Malformed scalar and collection types cannot pass through PowerShell coercion.

Start validates normalized Compose against supported keys before Python or
Compose mutation. Existing containers are checked before model startup, including
stopped containers; fresh creation
requires successful absence enumeration and validation of an existing named
state volume. Compose uses `--no-build --pull never`. SAT-B01a's model-key,
unique-instance and reported-profile guard still runs once before startup.

After startup, an invalid runtime can trigger cleanup only against the captured,
verified-owned container ID. The script claims a stop only after successful
native exit and stable stopped readback. It does not claim that saved automation
or model activity was inspected. Readiness failure does not automatically stop
Canvas or unload the model.

Verify refuses missing, stopped or mismatched runtime before HTTP or container
commands. Its Git root/status and curl commands are separate, checked calls
against the captured ID. Git optional locks and filesystem monitoring are
disabled. Curl disables configuration/proxies/redirect following, limits
connection/transfer time and file size, and must report HTTP 200.

Initialization requires HTTP 200 JSON with exactly one string `status` equal to
`ready`. Startup polls unavailable transport or HTTP 503 `initializing` within
a shared 120-second monotonic readiness budget; other statuses or malformed
readiness fail. Host transport disables proxying, redirects and cookies, uses
16 KiB headers / 64 KiB buffered-body limits, and configured request timeouts
of up to three seconds for readiness or eight seconds for other endpoints.
Normal cancellation/scheduling overhead applies. Docker, Git and Python calls
have no new whole-command deadline.

The scoped marker `SUPERVISED_PROMPT_STUDIO_VERIFICATION_PASS` proves only the
checked configuration, repository inspection, inventory HTTP routes, Canvas HTML
route and backend initialization. It does not prove loaded model identity,
selected conversation settings, inference, browser interaction or hardened
isolation. See [operator limits and commands](../agent-canvas/PREFLIGHT.md).

## Verification and failures

Windows used Python **3.12.10** and PowerShell **7.6.10**.

| Command or check | Actual result |
| --- | --- |
| `pwsh -NoProfile -File agent-canvas/test_startup_guards.ps1` | 142/142 PASS, exit 0, 3.313 s process |
| Same final fixtures with `-StartupScript` / `-VerifyScript` from published parent | 4/142 passed, 138 failed, exit 1, 2.375 s; zero fixture violations |
| `python -B agent-canvas/tests/test_prompt_studio_policy.py -v` | 4/4 PASS, exit 0, 4.018 s suite; includes the full offline fixture |
| `python -B agent-canvas/tests/test_prompt_studio_http.py` | 6/6 PASS, exit 0, 3.064 s suite |
| In-memory Python compilation, Windows and Linux | 39 files per platform, zero errors, no bytecode writes |
| Native PowerShell parsing | 10 scripts/modules, zero errors |
| Real `pwsh -NoProfile -File agent-canvas/Verify-Qwen-Agent.ps1` | Expected exit 1: stopped-runtime refusal, empty stdout and no PASS; 0.828 s |
| Actual read-only helper assertions | Compose, pinned image, named volume and stopped runtime policy all PASS |

The 142 cases run actual approved Start/Verify/helper source in a fresh
`-NoProfile` child with PATH cleared, all external commands intercepted and no
live fallback. Explicit reviewed source hashes gate execution. Wrong paths,
extra mounts/ports, unsafe or malformed metadata, local-routing changes, Compose
hooks, Git/curl failure masking, redirects, readiness and cleanup cases are
included. Both final RED and GREEN had zero unexpected fixture operations.

The six native transport cases exercise the actual .NET helper against temporary
ephemeral `127.0.0.1` fixtures. HTTP 200 succeeded; HTTP 302 was retained without
a follow-up request; 65,537-byte bodies and 17,000-byte headers were rejected.
At a configured 200 ms timeout, trickled body/header requests completed in
**226.0824 / 222.5524 ms**, within the one-second test allowance. Fixture threads
and owned temporary files were cleaned up. These requests did not contact
Satelligence endpoints.

Linux Python **3.12.14** compiled all 39 files. PowerShell is unavailable there;
direct native-HTTP test execution reported exit **77**, `qualified: false`.
Windows native results are not represented as Linux execution. Historical
controller/model suites were not unnecessarily rerun.

Failures and setup corrections were retained honestly:

- The original-source RED is a real behavioral failure: for example, a wrong
  same-suffix path reached startup, early Git failure still reached curl/PASS,
  and liveness opened the browser without a readiness check.
- The first candidate's real metadata check rejected a singleton image result.
  `ConvertFrom-Json` had enumerated its root array. Adding `-NoEnumerate` fixed
  that decoder; the old candidate source and failure record remain private.
- An initial preservation collector trimmed a leading Git status space; a
  corrected read established unchanged work before worktree creation. A separate
  metadata display assumed image `Cmd` existed; Docker legitimately omits that
  empty image default. Both were observation-script issues, not passing tests.

## Fresh observations and preservation

Baseline capture: **2026-11-20T06:28:01.534789Z** (00:28:01 CST).
Read-only helper pass: **06:38:17.9616251Z**.
Post-test preservation: **06:48:03.360785Z**.
Shortcut target readback: **06:49:38.1320559Z**.

All **32 protected files** (database, ownership lock, 30 relay files), all **four
stopped container state/configuration records**, and all **eight existing
checkouts** were preserved. Primary checkout's two untracked entries and the
MTerm fleet's 12 modified/untracked entries remain intact. The supervised MTerm
workspace remains clean at `15dd5de8387507774f6471e4b34d108a492393dc`.
All **32 previous acceptance-summary entries** remain unchanged.

The actual image's 21 environment names plus eight tracked Compose overrides
matched the container's 29 names and values; values were not printed. Image and
volume contents, private settings and conversations were not read.

The four shortcut targets still match their prior scripts: Prompt Studio
start/stop use the older recovery checkout, while model start/release use the
primary checkout. No shortcut was saved or retargeted. This repair is not
activated through those shortcuts. Loaded-model state and active model profile
remain unknown; no new inference or GPU-workload qualification occurred.

Private receipts are under
`.state/verification-validation-20261120` in the Windows worktree.

| Evidence file | SHA-256 |
| --- | --- |
| `guards-red.stdout.log` | `83c8fdaa85282e77d113fb0be53bf5a43ee62971bd4bf1383dba24a64665c474` |
| `guards-green.stdout.log` | `e0eb1071e4864c46c8684e378946f8425737746b4c12dda2211b2dbe968954f5` |
| `native-http.stdout.log` | `dad42b94bf5acdb1b3ef07e13a39d29942279dedac7f28e2c5d37fbfea991f34` |
| `policy-windows.stderr.log` | `1fc7f3e82b7cfa0e85e8bfcc19ce65d36e4195acee2d6f688e9081372ac10469` |
| `powershell-final-parse.stdout.log` | `ec860b15c49a2ff61798103b653006a804bbc245365ebcfa03a82d2cc5776cb9` |
| `verify-real-stopped.stderr.log` | `2986f555bb773e333a4c158640c0ad7ae3a971ebef0625e27742b80528a8d1aa` |
| `windows-compile.json` | `2a2a07ccb43bfba40680d90f5337d08ad1377a54b66ad6c2fa9dc10f7a091210` |
| `linux-compile.json` | `498c3d0fc93cf2304e222c191e16f34a3708b8c63322951bba5ae6d781298471` |

## Readiness and next task

Gate 0/1 remain historical records without fresh running attestation. Gate 2
retains independent historical read-only continuity acceptance. The original
Gate 3 task remains `blocked_isolation`; `ready_for_unattended_coding=false`.

**Next is SAT-B01c: prepare the bounded live supervised qualification plan.**
Pin the reviewed launch commit/path, clean workspace, allowed task, finite
inference/iteration/time budgets, manual tool approvals, evidence requirements,
and stop/model-release criteria. Reconcile saved profile/automation settings and
verify a fresh approved GPU/workload window before execution. Full SAT-B01 still
requires real model/profile, browser/task, conversation recovery and clean
stop/release receipts; no live workload was activated here.

Primary source contract references:
[SDK v1.62.0 readiness router](https://github.com/OpenHands/software-agent-sdk/blob/v1.62.0/openhands-agent-server/openhands/agent_server/server_details_router.py)
and [pinned Canvas entrypoint](https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/docker/entrypoint.sh).
They establish the documented initialization contract, not a fresh installed
package or live service attestation.
