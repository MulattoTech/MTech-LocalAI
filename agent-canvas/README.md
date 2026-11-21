# Qwen Engineering Agent — local OpenHands deployment

This is a small, **on-demand, locally hosted** engineering agent for isolated MTerm-CLI development. The agent uses OpenHands Agent Canvas 1.40.0 in Docker and your existing LM Studio Qwen model. This does **not** retrain Qwen's neural weights.

## Current durable deny-only session lifecycle qualification - SAT-B01m2f-f-i (November 20, 2026)

The [bounded session-lifecycle qualification](DENY-SESSION-LIFECYCLE-QUALIFICATION.md)
restarts a genuine *idle* OpenHands TerminalExecutor backend under
UID 10002 against its own private ledger in one new disposable IPC
volume. Controller UID 10001 uses the real TerminalTool with deny-only
injected executor and keeps its synthetic token private. The second
backend refuses the original nonce replay, revokes the original session,
keeps revoked status denied, expires a new short session and rejects
outsider UID 10003. Two backend boots produce nine audited events.

The [public result](deny-session-lifecycle-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-DENY-SESSION-LIFECYCLE.md)
pin unchanged installed SDK sources and separate original receipts.
Linux **967/967 passed**; Windows **928 passed + 39 platform skips**.

**No production user-session revocation, hostile-writer protection,
crash-safe restart, real TerminalAction transport or two full AppServer
instances have been qualified.** Application admission remains BLOCKED.

## Previous authenticated DENY-ONLY IPC qualification - SAT-B01m2f-f-h (November 20, 2026)

The [local Unix-socket handshake qualifier](DENY-ONLY-IPC-QUALIFICATION.md)
verifies Linux SO_PEERCRED mutual peer UID/GID checks between the
real installed TerminalTool's injected deny-only controller executor
(UID 10001) and an idle real TerminalExecutor backend (UID 10002).
One fresh HELLO produces DENY_ALL_ACTIONS; replay, action-shaped schema,
oversized payload and outsider UID 10003 are refused. The socket is
backend-owned, local-only and non-writable by the outsider.
Both passing native trials removed all owned containers and IPC volumes.

The [fixed-field evidence](deny-only-ipc-handshake-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-DENY-ONLY-IPC.md)
record exact source hashes and results: Linux 921/921, Windows 882
passed plus 39 platform skips.

**This is not authenticated TerminalAction routing, production shell
execution or persistent session revocation.** No user commands, model
requests or SDK tool actions ran. Application admission remains BLOCKED.

## Previous real terminal backend isolation initialization - SAT-B01m2f-f-g (November 20, 2026)

The [source-pinned real backend qualifier](REAL-BACKEND-BOUNDARY-QUALIFICATION.md)
shows actual OpenHands TerminalTool.create accepting a custom
deny-only ToolExecutor in controller UID 10001, with **zero local
tmux processes**. Independently, the **real installed** TerminalExecutor
initialized under UID 10002 in another Docker container with a
different mount namespace. Actual tmux server UID and namespace
were read back, and the backend closed cleanly without an action.

The [public result](real-backend-initialization-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-REAL-BACKEND-BOUNDARY.md)
pin 12 installed SDK/terminal files and both passing native attempts.
Final Linux **884/884 passed**, Windows **845 passed + 39 skips**.

**No authenticated remote tool transport, command routing, SDK TerminalAction,
live deployment or two full AgentServerApp instances were qualified.**
Application admission and unattended coding remain BLOCKED.

## Previous real TerminalTool initialization UID finding - SAT-B01m2f-f-f (November 20, 2026)

The [real terminal initialization qualification](ACTUAL-TERMINAL-UID-QUALIFICATION.md)
used the installed OpenHands TerminalTool.create, TerminalExecutor,
and TmuxPanePool with a synthetic state interface and an owned
no-network Linux fixture. The actual tmux process was verified to
have **UID/GID 10001 and the same mount namespace as the controller**.
No user terminal command, SDK tool action or model request ran.
The owned server was absent after close in this limited fixture.

The [public result](actual-terminal-uid-qualification-20261120.json)
and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-ACTUAL-TERMINAL-UID.md)
pin ten installed source files and exact native receipts.
Linux **852/852 tests passed**; Windows **813 passed + 39 skips**.

The separate-UID Docker worker from the preceding milestone was
synthetic and does not prove real OpenHands backend isolation.
Full two-AppServer, production tool separation, source lease security
and normal full-app teardown remain BLOCKED.

## Previous concurrent controller/tool UID isolation qualification - SAT-B01m2f-f-e (November 20, 2026)

The [owned concurrent UID/mount qualifier](CONTROLLER-TOOL-UID-ISOLATION.md)
launches a real strict-native lease controller at UID 10001 and a
**synthetic** untrusted tool-role worker at UID 10002 in separate
containers with **different named volumes**. While the controller
was alive, the tool role could not see the controller private path.
A separately tested outsider UID 10002 with a deliberate read-only
controller-volume mount was denied four filesystem operations.
The controller then released its owned lease and exited cleanly.

The fixed launcher also overrides the OpenHands image's implicit
`/projects` and `/home/openhands/.openhands` writable anonymous
volume declarations with private tmpfs. Actual controller mounts,
UID, network and read-only root were source-checked before
acceptance. [Evidence](controller-tool-uid-isolation-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-CONTROLLER-TOOL-UID.md):
Linux 825/825 passed; Windows 786 passed + 39 skips.

This is **not actual TerminalExecutor or TerminalTool UID isolation,
a full two-instance AgentServerApp test, or a production change**.
Application admission remains BLOCKED.

## Previous private controller UID boundary qualification - SAT-B01m2f-f-d (November 20, 2026)

The [private lease-directory test](TRUSTED-LEASE-UID-BOUNDARY.md)
uses three real isolated Docker containers sharing one disposable
named volume. Controller UID 10001 creates an owned 0700 hierarchy and
claims a strict native lease; UID 10002 is denied six lease-directory
access/mutation operations. A third independent process under the
**same UID 10001** can replace the lock inode after controller exit,
demonstrating why static permissions do not exclude same-UID writers.

The [fixed-field public result](trusted-lease-uid-boundary-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-TRUSTED-UID.md)
record SHA-verified native evidence. Linux 797/797 passed; Windows
758 passed with 39 platform skips. Both native test volumes and all
native containers were removed.

**No live tool UID isolation, full AgentServerApp two-instance
qualifier, or installed lease security fix is deployed.** Application
admission and unattended coding remain BLOCKED.

## Previous strict native FileLock source qualification - SAT-B01m2f-f-c (November 20, 2026)

The [strict-lock qualifier](STRICT-FILELOCK-QUALIFICATION.md) tests
the installed Unix FileLock and a new **undeployed**
[owned-lock candidate](../satelligence/strict_native_lease_lock.py)
with native flock only, no soft fallback, and explicit descriptor/inode
checks. Cooperative lease operations, a refused symlink path and an
unsupported flock refusal all passed.

The [public result](strict-filelock-qualification-20261120.json) and
[checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-STRICT-FILELOCK.md)
also document the **remaining pathname-replacement race**: a separate
child acquired the replacement lock inode while the original holder
still owned its earlier kernel lock. The candidate detected but
could not prevent this noncooperative takeover. Linux 774/774 tests
passed; Windows 739 passed, 35 platform skips.

This is not a deployed fix or qualified full AgentServerApp multiprocess
deployment. Application admission, inference, tools and unattended
coding remain BLOCKED.

## Previous atomic lease-write security qualification - SAT-B01m2f-f-b (November 20, 2026)

The [atomic-write qualifier](LEASE-ATOMIC-WRITE-QUALIFICATION.md)
reproduced the installed predictable-temp-file symlink overwrite in
new synthetic state. The isolated, **undeployed**
[atomic candidate](../satelligence/fail_closed_atomic_lease.py)
uses a unique no-follow, exclusive temporary file, owned-path checks
and atomic replacement. It passed native tests without touching the
synthetic sentinel; the old parser-only candidate remained unchanged.

The [public fixed-field result](lease-atomic-write-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LEASE-ATOMIC-WRITE.md)
retain the native receipts and two **blocked** full-app integration
attempts. Linux 748/748 passed; Windows 717 passed with 31 skips.

This is not a live patch or a qualified multi-process AgentServerApp
deployment. Both installed lease bugs and broader production gates
remain BLOCKED.

## Previous malformed lease-record security finding - SAT-B01m2f-f-a (November 20, 2026)

The [malformed-record investigation](LEASE-RECORD-INTEGRITY.md) reproduced
a fail-open issue in the actual installed ConversationLease parser:
a malformed synthetic record was treated as absent, allowing another
owner to claim generation 1 while the original synthetic lease owner
remained alive. The **undeployed** [fail-closed candidate](../satelligence/fail_closed_lease.py)
refused 15 malformed/unsafe record cases and preserved a valid lease
roundtrip in a dedicated network-none, read-only, nonroot container.

The [public result](lease-record-integrity-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LEASE-INTEGRITY.md)
retain both native trials and exact source hashes. Linux 725/725
passed; Windows 698 passed with 27 platform-specific skips.

**This is not a production security fix or full-app two-process test.**
The actual installed runtime was not modified, and no LLM, tool, model
or user service was activated. Application admission remains BLOCKED.

## Previous independent-process lease qualification - SAT-B01m2f-e (November 20, 2026)

The [same-host cross-process lease qualifier](MULTIPROCESS-LEASE-QUALIFICATION.md)
exercises the genuine installed ConversationLease with **five distinct
OS child processes**. It verifies two renewals and competitor refusal
past the original TTL, dead-owner takeover at generation 2 before the
renewed expiry, stale-generation fencing, and expiry takeover while
the previous owner is still alive. All synthetic lease files were
released and all child PIDs reaped.

The [public result](multiprocess-lease-qualification-20261120.json) and
[checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-MULTIPROCESS-LEASE.md)
record exact installed/child source hashes and one retained refusal.
Linux 698/698 passed; Windows 675 passed, 23 platform-specific skips.

This is **not** multiple full AgentServerApp processes, distributed
fencing, production session-key revocation or autonomous readiness.
No live model/tool activity or deployment change occurred.
Application admission remains BLOCKED.

## Previous full-app nonzero lease qualification - SAT-B01m2f-d (November 20, 2026)

The [owned full-app lease qualification](FULL-APP-LEASE-QUALIFICATION.md)
now tests the real installed AgentServerApp with a synthetic 60-second
conversation lease. The original owner held a generation-one lease;
another owner was denied claim and guarded-write access and could not
release the original lease. Following actual application shutdown, the
competitor successfully claimed and released its own lease. The same
isolated run preserved full-app header-authenticated run=false message
delivery and durable EventLog readback, with zero model requests,
agent runs or SDK tool actions.

The [public result](full-app-lease-qualification-20261120.json)
and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FULL-APP-LEASE.md)
capture the exact source/native evidence. Linux 671/671 passed;
Windows 648 passed with 23 explicit platform-specific skips.

Cross-process or cross-host lease loss, crash/renewal takeover,
production credentials, normal SDK-only terminal cleanup,
browser/TLS, and unattended coding remain BLOCKED.

## Previous full AgentServerApp authenticated no-run HTTP qualification - SAT-B01m2f-c (November 20, 2026)

The [full-app qualification](FULL-APP-HTTP-NO-RUN.md) used the **real**
AgentServerApp ASGI lifespan, ConversationService lookup and event router.
Four unauthorized header/cookie combinations returned 401 with no
message persistence; the synthetic valid header returned 200 and
stored one user event, independently recovered from disk.
The effective initialized tools remained finish and terminal; no
inference request, agent step or SDK tool action occurred. Explicitly
owned tmux recovery and application shutdown completed.

The [sanitized result](full-app-http-no-run-qualification-20261120.json)
and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FULL-APP-HTTP.md)
record the unchanged parent source contracts, ten native qualification
stages and final **645 Linux passes / 622 Windows passes + 23 skips**.

This was still **in-process ASGI with synthetic credentials**. Actual
listener/TLS, production profiles, full-app leases (disabled in the
fixture), normal SDK-only cleanup and unattended coding remain blocked.

## Previous HTTP event-route / competing lease qualification - SAT-B01m2f-b (November 20, 2026)

The [synthetic ASGI route qualifier](HTTP-ROUTE-LEASE-QUALIFICATION.md)
uses the real OpenHands event router and session-key dependency to test
five in-process POST requests. Four unauthorized header/cookie variants
returned 401 without writing events; a valid synthetic header returned
200 and persisted one user message, independently reloaded from disk.
A real competing lease claimant was rejected until the original started
EventService released its lease. The [public result](http-event-route-lease-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-HTTP-LEASE.md)
retain the six blocked native attempts and final cross-platform evidence:
624/624 Linux tests, 601 Windows passes plus 23 platform skips.

The synthetic wrapper is **not** full AgentServerApp startup or real
ConversationService request routing. No user model, agent run, tool action
or live deployment occurred. Application admission remains BLOCKED.

## Previous started EventService / lease qualification - SAT-B01m2f-a (November 20, 2026)

The [started-service test](STARTED-EVENT-SERVICE-QUALIFICATION.md)
executed actual EventService.start() with a synthetic, owned lease;
verified claim, guarded write and release; then delivered one no-run user
message and independently reloaded it from disk. The owned tool map was
finish and terminal, with zero SDK tool actions, agent runs or model
requests. The [public result](started-event-service-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-STARTED-SERVICE.md)
record the source pins, five blocked attempts and final Linux/Windows
offline verification (607 passed Linux, 584 passed/23 skips Windows).

The started service was **not** accessed through authenticated HTTP.
Competing lease owners, nonempty user plugins, normal SDK cleanup,
authorization, inference, browser and autonomous readiness remain
BLOCKED.

## Previous server no-run persistence qualification - SAT-B01m2e (November 20, 2026)

The [server-method fixture](SERVER-NO-RUN-QUALIFICATION.md) ran the real
installed EventService.send_message with run=False on a genuine
initialized LocalConversation, persisted one synthetic user event and
verified its identity through an independently constructed on-disk
EventLog. The server run branch was never called. The [sanitized result](server-no-run-message-qualification-20261120.json)
and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-SERVER-NO-RUN.md)
preserve the three negative attempts, source hashes and exact cleanup.
Linux 589/589 passed; Windows 567 passed with 22 explicit platform skips.

Full EventService.start(), ASGI/HTTP authentication, saved-user ambient
configuration, approvals, LLM requests and unattended coding are
**not** qualified. Application admission remains BLOCKED.

## Previous owned terminal and tool-map qualification - SAT-B01m2d (November 20, 2026)

The [reusable tmux cleanup qualifier](OWNED-TERMINAL-TOOLMAP.md) verified
source-pinned server/socket identity and confirmed process/socket cleanup.
A second native test called the real installed SDK lazy agent initializer,
without a message or action, and read back exactly **finish** and **terminal**.
The [public result](owned-terminal-toolmap-qualification-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-OWNED-TOOLMAP.md)
contain the native and regression evidence. Linux 572/572 passed; Windows
554 passed with 18 platform-specific skips.

This remains synthetic, network-disabled engineering evidence, not a live
release. SDK-only cleanup remains incomplete; messaging, inference,
approval, security and unattended gates are still BLOCKED.

## Previous tmux lifecycle qualification - SAT-B01m2c (November 20, 2026)

The [real terminal-backend trial](TERMINAL-BACKEND-QUALIFICATION.md) verified
pinned installed tmux, a true terminal pool initialization, SDK session
close, and an explicit owned-server/socket recovery. The SDK-only cleanup
was **insufficient** in the container, so the normal shutdown gate stays false.
The [fixed-field public result](terminal-backend-owned-lifecycle-20261120.json)
and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-TERMINAL-BACKEND.md)
record source hashes and 11 earlier blocked native attempts. Linux:
541/541 tests passed; Windows: 525 passes plus 16 platform skips.

This is a synthetic, network-disabled and nonprivileged test. No agent
terminal commands, model inference, live listener or production deployment
change occurred. Effective tool-map admission and unattended work are BLOCKED.

## Previous guarded discovery/tool boundary — SAT-B01m2b (November 20, 2026)

The [native ambient/tool boundary qualifier](AMBIENT-TOOL-BOUNDARY.md) now
executes real installed ambient plugin discovery and file-agent registration
in isolated empty state. It proceeds through actual agent tool resolution
until `TerminalExecutor.__init__` is reached, then deliberately blocks the
shell backend. All three owned native stages passed with no model or tool
actions. The [public record](ambient-tool-boundary-qualification-20261120.json)
and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-AMBIENT-TOOL.md)
document the source pins, blocked earlier attempts, cleanup and final
519-test Linux/Windows suites.

Application admission remains **BLOCKED**; effective tools, message
persistence, live tool approvals, inference and unattended operation remain
unqualified.

## Previous guarded first-message boundary — SAT-B01m2a (November 20, 2026)

The [direct SDK first-message entry probe](FIRST-MESSAGE-ENTRY-BOUNDARY.md)
stopped `LocalConversation.send_message` at its real ambient-initialization
entry point **before** executing any plugin/hook/tool initializer. The fifth final-source
owned native attempt passed with one trap call, one pinned IPv6 loopback
capability check (socket closed), no unexpected audited process/network
effects and exact cleanup. The [fixed-field result](first-message-entry-boundary-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-ENTRY.md)
record the three earlier refusals. Full Linux offline suite: 496 passed;
Windows: 481 passed and 15 platform skips.

**Application admission stays BLOCKED.** This test intentionally does not
qualify an effective tool map, ambient discovery, message persistence,
server-level `run=False`, actual model/tool calls, compiled Canvas or
unattended operation.

## Previous source preflight — SAT-B01m slice 1 (November 20, 2026)

The [first-message source preflight](FIRST-MESSAGE-SOURCE-PREFLIGHT.md) verifies
eight pinned installed public SDK/server sources and their actual initialization,
ambient-discovery, tool-registry and first-run call paths without importing or
executing the SDK. It records why `run=False` does not suppress tool
initialization. See the [source-only report](first-message-source-preflight-20261120.json)
and [checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-SOURCE.md).
All 478 Linux offline tests passed; Windows recorded 464 passes and 14
platform-specific skips.

**Application admission remains BLOCKED.** Tool-map materialization, first
message, hook behavior, inference budgets, individual approvals, exact-instance
cleanup, normal SDK shutdown and unattended operation remain unqualified.

## Previous preflight — SAT-B01l (November 20, 2026)

The [application-session qualifier](APPLICATION-SESSION-QUALIFICATION.md) drove
the genuine installed ASGI startup, all 22 fixed session/workspace requests,
shutdown and final import inventory in a fresh owned CPU-only test container.
The seventh native attempt passed in 47.203 seconds; earlier failures remain
retained. The [public summary](application-session-qualification-20261120.json)
records 153 source pins, zero model requests and SDK tool executions, and
confirmed container/input cleanup. Linux tests passed 456/456; Windows passed
443 with 13 explicit platform skips. See the
[application-session checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-APPLICATION-SESSION.md).

Application admission remains **BLOCKED**. Cookie deletion does not revoke
a retained session key under the observed route behavior. Browser/TLS,
initialized tools, first-message behavior, inference accounting, individual
approvals, leases, compiled Canvas and normal SDK shutdown remain unqualified.

## Previous preflight — SAT-B01k (November 20, 2026)

SAT-B01k's [server-workspace qualifier](SERVER-WORKSPACE-QUALIFICATION.md) now
exercises the real `ConversationService` dataclass factory in an owned CPU-only
container. Its first guarded native trial created one conversation without a
message and completed explicit service, executor and event-loop cleanup in
35.781 seconds. The [actual report](server-workspace-qualification-20261120.json)
confirms all 80 pins, one real Git repository check, a bounded Unix socketpair,
zero model requests or SDK tool executions, and exact container/input cleanup.
The full offline suite passed 364/364 on Linux; Windows recorded 352 passes and
12 explicit platform skips. See the
[server-workspace checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-SERVER-WORKSPACE.md).

Application admission remains **BLOCKED**. The direct service factory does not
qualify `get_instance`, FastAPI, HTTP authentication, lease lifecycle, lazy tool
initialization, first-message behavior, inference, compiled Canvas or normal SDK
shutdown. No desktop shortcut or live-workload release follows from this result.

The earlier SAT-B01j [installed-runtime qualifier](INSTALLED-RUNTIME-QUALIFICATION.md) imports
the real pinned SDK, validates the fixed candidate and constructs/closes an empty
LocalConversation in a new CPU-only container. Its
[actual report](installed-runtime-qualification-20261120.json) confirms all 67
source/metadata pins, scoped kernel boundaries and exact cleanup, with zero
model requests or SDK tool executions. Its default launcher remains independent
and retains the original direct-conversation scope and unrun server stage. See the
[installed-runtime checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-INSTALLED-RUNTIME.md).
Application admission remains **BLOCKED**.

The [offline pilot builder](OFFLINE-PILOT-BUILDER.md) now creates a fixed public
inline-settings candidate and materializes the four-file source-derived corpus
only in owned test storage. A fresh-process harness executes pinned upstream
function bodies with explicit synthetic dependencies, including selected lazy
plugin/file-agent paths. That historical harness does not itself qualify the
installed SDK or operating-system isolation. The [corpus prompt](prompts/PILOT_CORPUS_READONLY.md)
accurately describes its fixture and has not been submitted to a model.
See the [pilot-builder checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-PILOT-BUILDER.md).
Startup admission remains **BLOCKED**.

The [joint-policy preview](JOINT-POLICY-PREVIEW.md) combines the dated saved LLM
and agent observations with explicit public policy intentions. Its 32
comparisons retain 16 matches, 11 mismatches and 5 unknowns; they do not represent
a current joint runtime capture. The [isolated pilot plan](ISOLATED-PILOT-PLAN.md)
specifies fresh home, state and workspace construction and a distinct inline
agent-settings path to qualify. See the
[joint-policy checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-JOINT-POLICY.md).
Neither artifact applies settings or releases startup; admission stays **BLOCKED**.

The [saved agent-profile guide](AGENT-PROFILE-OBSERVATION.md) describes bounded
in-memory catalog acquisition, complete identity validation and exact saved-UUID
resolution. It compares the selected LLM reference and fifteen saved controls;
an empty skill exclusion list does not disable skill discovery. The
[agent-profile checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-AGENT-PROFILE.md)
records the observation and validation evidence. Effective conversation policy
and runtime loading remain unqualified; startup admission remains **BLOCKED**.

The [saved LLM-profile guide](LLM-PROFILE-OBSERVATION.md) describes a bounded
observation of one selected file at the captured state-volume root. It checks
parent-directory metadata and repeated source/settings/profile evidence, then
reports selected nonsecret comparisons. Runtime path resolution, credentials,
agent-profile selection and effective conversation policy remain separate.
The [LLM-profile checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LLM-PROFILE.md)
records its actual results. Startup admission remains **BLOCKED**.

The [policy proposal and background-control guide](POLICY-PROPOSAL.md) adds a
non-executable review of six proposed policy groups and selected Git-sync,
stream and retention checks. Both saved profile references remain unresolved.
The [policy checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-POLICY-PROPOSAL.md)
records actual observations, tests and preservation evidence. These diagnostics
keep startup admission BLOCKED and do not apply settings or launch a conversation.

The [offline admission diagnostic](OFFLINE-ADMISSION.md) now provides bounded
exact-file capture and conditional saved-state projection from the stopped
container. It always reports admission as BLOCKED. Read the
[admission checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-OFFLINE-ADMISSION.md)
for actual observations and unresolved conversation, retention, runtime-policy,
accounting and cleanup prerequisites.

The first proposed live probe now has a [reviewed runbook](LIVE-QUALIFICATION.md),
[explicit scope/budgets](qualification-plan.json), and a
[read-only task prompt](prompts/SUPERVISED_QUALIFICATION_READONLY.md).
Saved-state admission, effective confirmations, cumulative inference accounting
and exact-instance cleanup remain unresolved release prerequisites. No runtime
was activated by the plan or offline inspection. Use that plan's gates and exact source path
for qualification; the dated desktop workflow below is not the pilot procedure.

Read the [supervised preflight guide](PREFLIGHT.md) and
[verification checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-VERIFICATION.md)
before a workload. The development scripts now check exact runtime configuration,
individual command results and `/ready` initialization. Start also requires the
managed model and reported load profile. A read-only helper inspection matched
the stopped metadata at 00:38:17 CST; it did not launch services, load a model,
read private settings or qualify a supervised coding task. Full SAT-B01 remains
open. Existing desktop shortcuts still target older recovery/primary checkouts
and do not activate these repairs.

## Satelligence Prompt Studio (supervised, locally hosted)

This supervised interface was delivered November 16; it is not the hardened Satelligence
Gate 2/3 controller. It allows local Qwen development inside a separate
MTerm-CLI clone with visible, manually approved tool actions. Recheck that
checkout's branch, HEAD and clean status before each approved task.

- Open on this PC: http://127.0.0.1:18330/canvas
- During an approved workload window, **Satelligence - Prompt Studio** starts
  the managed model if needed and opens Canvas; it is not a read-only check.
  Verify its script target before use. **Satelligence - Stop Prompt Studio**
  stops Canvas without unloading LM Studio.
- Open **Satelligence - Starter Prompt.txt** from the Desktop, or copy the
  [versioned local iteration prompt](prompts/SATELLIGENCE_LOCAL_ITERATION.md)
  into a fresh Canvas conversation.
- Replace the final task line with one small improvement. With no task specified,
  it proposes a narrow read-only plan and asks for approval.
- Review its plan, then reply **Yes, I approve, continue** for that one change.
  Approve individual tool actions in OpenHands when required.
- Review actual Git diff and test evidence before authorizing any commit.

The **only writable Windows project bind** is
`C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI` to
`/projects/MTerm-CLI`. The OpenHands image also declares a Docker-managed
anonymous scratch volume at `/projects`; this is NOT a bind of the Windows
parent projects directory. Conversation/settings data remains in the named
`mtech-qwen-agent-state` volume.

The UI binds to Windows loopback only. Its Docker bridge network is **not**
egress-blocked, however, and this supervised UI is **not** governed by the
host-owned Gate 2/3 action admission and independent test contract. Never
paste secrets, allow network deployment, grant broad host folders, or trust
unreviewed model edits. Use the separate authorized controller for hardened
bounded engineering. Do not publish port 18330 through Cloudflare without a
separate authentication and isolation review.

Check the UI's selected model is `openai/mtech-local` and the base URL is
`http://host.docker.internal:1234/v1` if any older saved settings appear.
Keep confirmations on and never supply a real OpenAI billing key.

## Inspect first; start only for an approved workload

- Read-only runtime observations: `python -B satelligence/runtime_status.py --json` from the repository root; exit 0 means a report, not readiness.
- UI: http://127.0.0.1:18330/canvas (accessible on this Windows computer only)
- Desktop: **Start Qwen Engineering Agent** (launch/opens UI)
- Desktop: **Stop Qwen Engineering Agent** (stops only this Docker container)
- Read-only verification from the reviewed checkout: `pwsh -NoProfile -File .\agent-canvas\Verify-Qwen-Agent.ps1`. It requires the existing container to be running, validates its exact configuration before HTTP or container commands, and checks repository access, inventory routes, Canvas HTML and backend initialization. Its scoped PASS marker does not certify a loaded model, inference or browser interaction; see [the limits](PREFLIGHT.md#verification-and-readiness-limits).
- Qualification startup: satisfy the [runbook's release gates](LIVE-QUALIFICATION.md), then use its exact reviewed Start command once without automatic browser opening.
- Qualification cleanup: use captured-container stopped readback and the verified exact-instance release procedure in that runbook. The existing Release GPU shortcut can unload every instance matching the managed model path and is outside this pilot's narrowly owned cleanup.

The current reviewed worktree is
`C:\Tools\Dev\MTech-LocalAI-Verification-20261120`; confirm its published commit
against the checkpoint before use. Start refuses unsupported Compose settings
or an unsafe existing container before invoking the model launcher. It uses the
existing pinned image with no build or pull, then waits for `/ready` before
opening a browser when explicitly requested. The 120-second readiness polling budget permits normal
cancellation/scheduling overhead and does not bound Docker or Python execution.
A readiness failure can leave Canvas and the model running;
inspect the dedicated service and use explicit stop/release actions.

## Configured components and dated observations

- Expected model: Qwen3.8-27B Q4_K_M, key `qwen3.8-27b`, alias `mtech-local` on LM Studio localhost:1234; context **24,576**, parallel capacity **1**, no idle timeout. Loaded state and active settings require fresh observations.
- Expected OpenHands provider: `openai/mtech-local`, base URL `http://host.docker.internal:1234/v1`, nonsecret placeholder key `local-llm`. Historical profile readback established these values. SAT-B01a/b preflight did not read private settings or per-conversation selection; SAT-B01d now projects selected saved fields, while effective conversation settings remain unqualified.
- Dedicated container `mtech-qwen-agent-canvas` on Docker's default bridge, host port **127.0.0.1:18330**, CPU cap 2, memory cap 4 GiB; no Docker socket, privileged mode, or host production source mount.
- The only writable HOST project bind is the clean `MTerm-CLI` checkout at `/projects/MTerm-CLI`; the image-managed anonymous scratch volume at `/projects` is not a Windows host bind.
- Persistent Docker volume `mtech-qwen-agent-state` holds OpenHands settings and conversations; do not commit or publish this volume.

## Historical first real tool test

A read-only Phase 00 agent conversation was created with a six-step cap and risky-action confirmation. Qwen invoked a genuine terminal tool, and its initial `pwd/ls/git` command executed with returned evidence. At that checkpoint its next directory command awaited confirmation; an attempted remote approval was blocked and was not bypassed. This does not establish a current pending action. Review the chosen conversation and exact action during an approved workload rather than resuming from these historical notes. The historical pilot identifier remains in ignored local evidence.

The small initial prompt is `prompts/00_READ_ONLY_PRECHECK.md`. For later phases, use `prompts/01_TINY_PATCH.md` and `prompts/02_REVIEW_HANDOFF.md`. Paste one prompt at a time.

## Security and GitHub policy

1. The older Windows checkout `C:\Tools\Dev\MTerm-CLI` is dirty and **not** mounted. Production MTerm and unrelated MJobs/Cloudflare services are outside the sandbox.
2. No Github credentials, browser secrets, cloud tokens, or Docker daemon socket were mounted inside the agent. Git inside the sandbox can inspect and prepare local changes, but cannot automatically publish private GitHub changes. Use a reviewed, owner-authorized PR workflow later.
3. Git `safe.directory` is configured for **only** `/projects/MTerm-CLI`, not wildcard directories.
4. Each agent run should select exactly one small scoped task, with an iteration cap, confirmation for risky actions, exact HEAD and test evidence, and a durable handoff. Never automatically merge or deploy.
5. This container has regular network access and a writable **sandbox copy** of MTerm source; it is not a hardened security boundary for arbitrary untrusted code. Do not mount your home directory, secrets, Docker socket, or production services.
6. Avoid automatically starting multiple Qwen workers. GPU inference is shared with the gaming PC and other local applications.

## Networking
Docker's automatic subnet pool was exhausted by existing Docker networks. The Compose service therefore reuses Docker's existing default `bridge` rather than creating or pruning networks. A historical Windows test reached `host.docker.internal:1234` with HTTP 200 while LM Studio was bound to 127.0.0.1; that result does not establish current route availability. The Agent Canvas web UI is likewise published to loopback only; do not expose it through Cloudflare without a separate authentication and isolation review.

## Operational status and limits

- The initial 12-iteration default and six-step pilot are historical. The tracked corrected profile in `satelligence/apply_profile.py` sets **8 iterations**, confirmations enabled, input **24,576**, output **4,096**, a 12,000-token condenser threshold and one tool at a time. The offline diagnostic compared selected saved fields and found eight pilot mismatches; effective runtime settings remain unqualified. See the [current checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-OFFLINE-ADMISSION.md). Do not apply a profile merely to resume a conversation.
- The separate LM Studio desktop preset uses a 3,072-token output cap and a 1,024-token thinking budget. OpenHands supplies its own request settings; these two configuration layers must not be presented as one freshly observed active profile.
- OpenHands can issue shell/editor tool calls, but this **does not** prove it can reliably complete the entire 1,190-line Astra Pro engineering mission.
- No agent training/fine-tuning, automatic GitHub publishing, production MTerm source edits, CI schedule, autonomous unattended fleet, or Cloudflare deployment has been performed.
- If the first-run UI displays a different model, open Settings, select the custom OpenAI-compatible model `openai/mtech-local`, and set the base URL above. Never enter a real OpenAI API key for this local model.

## Sources

- https://github.com/OpenHands/OpenHands/blob/main/README.windows.md
- https://github.com/OpenHands/OpenHands/blob/main/README.md
- https://docs.openhands.dev/openhands/usage/llms/local-llms
- https://lmstudio.ai/docs/developer/core/server
