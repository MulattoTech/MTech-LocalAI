# Satelligence — SAT-B01m2f-f-k engineering checkpoint (2026-11-20)

## Worktree and source provenance

Parent: PR #38, commit 9d03917b9c6f49a276c3c9db4d3730e4989b3ad5. New isolated worktree C:\Tools\Dev\MTech-LocalAI-DenySessionAuthority-20261120 on branch satelligence/deny-session-authority-20261120. The base draft, main, other worktrees, installed OpenHands, LM Studio, model binaries, MTerm-CLI, MJobs, Cloudflare and current deployments are untouched.

The original SAT-B01m2f-f-i durable ledger source remains byte-identical to the previous milestone. The new source is opt-in fixture-only: deny_session_integrity_candidate.py, deny_session_authority_probe.py and test_deny_session_integrity_candidate.py, plus an exact source contract, sanitized evidence, operator guide and additive acceptance ledger.

## Verified new native result

The second native attempt passed **20/20** cases in a read-only-root/network-none disposable UID10002 Docker container with genuine legacy **synthetic durable ledger writes/readback**, followed by in-memory candidate verification. All four categories were observed: source/key-bound HMAC validation, old signed-state replay denial against a retained trusted anchor, irreversible denial after synthetic revocation/expiry, and refusal of backward injected wall-clock observations. Two meaningful limitations remain explicit: no independent attested clock and a forged forward time observation can force premature expiry. All actions were DENY-ONLY; there were zero model requests, agent runs, TerminalActions, other SDK tool actions and user shell commands.

Native attempt 1 refused because fresh enrollment was overconstrained to long-lived ISSUED but the actual legacy store also emits ISSUED_SHORT. The in-memory candidate source and source-pinned contract were corrected before successful attempt 2; both native attempt logs and exact SHA-256 hashes remain in ignored .state. No live state or production credential was tested.

**Security caveat:** The fixture deliberately uses the same backend UID for keyholder/attacker simulation; it does not implement separate key/anchor storage identity, trusted service, durable highwater authority, real crash recovery, cross-host fencing, authoritative time attestation, real user-session revocation or installed OpenHands lease repairs. No production security remediation is claimed.

## Validation and artifacts

- Native source-pinned test: 20/20 scenarios passed (attempt 2).
- New focused offline candidate suite: 39/39 passed.
- Linux full offline suite: 1,023/1,023 passed, no skips/failures, in nonroot UID10001/GID10001 disposable test container; that container was removed.
- Windows full offline suite: 984 passed + 39 platform skips (1,023 total), zero failures.
- Python syntax: 88 source files AST-parsed.
- Original ledger unchanged SHA-256 d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96.
- New candidate source SHA-256 0a3ea952fc04cf9974561fd5d6c1aa6af35746c65f8f5d8c67942b8195a9b81d.
- New native probe SHA-256 8a4b4ff5b727599986c6964248122b4ec23a44e5a3d6e2f0adc598f044e46f21.
- New focused tests source SHA-256 25c1e034f4d1803fac2c4c9f8f32087102a82a97ea5b4c39f370cbb76ca24944.
- Contract SHA-256 7787f83882a5c2c4a0a63d82ee3e503e542d0fcf24c9ead78db1a669782f6c81.
- Sanitized result SHA-256 64d3feea62a7ade8f066e2693e71617b7e1e206c11ced9aa26b4d276d901eb19.

Evidence and exact caveats: [operator guide](../agent-canvas/DENY-SESSION-AUTHORITY-QUALIFICATION.md), [public native result](../agent-canvas/deny-session-authority-qualification-20261120.json), [contract](deny-session-authority-source-contract-20261120.json). The original ignored evidence was copied (not edited) from PR #38's isolated worktree; no secret/session ledger bytes are committed.

## Release decision and next gated step

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.** No production tool executor integration, command transport, live inference, API spending, cloud fallback, unqualified lease fix or merge to main. The separate OpenHands malformed lease and predictable-temp vulnerabilities, same-UID lock inode replacement, two genuine AgentServerApp instances, real session key revocation, ambient plugin policy, per-action approvals, inference accounting and shutdown/release still block admission.

Next SAT-B01m2f-f-l: source-qualify a genuinely separately isolated authority UID/process holding the key and protected state/highwater, then test authenticated IPC, durable atomic anchor updates and crash/rollback refusal in new disposable containers. Do not assume that one-process HMAC tests establish this boundary.
