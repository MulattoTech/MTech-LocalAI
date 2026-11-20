# SAT-B01m2f-f-f — real installed terminal initialization UID/mount observation

## Result and exact scope

The **actual pinned OpenHands \`TerminalTool.create\` method**, its actual \`TerminalExecutor\` and real \`TmuxPanePool\` were initialized in a fresh network-disabled, nonroot, read-only Linux container with only a synthetic conversation-state *interface* pointing at an owned private workspace. The test supplied \`username=None\` and \`terminal_type="tmux"\`, and **did not invoke any \`TerminalAction\`, executor execution method, user shell command, agent step or model request**.

A genuine tmux server was initialized. An independent read of the test controller's and server process's \`/proc/[pid]/status\` and mount namespace showed **the same UID 10001/GID 10001 and the same mount namespace** for the controller and backend server. The pool had no command panes created. The installed \`TerminalExecutor.close()\` removed the only owned tmux server in this narrowly controlled fixture; this does not qualify ordinary shutdown of a complete running AgentServerApp or its other shared sessions.

**Security implication:** The installed default terminal initialization path does **not** provide the separate untrusted-tool UID and mount namespace previously demonstrated with the *synthetic* worker in SAT-B01m2f-f-e. That prior test is not evidence of actual SDK terminal isolation. Tool-process isolation is therefore an **unresolved production admission requirement**.

This observation is specific to \`username=None\`, a single initialized tool and the pinned image. The installed tmux backend also contains a special \`su\` branch when \`username\` is explicitly root or openhands; **that branch was not exercised or qualified**. The test did not create a complete \`ConversationState\`, start two real AgentServerApp instances or execute any user command.

Parent SHA \`23ee53107d2f52c1288ae1071c6d2ea4bc857c66\` (draft [PR #32](https://github.com/MulattoTech/MTech-LocalAI/pull/32)). Dedicated worktree \`C:\Tools\Dev\MTech-LocalAI-ActualTerminalUID-20261120\`, branch \`satelligence/actual-terminal-uid-20261120\`. Main, previous worktrees, user services, current LM Studio instance, GPU models, Cloudflare and other repositories untouched.

[Sanitized public result](../agent-canvas/actual-terminal-uid-qualification-20261120.json), SHA-256 **3377de6fe87d7d79d9052fe109b6be714288dce79450c4513c54a9265bb04284**. [Operator guide](../agent-canvas/ACTUAL-TERMINAL-UID-QUALIFICATION.md).

## Actual initialized runtime evidence

- The true \`TerminalTool.create()\` validated an owned working directory and built \`TerminalExecutor\` in the calling process using the synthetic \`conv_state.workspace.working_dir\` and \`env_observation_persistence_dir\` fields.
- Forced \`terminal_type="tmux"\` triggered the installed tmux pane-pool backend, which created one real tmux server/session using the caller's environment. **No command pane was checked out** and no user TerminalAction was created or executed.
- The actual controller and tmux server process were inspected through \`/proc\`; both reported effective/real UID 10001 and GID 10001. Their mount namespace identifiers matched, proving the backend had not entered a separate per-tool mount namespace.
- The tool was closed via its real executor; after closing, the owned server PID was absent in the fixture. A test-only exact-owned libtmux \`cmd("kill-server")\` recovery remains in the failure \`finally\` branch but was not needed to count the passing close. This test does **not** prove global SDK-only cleanup in an app with multiple sessions.
- The entire disposable container was removed. No real user input, model inference, SDK tool action, host project mount, Docker socket, public listener or external network was allowed.

**Native passing attempt 3**, result \`REAL_TERMINAL_TOOL_INITIALIZATION_SHARES_CONTROLLER_UID_AND_MOUNT_NAMESPACE\`. Passing probe source SHA-256 **b0cf1dd716c3ff9ad5eeb3b3529ed4e594bc2c93c844db1bba9089803b257cc7**, passing native receipt SHA-256 **35ae0ed4dd9a11d147d16fdd04bd4c35f76f5957229ade41a045187792272400**. Raw native log is ignored and hash checked.

## Source contracts and negative history

The same immutable image \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\` was inspected via \`docker create\` **without starting** the source-extraction container, then the exact installed files were copied/hash verified. The original ten-file terminal contract SHA-256 **1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9** is unchanged. The new [fixed terminal UID manifest](terminal-uid-source-contract-20261120.json), SHA-256 **8c69e3a7a79996db638701fea7910673a607e95a4f656ecd2f51ca3e18fda6b2**, pins all ten source bytes, the native probe, image ID and no-model/no-tool admission policy.

Source locations include installed \`openhands/tools/terminal/definition.py\`, \`impl.py\`, \`terminal/terminal/factory.py\`, \`tmux_pane_pool.py\`, \`tmux_terminal.py\`, \`subprocess_terminal.py\`, and SDK tool initialization/agent sources.

The native attempts were **retained in order**, without relabeling negative results:

| Attempt | Outcome |
|---|---|
| 1 | **Timed out** with no qualification receipt; owned container removed |
| 2 | Reached true TerminalTool creation and process inspection, but **refused** because the test attempted a deprecated libtmux cleanup method; container removed |
| 3 | **Passed** actual initialization, UID/mount observation, no-action checks and owned server cleanup; container removed |

Attempt 1 timeout and attempt 2 \`DeprecatedError\` both remain in ignored \`.state\` raw receipts/logs. The test never disabled a source, model, network, user-action or cleanup gate to reclassify them as successes.

## Independent offline verification

Final ignored validator receipt \`.state/b01m2f-f-f-final/final-validation.json\`, SHA-256 **ddec5cd89ca807cb115d8ead2454cc821db38ca64d03f88d6e2be44ebe898e40**. It independently verified all ten original installed source hashes, native log/receipt hashes, refused attempts, test-only cleanup, and complete offline regressions.

| Verification | Final result |
|---|---|
| Linux | **852/852 passed**, zero skips/errors/failures |
| Windows | **813 passed + 39 explicit platform skips**, zero errors/failures |
| New focused tests | **27/27 passed** |
| Python syntax | **112 Python files AST-parsed** |
| Prior ignored fixture material | 39 directories / 302 files hash-verified |
| Native and final test containers | Removed |

## Admission gate and next milestone

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.**

The real installed default terminal path **shares** the controller's UID and mount namespace. A trusted, separate tool execution identity must be implemented and tested in the actual initialized SDK backend, not merely simulated in Docker. Also unresolved: installed malformed lease parser/temp writer, hostile same-UID and distributed lock safety, two independent full AppServer instances, retained session-key revocation, per-action approvals, cumulative all-attempt inference accounting, nonempty live-user plugins/hooks, ordinary full-app SDK-only tmux shutdown, normal interpreter teardown, exact model-instance release and compiled Canvas/browser/proxy qualification.

**Next SAT-B01m2f-f-g:** design and source-review a real tool/backend process isolation boundary using a dedicated untrusted UID and mount namespace; qualify it under installed TerminalTool initialization without executing user actions, before returning to the two-instance full application lease gate.

**No live inference, model loading, SDK tool actions, production deployment or unattended coding authorized.**
