# SAT-B01m2f-f-g — real TerminalTool injection and separately initialized real terminal backend

## Result and strict boundary

**Real OpenHands TerminalTool.create initialized successfully in a source-pinned controller under UID/GID 10001 using an injected *deny-only* ToolExecutor, creating no local terminal process. In a separate, network-disabled Docker container under UID/GID 10002, the real installed TerminalExecutor initialized a genuine TmuxPanePool and one owned idle tmux server. Both containers were inspected. The controller and backend had DIFFERENT mount namespaces; the tmux server had UID/GID 10002 and shared only the backend's mount namespace.**

This qualifies a **two-container, initialization-only process and mount boundary**. It **does not** qualify authenticated controller-to-backend IPC, a remote action transport, a TerminalAction, actual user shell execution, per-action approvals, two full AgentServerApp instances or production tool isolation. The controller's injected executor is a local ToolExecutor subclass that always raises PermissionError if called; it was not called. The backend has no controller request channel. No model request, SDK tool action, agent step, public listener or network connection was authorized.

Parent exact commit: \`e968e516659f6dfc05df65699ac917cec0e6beaf\`, draft [PR #33](https://github.com/MulattoTech/MTech-LocalAI/pull/33). Isolated worktree \`C:\Tools\Dev\MTech-LocalAI-RealBackendBoundary-20261120\`, branch \`satelligence/real-backend-boundary-20261120\`. Main, other worktrees, installed OpenHands and active Docker/Cloudflare/LM Studio services remain unchanged.

[Sanitized fixed-field native result](../agent-canvas/real-backend-initialization-qualification-20261120.json), SHA-256 **2e8ace963750b781ca2dcb2f42c03a28a1c4e87acd94a262938e4bdbcfb16dce**. [Operator guide](../agent-canvas/REAL-BACKEND-BOUNDARY-QUALIFICATION.md).

## Genuine installed terminal types and source review

The installed \`TerminalTool.create(conv_state, executor=...)\` method in \`openhands/tools/terminal/definition.py\` accepts an explicit ToolExecutor. Its source constructs a local TerminalExecutor **only when executor is None**. The caller supplied a deliberately non-executing \`DenyOnlyExecutor(ToolExecutor)\` subclass; the real TerminalTool definition retained that exact instance. Source-pinned tests verified the abstract ToolExecutor __call__ method and the TerminalTool's injection branch. The controller checked that no tmux process appeared before/after creating its real tool definition. No SDK ToolDefinition __call__ was invoked.

The other container initialized the real installed TerminalExecutor with \`terminal_type="tmux"\` and \`username=None\`. Its real \`TmuxPanePool\` initialized one tmux server; the pool had **zero command panes** checked out. The backend remained alive while the controller constructed the TerminalTool, then received a fixed test-only stop marker. Its real \`TerminalExecutor.close()\` completed, the owned tmux server PID was absent, and the backend process exited with code 0.

The raw owned-container worker reports contained the controller/backend mount namespace identifiers and process identities. The independent validator compared the originals directly: **distinct controller/backend mount namespace; identical backend/tmux namespace; controller UID 10001, backend/tmux UID 10002**. Public evidence exposes only grounded boolean comparisons, not process identifiers, mount namespace IDs or private paths.

The immutable installed image remains \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\`.

## Source pins and both native attempts

New [source contract](isolated-terminal-source-contract-20261120.json) SHA-256 **4c9da1e3b1e7f2f1a3f4e0cdbd1d6d3fa059359d74ceb288a00d66a0a2434a03** pins twelve installed OpenHands modules (the preceding ten terminal/SDK source files plus exact \`sdk/tool/tool.py\` and \`sdk/tool/__init__.py\` interfaces), the synthetic worker SHA and no-tool/no-model policy. Original terminal source contract SHA-256 **8c69e3a7a79996db638701fea7910673a607e95a4f656ecd2f51ca3e18fda6b2** remains unchanged.

New source \`satelligence/isolated_terminal_initializer.py\` SHA-256 **5d02354d09366484553adf4e5a6b02a6083a2e57f08c995a675763dd98977427**. The actual installed abstract ToolExecutor implementation was pinned SHA-256 **a64a09f179873de01dea635d315923453c8fe0f90ea7ca2c13404c1334d43c32**.

Both native attempts **passed** independently, with no failure reclassification:

| Attempt | Source/evidence |
|---|---|
| **1** | Passing narrower initial 10-source manifest; original receipt SHA-256 \`2e2361489add06f1c3bb605ff84d207ce1583138194e37c440ab81c06fbf97d4\` retained |
| **2** | Passing final 12-source manifest; current receipt SHA-256 \`ecafa9911893d64bedd96c9c79760497ad84808a078c77d0032d2aaafe79f489\` |

The native runner ran only two collision-checked newly owned Docker containers per attempt. Both containers were nonroot, network-none, read-only-root, capabilities dropped, no-new-privileges, with private isolated tmpfs at \`/tmp\`, \`/projects\` and \`/home/openhands/.openhands\` to avoid the image's implicit anonymous writable volumes. Each container mounted only **two fixed, public read-only files** (worker and source contract); neither shared a writable workspace, user home, Docker socket, model binary, host project or container volume with the other.

Actual Docker configuration was inspected for both, including nonroot UID, no network, read-only root, no privileges, exact tmpfs targets, exactly two read-only source binds and zero data volumes. Both containers were removed after each attempt. The backend's actual tmux server was absent after its executor closed. No user submitted a terminal command or tool action.

## Independent regression and history preservation

Final ignored validation receipt \`.state/b01m2f-f-g-final/final-validation.json\`, SHA-256 **15acf626875439c8734264f29f4c84628a866336320089dbfe44291d3ac0754f**, verified original native logs, source pins, actual /proc namespace relationships, all owned container absences, and reran complete offline test suites.

| Verification | Result |
|---|---|
| Linux complete suite | **884/884 passed**, zero skips/errors/failures |
| Windows complete suite | **845 passed + 39 explicit platform skips**, zero failures |
| New focused initialization isolation regressions | **32 passed** |
| Python source parsing | **114 AST-parsed Python files** |
| Prior ignored fixture copies | **42 directories, 323 files SHA-256 verified** |
| Native/backend/test containers | All exact owned containers removed |

A native result that identifies a separate tmux process **does not prove a secure remote command path**. The deny-only injected controller executor has no backend transport, credentials, action router or approval token. The backend was initialized and closed independently with a fixed test-only marker. No action or model calls were submitted, and no agent loop or live model was started.

## Release status and next bounded gate

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.**

The proof shows that the installed \`TerminalTool.create\` executor-injection seam can avoid a local terminal process while a real backend can start under a different UID/mount namespace. It **does not implement production isolation** or solve hostile same-UID filesystem writes, existing installed lease parser/tmp writer vulnerabilities, full AppServer lease contention or distributed fencing. The normal complete-AppServer SDK-only teardown, retained session-key revocation, saved-user plugins/hooks, per-tool approvals, cumulative all-attempt inference accounting, exact model release and compiled Canvas remain separate release blockers.

**Next SAT-B01m2f-f-h:** source-review and qualify a *deny-only, authenticated, non-executing control-plane handshake* between a controller-injected ToolExecutor and the isolated backend. The handshake must not carry user commands, trigger TerminalAction execution, expose a public listener or enable network/cloud fallback. Only after separate approval/authentication, isolated routing and auditing gates could any real action path be considered.

**No live inference, tool execution, production deployment, merge or unattended coding is authorized.**
