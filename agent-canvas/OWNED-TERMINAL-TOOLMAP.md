# SAT-B01m2d — reusable owned terminal cleanup and genuine tool-map readback

This milestone replaces the earlier **one-off synthetic tmux recovery** with a source-pinned cleanup module and verifies the actual two-tool map produced by the installed SDK's lazy initializer. See the [public result](owned-terminal-toolmap-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-OWNED-TOOLMAP.md).

## What the native tests did

The first native trial initialized an actual pinned terminal pool, captured the exact owned server/socket identity, and invoked `owned_tmux_cleanup.close_owned_pool`. It returned zero tmux/shell processes and zero residual sockets. The second test built one real `LocalConversation` and called `_ensure_agent_ready()` directly, then read `agent.tools_map` without executing any tool or sending a user message.

Its effective tool names were **`finish` and `terminal`**, both with expected installed classes. Ambient plugin/file-agent discovery in the *empty fixture* returned no entries. Cleanup was repeated with the reusable policy, followed by SDK conversation close.

These results do not qualify message acceptance, real-user ambient plugins, an interactive terminal action, the normal SDK-only shutdown, or any model request.

## Isolation and cleanup rules

Native runners and raw evidence live in ignored `.state/b01m2d-native` and `.state/b01m2d-toolmap` within the dedicated worktree. They accept only fixed, hash-pinned public inputs on a read-only mount. Their separately named disposable containers use network `none`, nonroot UID/GID 10001, read-only root, fresh tmpfs HOME/state, dropped capabilities, no-new-privileges, 2 CPUs, 3 GiB RAM, 128 PIDs and Docker `--init` for child reaping.

The cleanup policy works only under the synthetic `/tmp/b01d-owned` root. It refuses wrong server identity, UID, path, inode, symlink, source hash or live process. Do **not** reuse it to clean any host/shared tmux session or another application. It is not installed into the live Satelligence deployment.

## Offline validation

From the dedicated checkout:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-ToolMap-20261120'
python -B satelligence/test_owned_tmux_cleanup.py -q
python -B satelligence/test_owned_toolmap_probe.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Final verification: Linux **572/572 passed**; Windows **554 passed and 18 platform skips**; 82 Python source files parsed. The exact final validation receipt and source hashes are recorded in the checkpoint. A passing unit suite cannot replace the native source- and container-bound evidence.

## Decision

**Application admission is still BLOCKED.** No first user message, SDK tool action, agent run, model inference or live deployment was enabled. The next bounded gate is the real server-level `run=False` message workflow; subsequent gates include approvals, all-attempt accounting, normal SDK/interpreter shutdown, model release, compiled Canvas and unattended readiness.
