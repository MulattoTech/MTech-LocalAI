# SAT-B01m2a — guarded real first-message entry boundary

## Outcome and qualification boundary

**The real installed `LocalConversation.send_message` reached the expected ambient-initialization entry point exactly once in a disposable, owned, CPU-only container.** An intentionally installed test-only sentinel stopped the call before plugin/skill/hook loading or tool initialization. The user message was **not** persisted, no agent run or model inference was submitted, and no SDK tool action was executed. This is a positive *pre-ambient entry-boundary observation*, **not** an end-to-end first-message or effective tool-map qualification.

Native passing attempt: `FIRST_MESSAGE_PRE_AMBIENT_TRAP_OBSERVED` (final source-matching attempt 5), on November 20, 2026, from the dedicated worktree `C:\Tools\Dev\MTech-LocalAI-FirstMessageRuntime-20261120`. Parent: `e5019d8c0c5f9f214a69be114056b6c02bc2fade` (SAT-B01m source preflight, [draft PR #17](https://github.com/MulattoTech/MTech-LocalAI/pull/17)). Public [fixed-field evidence](../agent-canvas/first-message-entry-boundary-20261120.json) is 2,628 bytes, SHA-256 `99a4768c048b4d35a35a3a4c2de5454efaeb43255ef7ea10fbd2b697b5be7f2c`. The [operator guide](../agent-canvas/FIRST-MESSAGE-ENTRY-BOUNDARY.md) distinguishes the safe trap from the still-blocked tool-map trial.

The direct SDK route is different from the agent-server `EventService.send_message(run=False)` endpoint. This result does **not** certify that service-level path, lazy capability loading, full tool materialization, hook evaluation, run readiness, inference accounting or cancellation. SAT-B01, Gate 3 and unattended operation remain unqualified.

## Original source, exact inputs and ownership

The test uses the existing pinned image:
`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`.

The host stages **only three public fixed inputs** into an ignored, separately owned directory mounted **read-only** at `/opt/b01m-input`: (1) the new probe, (2) `offline-pilot-candidate-20261120.json` (SHA-256 `0de9932bec1d5a1d726348272e60840e9f8c04140be5b136b622e472b7c2dd26`), and (3) the existing eight-source manifest (SHA-256 `f61efc62c4643c4e778b7f950afbecfd30219301e0855a882362cd4f8cfda584`). The probe checks every source listed in that manifest against its size and SHA-256 in the actual installed image, plus `urllib3/util/connection.py` at 4,444 bytes / SHA-256 `2633bbdb69731e5ccb5cf4e4afd65605d86c7979cc5633126f50c92d5ad74a74` from the previous published SDK-qualification contract.

The native container uses `--network none`, no public ports or Docker socket, `--read-only`, nonroot `10001:10001`, dropped capabilities, no-new-privileges, 2 CPUs, 3 GiB memory, 128 PIDs, and fresh `/tmp` tmpfs. The probe prepares only owned home/workspace/persistence directories, uses the actual installed request validation, inline-source launch and agent finalization, and constructs one genuine `LocalConversation` with `AlwaysConfirm`. It checks no auto-title, no initial message, no saved profile selection, no explicit plugins/hooks/client tools, no user/project/memory skill-loading flags, one terminal specification and the Finish default declaration.

Before calling `conversation.send_message`, the test replaces **only** `LocalConversation._ensure_plugins_loaded` with a sentinel that checks the exact owned conversation identity and raises before the original method can execute. The class method is restored in `finally`. The resulting observation must show exactly one sentinel call, `agent._initialized=false`, `conversation._agent_ready=false`, `conversation._plugins_loaded=false`, no hook processor and no user event in the conversation state. The actual `conversation.close()` must set its SDK cleanup marker. No real plugin/hook or tool initializer was permitted to run, so there is no effective tool-map evidence yet.

The Python audit layer refuses process creation and arbitrary network socket use. Its one carefully bounded allowed exception is the previously verified `urllib3.util.connection._has_ipv6` capability test: exact installed source and function, one `AF_INET6` stream socket, one `("::1", 0)` bind, no listen/connect and observed socket closure. This is a **loopback capability probe**, not a reachable public listener. Python audit interception is not a kernel sandbox; the separate Docker network/root/privilege boundaries remain required.

## Native attempt history

| Owned trial | Observation | Cleanup |
|---|---|---|
| Attempt 1 | Blocked. A dependency attempted an online LiteLLM model-cost-map lookup before the message boundary; container network isolation prevented connectivity | Owned container removed |
| Attempt 2 | Blocked. Offline cost-map settings removed the online retry, but an unclassified socket bind remained denied | Owned container removed |
| Attempt 3 | Blocked. Sanitized diagnosis recorded one `socket.bind` denial; the real message reached the pre-ambient sentinel once | Owned container removed |
| Attempt 4 | **Qualified the pre-ambient trap boundary on the original Windows-line-ending source.** Verified one pinned IPv6 loopback capability bind and closure, zero unexpected effects, exactly one trap and no persisted message or tool/model request. Source normalization later required a fresh qualification for the committed bytes | Owned container removed |
| Attempt 5 | **Final committed-source qualification PASS.** Same bounded observation as attempt 4 after explicit LF normalization; exactly one trap, no ambient/tool initialization or message persistence, no model/tool requests, exact SDK and container cleanup | Owned container removed |

All earlier refusals retain their own ignored logs and, where available, native receipts. No blocked run is reclassified as passing. A later unit-test-only Windows path-format assumption was corrected without modifying the actual passing probe bytes.

The original native output and host receipt remain only in ignored `.state/b01m-native`. Attempt 5 receipt SHA-256 is recorded in the public fixed-field report, and the source SHA-256 tied to the final passing run is `3913c9aaca2b31a8e00ab98a4a746038ffbadb6460daef6fe4d4f3f097c9af28`. Attempt 4 and its exact pre-normalization source snapshot remain retained separately. The host confirmed the exact named owned container absent after the run; it did not stop or restart any pre-existing workload.

## Offline regression and preservation

The independent final validation receipt (ignored under `.state/b01m-native/final-validation.json`) has SHA-256 `74b9b4b2d0f46e7982912b9bc43cae24a707992f57cdd0a465bbe25d8228edbb`. The earlier full passing validation receipt is retained separately. Its Windows and Linux suites validate the new test module plus the inherited Satelligence offline regressions.

| Verification | Result |
|---|---|
| Native direct-SDK boundary | Final attempt 5 passed at exact published source bytes; one real send-message call stopped before ambient effects |
| Windows full suite | 496 tests, 481 passed + 15 explicit platform skips; 0 failures/errors |
| Linux full suite | 496/496 passed, 0 skips/failures/errors |
| Python source syntax | 70 project Python files parsed |
| Existing public source preflight | 8 image-source fingerprints reverified |
| Source snapshots | Both new Python files retained identical hashes across validation |
| Docker cleanup | Native attempt 5 and separate offline Linux test container absent afterward |
| Model/tool execution | 0 model requests; 0 agent tool actions |

The initial validation driver expected fourteen Windows skips, not fifteen: the additional Windows symlink-privilege fixture introduces one more. Its first log was retained, the fixture expectation corrected, and the full Windows/Linux suites rerun. This is a validation-report expectation correction, **not** a runtime failure fixed by skipping a test. All platform-skipped cases were exercised by the Linux suite.

All new host-owned source and evidence data remains in the dedicated worktree's ignored `.state` area, not Git. The earlier source preflight worktree, main, other Satelligence drafts, existing stopped containers, model residency, desktop shortcuts and unrelated M-TechLabs projects were left untouched. Current LM Studio model-loaded state was **not queried**. Hosted CI acceptance is not assumed.

## What remains

This milestone confirms the real SDK entry ordering through the deliberate pre-ambient refusal. It does **not** verify ambient plugin/skill/hook discovery, user/project file-agent registration, initialization of terminal/Finish/optional tools, effective runtime tool map, model-routing requests, per-action approvals, total inference budgets, leases, first-message persistence, server `run=False`, normal Python/SDK shutdown or exact-instance model cleanup.

**Next:** SAT-B01m2b — qualify an explicitly owned, effect-limited genuine ambient-discovery and tool-initialization stage, with installed-source guards, allowed-resource manifests, a truthful effective tool-map readback and complete cleanup; no inference or tool action. Then separately qualify service-level first-message persistence, per-action approval, cumulative accounting and run cancellation. Continue to report `application_admission=BLOCKED`, `gate_3_qualified=false` and `ready_for_unattended_coding=false`.
