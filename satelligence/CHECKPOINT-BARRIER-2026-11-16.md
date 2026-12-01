# Satelligence Gate 2 - host-authorized inference checkpoint barrier

**Status: IMPLEMENTED AND OFFLINE VERIFIED; NOT YET LIVE ATTESTED. Gate 2 BLOCKED; Gate 3 NOT STARTED.**

This change creates a concrete, opt-in, fail-closed checkpoint barrier in Satelligence's trusted inference relay and host controller. It has NOT been enabled in the running relay config. No workers, model tasks or isolated services were restarted by this implementation. Neither original blocked coding task was resumed or reset.

## Host-owned architecture

The new isolation/checkpoint_gate.py provides an append-forward revision authority stored in the host-only relay state directory, outside the model-worker mounts. Each grant is bound to the exact run ID, conversation UUID, task ID, source HEAD, original deadline and durable receipt digest. The controller records the intended grant in SQLite before publishing an atomic permission file. On controller restart it reconciles the same grant and does not duplicate authority.

The relay permits at most one primary tool-capable agent inference request per verified grant revision, plus up to two fixed-shape pinned OpenHands condensations before that primary request. Other inference requests are refused or wait for a bounded duration while holding the existing single inference slot. Relay admission is persisted before contacting the local model; a connection loss consumes rather than replays permission. Independent inference budgets continue to apply.

The outgoing model request is augmented at forwarding time with an authoritative developer-role checkpoint copied from the host-verified receipt record. Thus a request constructed with stale SDK context is updated before it can reach LM Studio. The source SDK request is copied, not mutated. No network endpoint for worker-issued grants, extra command execution capability or authorization bypass is introduced.

The controller issues a new revision after real, independently verified tool observations or a durable host-side refusal, never from agent claims or pending tool proposals. The controller and qualification harness use an explicit opt-in configuration. The attestation manifest now hashes the new code module in addition to the existing gateway files; old disabled configurations remain valid for historical checkpoints.

## Fail-closed threat review

- A model worker cannot mount the grant files. A forged or unrecognized prompt, wrong session UUID, missing or expired authority, or changed grant is rejected.
- Multiple concurrent primary requests cannot reuse one revision. A new relay process cannot replay prior consumed authority.
- A stale or unconfirmed tool proposal earns no new model request. A durable rejected duplicate can be recorded without permitting the original tool to execute.
- A forged canonical condensation request could consume one of the at-most-two summarization admissions and associated bounded inference quota. It cannot mint a second primary tool-capable request.
- Any interruption after an admission but before upstream output sacrifices that admission rather than retrying unverified inference.
- All existing task deadlines, budgets, historical evidence and AlwaysConfirm settings remain unchanged. Only the one dedicated Satelligence relay can forward this model path.
- Disk quota remains the known cooperative host watchdog limitation; host administrators remain trusted.
- Injected developer-role messages and pinned SDK classification are verified offline, but real LM Studio behavior is not yet qualified.

## Executed tests

- controller-win: PASS; SHA-256 15dc85cd67cf2071368e4e231597997573ee89b3b2bc45a0088384c7aec2a584
- isolation-win: PASS; SHA-256 16753251fe51044745cc9509c5f7ebc887e13fea14eaae25b0a3de23e99e5c33
- controller-pinned: PASS; SHA-256 9cec71d1dd6456d834c466ff3ba2d03fd5860ec514226b5e279a7ae114e12013
- isolation-pinned: PASS; SHA-256 d0a8a4030afd29bda719ea243dadc58a6483d4e068e18ab2eeaf487f4e53f28e

Windows: 181 of 181 controller tests passed; 62 of 62 isolation tests passed (one symlink test skipped due to Windows privileges).
Pinned, network-disabled, non-root Linux verification: 181 controller tests and 62 isolation tests passed without skips.
Tests cover concurrent admission, crashes and restarts, authority rollback, tampering, exactly-once use, wrong conversation, expiration, incomplete tool proposals, host rejection, conditional checkpoint injection, and mocked end-to-end gateway forwarding.
The pinned SDK source audit confirmed agent requests carry tools and the condenser's canonical two-message template.

Private test logs, source hashes, historical task/budget snapshots and source-shape evidence are preserved only on the host under:
C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate2-inference-barrier-20261116

## Remaining release blocker: compatible live attestation

The existing host attestor's positive model request predates checkpoint authorization. When host_file gate mode is enabled, that ungranted no-tools request is *correctly refused*. Therefore the current attestor cannot yet sign an end-to-end gated inference proof. Do not work around this by weakening the gateway or reusing a previously blocked task/relay budget.

Next, implement and independently verify a dedicated host-owned model-attestation path with separate authorization and budget, or an equivalent positive host-and-relay verification scheme, that cannot consume the first real task admission. After verifying restart/replay semantics and running full security tests, create a new genuinely distinct read-only Gate 2 qualification, a new bounded relay ID, and a fresh signed attestation. Require all genuine receipts, actual condensation, controller kill/resume, deliberate duplicate rejection and normal FINISHED. Do not begin Gate 3 unless independent qualification passes.

A conversational instruction to continue authorizes ordinary engineering steps, not bypassing controls enforced by the host, account, tool or operating system.
