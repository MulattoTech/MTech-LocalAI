# SAT-B01m2f-f-e — concurrent synthetic controller/tool UID and volume isolation

## Verified boundary, not a live application release

A real, source-pinned \`StrictNativeLockConversationLease\` controller ran as **UID/GID 10001** in a disposable Linux container, holding an owned generation-one lease and a guarded-write scope. While that controller was *still alive*, a separately running **synthetic untrusted tool-role worker** ran as **UID/GID 10002** in its own container on a **different named volume**, confirmed that no controller private directory was visible, and wrote only to its own synthetic scratch volume. A subsequent separate outsider-role container, also UID 10002, deliberately mounted the controller's volume **read-only** and was denied four operations by UID DAC.

The controller remained alive throughout both tests and then received a fixed trusted stop signal, exited its guarded-write scope, released its synthetic lease and left the lock file safely in place. Both owned volumes and all three native containers were removed; all owned resources from attempts 1–5 were independently checked absent. **No actual OpenHands TerminalTool or TerminalExecutor action was executed.** The simulated tool role is a filesystem/mount identity test, not a production SDK isolation qualification.

**Production admission remains BLOCKED.** The live Satelligence stack has not adopted a separate controller/tool UID model. Two complete \`AgentServerApp\` processes, hosted networking, saved-user hooks, approvals, inference accounting and model release have not been qualified here.

Parent commit: \`0379653b42802b9fc8371f0d9841e2d70ed185a4\` (draft [PR #31](https://github.com/MulattoTech/MTech-LocalAI/pull/31)). This milestone runs in a new worktree \`C:\Tools\Dev\MTech-LocalAI-ControllerToolUID-20261120\` on \`satelligence/controller-tool-uid-20261120\`; main, earlier PRs, user Docker/Cloudflare services, MTerm-CLI, MJobs and model state remained untouched.

[Public fixed-field result](../agent-canvas/controller-tool-uid-isolation-qualification-20261120.json), SHA-256 **edac04a62e937ce00e21937d3ff973367ccb1fb09a3bd27280af59dad5c931ee**. [Operator guide](../agent-canvas/CONTROLLER-TOOL-UID-ISOLATION.md).

## Important Docker image volume finding

The installed immutable image \`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1\` declares writable \`VOLUME\` targets for \`/projects\` and \`/home/openhands/.openhands\`. Even with \`--read-only\`, Docker creates **two additional writable anonymous volumes** unless those targets are explicitly overridden.

An actual \`docker inspect\` of the owned controller demonstrated this behavior before the source-pinned fixture was corrected. The final fixture uses container-private, small tmpfs overrides at both paths and then verifies the **actual** controller \`HostConfig.Tmpfs\` and \`Mounts\` entries: **one explicitly owned controller volume, five exact public read-only file binds, zero other Docker volumes**. The controller has \`--network none\`, a read-only root, no-new-privileges, all capabilities dropped, strict nonroot UID 10001, resource limits, and no public listener. Untrusted-role commands are fixed by the same policy to UID 10002, with no controller-volume mount; the separate read-only negative role confirms DAC rejection even when its mount is deliberately supplied.

This closes the **implicit anonymous-volume problem within the test fixture only**. It is not evidence that existing/live OpenHands deployments were remounted or made safe.

## Native experiment and source identity

Final successful **native attempt 5**, fixed image and inputs:

- Controller started and Docker's *actual* user, network, readonly-root, capabilities, privileges, tmpfs overrides and exact mounts were inspected. A health request through a fixed, source-pinned Python entrypoint confirmed the real owned lease record while the controller remained running.
- The synthetic tool-role worker used UID 10002 and a different named volume; its controller-private path was absent. It created only an inert synthetic scratch marker, **without calling any installed SDK terminal tool**.
- A separate UID 10002 outsider mounted the controller volume read-only and received four verified permission denials: opening the controller directory, reading the lease, writing its lock file and creating an entry under the controller's directory.
- Controller liveness was reverified after each role, and the final approved stop marker caused clean lease release. The controller log contains source-bound \`controller-ready\` and \`controller-released\` responses.
- The controller, outsider and tool-role containers were removed; both explicitly created named volumes were removed. The final validator confirmed absence for **all five attempts**, not just the latest.
- **Zero model requests, agent runs, SDK tool actions, user terminal commands, cloud fallback or external network operations.**

Sources and SHA-256:

| Reviewed source | SHA-256 |
|---|---|
| \`satelligence/controller_tool_uid_policy.py\` | \`7eb6b28fc9e2abd44708fc2e5a29e675567707cd55c31bca2e295e1208b1d03b\` |
| \`satelligence/uid_role_worker.py\` | \`e9dd12cd6c53baf55d38a3d71f8a04d0661752ede53936a9ab177e4e2235d2a4\` |
| \`satelligence/uid-isolation-source-contract-20261120.json\` | \`caa855c059a28f96af9d88f8919ee5eeb5f9c17efae3d678f6025be6e8b59b9a\` |
| Existing strict native lock candidate (unchanged) | \`d22a98b79905e65a446da8e1d330f8ae1fd1e8022a4fb6f0ea52e2c3b7f7d3fb\` |
| Existing atomic lease candidate (unchanged) | \`2c754274c995ea569d45ed500e681cd36660ed91a1f48e63ff4bf18890c105a2\` |

The native passing attempt receipt \`.state/b01m2f-f-e-native/attempt-05.json\` is SHA-256 **c51435c4af3db6a57d9093f7f46dd411d3749b16414045709e69d1e7e8fda265**. The full independent validation receipt \`.state/b01m2f-f-e-final/final-validation.json\` is SHA-256 **ac771745ad3a6c8713a9f549566f829eb6e75f372bb62e6a54c8d2718c0399a5**.

## Refusals and correction history

Native attempts 1–3 refused and remain **distinct ignored original receipts**, with their exact newly created resources removed. The first caught a WindowsPath versus Path concrete-type bug in the host test policy. The second's Docker configuration check correctly objected to unexpected image-declared writable anonymous volumes. The third refused because the synthetic worker's own launch-policy source file had not been mounted as a hash-checked read-only input. The corrected fixture added the fifth source file, retained both tmpfs overrides and did not relax any network, UID, privilege or model/tool constraints.

**Attempt 4 passed**, using the corrected isolation, and is preserved as a separate passing historical version. **Attempt 5 passed** with a comment/source cleanup and is the sole current SHA-pinned candidate. All logs and native receipts remain ignored under \`.state\`; no private conversations, credentials or model binaries were committed.

## Independent regressions and scope

The final validator reread all native attempt receipts, fixed source hashes and exact child log hashes, verified all 15 potential named container identifiers and 10 potential named volumes absent, then reran complete offline suites.

| Verification | Final result |
|---|---|
| Linux full offline suite | **825/825 passed**, zero skips/failures/errors |
| Windows full offline suite | **786 passed, 39 explicit POSIX/platform skips** |
| Python source parsing | **110 Python files AST-parsed** |
| New focused UID/mount tests | **28 passed** |
| Historical ignored fixture copies | 37 directories, 286 files hash-verified |
| Final Linux test container | Removed |
| Main and existing development worktrees | Unchanged |

## Release decision and next gate

**application_admission=BLOCKED, ready_for_unattended_coding=false; Gate 3 unqualified.**

The controller/tool UID separation is verified for **synthetic source-pinned roles** only. It is **not integrated into the installed OpenHands \`TerminalExecutor\`, \`TerminalTool\` or a real two-process \`AgentServerApp\` deployment**. The existing source-pinned FileLock, malformed lease-record and temporary-file vulnerabilities must still be addressed in the installed app, not merely candidate source.

**Next SAT-B01m2f-f-f:** qualify the actual SDK terminal backend's process/mount namespace and UID behavior under its source-pinned initialized state without running user commands, then attempt two genuine independent \`AgentServerApp\` processes with separate controller/tool identities and trusted shared lease storage. Preserve baseline source inventories, existing no-inference/no-tool guards and exact owned cleanup. Do not infer distributed/cross-host fencing from a same-host Docker volume.

Other blockers: retained session-key revocation, real-user saved plugins/skills/hooks, per-tool approval gates, cumulative all-attempt inference accounting, ordinary SDK-only tmux cleanup, exact model-instance release, compiled Canvas, normal interpreter shutdown and public TLS/browser deployment.
