# SAT-B01m2d — owned tmux cleanup policy and real initialized tool map

## Verified outcome

**The genuine installed OpenHands agent initialized a two-tool map containing exactly `finish` and `terminal` inside a disposable, network-disabled, CPU-only container.** The test called the SDK's real lazy initializer without submitting a user message or agent run. It then used a separately source-pinned, ownership-checked cleanup module to close that agent's tmux pool and verify zero remaining tmux/shell processes and sockets.

This result qualifies the **fresh, synthetic, isolated configuration only**. The SDK's normal `close()` remains insufficient by itself; the pass required explicit owner-checked recovery. No live Satelligence runtime or existing user profile was modified. Live application admission is **BLOCKED**, Gate 3 is unqualified, and `ready_for_unattended_coding=false`.

Published parent: `ceeccea313a1e02cc173db2e497953bec3fe5392` ([draft PR #20](https://github.com/MulattoTech/MTech-LocalAI/pull/20), SAT-B01m2c). Dedicated Windows worktree: `C:\Tools\Dev\MTech-LocalAI-ToolMap-20261120`, branch `satelligence/owned-terminal-toolmap-20261120`.

[Fixed-field public result](../agent-canvas/owned-terminal-toolmap-qualification-20261120.json) SHA-256 `f10ae6d3f874a46f63986096f438dc261149c00e10c930525080ab2738d0186d`. The [operator guide](../agent-canvas/OWNED-TERMINAL-TOOLMAP.md) documents the separate boundaries. Raw receipts, native logs, copied public installed sources and test input stages remain ignored under `.state`.

## Real native evidence

| Isolated native attempt | Actual observation | Cleanup |
|---|---|---|
| SAT-B01m2d cleanup, attempt 1 | Real pinned tmux-backed `TerminalExecutor` initialized. The reusable `owned_tmux_cleanup.py` policy captured the exact owned pool and performed SDK close, exact owned `Server.kill()`, bounded child reaping and stale-socket cleanup | Passed; zero remaining processes/sockets, container removed |
| SAT-B01m2d tool map, attempt 1 | Genuine `LocalConversation._ensure_agent_ready()` initialized an agent with one configured terminal tool and the default Finish tool, then returned exactly `finish` and `terminal` from `agent.tools_map` | Passed; reused same cleanup policy; SDK conversation closed, container removed |

The second trial executed genuine user/project ambient plugin and file-agent discovery once each against fresh owned HOME/workspace. Their results were empty; nonempty real-user ambient plugins and hooks are **not** qualified. The source-verified agent policy had `AlwaysConfirm`, no selected saved agent profile, no explicit plugins or hooks, no MCP servers, no user/project/public skill loading and no preloaded memory. The lazy initializer was invoked **directly**, not by `send_message`. No user `MessageEvent` was emitted. The system prompt may be constructed internally; no prompt contents, credentials or model responses are published.

Both native trials reported **zero user messages, zero agent runs, zero SDK tool actions, zero model requests, zero unexpected audited process/network effects, and exact owned-container removal**.

The reusable cleanup source is SHA-256 `1bdc70f7725d2054d90283b390e11dcd50bddce5e69c7ee4a06f9435cb6cacd4`, and the first native result verifies that same exact module hash. The actual tool-map source SHA-256 is recorded in the public result and independently matched to its passing native receipt. The pinned image, previous eight-file first-message contract, ten-file terminal contract and installed tmux binary are unchanged.

## Cleanup policy: strictly fixture-owned

`satelligence/owned_tmux_cleanup.py` is **not a general-purpose host cleanup tool**. It accepts only the fixture path `/tmp/b01d-owned`, the synthetic UID/GID `10001`, exact HOME/TMUX_TMPDIR settings, pinned libtmux/terminal/pool Python sources and a dedicated read-only, network-none Docker container. It refuses visibility of a host Docker socket or unrelated MTerm workspace.

Before taking action, the policy verifies the actual `TerminalExecutor` and `TmuxPanePool` class/source identities, a fresh initialized pool with no agent panes checked out, the unique `openhands-<32-hex>` server socket name, secure directory mode/owner, and the exact socket device/inode/UID. It calls SDK `close()` and a single owned `Server.kill()`, then waits within fixed limits for zero tmux/shell processes, including zombies. Only if the server is gone may it unlink the **same exact stale Unix socket** using a directory file descriptor, no-follow flags and a fresh inode/owner check. It never removes directories, performs a wildcard kill, or acts on host/shares/user sockets.

If SDK close fails, the owned recovery is still attempted where safe, but the result **refuses** rather than falsely reporting a normal close pass. A failed server kill, changed source/identity, changed socket inode, inaccessible process state or still-live process also refuses. In all cases the owned Docker container is the final isolation boundary.

This policy is currently **fixture-scoped** and is **not deployed or integrated into the live Canvas runtime**. It does not establish complete operating-system side-effect attestation or qualify normal SDK-only cleanup.

## Validation and preservation

Final ignored validation receipt: `.state/b01m2d-final/final-validation.json`, SHA-256 `d0df153001d59dbe00c30d1f72671937b05c4218705490c42a3d8a78e6ce4648`. It reverified both successful native receipts, their raw-log and tested-source hashes, earlier public source contracts, blocked/readiness flags and source integrity across the full regression suites.

| Check | Result |
|---|---|
| Linux complete offline suite | **572/572 passed**, no skips, failures or errors |
| Windows complete offline suite | **554 passed + 18 explicit platform skips** out of 572; no failures/errors |
| Python syntax | 82 Python files AST-parsed |
| Cleanup policy focused tests | 21 executed; Windows 2 platform-specific skips, no failures |
| Tool-map focused tests | 10 passed, no skips |
| Actual native attempts | 2 passing owned/container-cleaned results |
| Existing native and user state | Original checkouts, private state, model residency, desktop shortcuts and deployment left unchanged |

The original parent acceptance ledger has 47 entries, preserved unchanged. The source-only and native tests are not proof of frontend/browser behavior, compiled Canvas, ordinary interpreter exit or the user's current loaded-model status (which was **not queried**).

## Remaining gates and next work

**SAT-B01m2e** is the next bounded milestone: qualify the real agent-server `EventService.send_message(run=False)` path and first user-message persistence in separately owned no-network state, with the now observed two-tool initialization and exact cleanup, **without calling `run=True`, executing tools or submitting inference**.

Other blockers remain: nonempty installed real-user plugin/skill/hook behavior, long-lived cookie/session-key revocation, cumulative all-attempt inference accounting, individual tool approvals, interruption/recovery, normal SDK/interpreter shutdown, exact model-instance release, compiled Canvas and Gate 3. The passing two-tool readback does **not** mean Satelligence is ready for autonomous coding.
