# SAT-B01m2b — genuine discovery and terminal-constructor boundary

## Outcome

**Three consecutive, source-pinned installed-SDK boundaries were exercised successfully in separately owned disposable CPU-only containers.** The real SDK's ambient plugin discovery returned no plugins in a fresh HOME/workspace; its file-agent registration returned no user/project agents; its configured terminal tool resolved far enough to call `TerminalExecutor.__init__` exactly once. At that last boundary, a test-only sentinel deliberately stopped before tmux or any subprocess-backed terminal session could start.

**This does not qualify the final initialized tool map, successful first-message persistence, an agent run, or live inference.** Application admission remains `BLOCKED`; full SAT-B01, Gate 3 and unattended coding remain unqualified.

This slice is based on `222b7d66c5451d9d1276d072b1170f268fe96d2d` ([SAT-B01m2a draft PR #18](https://github.com/MulattoTech/MTech-LocalAI/pull/18)). Dedicated Windows checkout: `C:\Tools\Dev\MTech-LocalAI-ToolInit-20261120`, branch `satelligence/ambient-tool-init-20261120`. Main and the earlier worktrees are not edited.

[Fixed-field public result](../agent-canvas/ambient-tool-boundary-qualification-20261120.json) SHA-256 `65ce5a2af555425ead5cc35b00ac4026f8fa8381b369a2fb3f20c81c5575752e`. The [operator guide](../agent-canvas/AMBIENT-TOOL-BOUNDARY.md) explains the stages and the restrictions. The original raw logs and receipts remain ignored under `.state`.

## Native observations

| Stage | Native receipt | Actual behavior | Explicit stop |
|---|---|---|---|
| SAT-B01m2b-a — ambient | `.state/b01m2b/attempt-03.json` | One call to real `load_available_plugins`; returned empty; zero wrapper errors | `_register_file_based_agents` before file-agent lookup |
| SAT-B01m2b-b — file agents | `.state/b01m2b-files/attempt-01.json` | Real ambient discovery plus one real `register_file_agents` call; returned empty | `AgentBase._initialize` before tool resolution |
| SAT-B01m2b-c — terminal entry | `.state/b01m2b-terminal/attempt-01.json` | Real ambient discovery and file-agent registration, then real `AgentBase._initialize` and configured terminal-tool resolution | `TerminalExecutor.__init__` before backend initialization |

All three native receipts report the exact expected one-shot call, cleanup confirmed, zero unexpected audited process/network effects, zero SDK tool *actions*, zero model requests, and no persisted first user message. The explicit sentinel is restored before `LocalConversation.close()` is confirmed. The owned Docker container for each attempt was absent after execution.

The first ambient trial failed before loading its intended entry file because the private test driver retained the older filename; the second was blocked after an overly strict path-type assertion was caught by the SDK's best-effort discovery layer. Both are preserved as failed/blocked attempts, not successes. The third corrected ambient attempt added a latched error counter to prevent any swallowed discovery exception from qualifying. The file-agent and terminal-boundary trials passed on their first native attempts.

The *observed empty plugin/agent sets* are scoped to the new, empty owned HOME, persistence and workspace. They do not assert all plugins/agents are disabled in the user's existing deployment, nor that the SDK's best-effort discovery is immune to every failure.

## Sources, effects and limits

All native runs use the existing pinned image `sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`. A stopped, never-started source-extraction container was used to copy public installed-package sources, then removed. The seven additional selected public sources total **136,592 bytes** and were matched to exact SHA-256 values: plugin discovery/installed management, skills, subagent registry/loader, terminal definition, and terminal executor. See [the public source-pins ledger](../satelligence/ambient-tool-source-pins-20261120.json), SHA-256 `cebf229841b2e645394ed6f9e2c5e9f304b7aa6c765abceaea2b672191abdca5`. The probes independently check the exact source hashes they actually use; the ledger is a review manifest, not an additional runtime enforcement mechanism. The prior eight-file contract and the earlier exact urllib3 IPv6-helper pin remain in force.

Each owned native container has network `none`, a read-only root and read-only three-public-file input mount, no Docker socket or host workspace, numeric user `10001:10001`, dropped capabilities, no-new-privileges, 2 CPUs, 3 GiB memory, 128-PID ceiling, and private `/tmp` tmpfs. A pinned single `urllib3._has_ipv6` loopback `("::1",0)` capability bind is admitted with observed socket closure; all other process/network effects remain denied. The harness creates only fresh owned home, workspace and persistence directories. Python audit guards are cooperative diagnostics layered on the Docker boundary—not full OS-side effect attestation.

The terminal source identifies an important future dependency: `TerminalExecutor.__init__` calls `_initialize_pool()` when tmux is available or initializes a subprocess session otherwise. That can start a shell process even before any agent command is sent. The third probe stops **before** that constructor runs. It cannot establish the existence or identity of a final terminal/Finish tool map or successful terminal cleanup.

## Independent regression evidence

Retained final cross-platform validation receipt: `.state/b01m2b-final/final-validation.json`, SHA-256 `9fa99728373fe3e40affa4f4d90522323cc90fcfa8eb21fdbafa390b7ea24292`. The validation script rechecks each native receipt's source SHA and raw-log SHA, all seven new public source pins, the earlier eight source pins, and the blocked/readiness flags before running the complete offline suites.

| Validation | Observed result |
|---|---|
| Windows full Python offline tests | 519 cases: 504 passed, 15 platform-specific skips, no failures/errors |
| Linux full Python offline tests | 519/519 passed, no skips/failures/errors |
| Python syntax | 74 Python source/test files AST-parsed |
| Additional public source fingerprints | 7/7 matched (plus 8/8 previous pins) |
| Native success stages | 3/3 retained result/cleanup/source hashes matched |
| Linux test isolation | New CPU-only, no-network, read-only, nonroot container; exact owned name removed |

All three new source probes and the new regression test file stayed byte-identical across final validation. The older failed/blocked ambient attempts remain separately stored. The new Linux test container was removed; no original named container or existing desktop deployment was restarted, unloaded, or reconfigured. Actual local-model residency was **not queried**. The existing SAT-B01l long-lived cookie/retained-session-key limitation is unchanged.

## Unqualified gates and next action

The next task is **SAT-B01m2c — controlled terminal backend construction and effective tool-map readback**. Its prerequisite is an exact source/argv/resource and lifecycle contract for the terminal backend's process initialization, with a bounded owned process name, approved working directory, no command execution, and proven cleanup. Only afterward may the real `agent.tools_map` be inspected. This source-level checkpoint must not be substituted for terminal backend qualification.

Still pending: actual first-message persistence; server `EventService.send_message(run=False)`; plugin and hook behavior in a nonempty policy-controlled resource set; per-action approvals; cumulative all-attempt inference accounting; exact-instance abort/model release; ordinary SDK/interpreter shutdown; compiled Canvas application; full SAT-B01 and Gate 3.

**No model request, tool action, agent run, live deployment or unattended release was authorized or performed by this slice.**
