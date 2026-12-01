# SAT-B01m2f-f-d — owned controller UID boundary

The [public qualification result](trusted-lease-uid-boundary-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-TRUSTED-UID.md) document a **real three-container, shared-volume POSIX UID test**, not live application admission.

A controller UID 10001 held an owned 0700 hierarchy in a new synthetic Docker volume and successfully claimed/guarded an installed-source-bound strict native lease. A different untrusted UID 10002 was denied access, read/write, creation, rename and stat operations. A third independent container running **the same UID 10001** replaced the synthetic lock inode after the controller exited, confirming that same-UID filesystem writers remain inside the directory's trust boundary.

The earlier [strict FileLock evidence](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-STRICT-FILELOCK.md) separately shows a replacement-inode split while a lock was *still held*. This boundary test does not claim to repeat that concurrent condition.

## Native test safety

The native trial uses exactly three collision-checked containers, users 10001 / 10002 / 10001, one uniquely named Docker volume, fixed read-only public script/contract mounts and no network, no Docker socket, nonroot execution, dropped capabilities and no-new-privileges. The host orchestrator removes **only its exact newly owned volume and containers**, even after refusal. Both native attempts and their original raw logs remain in ignored \`.state\` and the final validator independently confirms removal.

The test-only policy checks root-owned sticky \`/tmp\`, each private directory at mode 0700, UID/GID, symlink-free paths and inode identity, and the installed lock file as an owned regular 0600 file. These are necessary fixture checks, **not permanent protection from path replacement** and not a production deployment policy.

## Offline regressions

From the dedicated worktree:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-TrustedDirectory-20261120'
python -B satelligence/test_trusted_lease_boundary.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```


Final results: Linux **797/797 passed**; Windows **758 passed plus 39 platform skips**. The final ignored receipt and native source hashes are in the checkpoint.

## Release decision

**application_admission=BLOCKED; ready_for_unattended_coding=false.** Do not run user tool commands under the controller's filesystem UID. No two full AgentServerApp instances, installed upstream lease repair, cross-host fencing, browser/TLS or model release are qualified.

The next bounded step is to implement and verify controller/tool UID separation before trying real two-process AgentServerApp ownership and crash tests. Model inference and SDK tool actions remain disabled.
