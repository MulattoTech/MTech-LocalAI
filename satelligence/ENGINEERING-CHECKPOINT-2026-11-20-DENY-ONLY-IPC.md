# SAT-B01m2f-f-h — Deny-only authenticated local control handshake

## Qualification

**Two native attempts passed.** A controller container (UID 10001) created a genuine installed OpenHands TerminalTool using an injected deny-only ToolExecutor. A separate backend (UID 10002) initialized the real TerminalExecutor and TmuxPanePool with zero command panes. They occupied distinct Docker mount namespaces and shared only a disposable IPC volume. Neither container mounted the user's projects or Docker socket, and there was no TCP/public listener.

A local filesystem AF_UNIX socket, owned by the backend under a directory mode 0710 and socket mode 0660, provided a **strictly non-executing control handshake**. Linux SO_PEERCRED verified both peers' UID/GID; all roles shared only IPC GID 10003. One fresh HELLO with a 128-bit nonce received DENY_ALL_ACTIONS plus a bound nonce echo and fresh server nonce. The following four cases were explicitly refused: repeated nonce (REPLAY_REFUSED), action-shaped request (SCHEMA_REFUSED), oversized request (SIZE_REFUSED), and unauthorized outsider UID 10003 (PEER_UID_REFUSED). The outsider could not unlink the backend-owned socket. The raw source-bound backend logs showed exactly five connections, one of each outcome. **Zero TerminalAction calls, user shell commands, SDK tool actions, model requests or agent runs.**

**Security limitation:** SO_PEERCRED attests same-host kernel peer identity; it is not cross-host cryptographic authentication, a revocable credential, or persistent access control. Replay state is kept only for the backend process, not across restart. The injected ToolExecutor has **no remote command transport**, and the only successful response is a refusal to run actions. This is an *initialization/control-plane test*, not production tool functionality.

## Source identities and exact trial scope

Parent commit **141e2e9f6219b2264a9d15cd6fbc505da16d8712**, draft [PR #34](https://github.com/MulattoTech/MTech-LocalAI/pull/34). Isolated checkout **C:\Tools\Dev\MTech-LocalAI-DenyHandshake-20261120**, branch **satelligence/deny-only-ipc-20261120**; main and other services untouched.

The pinned immutable OpenHands image was sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1. The [fixed source contract](deny-only-ipc-source-contract-20261120.json) has SHA-256 **0a1bae8c35f97e5eb42c93e475e8afa90b992301992e5ec3a725c240b6c40a56** and pins 12 unchanged installed SDK/terminal sources plus **deny_only_ipc_worker.py**, SHA-256 **70875ea20478b62dc92bd152687cafc3819c919c1ca80cda9ee97f859947deaf**.

Native attempt **1 passed**, SHA-256 receipt e1785f1d6d8e560bafdc6034631df017112fbe8b99190069d5bf80f00bb27eb8. Native attempt **2 passed**, SHA-256 receipt **e58beb92ce50cd93c6f4081050c9ecb4333b9f3f75aa29f321864602c0068310**. All six exact native containers and both newly owned IPC volumes were removed; raw logs remain ignored under .state. Every container was nonroot, network-none, read-only-root, with dropped capabilities, no-new-privileges and bounded resources. Image-declared implicit writable volumes were overridden by separate private tmpfs mounts. The shared IPC volume contained no controller lease, user conversation or model state.

## Independent validation

[Sanitized result](../agent-canvas/deny-only-ipc-handshake-qualification-20261120.json) SHA-256 **df4190a2f819b510e409527952b28e4ee785b4af92e2272294788d704b4d84be**. Final ignored validator receipt SHA-256 **98681118c4e9b6d1e574204a7f08d10ff0a73ad9d5d41c868c460bf77725e7b3**.

| Check | Result |
|---|---|
| Linux full offline suite | **921/921 passed**; zero skips/errors/failures |
| Windows full offline suite | **882 passed + 39 platform skips** |
| New focused protocol tests | **37/37 passed** |
| Python syntax | **116 AST-parsed files** |
| Prior ignored fixtures copied | **45 directories / 348 hash-verified files** |
| Owned native and final test resources | **All removed** |

Two test-only assertions originally refused: a Windows pathlib string comparison and a validator check treating terminal_action_count=0 as Boolean true. Both source versions and SHA-256 hashes are preserved in ignored evidence. Their corrections did **not** change the native protocol worker or installed SDK; the complete final suites passed.

## Release decision and next gate

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.**

Not qualified: authenticated command transport, TerminalAction execution, per-action approvals, persistent revocation and cross-restart replay, two full AgentServerApp instances, production tool isolation, installed lease parser/temp-writer repairs, hostile same-UID or cross-host fencing, real-user plugins/hooks, cumulative inference accounting, full-app SDK shutdown, model release or compiled Canvas.

**Next SAT-B01m2f-f-i:** qualify an auditable deny-only session lifecycle with expiry/revocation and restart-resistant replay refusal—still with no user commands or tool actions. See [operator guide](../agent-canvas/DENY-ONLY-IPC-QUALIFICATION.md).
