# SAT-B01m2f-f-e — concurrent synthetic controller/tool UID isolation

The [public fixed-field result](controller-tool-uid-isolation-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-CONTROLLER-TOOL-UID.md) record a **source-pinned three-role Docker test**.

One controller container ran as UID/GID 10001 and held an actual strict-native synthetic lease. While it was alive, a *synthetic* untrusted tool-role container ran as UID/GID 10002 with a different named volume and no access to controller state. A third UID 10002 container deliberately mounted the controller volume read-only and was denied four lease and directory operations. The controller then released its lease and exited cleanly. All named containers and volumes were removed.

**This does not call an OpenHands TerminalTool, TerminalExecutor, LLM or agent step.** It qualifies the declared role/mount boundary in this owned fixture, not production tool isolation.

## Image-declared volume precautions

The installed image declares VOLUME targets \`/projects\` and \`/home/openhands/.openhands\`. A read-only root alone does **not** disable automatic writable anonymous volumes. The test launch policy explicitly overrides both paths with limited, container-private tmpfs and verifies the controller has exactly **one** intended named data volume plus **five** read-only, pinned public source-file mounts.

The tool role receives **only its own named volume**. The separate outsider negative test mounts the controller volume read-only intentionally to prove different-UID permission denial. Do not confuse that negative test with the normal tool-role launch policy.

## Evidence and repeatable offline checks

Passing native attempt 5, earlier passing variant 4, refused attempts 1–3, all raw logs and the final Windows/Linux validation receipt are ignored under \`.state\` in the dedicated worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-ControllerToolUID-20261120'
python -B satelligence/test_controller_tool_uid_policy.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```


Final results: Linux **825/825 passed**; Windows **786 passed plus 39 explicit platform skips**. Source and native receipt hashes are recorded in the checkpoint. Native tests and previous attempts removed all exact owned containers and volumes.

## Decision

**application_admission=BLOCKED, ready_for_unattended_coding=false.** Separate filesystem UIDs and mount namespaces for the simulated roles are necessary but insufficient to qualify actual SDK tool subprocesses, two running full AppServer instances, upstream malformed-file fixes or hostile same-UID/cross-host fencing.

The next bounded milestone must verify the real installed SDK terminal architecture under source-pinned controls, before any actual user tool is allowed to execute. No production deployment, model request or unattended coding was authorized.
