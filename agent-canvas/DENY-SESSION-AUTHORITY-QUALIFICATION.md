# SAT-B01m2f-f-k — Deny-only authenticated state and clock-fence candidate

## What actually passed

A new opt-in, fixture-only candidate seals the genuine SAT-B01m2f-f-i synthetic ledger *format* with a domain-separated HMAC-SHA256. It refuses changed payloads and incorrectly keyed signatures, and binds each signed snapshot to an externally expected generation and full-document digest. The expected generation, last observed time, and irreversible expired/revoked session IDs live in a TrustedAnchor value.

**Native result: 20/20 source-pinned scenarios passed**, using actual source-pinned legacy ledger creation, atomic on-disk persistence and independent disk readback in a new container-private test directory. The new candidate then operates *in process* against those reloaded synthetic records. It refuses signed-record edits, deliberate rehashing of the old unkeyed audit, stale signed snapshot replay after synthetic revocation, incorrect keys, missing anchors, corrupted session types, duplicate JSON fields, nonfinite JSON and backward time observations. It retains expired/revoked status through a fresh authority object when explicitly supplied the original key and trusted anchor. No tool action or model was called.

Two negative observations are intentionally **not** counted as security controls: a forward time jump can expire a session prematurely, and a session whose elapsed lifetime was never observed by the putative authority can still report active (always DENY-ALL). A trusted, independently verified clock is not implemented. The initial native attempt refused a valid short-lived ISSUE event because the enrollment fixture had been too narrow; the source was corrected, hash repinned, and native attempt 2 qualified. The initial error log remains ignored under .state.

## Exactly what the candidate does and does not prove

The HMAC binds the *entire* legacy snapshot to its generation and source fingerprint. If the key is unavailable to the adversary, unkeyed audit rewriting alone is insufficient. The trusted generation/digest anchor also detects signed snapshot replacement or old-state replay **provided the anchor was retained separately and is authoritative**. A backwards time observation below the anchor's highest accepted time is refused; after an expiry/revocation has been observed, a retained anchor preserves the denial across creation of a new authority object.

**This native fixture does not implement key/anchor separation.** The simulated adversary and authority candidate execute in the same UID10002 process, without a real protected authority service, key store, process-level access control, external durable anchor database, monotonic timestamp attestor, antirollback hardware, key rotation or true crash/restart recovery. A hostile process with the actual authority key and anchor write privileges can forge records and reset its highwater. Merely calculating an HMAC in the backend does not repair that weakness. Likewise, a forged or untrusted now_ms argument can force early expiry; the caller must be a trusted authority supplying authenticated observations. Reinitializing a fresh authority against existing production state must never be allowed.

The candidate has *no execution transport or approval path*. It does not alter installed OpenHands ConversationLease, TerminalExecutor or TerminalTool behavior, and does not qualify two complete AgentServerApp instances, browser/TLS auth, real retained session key revocation, per-action authorization, inference accounting, model shutdown, production sessions, or physically interrupted filesystem writes.

## Reproducible test boundary

- Parent: [SAT-B01m2f-f-j PR #38](https://github.com/MulattoTech/MTech-LocalAI/pull/38), commit 9d03917b9c6f49a276c3c9db4d3730e4989b3ad5.
- Native fixture: one disposable Linux Docker container with UID10002/GID10003, network none, read-only root, dropped capabilities, no-new-privileges, fixed memory/CPU/PID limits and private tmpfs covering all image-defined writable anonymous-volume paths.
- Source-pinned image: sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1.
- Original ledger source SHA-256: d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96.
- Candidate SHA-256: 0a3ea952fc04cf9974561fd5d6c1aa6af35746c65f8f5d8c67942b8195a9b81d.
- Native probe SHA-256: 8a4b4ff5b727599986c6964248122b4ec23a44e5a3d6e2f0adc598f044e46f21.
- New regression SHA-256: 25c1e034f4d1803fac2c4c9f8f32087102a82a97ea5b4c39f370cbb76ca24944.
- Source contract SHA-256: 7787f83882a5c2c4a0a63d82ee3e503e542d0fcf24c9ead78db1a669782f6c81.
- [Sanitized public native evidence](deny-session-authority-qualification-20261120.json) SHA-256: 64d3feea62a7ade8f066e2693e71617b7e1e206c11ced9aa26b4d276d901eb19.
- Raw native attempt 1 (refused): ignored .state/b01m2f-f-k-native/attempt-01.log SHA-256 e0eb82883b6cb8d4fed6cefd6843b30f427f717aa07d8153d2c66d076ac22532.
- Raw native attempt 2 (passed): ignored .state/b01m2f-f-k-native/attempt-02.log SHA-256 fe52be83df47842cf07eac7ca731941eba9565e356488fb13349a0f0ee281a86.

All 20 case directories were created under new random-named container-private /tmp and removed on normal completion. The exact native container was removed; no public listener, production volume, host Docker socket, user conversation or model binary was mounted into it. Only synthetic session nonces/tokens existed in process memory or privately owned test-ledger state. No secrets or test token material were published.

## Cross-platform regression validation

- Linux: **1,023/1,023 tests passed, zero skips** inside a separately owned network-none, nonroot, read-only-root test container (UID/GID10001:10001). That container was removed.
- Windows: **984 passed, 39 explicit platform skips** (1,023 total); zero failures.
- New focused candidate tests: **39/39 passed**.
- 88 Python source files passed AST parsing. All source, acceptance records and documentation links must remain byte/hash bound when publishing.

These are local test results, not a hosted GitHub CI determination.

## Release hold and next engineering step

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.** The new code is a tested in-memory candidate, not deployed remediation and not a reason to merge the stacked drafts into main.

Suggested next milestone SAT-B01m2f-f-l: design and source-qualify a genuine **independent authority process and protected key/anchor lifecycle**. Establish separate UID/mount/storage write domains, exact IPC peer authentication, safe durable anchor commits, and fail-closed recovery for loss or rollback of that anchor. Only after that boundary is independently verified should actual multi-AgentServerApp lease repair and per-action approvals be reconsidered. Keep agent inference and terminal actions disabled.
