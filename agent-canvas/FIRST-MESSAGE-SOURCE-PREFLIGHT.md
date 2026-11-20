# SAT-B01m slice 1 — first-message source preflight

This is a **read-only source-verification tool**, not a first-message launcher or an initialized-tool test. Its only successful outcome is a reproducible call-path review and an explicit refusal to promote the runtime into unattended readiness.

## What the source audit established

For the installed regular OpenHands agent, `LocalConversation.send_message` initializes the agent before saving its first user event, even when the API caller sets `run=False`. Initialization can discover user/project plugins, skills, file-based agents and hooks, then resolve terminal/default tools and runtime MCP tools. `run=True` introduces the further agent-step/inference boundary. The exact installed-source files, structural call locations and source hashes are in the [public review JSON](first-message-source-preflight-20261120.json) and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-SOURCE.md).

**Do not use `send_message(run=False)` as an isolation bypass.** That API flag postpones the agent run; it does not guarantee the absence of plugin hooks or tool construction.

## Reproduce the CPU-only review

The operator must first copy the eight **public installed source files** named in [the fixed manifest](../satelligence/first-message-source-contract-20261120.json) from the **exact pinned local Docker image** into the ignored `.state/b01m-source-inspection` directory. This can be done with a separately named source-only container created by `docker create` and queried by `docker cp` without starting it; remove that owned container afterward. Do not mount or copy any private settings, model data, credentials or conversation state. The checker does not perform this acquisition or auto-download dependencies.

From the separate development checkout:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-FirstMessage-20261120'
python -B satelligence/first_message_preflight.py --json
python -B satelligence/test_first_message_preflight.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

The preflight accepts only `--json` and exactly the hard-pinned source inputs. Source data stays in ignored `.state`; the public report contains only fixed nonsecret findings and hashes. An exit code of 0 qualifies the **source review**, not Canvas startup, initialized tools, a first message, model inference or safe unattended work.

## Recorded validation

Eight source hashes verified, seven structural stages passed, all 478 Linux offline tests passed, and Windows recorded 464 passes and 14 platform-specific skips out of 478 tests. The Linux container was network-disabled, read-only, nonroot and removed. The detailed hash-bound evidence remains ignored locally; only a sanitized fixed-field report and checkpoint are committed.

**Runtime admission remains BLOCKED.** Next: create a separately owned, guarded no-inference initial-message tool-map trial, with safe ambient-resource discovery, constrained effects and proven cleanup. An actual run, model requests, per-action approvals, cumulative budgets and model release remain later gates. The SAT-B01l cookie-revocation limitation also remains open.
