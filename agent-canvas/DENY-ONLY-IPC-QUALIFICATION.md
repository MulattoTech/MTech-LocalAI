# SAT-B01m2f-f-h — Operator guide: deny-only AF_UNIX handshake

[Public result](deny-only-ipc-handshake-qualification-20261120.json) · [Checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-DENY-ONLY-IPC.md)

A real installed OpenHands TerminalTool uses an injected **deny-only** ToolExecutor in a UID 10001 container. A separate UID 10002 container initializes the real idle TerminalExecutor/TmuxPanePool. They communicate **only** through a test-only filesystem Unix socket, with Linux SO_PEERCRED authenticating peer UIDs and GIDs. The socket is private, backend-owned, and accessible through one disposable shared IPC volume. Each container retains its own private work/tmpfs.

The protocol accepts exactly one fresh HELLO and answers DENY_ALL_ACTIONS. It refuses a nonce replay, action-shaped schema, oversized request and UID 10003 outsider. The response never instructs the backend to execute anything. The backend processes exactly five connections, closes its real executor, and exits; all native containers and shared IPC volumes were removed.

This is **not a working remote terminal** or production-ready authenticated action router. There is no per-action approval, user command transport, durable replay state, session revocation, cross-host authentication or live deployment. The backend idle pool has zero command panes, and neither model inference nor SDK terminal execution was authorized.

Run offline regressions from the separate worktree with:

    python -B satelligence/test_deny_only_ipc.py -q
    python -B -m unittest discover -s satelligence -p 'test_*.py' -q

Final tests: Linux **921/921 passed**, Windows **882 passed + 39 platform skips**; 37 focused protocol tests. Original native logs, a test-only Windows path assertion failure, and a refused validator assertion are preserved in ignored .state.

**application_admission=BLOCKED; ready_for_unattended_coding=false.** Next: expiry, revocation and restart-safe replay under a continued non-executing control policy.
