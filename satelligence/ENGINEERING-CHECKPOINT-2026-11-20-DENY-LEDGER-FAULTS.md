# Satelligence — SAT-B01m2f-f-j engineering checkpoint (2026-11-20)

Parent is SAT-B01m2f-f-i, PR #37, commit 1649dff9fc0ef88916f53bf3f1c7c95197936664. This new work is isolated in worktree C:\Tools\Dev\MTech-LocalAI-DenySessionCorruption-20261120 on branch satelligence/deny-session-corruption-20261120. Main, earlier drafts, live Docker/LM Studio/OpenHands/Cloudflare, model binaries, MTerm-CLI and MJobs remain unchanged.

## Observed new milestone

The original deny_only_session_store.py source from PR #37 was reused byte-for-byte (SHA-256 d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96). A new fixture ran as backend UID10002 inside one disposable, nonroot, network-disabled, read-only-root Docker container pinned to immutable image sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1.

The first native attempt completed 16 source-bound scenarios. Eleven corrupted or unsafe durable-ledger records failed closed. Three abrupt child-process exit windows showed readable previous/new ledgers as appropriate, but the pre-replace exit left an orphaned temporary file. Two deliberately insecure cases reproduced unkeyed same-UID state-tampering acceptance and backward-wall-clock reactivation of an expired deny-only session. Neither case granted a tool action. The case trees were removed and the exact owned Docker container was absent after exit.

This is a **source-bound ledger-only** assessment, not full AgentServerApp, actual computer power-loss, distributed fencing, or production credential verification. Backward wall-clock movement was deliberately injected into the Python policy clock, not applied to the host operating-system clock. Child-process exit is not equivalent to abrupt filesystem power failure.

## Test and source evidence

- Dedicated native case count: 16/16.
- New offline regressions: 17/17.
- Windows final qualifying full offline suite: 984 total, 945 passed, 39 skipped, no failures. One intermediate rerun failed an existing timing-dependent network-budget test; the focused test passed 3/3 isolated retries and the next full suite passed. Failed log preserved.
- Linux final full offline suite: 984/984 passed, zero skips or failures, with UID/GID 10001:10001. Earlier limited-UID and mismatched-GID attempts preserved as nonqualifying evidence.
- Native probe source SHA-256 994ec1d48ed1e36a363fe2f32e1106d0a76521c6979328150e40400464f72cd7.
- New regression source SHA-256 3353921f1fa7351ae08b9d1f97d07f4d676b10ea05f8e593482956148dbddd9f.
- New source contract SHA-256 41c96d854be91a0865772797ee8320744cae30428de9e0b604f33d95f00ea099.
- Sanitized public native report SHA-256 9ac5451b031aeec97f1599ca68c91705c05dd08c7aa7969ebc8bc0dea50bc106.
- Native raw stdout retained only under ignored .state/b01m2f-f-j-native, SHA-256 9c9fc670ac0ccab7781a89dcdc94d3d03aa50f576f5a4d0477e3df7e2e6c98d5.

Operator details and limitations: [DENY-LEDGER-FAULT-QUALIFICATION.md](../agent-canvas/DENY-LEDGER-FAULT-QUALIFICATION.md). Public result: [deny-ledger-fault-qualification-20261120.json](../agent-canvas/deny-ledger-fault-qualification-20261120.json).

## Release decision

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.** Both reported new hazards are unresolved. Existing OpenHands installed lease parser/temp-file vulnerabilities, noncooperative same-UID lock replacement, production UID segregation, two full AgentServerApp instance fencing, per-action authorization, retained session-key revocation, inference usage budgeting, real-user ambient plugin policies, runtime shutdown and model instance release are still independent blocked requirements.

Next SAT-B01m2f-f-k: propose guarded repairs for unkeyed session integrity and rollback-resistant session/expiry semantics, verify in new synthetic fixtures first, and do not promote any implementation to production without independent full-app testing. No agent command transport, inference or SDK TerminalAction is authorized by this milestone.
