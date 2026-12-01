# Satelligence Gate 2 ? post-observation checkpoint API audit (2026-11-16 UTC)

**BLOCKED ? NOT READY FOR UNATTENDED CODING. Gate 3 NOT STARTED.**

The required durable, exactly-once host-verified checkpoint AFTER each successful tool observation and BEFORE the next model generation cannot be guaranteed by the currently installed and exposed OpenHands SDK/agent-server 1.62.0 APIs. This is a supported-API compatibility blocker, not proof that all OpenHands versions or extensions are incapable. Stop instead of injecting messages during unpaused model execution or weakening refusal gates.

## Live failure being investigated

The previous read-only task toolchain-provenance-v1 (one attempt, six relay reservations) was accepted against source SHA 15dd5de8387507774f6471e4b34d108a492393dc. It independently verified two full-file inspections, one rejected duplicate, one genuine condensation and a controller kill/resume. The condenser summarized the just-observed parity script as awaiting host verification, so Qwen proposed that completed inspection again. The controller refused the repeated action before execution and stopped the worker. It did not reach FINISHED, write code or release Gate 3. See GATE2-LIVE-QUALIFICATION-2026-11-16.md.

## Pinned implementation evidence

The actual running deployment uses OpenHands SDK and agent-server 1.62.0 from pinned container image:
`ghcr.io/openhands/agent-canvas:1.40.0@sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`

The independent audit read the installed packages inside a separate network-disabled, non-root, read-only verifier. The six negative characterization tests executed the real implementation methods with controlled fakes and no inference calls.

| Route/method | Actual behavior established | Why it is not a supported atomic checkpoint barrier |
|---|---|---|
| POST /events/respond_to_confirmation, accept=true | EventService.respond_to_confirmation immediately awaits run(); on accept the reason is not used to await a host receipt | The SDK can execute the tool and continue to another generation without waiting for a host observation ACK |
| POST /events, run=false | EventService.send_message stores the user message but does not pause the active run | Its event can be appended too late relative to the already-running next step; no causal ordering is established |
| POST /pause | LocalConversation.pause is a no-op in WAITING_FOR_CONFIRMATION, and in RUNNING takes effect only at a later iteration | A before-confirmation pause does not arm a post-tool barrier; an after-observation pause may arrive after the next generation starts |
| POST /interrupt | Cancels in-flight work; may create interrupted-tool/error events | Cannot safely substitute for a verified success/acknowledgment transaction |
| GET /events/search | Polls recorded events after publication | A post-hoc observation cannot block the SDK's next model call |
| POST /run | Schedules the SDK run and its normal multi-step event loop | No API parameter requires a host receipt before the next generation |

The deployed fixed ingress explicitly permits these routes but has no supported post-tool host acknowledgment endpoint. The installed non-ACP LocalConversation._arun loop calls agent.astep() and may proceed to another step without an external host acknowledgment between them. Stronger prompts, a conditional successor hint, shorter polling intervals, repeated messages or delaying a pause cannot prove a happens-before relationship.

Also, send_message(run=false) returns a generic success response rather than a caller-supplied idempotency-key acknowledgment for the exact host checkpoint. Existing readback of stable message markers is valuable for ambiguous delivery, but it does not ensure that the model had the checkpoint before an already-started generation.

## Deterministic tests actually executed

- 6 of 6 negative API-contract tests passed against installed 1.62.0: accept invokes run; reject does not run; run=false appends without pausing; pause in WAITING_FOR_CONFIRMATION is a no-op; running pause merely changes state; no post-observation ACK parameter exists.
- 174 of 174 Windows controller regressions passed with no failures.
- 38 of 38 Windows isolation regressions passed with no failures.
- 174 of 174 controller regressions passed in a separately pinned, network-disabled, read-only verifier with no failures.

These checks demonstrate existing refusal and restart protection. No complete positive race/acknowledgment/delivery test suite was implemented because the required capability does not exist on the verified API surface; claiming those tests would be false. No live qualification was started in this turn. No previous task, relay budget, worker image, SDK file, Compose service or MTerm source was modified.

### Installed-source integrity

- `agent_server/conversation_router.py` SHA-256 `7586400a561ff00f472e5caf453c6e95e753bf9ccd4661b3aebecd611ea489f1`
- `agent_server/conversation_service.py` SHA-256 `5b41a9b671c1da4de1790024e82b413cb8bb45b86db2c3cbd3f1c2fc5a304930`
- `agent_server/event_router.py` SHA-256 `28ee7da487f6247e55dfd77c010c13d9c4e0a878d551d519059ca4c004344751`
- `agent_server/event_service.py` SHA-256 `9a846bdbc87c109696aaf1ed18c1594d8b22aab2dadf925d275b40b429e7b14e`
- `sdk/conversation/impl/local_conversation.py` SHA-256 `1a272a4c714652a554bbd602cfe825a5044c412b1da7101e5e02403b4c413854`

### Private evidence

Saved under the host-only directory:
`C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate2-post-observation-api-audit-20261116`

- Installed API negative test script SHA-256: `1f5b316f677b696bd40e2462572222d797643a41f4d55cb1cc1635764fbdf762`
- Negative test log SHA-256: `246839a0d95b2c2d12644f5470cfc2acadbfd4f26eaae7a5dfcbe57532b50746`
- windows-controller log SHA-256: `00c3be20cec79bb43a17b8b06dbd91ab340c55e7a76c18d52d02e325138c7972`
- windows-isolation log SHA-256: `31ffba2bd145b44389f2168612a4d6ea1ad6c5b087f582f42182efcd7ba3dd3f`
- offline-pinned-controller log SHA-256: `c4f8d1f46d585b19b2c958483430f6c9ec895acabf2b7ff86651b2713249672c`

- Source manifest records the pinned image digest, SDK version, API source hashes and exercised contract.
- Pre-inspection task and relay-value SHA-256 snapshots are retained outside the worker. No conversations, credentials, signing keys or private database contents are committed in this report.

## Required implementation capability before another Gate 2 run

A supported server-side post-tool checkpoint contract must:
1. Put the conversation in a durable awaiting-host-ack state AFTER the actual tool observation and BEFORE any new LLM call, including condensation.
2. Include an immutable conversation/action/observation identity, task-spec and source digest, original deadline and generation budget.
3. Permit the host to verify the actual observation and file bytes, commit a durable SQLite receipt, and send an idempotent checkpoint with supported readback/ack semantics.
4. Resume that exact conversation only after server-side acknowledgment of the matching receipt; preserve this causal ordering over host restart, server restart, timeout, duplicate messages, retry and ambiguous HTTP outcomes.
5. Fail closed on every mismatch, never execute a rejected tool, never mint a new budget after failure, and retain AlwaysConfirm, model isolation and the strict allowlists.

Possible routes to investigate separately: an upstream OpenHands post-tool/pre-LLM host hook with idempotent acknowledgment, or a separately designed trusted inference-admission barrier. The latter would change the privileged relay and needs independent threat review; it is NOT a verified supported OpenHands API capability, and must not be silently deployed.

**Final decision:** no worker start, no relay change, no task queue, no fresh model budget and no Gate 3. Keep existing draft PR #1 open. Preserve both original blocked coding tasks and all later blocked qualifications; do not requeue or rename them. Keep ready_for_unattended_coding=false.
