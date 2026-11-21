# SAT-B01m2f-f-i — operator guide: durable DENY-ONLY session lifecycle

[Public qualification](deny-session-lifecycle-qualification-20261120.json) · [Engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-DENY-SESSION-LIFECYCLE.md)

The new test-only backend session store retains a bounded, private, hash-chained ledger across **one graceful backend restart**. It holds only SHA-256 hashes of synthetic 128-bit request nonces and 256-bit session tokens, plus session expiry/revocation flags and fixed audit event codes. It does not store commands. Each audit update is written using a unique no-follow temporary file, fsync, atomic rename and directory fsync.

A real installed TerminalTool with injected deny-only ToolExecutor runs under controller UID10001. Two successive real *idle* TerminalExecutor/TmuxPanePool backend processes run under UID10002 against the same disposable named IPC volume. Controller credentials use a distinct private UID10001 directory, while backend ledger state uses UID10002-owned mode0700 state with mode0600 file. All network interfaces remain disabled; AF_UNIX and kernel SO_PEERCRED are local-only.

The second backend rejects the original nonce after restart, honors explicit revocation, keeps revoked status denied, and enforces expiration of a second short-lived deny-only session. Outsider UID10003 is denied and cannot read ledger storage. The audit records 9 fixed events across the two backend boots; all 5 owned containers and the shared disposable volume were removed.

**Limitations:** the audit hash chain is unkeyed and not tamperproof against a same-UID writer. Session expiry relies on wall-clock time, the nonce database is bounded, and the native test covers *graceful* restart rather than crash or power loss. Neither real user session revocation, production action routing, cross-host cryptographic authentication, per-action authorization, nor installed lease security repair is qualified.

To run offline source-only regressions from the dedicated worktree:

    python -B satelligence/test_deny_session_lifecycle.py -q
    python -B -m unittest discover -s satelligence -p 'test_*.py' -q

Final results: **967/967 Linux passed**, **928 Windows passes + 39 platform skips**, **46 new focused tests**. Native raw receipts and diagnostic refusals remain ignored under .state.

**application_admission=BLOCKED; ready_for_unattended_coding=false.** Next milestone: corrupted-ledger fail-closed and clock/crash boundary tests, still with zero SDK TerminalAction calls, user commands, model requests or agent runs.
