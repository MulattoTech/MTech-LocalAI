# Satelligence Gate 2 - gated attestor compatibility repair (2026-11-16 UTC)

**Status: OFFLINE TESTS PASSED. No live gated qualification has passed yet. Gate 3 NOT STARTED.**

The previous checkpoint-barrier implementation correctly refused an ungranted no-tools boundary inference probe. This change repairs the trusted host attestor so it can prove useful independent facts without consuming, replacing, renaming or resetting a real task's grant or relay budget.

## Independently evidenced phases

1. For an active opt-in host_file relay config, the dedicated isolated worker sends the existing fixed no-tools boundary request, which MUST be denied with HTTP 403 before inference. Unbounded, malformed, missing and unexpected successful responses are not accepted. The relay's hard inference budget remains untouched by that denied request.
2. The trusted Windows host sends one bounded, fixed marker request directly to the local LM Studio endpoint 127.0.0.1:1234. It requires HTTP 200, JSON, a normal stop completion and the requested marker. It records a SHA-256 of the response and verification booleans, not the raw model conversation.
3. The attestor signs the exact worker/network isolation proof, reviewed code module hashes, active relay configuration, negative relay-admission evidence and independent host direct-model positive evidence. Proof explicitly indicates that positive inference THROUGH the gated relay remains unverified.
4. Only a subsequent distinct, bounded task may prove positive gated-relay Qwen/OpenHands requests. It must hold a new run ID, fresh immutable task, a separately issued host-owned initial grant, and independently verified post-tool receipts. A signed host proof by itself is never a Gate 2 pass.

On a legacy disabled relay config, the earlier positive worker-to-relay probe and evidence contract are unchanged. Gated mode requires the real probe flag and has no valid no-inference shortcut.

## Admitted safety constraints

The host direct probe does not go through the worker's network, does not grant model command execution, does not call public APIs and cannot create a second task grant. The ungranted worker relay probe is a negative test, not a simulated positive inference. Existing model budget, request/response limits, denial behavior, pinned image, permissions, and host code/source roots are unchanged.

The positive host endpoint is fixed to IPv4 loopback and the existing LM Studio local API port. HTTP redirection is not followed; response byte length and output token caps apply. Failure to verify any of the two complementary observations causes the attestor to refuse signature and leaves Gate 2 blocked.

## Final offline validation

- controller-win-gated-attestor: PASS, SHA-256 fc5d8d152fac02ecf3da9cc66fa6de7546b45ade87f5681dde8399e949609057
- isolation-win-gated-attestor: PASS, SHA-256 c67679aacd05acebfced27c6f85928df36b41d577690b4ba9a7eda636ddf0514
- controller-pinned-gated-attestor: PASS, SHA-256 c5ac54f270f2d6fbbcf369b07d34b788c216632e04952c520d310b9a34a35579
- isolation-pinned-gated-attestor: PASS, SHA-256 07b441e4a8734716cb28585f147a6bab25776539042d3df04dc9147799113e33

Windows tests: 181 of 181 controller, 64 of 64 isolation (one Windows privilege-related symlink skip).
Pinned Linux verifier: 181 of 181 controller, 64 of 64 isolation (zero skips).
The new checks include denying wrong gated inference statuses and rejecting a host direct inference response lacking the required marker.
Private raw logs and the protected original task/relay hash snapshot remain in:
C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate2-inference-barrier-20261116

Next, review one genuinely distinct read-only Gate 2 task/spec, prepare a new task-specific budget without resetting prior runs, configure only the isolated Satelligence relay, recreate the modified Satelligence gateway containers, start only the exact owned worker, perform the fresh signed gated attestation, and run the qualification with the explicit checkpoint gate arguments. If any step fails, retain all original evidence and do not release Gate 3.
