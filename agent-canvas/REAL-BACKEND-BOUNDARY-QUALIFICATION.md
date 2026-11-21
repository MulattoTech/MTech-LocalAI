# SAT-B01m2f-f-g — real terminal/backend initialization boundary

The [public result](real-backend-initialization-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-REAL-BACKEND-BOUNDARY.md) describe an **initialization-only real OpenHands TerminalTool and TerminalExecutor isolation experiment**.

A controller container (UID10001) called the installed \`TerminalTool.create\` using an injected \`ToolExecutor\` subclass whose __call__ raises PermissionError. It spawned **no local tmux process**. Separately, a backend container (UID10002) initialized the genuine TerminalExecutor/TmuxPanePool and one idle tmux server. An independent test verified that the controller and backend had different mount namespaces, and that the tmux server shared only the backend UID/namespace. No TerminalAction, user shell command, tool execution or model request occurred.

This is a potential *design seam*, not a remote execution implementation. There is **no IPC or control transport** between these containers. The controller executor is deny-only, and the backend stops only through a fixed test fixture marker.

## Reproduction and isolation

The current native evidence is from attempt 2, with the twelve-source contract. Attempt 1 also passed with the initial narrower manifest; both original receipts and raw logs remain under ignored \`.state/b01m2f-f-g-native\`. Each source is pinned to the immutable OpenHands image; no live service, private conversation, model binary or user project directory was mounted.

Both disposable containers used nonroot distinct UID/GID, no network, read-only root, no-new-privileges, dropped capabilities, private tmpfs workspace and exact fixed public read-only inputs. The original image's implicit writable VOLUME targets were overridden with private tmpfs. The owned real backend was closed and the tmux server exited; all four native containers across two attempts were removed.

Run source-only regressions in the isolated worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-RealBackendBoundary-20261120'
python -B satelligence/test_isolated_terminal_initializer.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```


Final validation: Linux **884/884 passed**; Windows **845 passed + 39 explicit platform skips**; **32 focused tests**, **114 Python sources AST-parsed**. The exact source, receipt and log hashes are in the checkpoint.

## Gate

**application_admission=BLOCKED; ready_for_unattended_coding=false.** This does not qualify real remote TerminalAction handling, approval controls, a live controller tool split, two full AgentServerApp instances or production lease hardening. The next step is a strictly **non-executing, authenticated control-plane handshake** design/test, still without user shell commands or model requests.
