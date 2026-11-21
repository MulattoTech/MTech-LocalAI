# SAT-B01m2f-f-i — deny-only session lifecycle, graceful restart and audit

## Qualified result and strict scope

The isolated native test **passed** with two separate real idle OpenHands \`TerminalExecutor\`/TmuxPanePool backend processes, a source-pinned injected deny-only \`TerminalTool\` controller, and one fresh disposable IPC named volume. Backend A created an owned, persistent synthetic session ledger and issued a long-lived **deny-only** session. After its real idle terminal executor closed and its container was removed, backend B started against the same backend-owned private ledger and **rejected the original nonce after restart**, honored explicit revocation of the original session, continued denying revoked-session status, issued a new short-lived deny-only session, and rejected that session after its real two-second TTL. Outsider UID10003 was rejected by kernel peer credentials and could not traverse the private ledger.

**This qualifies one graceful restart in a controlled POSIX local fixture only.** It does not demonstrate unclean-crash consistency, power-loss recovery, rollback-resistant expiry, arbitrary clock-skew behavior, cross-host fencing, malicious same-UID rewriting, unbounded replay retention, real user session key revocation or production deployment.

The backend persisted a bounded ledger with one cooperative writer at a time: nonce hashes, token hashes, session state, and an **unkeyed SHA-256 hash-chained audit**. Its private state directory was backend UID10002-owned mode0700 and ledger file mode0600. Atomic writes used a new O_EXCL/O_NOFOLLOW file with fsync and same-directory replacement followed by directory fsync. On each read the source checked record identity, strict schema, bounded sizes, audit sequence and hash chain; present malformed records are not treated as empty. The audit never stores raw controller nonces or bearer tokens. The controller stored its synthetic session token in a separate UID10001-owned mode0700 directory/file0600 and deleted it after the final status test.

**An unkeyed hash chain is not tamperproof:** a malicious writer sharing backend UID could rewrite entries and recompute hashes. The current design also depends on wall-clock time; backward clock adjustments can delay expiry. These are unresolved security boundaries.

Parent commit **18ff6e34a033be955494750a1975ab503d4e6ea3** (draft [PR #36](https://github.com/MulattoTech/MTech-LocalAI/pull/36)). Dedicated worktree \`C:\Tools\Dev\MTech-LocalAI-DenySessionLifecycle-20261120\`, branch \`satelligence/deny-session-lifecycle-20261120\`. Main, prior draft heads, live Docker/Cloudflare/LM Studio state, model binaries, MJobs and MTerm-CLI remain unchanged.

[Public fixed-field result](../agent-canvas/deny-session-lifecycle-qualification-20261120.json), SHA-256 **0e970cadcdd61c7cb2b6c9871e4c4beb697d010ff4c3aa6eefdcd4bbeca59f32**. [Operator guide](../agent-canvas/DENY-SESSION-LIFECYCLE-QUALIFICATION.md).

## Genuine native lifecycle and event sequence

The pinned immutable image was \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\`. Controller UID10001, backend UID10002 and outsider UID10003 shared only IPC group GID10003. Each process ran in its own nonroot, read-only-root, network-none Docker container with dropped capabilities, no-new-privileges, bounded CPU/RAM/PIDs, exact public read-only source mounts, private /work tmpfs and separate overrides of the image-declared anonymous writable volumes. No host Docker socket, private user checkout, real saved conversation, public listener or model binary was mounted.

The successful **native attempt 4** used the following bounded sequence:

1. Backend A booted, initialized the real **idle** TerminalExecutor/TmuxPanePool with zero command panes and wrote audit BOOT.
2. Controller A created the genuine TerminalTool with an injected deny-only ToolExecutor, obtained one deny-only session on a local AF_UNIX socket and stored its synthetic token in a private controller-owned file. Backend audit recorded ISSUED. Backend A completed real executor.close and exited.
3. Backend B initialized a **different real idle executor process**, reopened the previous ledger on the same owned disposable volume, validated the original audit and wrote its own BOOT event.
4. Controller B replayed the original nonce: **REPLAY_REFUSED**. It revoked the original session with the correct synthetic token: **SESSION_REVOKED**. A subsequent status check stayed **SESSION_REVOKED**.
5. Controller B issued a second, short-lived *deny-only* session, waited beyond the two-second TTL, then received **SESSION_EXPIRED**. Its private token file was removed.
6. Outsider UID10003 connected to the local socket and received **PEER_UID_REFUSED**; it could not traverse the backend-private ledger directory.
7. The backend validated its persistent audit, completed real idle executor.close, and exited normally. All test containers/volume were removed.

The final source-verified audit sequence is exact:

\`BOOT → ISSUED → BOOT → REPLAY_REFUSED → REVOKED → SESSION_REVOKED → ISSUED_SHORT → SESSION_EXPIRED → PEER_UID_REFUSED\`.

Backend A recorded **2 events** and backend B extended the ledger to **9 events**, with two nonce hashes, two sessions and one revoked session. Both backend owner identity/audit reads and all five native role logs were independently hash checked. **Zero TerminalAction, user shell command, SDK tool action, model request or agent run.**

## Source identities and negative attempt history

The new [session source contract](deny-session-lifecycle-source-contract-20261120.json) SHA-256 **3019bed1ceb7e78e974bfefff9c1439743276d9d976c201d28e97b53050e86b4** pins the 12 previous installed OpenHands SDK/terminal sources and the two new sources:

| Source | SHA-256 |
|---|---|
| \`satelligence/deny_only_session_store.py\` | \`d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96\` |
| \`satelligence/deny_lifecycle_worker.py\` | \`d258be929beccea534ef418013ec894bf901b38454c4a0639ccdf16345441237\` |
| Prior source-pinned deny-only IPC contract (unchanged) | \`0a1bae8c35f97e5eb42c93e475e8afa90b992301992e5ec3a725c240b6c40a56\` |

The first driver preflight **refused before creating a Docker container** because its field name differed from the existing no-terminal-action manifest key; the original ignored worker/runner source was retained. Attempt **2** refused at the Docker runtime check because backend preflight had exited. Attempt **3** exposed a test-only manifest filename mismatch and refused before its session logic; both refused receipts and resource cleanup were retained. A separate exact-owned diagnostic container identified the missing path without modifying SDK source. Attempt **4** passed at the final source hash.

Passing native receipt \`.state/b01m2f-f-i-native/attempt-04.json\` SHA-256 **015e67216d3df32e997df5bfc1a6611246843bcaadda180205f9e74025aff362**. All five native containers and the owned IPC named volume were removed; all prior attempt and diagnostic resource names were independently verified absent. No raw nonce/token or ledger database was committed.

## Independent offline verification

Final ignored validator receipt \`.state/b01m2f-f-i-final/final-validation.json\` SHA-256 **6e8e3f5ccf93bbbb5c3fa51b724681e88f4348594f8abbf68c98401913b49802**. It verified source bytes, the installed SDK manifest, native receipt/audit claims, original raw log hashes, refusal history, Docker cleanup and full offline suites.

| Verification | Result |
|---|---|
| Linux complete offline suite | **967/967 passed**, zero skips/failures/errors |
| Windows complete offline suite | **928 passed + 39 explicit platform skips**, zero failures/errors |
| New focused lifecycle regressions | **46/46 passed** |
| Python syntax | **119 Python files AST-parsed** |
| Historical ignored source material | **48 directories / 365 files SHA-256 verified** |
| Final Linux test container | Removed |

The new pure tests exercise strict JSON duplicate/nonfinite rejection, audit-hash and sequence corruption, invalid session expiry data, replay after a simulated state reload, revocation, expiry, bad-token denial, unauthorized UID and action-shaped schema rejection. These do **not** replace the native graceful restart test or prove crash-safe recovery.

## Admission and next gated milestone

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.**

Production session storage/revocation, unclean-crash integrity, rollback-resistant expiry, keyed/signed audit, hostile same-UID/cross-host fencing and actual TerminalAction routing remain unqualified. So do installed malformed lease parser/temp-write repairs, two complete AgentServerApp processes, retained real-user session-key revocation, per-tool-action approval, ambient user plugin/hook policies, cumulative inference accounting, normal full-app SDK-only shutdown, exact model instance release and compiled Canvas.

**Next SAT-B01m2f-f-j:** test damaged/tampered durable ledger refusal and unclean restart/clock rollback limitations using source-pinned, isolated, no-action fixtures, before considering any production implementation. No live inference or tool action is allowed.
