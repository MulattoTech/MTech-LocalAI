# SAT-B01m2c — isolated terminal backend and owned recovery

The [public qualification result](terminal-backend-owned-lifecycle-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-TERMINAL-BACKEND.md) describe two different native bounds.

The **pre-session** test calls the real installed terminal constructor, permits a hash-pinned `tmux -V` capability probe, and traps exactly before `TmuxPanePool._new_owned_session`. It creates no tmux server or shell.

The **owned pool** test advances through a real terminal constructor and tmux session in a new disposable, network-none container. No agent terminal action, arbitrary shell command, LLM call or first-message submission occurs. tmux creates its *own default shell window* as part of initialization; that window and server belong only to the synthetic container. Python's subprocess and POSIX-spawn audit hooks allow only the reviewed tmux command family. This guard is layered on top of the nonroot, read-only, capability-dropped Docker boundary.

## Cleanup must not be misrepresented

The pinned SDK's `close()` kills the session but did **not** remove the whole tmux server/socket in this trial. It was **not** a complete SDK cleanup pass. The final owned fixture required a separately source-verified `Server.kill()`, Docker `--init` to reap the exited daemon, and the removal of exactly one owned stale Unix socket after no live tmux/shell process remained. The socket path, ownership, mode, link count and original server identity were verified; no broad deletion was used.

A passing owned-container run establishes that this **explicit recovery** succeeded inside the fixture, not that an unmodified production terminal or shared server can be cleaned the same way. Do not run the cleanup procedure against a non-owned socket, another UID, a shared TMUX_TMPDIR, or any live user session.

## Reproduce offline regressions

From the dedicated new checkout, without a model:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-TerminalBackend-20261120'
python -B satelligence/test_terminal_backend_lifecycle.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Expected final evidence: 541/541 Linux tests passed; Windows 525 passes and 16 explicit platform-specific skips. The bounded native drivers, their exact public inputs and raw receipts remain ignored under `.state/b01m2c-*`. Their existing receipts are independently verified by the final offline validation script; re-executing a native probe requires a new unique owned container name and a separate recorded attempt. Do not use these scripts as deployment launchers.

## Decision

**Application admission stays BLOCKED.** The effective initialized agent tool map has not been checked. No first user message was persisted, no model request or tool action occurred, and normal interpreter/SDK shutdown, session revocation, live approvals/accounting, exact model release and compiled Canvas remain unqualified. The next step is a separately tested owned-cleanup wrapper and then a genuine tool-map readback, not live autonomous coding.
