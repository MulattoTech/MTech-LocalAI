# Satelligence Gate 2 ? LM Studio system-message compatibility repair

**Status: offline tests PASS, live gated task NOT YET PASS. Gate 3 NOT STARTED.**

The first gated read-only qualification, packaging-orchestration-continuity-v1, completed a fresh signed gated attestation with zero task budget reservations and was queued exactly once. Its initial agent request was correctly authorized and consumed one durable relay admission/request, but the local model refused the prompt: the gateway inserted a separate developer-role checkpoint after an existing system message; Qwen's LM Studio chat template raised "System message must be at the beginning." The controller marked blocked_agent_error, stopped the same worker, and preserved one attempt, zero verified inspection receipts and the exact independent budget. It did not run the qualification to completion, and no Gate 3 coding work started. This failed task is not reset, renamed or requeued.

## Narrow reviewed correction

The trusted inference gateway now appends the host-verified checkpoint text to the existing FIRST system message, preserving its role, position, original content, tool schema and all subsequent conversation messages. It never inserts a second system/developer message after the system header. Both plain-string and canonical structured text system-message content are supported. An invalid system envelope is refused BEFORE spending the one-shot host inference admission, and actual observations are still verified independently by the host before a new checkpoint revision.

The same fix applies to the pinned OpenHands condenser system message. All existing request, sandbox, task limits, AlwaysConfirm, duplicate guards, host-only grant states, provider routing, deadline and budget policies are unchanged.

## Reproduced evidence

Three targeted regressions failed RED with the extra developer message and passed GREEN after correction, verifying no extra role, original system content preserved, valid structured system content and genuine HTTP relay forwarding. Additional negative regression confirms malformed system content cannot burn a valid host admission.

An actual bounded direct local model request containing one first-position system message returned HTTP 200, normal finish_reason stop and the expected exact marker. The observed response SHA-256 is d5c108cbe74fd20df0446916151091a1b28a8360bc02bd3ac5d77d4599977bef. This is a chat-template compatibility result, not a Gate 2 acceptance or positive gated-relay end-to-end result.

## Full latest regression suites

- controller-windows: PASS; log SHA-256 45bf59d6da6536f2bb0ac26385b232c96cb5a71a717ea85de282de8d970bb269
- isolation-windows: PASS; log SHA-256 0ad68eb04e217b99ab287d0c15118ab560365aacc1d4c4d4b1a89e85e032f7ac
- controller-pinned: PASS; log SHA-256 fb644d3923033f288c4cce389b42b3d0f093c9f65e7aeec74b3941c08c2f15a6
- isolation-pinned: PASS; log SHA-256 3c10de050bdf9a02e9f813a8af78150f3d201231acb64fb65dfe98b3344e6cf2

Windows controller: 181/181. Windows isolation: 66/66, one Windows privilege-related symlink test skipped. Pinned non-root, network-disabled Linux controller: 181/181. Pinned Linux isolation: 66/66, zero skips.

The source hash for the trusted checkpoint_gate.py module was updated in the reviewed-code manifest. Test logs, the exact prior failed-task record hash and relay budget/grant file hashes are preserved privately in:
C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate2-system-template-repair-20261116

## Next bounded real gate

Only a new materially distinct, read-only objective with its own task ID, relay run ID, immutable admission and hard request/time budget may attempt live Gate 2 again. Start with the already stopped pinned worker, fresh signed isolation and a new active relay instance loaded with this code and reviewed manifest. Require actual OpenHands condensation, four genuine receipts, one expected duplicate refusal, controller restart with same UUID/deadline, normal FINISHED, preserved old task/budget hashes and positive gated local model inference. Fail closed on any uncertainty. Gate 3 must not start unless that independent verification actually passes.
