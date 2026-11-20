# SAT-B01m2f-f-f — actual OpenHands terminal UID and mount check

The [fixed-field qualification](actual-terminal-uid-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-ACTUAL-TERMINAL-UID.md) contain a native observation of the installed \`TerminalTool.create\`, its real \`TerminalExecutor\`, and \`TmuxPanePool\`.

**Observed in one source-pinned, owned Linux container:** controller and real tmux server both had UID 10001/GID 10001 and the same mount namespace. \`TerminalExecutor\` did not supply an automatic separate sandbox for the actual terminal backend in the tested \`username=None\` configuration. The source has explicit username-dependent behavior that was **not** tested; the result is not a general claim about every configuration.

No \`TerminalAction\` or user shell command was submitted. Pool initialization created one idle tmux session with zero command panes checked out. Actual executor close removed the owned server in this fixture, but ordinary multi-session AgentServerApp SDK shutdown is still a separate release gate.

## Test isolation

The fixed script was mounted read-only into a newly owned container with \`--network none\`, nonroot UID/GID 10001, a read-only root, dropped capabilities, no-new-privileges, private tmpfs for workspace and image-declared volumes, resource limits and no host Docker socket. Ten exact installed OpenHands terminal/SDK source files were pinned by hashes. Source extraction used a container that was **created, never started**, and removed afterward.

The first native attempt timed out, the second refused during deprecated cleanup, and **attempt 3 passed**. All native containers were removed, and the earlier failed receipts remain ignored.

Offline verification from the separate worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-ActualTerminalUID-20261120'
python -B satelligence/test_terminal_uid_initialization.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```


Final checks: **852/852 Linux tests passed**, **813 Windows passed + 39 platform-specific skips**, 27 focused tests and 112 Python files parsed.

## Deployment decision

**Not a live tool sandbox. application_admission=BLOCKED.** The previous synthetic separate-UID tool worker from SAT-B01m2f-f-e does not describe the actual installed OpenHands terminal backend. Before any tool action or two-AppServer runtime test, an explicit separate process/mount/UID boundary must be integrated and verified within the real SDK tool architecture.

No live model, user terminal command, tool execution, cloud fallback or production deployment was approved.
