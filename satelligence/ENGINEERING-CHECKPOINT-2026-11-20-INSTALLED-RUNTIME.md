# SAT-B01j — installed Python runtime qualification

## Outcome and scope

**The fixed public candidate passed real installed-package validation, Agent construction, and direct no-message LocalConversation construction and explicit close. Application admission remains BLOCKED.** The successful native observation ran on 2026-11-20 at **05:48:03–05:48:23 CST (America/Chicago)**. Detailed UTC timestamps are retained to match the receipts: 11:48:03.090305–11:48:23.047637 UTC. The host reported **19.953 seconds** and `DIRECT_CONVERSATION_QUALIFIED`; the probe reported 18,279.582 milliseconds. The owned container and its staged host inputs were removed with confirmed cleanup.

The [public native receipt](../agent-canvas/installed-runtime-qualification-20261120.json) is 107,921 bytes, SHA-256 `fae40dc624b5a1da6e126331e84466a51ab0e410471760d1922901460667b536`. It contains the exact source identities, stage results, selected constructor observations, package provenance, kernel observations and cleanup result. The [operator guide](../agent-canvas/INSTALLED-RUNTIME-QUALIFICATION.md) describes invocation and limits.

This advances the [B01i reference-function result](ENGINEERING-CHECKPOINT-2026-11-20-PILOT-BUILDER.md): actual installed models and constructors now executed against the candidate. B01i's synthetic dependency boundaries remain historical evidence. This result does not qualify the compiled Canvas executable, full server creation, initialized SDK tools, an agent turn, live inference, or unattended operation. No model load or inference was requested; current loaded-model state was not queried.

## Source and worktree identity

The native work started from published parent `5ba4ccaa74363797fcaf2e3e7a218ce910307296`, tree `9ac992552c7f79fdb614e3ec53cef5cfdb0800f6`, on branch `satelligence/installed-runtime-20261120`. The dedicated native checkout is `C:\Tools\Dev\MTech-LocalAI-InstalledRuntime-20261120`.

| Deliverable | SHA-256 |
|---|---|
| [Host lifecycle verifier](installed_runtime.py) | `71d7188db497636a66da16641f0f1ebbc331cd349ba2149af3c123abbc16682e` |
| [Installed probe](installed_runtime_probe.py) | `e939785e7553d3d1a0514f408fa4e674951feec519b9a37c89f220f38a1652a2` |
| [Source contract](installed-runtime-contract.json) | `8b93570bc72936d3a7f7373857a5a8aa102075be507c80d934b5191747ebd688` |
| [Independent tests](test_installed_runtime.py) | `a5202773ea831022b7c947815b5f36945f35086cfdd3da46d0244c5507760c05` |
| [Dependency notices](INSTALLED-RUNTIME-REFERENCE-LICENSES.txt) | `7d6a900633688e2bec412ebc4adfbaa48a5957af87b610221d4df842a294b414` |

The unchanged [candidate](../agent-canvas/offline-pilot-candidate-20261120.json) remains pinned by `0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26`. It supplies an explicit inline policy and a four-file public corpus. It is not a saved-profile update, complete MTerm checkout, or payload approved for submission to an application endpoint.

The container uses local image `sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`. The observed interpreter was **CPython 3.13.15**. SDK, agent-server and tools metadata reported **1.62.0**; automation metadata reported **1.32.1**, urllib3 **2.8.0**, and filelock **3.32.7**. Automation was not imported or started. The tools version was observed rather than invented as an expected contract value.

All **67 pins**, totaling **1,417,442 bytes**, matched before installed imports. The contract records immutable source references and separately identifies generated package metadata. Its observed source-manifest digest is `214b6e5fb66c82fa8783699c552b31297d15fc5848d9aa83bff1613d9d1d8459`.

## What the native result establishes

| Stage | Observed result |
|---|---|
| Fixed inputs, environment and kernel boundaries | PASS |
| Source pins and distribution inventory | PASS |
| Installed SDK/server imports | PASS |
| Full request/settings model validation | PASS |
| Inline launch resolution and real Agent construction | PASS |
| Fresh direct LocalConversation and explicit close | PASS |
| Imported-module inventory | PASS |
| Full server no-message creation | NOT RUN: pinned Git prerequisite |

The constructed Agent retained one terminal specification and Finish as its default control. It had concurrency one, empty MCP configuration, disabled condenser and critic, no subscription mode, no model retries, and nonstreaming configuration. The selected model route and token limits matched the candidate. User, public and project skill loading and memory were disabled; explicit skills and context secrets were empty.

These are construction observations. The agent remained uninitialized, so the final executable tool map was not qualified. The SDK's prompt-level security guidance was present, while the actual conversation security analyzer was `None`; those are distinct controls.

The direct conversation used fresh disposable persistence, applied `AlwaysConfirm`, contained zero events, and closed explicitly. Plugins were not loaded, the hook processor was not created, and agent readiness/tool initialization remained deferred. The probe did not call `send_message`, `run`, or a model transport to obtain its result.

The guard recorded **zero unexpected denials and zero subprocess attempts** in the successful run. Captured Python stdout/stderr log content was **zero bytes**. The probe's JSON stream was 70,049 bytes, SHA-256 `0ddf94c46eb9c20df9990d4200ba4874cc5511a9fff953c8df02068f8598bfa0`.

Provenance also includes six distribution `RECORD` hashes and actual SDK/server/tools tree digests: **323, 104 and 110 files**, respectively. The imported-module inventory covered **3,893 file-backed module entries**, **3,837 unique files**, and **103,527,653 bytes**. It emits 313 SDK/server/tools records and an aggregate digest for the complete observed file-backed inventory. These observations do not attest a complete native-library, frozen-module or operating-system dependency closure.

## Boundaries and reviewed bootstrap behavior

The host created and inspected the container before starting it. Runtime observations confirmed numeric UID/GID **10001**, zero effective/permitted capabilities, no-new-privileges, a seccomp filter, **2 CPUs**, **4 GiB** memory and **256 PIDs**. The root filesystem and public input/corpus mounts were read-only. Two attempted root/corpus writes were refused. Only loopback was present in the network namespace; no application listener or model connection was requested.

Only owned public inputs were mounted. Fresh tmpfs destinations covered the image's volume declarations and provided temporary state. Image environment values were cleared; an explicit environment preceded imports. `-I -S -B`, an explicitly added site-packages path and a fresh bytecode-cache prefix excluded normal site startup and existing application bytecode caches from the tested import route.

Three observed import requirements received specific source-reviewed treatment:

- **urllib3 IPv6 capability:** one exact helper created an IPv6 stream socket, bound numeric `::1` at port zero, and closed it. The actual result was true. Caller, source, stage, socket identity and counts were checked; the permission window closed before subsequent stages. No connection, listener, transmission or DNS permission followed from this check.
- **filelock boot identity:** only `/proc/sys/kernel/random/boot_id` became readable for the pinned import helper. No adjacent kernel tree or arbitrary process path was authorized. The identifier, derived value and value hash are absent from the public report.
- **filelock hardlink capability:** one exact helper created a fresh private temporary directory, touched an empty `probe-source`, and linked its absent sibling `probe-link`. The genuine result was true and directory removal was observed. The original `os.link` remained unchanged. Other link/symlink attempts, unexpected endpoints, directory descriptors, owners and source types remain refused.

All 67 image pins had link count two. Their acceptance requires an ordinary file beneath the fixed Python image root, with the longest observed mount read-only, stable path/handle identities, bounded size and exact hash. Copied inputs and corpus files still require one link.

Python interception remains a cooperative diagnostic/refusal layer. The required kernel boundary settings were observed separately by the host and running process. The probe budget remains **60 seconds**, the host default **120 seconds**, with a separate **30-second cleanup reserve**. Cancellation and scheduling add overhead; these are not hard real-time guarantees.

## Retained failures and corrections

Eight native attempts are preserved. Attempts 01–02 failed during daemon-metadata formatting before container creation. Attempts 03–08 each created, started and removed a distinct owned container; cleanup and input removal are confirmed for all six.

| Attempt | Retained finding and resolution |
|---|---|
| 03–04 | Source-file checks rejected image hardlinks. A diagnostic run established regular mode 0644, size zero, no symlink and two links. Acceptance was then limited to verified read-only image files. |
| 05 | urllib3's real IPv6 capability check hit the socket refusal. Its exact source and operation were reviewed before the bounded exception was added. |
| 06 | filelock's boot-ID read was refused; module inventory also reached the 60-second cooperative deadline. The exact read was authorized, and repeated path-object mount comparisons were replaced by equivalent component-aware comparisons. Profiling overhead was reduced without dropping application-call guards. |
| 07 | The owned filelock hardlink capability check was refused. Source-bound endpoints, private-parent checks and cleanup observation replaced the blanket refusal for that one helper. This run completed in 12.016 seconds, confirming no budget increase was needed. |
| 08 | All required construction stages passed in 19.953 seconds, with confirmed cleanup. |

Separate retained regressions include an actual owned `os.replace` failure, corrected to permit atomic replacement only within the same owned writable root. Its unchanged method changed from RED to GREEN. Independent review also found three host defects: mismatched actual mount sources were accepted; missing `Privileged`/`PublishAllPorts` values were treated as false; and unknown daemon metadata could enter the public report. The same three regression methods passed after correction.

Fixture corrections are distinguished from production fixes. One test incorrectly assumed a fixed 2,000-level JSON nesting limit; it now checks normalization of an explicit `RecursionError`, without weakening duplicate/nonfinite checks. IPv6-only fixtures were adjusted when combined import completeness began requiring both bootstrap helpers. An initial Windows test-driver invocation exited 2 because its owned evidence directory was absent and executed **zero tests**; the corrected driver produced the final receipt. None of those events is counted as a production pass or concealed failure.

## Verification and evidence retention

| Verification | Actual result |
|---|---|
| Independent new fixtures, Linux Python 3.12.14 | **43/43 passed**, zero failures/errors/skips; 0.310 seconds |
| Complete offline suite, Linux Python 3.12.14 | **336/336 passed**, zero failures/errors/skips; 3.943638 seconds; 60 Python AST parses |
| Complete offline suite, Windows Python 3.12.10 | **332 passed, 4 skipped, 336 discovered**, zero failures/errors; 10.781 seconds; 60 Python AST parses |
| Existing PowerShell sources, PowerShell 7.6.10 | **16 parsed, zero errors**, 11:03:23 UTC; 0.359 seconds |

The Windows skips are three unavailable real-symlink fixtures and one Linux-specific actual POSIX mode/UID hardlink fixture. That hardlink fixture passed on Linux, and the real installed-container operation passed separately. PowerShell sources were unchanged; the earlier 131 PowerShell fixture cases were **not rerun**. Offline suites do not claim installed SDK execution; the native receipt supplies that separate evidence. Hosted CI remains unverified pending publication/readback.

Key retained receipt SHA-256 values are:

| Receipt | SHA-256 |
|---|---|
| Independent 43-case gate | `f915a416189699e5ef8d0a1f975649aa9d665002cb6e963af66bcce7154d40e7` |
| Linux complete suite | `32cfef13d7401c67b4302bb1ef555a3c1f7b8666866392cd4bb2cb10ca9686b9` |
| Windows complete suite | `53b6733d2d094563be71f3ca1eb6389dd5c4ba5fbf2ff7d22eed00e99802c141` |
| PowerShell parse | `3045e9b5e5a0dd40074ecd712505af69229821d9d14662c4b03fd9e428766588` |
| Eight-attempt rollup | `452d4e3bc45ac0aeb11515c594b1a31dce50af7d2a130ebc8ebbc2c30c8fdf19` |
| Evidence mirror readback | `824db4df3450327fa7b907c691843acd91111d9a89e1538369604828d4404957` |

At 11:53:20.806093 UTC, **84 evidence/source-reference files totaling 1,710,849 bytes** were copied to the native ignored evidence directory and individually verified. Archive SHA-256: `33d6d9991279e5c7a2b1cc9cb66c695d863bae38598e03eb76ec8de4c17bbf52`. Original failed sources, logs and corrected fixture classifications remain available there; private deployment state was not added to these public artifacts.

## Preservation, acceptance and next work

The baseline at 10:54:08.425744 UTC is bound by `69dccd6c3ce0367bfee6c5c43db1df4cb2342267a7178eb960679fe243b26d0d`. The post-run observation at 11:51:11.481952 UTC confirmed **32 protected file hashes, 16 pre-existing checkout HEAD/branch/status records, and four original stopped-container records unchanged**. Preservation receipt: `685f70e8ce566b9fca9f13da90e114662d88c587207c5605878c934688e08ee6`.

The [acceptance ledger](acceptance-summary.json) adds only `installed_runtime_qualification_20261120`, preserving all 40 preceding values for 41 total records. Historical Gates 0–2 remain historical; Gate 3 is not promoted. No publication commit, PR number or CI success is asserted by this pre-publication checkpoint.

Full server construction remains blocked by the pinned `EventService.start` Git-repository initialization path: the four-file corpus has no `.git` and is read-only. A compatible server route needs separate review. The successful direct conversation does not establish lazy plugin/skill behavior, the final executable tool map, normal server persistence/notifications, live session authentication, cumulative inference limits, or inference-time abort/recovery.

Explicit conversation close was observed. The probe then emitted its report and used `os._exit`; normal SDK/interpreter shutdown remains unqualified. Container removal supplies the disposable-process cleanup boundary.

The next bounded work is preparation for qualification of the remaining initialized-tool and compatible server paths, as tracked in the [engineering backlog](ENGINEERING-BACKLOG.md). Any live-model task remains a separate bounded decision. Existing saved policy, the compiled Canvas route, full SAT-B01 acceptance and unattended release remain unresolved. This checkpoint provides a reproducible installed construction result without converting those remaining requirements into acceptance.
