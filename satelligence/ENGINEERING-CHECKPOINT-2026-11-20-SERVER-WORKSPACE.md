# SAT-B01k — owned server workspace qualification

## Outcome and scope

**The real installed `ConversationService` created and explicitly closed one new conversation without a message, agent run or model request. Application admission remains BLOCKED.** The first guarded native trial passed on November 20, 2026, from **06:25:27 to 06:26:02 CST (America/Chicago)**. Receipt timestamps retain UTC precision: `12:25:27.154543–12:26:02.927349+00:00`. The host reported **35.781 seconds** and `SERVER_FACTORY_NO_MESSAGE_QUALIFIED`; the shared in-container probe reported 33,966.925 milliseconds. Both the owned container and staged input-directory cleanup were confirmed.

The [public native receipt](../agent-canvas/server-workspace-qualification-20261120.json) is 144,452 bytes, SHA-256 `a55c7368b7608203346c2554d4015fce222442524ccf1576b979c90699c85640`. Its actual probe stream was 95,014 bytes, within the 128 KiB limit. The [operator guide](../agent-canvas/SERVER-WORKSPACE-QUALIFICATION.md) explains the command and qualification boundaries.

This resolves the workspace prerequisite that prevented the [B01j probe](ENGINEERING-CHECKPOINT-2026-11-20-INSTALLED-RUNTIME.md) from exercising the service factory. It does not qualify the FastAPI application, HTTP authentication, initialized agent tools, first-message behavior, inference or unattended operation. No model was loaded by this iteration; current loaded-model state was not queried.

## Source and worktree identity

The published parent is `87d8ab0b2adb7188e0f007c056c7f3d8ba4cc16d`, tree `ac2654e6d1c660f1301f0c5df8ef2cc5ad6c7510`. Work uses branch `satelligence/server-workspace-20261120` and the dedicated native checkout `C:\Tools\Dev\MTech-LocalAI-ServerWorkspace-20261120`.

The native receipt binds these exact runtime files; the same hashes were independently read back from the reviewed source after the trial:

| File | Bytes | SHA-256 |
|---|---:|---|
| [Shared host lifecycle](installed_runtime.py) | 52,897 | `07c96186ce6c8dea2316d727309a8b4ede7a220926ffec8f22690e7e9f252244` |
| [Baseline installed probe](installed_runtime_probe.py) | 61,742 | `ce1cb77961a10f73ec972ce0035280409bd642f1e278923af8d4646ef3f89990` |
| [New host adapter](server_workspace.py) | 26,442 | `00b1d97e8e22a95524d18d7497a8ef2c243f6d2ec4675fbf5bc9b4ac131c9ba9` |
| [New service probe](server_workspace_probe.py) | 47,858 | `4e596397918b8eca248621340ca9e9e4fd459fbe0b824a9a68a9d95ccf2ce3de` |
| [Extension contract](server-workspace-contract.json) | 17,284 | `0e4ed3cddb8e418ea19ab5b3079df14c71b474c4cb9faf74b326590cb3aa2bd8` |

The B01j default launcher remains independently usable. Its probe accepts an internal guard parameter and one fixed, hash-bound extension module origin; its default guard admits no additional origin. The shared host accepts a fixed internal recipe without adding caller-selected commands or paths to the CLI. The new launcher retains the fresh baseline report instead of rewriting B01j's historical result.

## Genuine workspace and bootstrap operations

The original four-file corpus stays read-only at `/projects/MTerm-CLI`. The probe copies its exact 54,404 public bytes into `/pilot/workspace` and adds two fixed Git metadata files: a 22-byte `HEAD` referring to unborn branch `pilot`, and a 50-byte configuration. Empty `objects`, `refs` and `refs/heads` directories complete the minimal repository. No commit, remote, index, hook, credential or user checkout is copied. The six files and Git directories are read-only; their parent workspace is owned disposable storage. Exact members and hashes are checked before and after service execution.

The derived request changes only `workspace.working_dir`; its fixed conversation UUID and all other candidate values are preserved. Derived-request SHA-256: `509709c194acc642018e0b67ef7b02d58e9910d3882854b0a19e74cd740837f5`. Workspace manifest SHA-256: `a429c17ba25d0b8292f2eaa4f20b5d8bbdceef19f04f17133a579fde709d9447`.

Pre-seeding `.git` alone would not satisfy the earlier blanket subprocess refusal. The pinned [Git validator](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/git/utils.py) always runs `git rev-parse --git-dir`. This iteration allows that one genuine command from the exact caller chain and owned directory, with protected environment values rechecked. The image executable is pinned by bytes, root ownership, exact mode 0755 and a read-only mount. Actual exit status was zero, stdout was the expected `.git` line, and stderr was empty. No `git init` or other subprocess was requested. The child remained subject to the container boundary settings; Python interception does not inspect its internal operations.

The real async service also requires an event-loop wakeup channel. The reviewed [CPython selector loop](https://github.com/python/cpython/blob/4061bc4c35f7c26f25264666d4ba083b93d2f6f9/Lib/asyncio/selector_events.py) and [socket wrapper](https://github.com/python/cpython/blob/4061bc4c35f7c26f25264666d4ba083b93d2f6f9/Lib/socket.py) executed with one source-bound native Unix socketpair. Its two Python wrappers, actual object identities and closure were observed. Eleven one-byte NUL sends produced eleven received bytes through 22 read attempts. Arbitrary socketpairs, network connections, listeners, DNS and other transmission remained refused. The guard calls genuine primitives; it does not synthesize successful socket or application results.

The new host command supplies `-X pycache_prefix=/pilot/cache/pyc` before the entry module, alongside `-I -S -B`. The native entry checks the startup option and current prefix. This prevents pre-existing bytecode from silently substituting for the standard-library source imported before the baseline prepares its cache directory. The directory starts absent, and bytecode writes remain disabled. The default B01j command is unchanged.

## What the actual factory established

All ten executed baseline stages passed. Its separate server stage retains `NOT_RUN`; the **nine extension stages** establish the new service result. The actual [ConversationService implementation](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/conversation_service.py) was constructed through its public dataclass, entered, given one validated request, and exited. No application model or factory method was replaced with a successful stub.

Readback established the real service, event-service and local-conversation classes, one owned conversation, matching identity and workspace, `AlwaysConfirm`, no security analyzer, eight configured iterations, stuck detection, one terminal specification, Finish as the only default control, and the intended local LLM route and limits. Retry count was zero; streaming and subscription behavior were disabled. The final executable tool map remained uninitialized.

The owned settings file was absent before and after the operation, and the actual settings store returned no saved settings. A real `PersistedSettings` default supplied `load_memory=False`; this can construct temporary LLM metadata objects and is not an inference request. The final agent separately retained the inline candidate. The process telemetry sink was disabled. No existing settings, conversation catalog, automation database or credential store was mounted or inspected.

The request had no initial message, auto-title, parent conversation, worktree operation, explicit plugins/hooks or client tools. The event log was empty, with no run, goal or Bash service. Plugins were not loaded, the agent was not ready, and no hook processor existed. The four skill/memory flags and empty explicit skill/context-secret fields were observed; lazy ambient discovery remains unqualified. Internal initial-state subscriptions occurred as part of genuine service startup, so an empty conversation event log is not a claim of zero internal notifications.

Service configuration explicitly selected one concurrent run, no browser, webhooks, credentials or MCP provider, no idle-eviction timer, and supported single-instance `lease_ttl_seconds=0`. No lease was claimed. The central renewal coroutine still existed and was cancelled during cleanup. Lease acquisition, renewal, takeover and recovery remain outside this result.

The service created bounded `meta.json` and `base_state.json` objects in fresh owned persistence. Their bodies were not emitted. Actual exit cleared service/record/credential maps, released the service executor and closed the observed conversations. No other asyncio tasks remained; async generators were shut down, one default-executor thread was observed joined, and real `Runner.close()` closed the loop and wakeup descriptors. This does not prove all SDK threads or ordinary interpreter shutdown. After reporting, the probe uses `os._exit`; normal SDK/interpreter callbacks remain unqualified.

## Provenance and resource limits

Both contracts matched **80 distinct files totaling 5,795,781 bytes**. The original 67 comprise 60 immutable source files, five installed metadata files and two generated version files. The extension adds six OpenHands source files, six CPython source files and the exact image Git executable. The combined set therefore has 72 immutable sources, five metadata records, two generated versions and one image binary. The twelve new text files were matched to immutable upstream Git blobs; Git's observed binary is not a reproducible-upstream-build or queried-version claim.

The final imported-module inventory recorded 4,030 file-backed module entries, 3,974 unique files and 105,464,080 hashed bytes. It retained the baseline's 313 SDK/server/tools records and added 78 new records. Its complete observed manifest digest is `6bf515781152f45c313cab8fbc2b8a9161ddf2bc8b2f612918bdc9e607369340`. These observations do not establish complete native-library, frozen-module, normal site-startup or operating-system closure.

The required boundary settings were observed separately by the host and running process: fixed image, numeric nonroot identity, network `none`, read-only image/input mounts, fresh tmpfs state, dropped capabilities, no-new-privileges, two CPUs, 4 GiB memory and 256 PIDs. No GPU, existing state volume or public listener was supplied. Python effect interception remains a cooperative diagnostic layer.

One 60-second cooperative budget covers baseline and extension, inventories and explicit cleanup. The default host budget remains 120 seconds with a separate 30-second cleanup reserve. The canonical probe report accepts up to 128 KiB; combined captured Python output accepts up to 256 KiB. Both captures actually contained zero bytes, with no unexpected guard denial. Ordinary scheduling/cancellation overhead and host cleanup remain distinct from a hard real-time guarantee.

## Regression evidence and validation

Retained tests exposed two initial boundary problems: the Git reader assumed mount records were pairs instead of the actual dictionary, and subprocess admission did not recheck inherited Git/PATH/HOME/loader variables. Corrected code uses the actual longest read-only mount, exact 0755 mode and protected environment checks. The initial four-method run recorded five failed subcases and five errors; mode cases were initially masked by the mount-shape error. The already-fixed `None` frame sentinel passed and is not a fabricated regression.

A separate public-canary test proved arbitrary exception `.code` values could leak or break JSON. Two subcases failed and one errored. The same method then passed after every reporting path accepted codes only from the probe's fixed-code exception types.

Shared log-budget validation was also retained against exact saved pre-fix host bytes: two methods produced four failed subcases. The same fixture passed the corrected host, which checks combined capture counts, prefix lengths and overflow consistency. Raw log text is not emitted, so the host checks digest format rather than recomputing captured-content hashes. An initial zero-test setup failure was not product evidence; a later successful current-source run was not relabelled a failure merely because its filename contained “red.”

Fixture-only corrections remain distinguished: synthetic image ownership needed explicit UID/GID 0 while scratch files belonged to another user; argv expectations needed to accept the declared split form; historical inner observations remain retained when later host cleanup fails. A fresh native checkout's line-ending mismatch was caught before a probe container was created and repaired only in that new owned checkout. None of these is presented as an installed-runtime failure.

The first Windows full-suite attempt recorded 351 passes, nine skips and four errors from host-fixture portability: one Git path assertion used Linux path resolution, and three workspace fixtures assumed POSIX `lstat`/`fstat` identity semantics. Its receipt is retained as `e097eac2b5dbe6d873bb68715ba60bce6b8b0f811078a472f5428c538c5730e2`. Test-only changes made the path assertion portable and explicitly skipped Linux-only metadata cases on Windows. All five runtime files stayed byte-identical to the successful native trial. The final fixture is 44,848 bytes, SHA-256 `9c6fca975e1490d8c18c45f81bd3d14d18d27ba9e53335af0fe2f2891771350e`.

| Validation | Result | Receipt SHA-256 |
|---|---|---|
| Focused independent gate | 28/28 passed; no failures, errors or skips | `98e9b9e4c09c9623aa7e159e082cd0f887a94e17c663ac0c2aab6ec0989360ee` |
| Final Linux offline suite | 364/364 passed; no skips, failures or errors; 63 Python AST parses; 4.067565 seconds | `2ca8092e1062bb1ab145f44878f80817ebf44287b87a2bbab4bbf91e8f46bba9` |
| Final Windows offline suite | 352 passed, 12 skipped out of 364; no failures or errors; 63 Python AST parses; 10.328 seconds | `9749f16b1471973b984c3e8906a362c792ba3081554338129ac6a09c3f67e7b8` |
| PowerShell syntax | 16 files parsed with zero errors using PowerShell 7.6.10 | `4033dce7c9a7832aa46b7cf3b657263cc6dfbf6fcfb715aeda5a7085f2dc6ca9` |
| Post-iteration preservation | 45 file records, 17 prior checkouts and four original stopped-container records unchanged | `f13f32e484e7985ee94bd74a17cb571e932dee0edde1881e41362104a970f69f` |

The final Linux suite used Python 3.12.14 at `12:30:57.818586–12:31:01.886741 UTC`; its log digest is `37a0c693beeea18e29b40149227a709ded45ea9d1d2bcf90a287b6d9ca89e980`. Windows used Python 3.12.10 at `12:31:48.162892–12:31:58.488267 UTC`, with log digest `580e1519616ade7a5c35ef18761dcedfd04e1348c0a2ed1a7604cef85a8ba458`. Its twelve explicit skips comprise three earlier unavailable-symlink cases, one earlier Linux hardlink case, two new POSIX Git-metadata cases, three new Unix-socket cases and three new POSIX workspace cases. They are not counted as passes. The earlier Linux 364/364 receipt (`374127905fc299c0984778e42c0817be46dbdf7cabb0e229b60c01b864bc73fc`) is retained separately.

Offline tests use synthetic lifecycle/report cases, owned public files and actual local IPC; they do not import the installed SDK or operate Docker. The separate native observation supplies that evidence. The first runtime trial passed: one test container was started and removed. A distinct public-source extraction container was created, never started, and removed. PowerShell production files did not change; this iteration records syntax parsing rather than a fresh claim that all older PowerShell behavioral fixtures ran.

## Preservation, publication and remaining gates

Baseline receipt `a4b86f0dffbee9599b96dfa3ef68867b95f7bdd3ba1442ed3dfd070c714b4aca`, observed at `12:11:43.701698 UTC`, records the prior 32 protected file paths plus 13 published B01j artifacts, 17 pre-existing checkouts and four original stopped containers. The final readback at `12:32:27.098659 UTC` confirmed every file record, checkout HEAD/branch/status and original container record unchanged. Both newly owned source-extraction and probe containers were absent.

The native evidence mirror was read back at `12:37:20.745666 UTC`: **66 files / 1,271,074 bytes**, comprising 41 test-evidence files, 21 source-reference files and four native setup/attempt scripts. Every copied file matched its recorded size and SHA-256. Mirror receipt: `32d5e70c3a9c0f5ca8afd6bd7c5a3b4e650089d6b43f6e2c01277344bb44ec50`. The 328,739-byte archive has digest `ab93fda8ebf1b1b3901750916db70e0b20568c8ba90e9e5640ae6416ff3c1dd9`; its manifest digest is `28fb8be930d61f5370a5d7fec735c358f0a2c4385998f8520c56d04b855939ab`. These ignored evidence files remain outside the published source tree.

The [acceptance ledger](acceptance-summary.json) adds only `server_workspace_qualification_20261120`. Independent comparison with the published parent's JSON confirmed **all 41 prior top-level values unchanged**, for 42 total. The updated ledger is 240,719 bytes, SHA-256 `bfc102c3e1e78c6e93c67d41b987fbd881e53bdceeb89394ad2a70223bb2db60`; reconciliation receipt `d79ebe8ad6946852dfe3620441cff7e752183c1ce3167278ef92acc231ccb4bf` records the comparison at `12:38:31.627716 UTC`. No new publication commit, PR number or CI success is asserted here.

The next bounded work can address the still-unexecuted application/authentication and initialized-tool/first-message paths, with explicit cumulative request accounting, individual approvals and abort/cleanup requirements before inference. Earlier Gates 0–2 evidence remains historical and unchanged. The compiled Canvas route, normal SDK shutdown, full SAT-B01, Gate 3 and unattended release remain unqualified. The completed result is genuine no-message service construction and explicit observed cleanup in an owned fixture.
