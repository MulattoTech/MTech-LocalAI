# SAT-B01m2b — isolated ambient discovery and terminal-constructor boundaries

This milestone advances the prior [first-message entry trap](FIRST-MESSAGE-ENTRY-BOUNDARY.md) through **real installed SDK** ambient plugin discovery, file-agent registration and configured terminal-tool resolution. It uses three deliberately separate, owned CPU-only native probes that stop before unqualified effects. The [public result](ambient-tool-boundary-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-AMBIENT-TOOL.md) record actual evidence and explicit limits.

The stage sequence is:

1. **Ambient discovery:** invokes actual `load_available_plugins` against a fresh private HOME/workspace and checks an empty actual result; stops before file-agent registration.
2. **File-agent discovery:** executes real ambient discovery and `register_file_agents`; checks no registered agents in that fresh state; stops before `AgentBase._initialize`.
3. **Terminal constructor entry:** executes the above plus actual `AgentBase._initialize`, until the configured terminal tool invokes the exact pinned `TerminalExecutor.__init__`. The sentinel stops before a tmux/subprocess-backed terminal session can start.

Successful stage three is **not** a successful terminal initializer or final tool map. No SDK tool action, initial-message event, model inference or agent run occurs. The injected sentinels are restored in `finally`, and each actual `LocalConversation.close()` and owned-container removal must be confirmed.

## Local offline regression

Run from the dedicated checkout, without a local model:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-ToolInit-20261120'
python -B satelligence/test_ambient_tool_boundaries.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

The reproducible native runners and raw receipts are kept in ignored `.state/b01m2b*` folders. They accept only fixed public-source input files, a pinned existing Docker image, new collision-checked owned container names, and the same no-network/read-only/nonprivileged limits as the prior qualifier. They must not be repurposed to launch the live Canvas deployment, an agent run or a model request.

Final suites: Linux **519/519 passed**; Windows **504 passed and 15 platform-specific skips**. No production source or persistent user state is changed. All seven added installed-source fingerprints are listed in [the review manifest](../satelligence/ambient-tool-source-pins-20261120.json).

## Operator decision

**Application admission remains BLOCKED.** The empty plugin/agent result is specific to fresh test state, not proof that installed real-user profiles have no ambient capabilities. Terminal initialization can create a shell process; this milestone intentionally refuses it. Before moving further, separately qualify the terminal backend's exact process, resource, cleanup and tool-map semantics, then server-level `run=False`, cumulative accounting, approvals and model release. The long-lived cookie/credential-revocation limitation remains unresolved.
