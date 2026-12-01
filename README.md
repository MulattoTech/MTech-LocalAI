# M-TechLabs Local AI

## Latest bounded durable deny-only session lifecycle - SAT-B01m2f-f-i (November 20, 2026)

The [deny-only session lifecycle qualification](agent-canvas/DENY-SESSION-LIFECYCLE-QUALIFICATION.md)
now tests a private backend-owned session ledger across **one graceful
restart of the real idle TerminalExecutor backend**. It persistently
rejects replay of the original request nonce, honors explicit session
revocation, keeps revoked status denied, enforces a short-lived session
expiry and refuses an unauthorized UID. The ledger uses a bounded
schema, hashes of synthetic nonces/tokens, atomic no-follow/fsync
writes and an **unkeyed SHA-256 audit chain**. The exact persisted
audit contains nine fixed events across both backend boots.

The [public fixed-field evidence](agent-canvas/deny-session-lifecycle-qualification-20261120.json)
and [engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-DENY-SESSION-LIFECYCLE.md)
record original native attempts and cleanup. Linux **967/967 passed**;
Windows **928 passed + 39 platform skips**.

**This is not production authentication or durable crash recovery.**
An unkeyed audit can be rewritten by a malicious same-UID process,
expiry depends on wall-clock time, and the native test covers only
one graceful restart. There is no command transport, TerminalAction,
model request, cloud fallback, deployment, or unattended coding.
Application admission remains BLOCKED.

## Previous bounded authenticated deny-only terminal handshake - SAT-B01m2f-f-h (November 20, 2026)

The [local deny-only handshake qualifier](agent-canvas/DENY-ONLY-IPC-QUALIFICATION.md)
now tests a real OpenHands TerminalTool with an injected **deny-only**
ToolExecutor in UID 10001 against a separately initialized real idle
TerminalExecutor backend in UID 10002. A private AF_UNIX socket and
Linux SO_PEERCRED authenticate peer UIDs/GIDs; one fresh HELLO receives
DENY_ALL_ACTIONS. Replayed nonces, action-shaped requests, oversized
requests and unauthorized UID 10003 receive explicit refusal. The
outsider also cannot replace the backend-owned socket. Two native
attempts passed with exact container and volume cleanup.

The [public result](agent-canvas/deny-only-ipc-handshake-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-DENY-ONLY-IPC.md)
pin 12 installed sources and raw native receipts. Linux **921/921
passed**; Windows **882 passed + 39 platform skips**.

**No TerminalAction or user command was routed or executed.** This is a
same-host kernel-credential handshake with a backend-process-only
replay cache, not production cryptographic authentication, persistent
revocation or a usable remote shell. Application admission and
unattended coding remain BLOCKED.

## Previous bounded real terminal/backend isolation - SAT-B01m2f-f-g (November 20, 2026)

The [real backend isolation qualifier](agent-canvas/REAL-BACKEND-BOUNDARY-QUALIFICATION.md)
used the real installed OpenHands TerminalTool.create with an injected
**deny-only ToolExecutor** in a controller container running UID 10001.
The controller created **no local tmux process**. A second isolated
container under UID 10002 initialized the **actual installed
TerminalExecutor and TmuxPanePool** with one idle tmux server.
The two containers had **different mount namespaces**, with the
tmux server sharing only the backend container's UID and namespace.

Both actual Docker users, mounts, network=none and read-only roots
were inspected. No TerminalAction, user shell command, model request
or agent run occurred; the owned backend server exited on close.
The [public evidence](agent-canvas/real-backend-initialization-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-REAL-BACKEND-BOUNDARY.md)
retain both native passes and exact source identities.
Linux **884/884 passed**; Windows **845 passed + 39 platform skips**.

**This is initialization-only isolation.** The controller's deny-only
executor has **no backend transport**, authenticated IPC, action
routing or approval system. It is not deployed into the live app.
Two full AgentServerApp instances, installed lease security fixes,
production action execution and unattended coding remain BLOCKED.

## Previous bounded real terminal UID finding - SAT-B01m2f-f-f (November 20, 2026)

The [actual OpenHands terminal UID qualification](agent-canvas/ACTUAL-TERMINAL-UID-QUALIFICATION.md)
initialized the **genuine installed TerminalTool, TerminalExecutor
and TmuxPanePool** in a network-disabled, nonroot, owned Linux
container without executing a TerminalAction, user shell command or
model request. The observed tmux backend server used **the same
UID 10001 and mount namespace as the controller process**.
A close operation removed the owned server in the test fixture.

The [source-pinned public result](agent-canvas/actual-terminal-uid-qualification-20261120.json)
and [engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-ACTUAL-TERMINAL-UID.md)
record a final native pass, two earlier refused attempts, ten exact
installed source pins, and full offline tests: **852/852 Linux passed**;
Windows **813 passed + 39 platform skips**.

**This confirms the prior synthetic untrusted tool UID separation
is not implemented by the default installed OpenHands terminal path
tested with username=None.** Actual SDK/tool process separation,
two full AppServer instances and installed lease security fixes remain
unqualified. The real test used a synthetic conversation-state
interface with no tool execution. Application admission and unattended
coding remain BLOCKED.

## Previous bounded concurrent controller/tool UID isolation - SAT-B01m2f-f-e (November 20, 2026)

The [concurrent UID isolation qualification](agent-canvas/CONTROLLER-TOOL-UID-ISOLATION.md)
now verifies the **real strict-native lease controller** running as
UID 10001 while a **synthetic untrusted tool-role worker** runs
simultaneously as UID 10002 with a **different Docker volume**.
The tool-role worker had no controller lease path; a separate
read-only negative mount of the controller volume still resulted in
four UID-based filesystem denials. The controller stayed alive and
then released its lease cleanly.

The test also found two **implicit writable anonymous volumes**
created by the OpenHands image even with a read-only root. The
fixed source-bound test launch now overrides `/projects` and
`/home/openhands/.openhands` with small private tmpfs mounts.
The actual controller's Docker configuration was inspected and
contained no unexpected named or anonymous data volumes.

The [sanitized public result](agent-canvas/controller-tool-uid-isolation-qualification-20261120.json)
and [engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-CONTROLLER-TOOL-UID.md)
document five native attempts, final passing attempt 5, source pins
and exact cleanup. Linux offline **825/825 passed**; Windows
**786 passed + 39 platform skips**.

**Application admission remains BLOCKED.** This is a **synthetic
tool-role** test, not an actual SDK TerminalTool process, two full
AgentServerApp instances or a deployed controller/tool UID split.
Existing installed lease bugs, approvals, inference accounting and
unattended coding are still unqualified. No live model or tool ran.

## Previous bounded controller UID boundary qualification - SAT-B01m2f-f-d (November 20, 2026)

The [trusted lease-directory qualification](agent-canvas/TRUSTED-LEASE-UID-BOUNDARY.md)
verified a real 0700 Linux directory hierarchy owned by controller
UID 10001 with the source-pinned strict native lease. A separate
container under UID 10002 was denied six attempts to access, read,
write, rename, create inside or stat the protected lease state.
A third independently running container using the **same controller
UID 10001** could replace the synthetic lock inode after the original
controller process exited. Directory modes and one-time inode checks
are therefore **not sufficient** against same-UID untrusted writers.

The [public evidence](agent-canvas/trusted-lease-uid-boundary-qualification-20261120.json)
and [engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-TRUSTED-UID.md)
preserve the first refused native attempt and a passing three-container
test with all owned volumes/containers removed. Linux offline
**797/797 passed**; Windows **758 passes + 39 platform skips**.

**Application admission stays BLOCKED.** This is not two real
AgentServerApp processes or deployed tool UID segregation.
Untrusted tool processes must be isolated from the controller's
filesystem UID before the full-app ownership gate can be attempted
safely. No model requests, agent tool actions or deployments occurred.

## Previous bounded FileLock security qualification - SAT-B01m2f-f-c (November 20, 2026)

The [strict native FileLock investigation](agent-canvas/STRICT-FILELOCK-QUALIFICATION.md)
inspected the installed Unix filelock source and tested a separate,
**undeployed** [strict-lock candidate](satelligence/strict_native_lease_lock.py).
It used native flock with no soft fallback, owned-directory validation,
and checked the lock descriptor and pathname inode before and after
cooperative claim/renew/guarded-write/release. These checks passed,
including a refused preplanted symlink and forced unsupported-flock case.

**A noncooperative file-path replacement remains unsafe.** While the
original process held a valid kernel lock, a synthetic replacement
made a different child PID acquire a new lock inode at the same
pathname. The candidate detected the replacement at exit but did not
prevent the second acquisition. The [fixed-field result](agent-canvas/strict-filelock-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-STRICT-FILELOCK.md)
record exact source hashes and native evidence. Final Linux offline
**774/774 passed**; Windows **739 passes + 35 platform skips**.

**Production admission stays BLOCKED.** The original installed parser,
temp-file writer and cooperative lock assumptions have not been
repaired. No full two-AppServer process or hostile-fileystem guarantee
has been qualified. No live model, tools, or deployment was touched.

## Previous bounded atomic-write security finding - SAT-B01m2f-f-b (November 20, 2026)

The [lease atomic-write investigation](agent-canvas/LEASE-ATOMIC-WRITE-QUALIFICATION.md)
confirmed a second installed OpenHands lease issue: the fixed
`owner_lease.tmp` path followed a planted synthetic symlink and
overwrote its target. A new, **undeployed POSIX-only**
[atomic-write candidate](satelligence/fail_closed_atomic_lease.py)
uses an unpredictable O_EXCL/O_NOFOLLOW temporary file, ownership
and directory checks, fsync and same-directory atomic replacement.
It preserved the synthetic symlink target and valid lease operations.

The earlier [parser-only candidate](satelligence/fail_closed_lease.py)
remains byte-identical to PR #28. The [sanitized public result](agent-canvas/lease-atomic-write-qualification-20261120.json)
and [engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LEASE-ATOMIC-WRITE.md)
record the passing native evidence, source hashes and two refused
full-app integration attempts. Linux offline **748/748 passed**;
Windows **717 passes + 31 explicit platform skips**.

**Application admission remains BLOCKED.** Both installed lease issues
are still present in the real SDK. The atomic candidate is not deployed,
FileLock/race controls and two full AgentServerApp processes are not
qualified, and no model inference, tools or unattended coding ran.

## Previous bounded security finding - SAT-B01m2f-f-a (November 20, 2026)

The [lease-record integrity investigation](agent-canvas/LEASE-RECORD-INTEGRITY.md)
confirmed a release-blocking **fail-open behavior** in the installed
OpenHands ConversationLease: when a synthetic active lease record was
made malformed, the installed parser treated it as absent and let a
different owner claim generation 1 while the original process was alive.

An [opt-in candidate](satelligence/fail_closed_lease.py) refused 15
malformed/unsafe records, including duplicate JSON keys, invalid
generations and expiry values, oversized records and symlinks. A valid
synthetic claim, renewal, guarded write and release still worked.
The [sanitized result](agent-canvas/lease-record-integrity-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LEASE-INTEGRITY.md)
contain source-pinned native proof and failure boundaries. Linux
**725/725 offline tests passed**; Windows **698 passed with 27 skips**.

**The fix is not deployed. Application admission stays BLOCKED.**
The original installed SDK remains unsafe on malformed lease records.
Full AgentServerApp multi-process adoption, filesystem race controls,
session-key revocation, tool approvals, inference accounting, SDK-only
cleanup and unattended coding remain unqualified.

## Previous bounded runtime evidence - SAT-B01m2f-e (November 20, 2026)

The [independent-process lease qualifier](agent-canvas/MULTIPROCESS-LEASE-QUALIFICATION.md)
now validates the **actual installed OpenHands ConversationLease**
across five distinct OS processes in a new, network-disabled Linux
container. A live owner renewed twice; a competitor remained refused
beyond the original TTL, then took generation 2 after the exact
original child process was killed and reaped, before the renewed expiry.
A stale owner could not write, renew or release the successor lease.
Separately, an **alive but expired** owner was fenced out after
another process took generation 2. Both synthetic leases were released.

The [sanitized public result](agent-canvas/multiprocess-lease-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-MULTIPROCESS-LEASE.md)
pin the installed source, child scripts and native receipts. Final
Linux offline tests: **698/698 passed**; Windows: **675 passes + 23
platform skips**.

**Application admission remains BLOCKED.** These are separate local
processes exercising the installed *lease class*, not multiple running
AgentServerApp instances or cross-host/distributed fencing. Malformed
lease records, session revocation, action approvals, normal SDK-only
cleanup, inference budgets and unattended coding remain unqualified.
Nothing was deployed and no model or SDK tool action ran.

## Previous bounded runtime evidence - SAT-B01m2f-d (November 20, 2026)

The [full-app lease qualifier](agent-canvas/FULL-APP-LEASE-QUALIFICATION.md)
now proves a **real 60-second conversation lease inside the installed
AgentServerApp**, with the genuine ConversationService managing renewal.
The generation-one owner rejected a second synthetic claimant, rejected
that claimant's guarded write, and ignored its attempted wrong-owner
release. The original owner retained its guarded-write capability before
and after one authenticated, durable run=false HTTP message.

When the isolated full application shut down, its lease and renewal
task were released; only then could the competitor claim and release
the same synthetic conversation. The initialized tools remained
finish and terminal. No agent run, SDK tool action or model request occurred.

The [sanitized result](agent-canvas/full-app-lease-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FULL-APP-LEASE.md)
record exact source pins and the first refused attempt. Linux offline:
**671/671 passed**; Windows: **648 passes + 23 platform skips**.

**Application admission remains BLOCKED.** This is single-container,
same-process lease competition with synthetic credentials, not
cross-process fencing, crash/takeover recovery, public TLS/browser,
session-key revocation, or approval for live inference. SDK-only
terminal cleanup, action approvals, budget accounting and unattended
coding also remain unqualified. Nothing was deployed.

## Previous bounded runtime evidence - SAT-B01m2f-c (November 20, 2026)

The [full application HTTP qualifier](agent-canvas/FULL-APP-HTTP-NO-RUN.md)
now verifies the **actual installed AgentServerApp ASGI lifespan**, real
ConversationService lookup and installed event router for an in-process
authenticated POST /api/conversations/{id}/events with run=false.
Missing, wrong, cookie-only and wrong-header-plus-cookie credentials
each returned 401 without writing an event; a correct synthetic
X-Session-API-Key returned 200 and persisted exactly one user event.
An independent on-disk EventLog recovered it. The effective tools
were finish and terminal, and the run branch, tool actions, model
requests and agent steps remained uncalled.

The [fixed-field public result](agent-canvas/full-app-http-no-run-qualification-20261120.json)
and [engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FULL-APP-HTTP.md)
record the source pins, native attempts and owned cleanup. Final offline
tests: Linux **645/645 passed**; Windows **622 passed + 23 platform skips**.

**Application admission stays BLOCKED.** This was isolated in-process
ASGI with synthetic credentials, no public network/TLS/browser, and the
full-app lease policy was explicitly **disabled** by the historical
configuration. Retained-key revocation, normal SDK-only terminal
shutdown, nonempty real-user resources, approvals, inference accounting,
model release and unattended coding remain unqualified.

## Previous bounded runtime evidence - SAT-B01m2f-b (November 20, 2026)

The [HTTP event-route and lease qualifier](agent-canvas/HTTP-ROUTE-LEASE-QUALIFICATION.md)
executed the actual installed OpenHands event router and header-auth
dependencies through a synthetic in-process FastAPI application attached
to one genuinely started EventService. Missing, incorrect, cookie-only,
and wrong-header-plus-cookie requests returned 401; the correct synthetic
session header returned 200 and saved one durable user event, independently
reloaded from disk. A competing lease owner was rejected while the
original owner was active and could claim only after the original closed.
The effective tools stayed finish and terminal, with zero agent runs,
SDK tool actions, model requests or residual tmux resources.

[Sanitized result](agent-canvas/http-event-route-lease-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-HTTP-LEASE.md)
record the source pins and six preserved native refusals. Final Linux
offline suite: 624/624 passed; Windows: 601 passed, 23 platform skips.

**Application admission stays BLOCKED.** This is a synthetic FastAPI
wrapper with a synthetic conversation lookup, not the full AgentServerApp
or real ConversationService HTTP lifecycle. Saved-user authentication,
browser/TLS, normal SDK-only terminal shutdown, approvals, inference
accounting and unattended coding are not qualified. No deployment occurred.

## Previous bounded runtime evidence - SAT-B01m2f-a (November 20, 2026)

The [started-service qualifier](agent-canvas/STARTED-EVENT-SERVICE-QUALIFICATION.md)
now proves real installed EventService.start(), a synthetic single-owner
lease claim/guarded write/release, and genuine EventService.send_message(run=False)
with independent durable user-event readback. The effective tools were
finish and terminal. The source-bounded Git validation used one read-only
git rev-parse --git-dir call against a fresh synthetic repository. Zero
agent runs, SDK tool actions, or model requests occurred; the
owned tmux policy left no residual processes or sockets. The
[public record](agent-canvas/started-event-service-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-STARTED-SERVICE.md)
record exact native and validation hashes. Linux: 607/607 tests passed;
Windows: 584 passes plus 23 explicit platform skips.

**Application admission remains BLOCKED.** This is a started service in
synthetic isolated state, not an authenticated HTTP message route or
competing-owner lease test. Normal SDK-only terminal shutdown, live
profiles, approvals, inference accounting and unattended coding remain
unqualified. No deployment or model was activated.

## Previous bounded runtime evidence - SAT-B01m2e (November 20, 2026)

The [server no-run message qualifier](agent-canvas/SERVER-NO-RUN-QUALIFICATION.md)
executed the installed EventService.send_message(run=False) method on a
genuine initialized OpenHands LocalConversation in a new, owned,
network-disabled container. It persisted one synthetic user event and a
separate EventLog independently read the event from disk. The run branch
remained uncalled, with zero agent runs, SDK tool actions or model requests.
The effective tool map remained **finish** and **terminal**, and exact tmux
cleanup left no surviving owned processes or sockets. See the
[public result](agent-canvas/server-no-run-message-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-SERVER-NO-RUN.md).
Linux offline: 589/589 passed; Windows: 567 passes plus 22 platform skips.

**Application admission stays BLOCKED.** This qualified a real server method
attached to synthetic state, not EventService.start(), an authenticated HTTP
request, a real-user profile, tool execution or model inference. Nothing
was deployed, and normal SDK-only terminal cleanup remains unqualified.

## Previous bounded runtime evidence - SAT-B01m2d (November 20, 2026)

The [owned terminal/tool-map qualifier](agent-canvas/OWNED-TERMINAL-TOOLMAP.md)
verified a reusable, fixture-scoped tmux cleanup policy and the real
installed agent's initialized tools. In an isolated network-disabled,
nonroot container the effective tool map was exactly **finish** and
**terminal**. No user message, tool action, agent run or inference was
submitted. The [public result](agent-canvas/owned-terminal-toolmap-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-OWNED-TOOLMAP.md)
document zero residual tmux processes/sockets and passing final offline
tests: Linux 572/572, Windows 554 passes plus 18 platform skips.

**Application admission stays BLOCKED.** The observed tool map applies
only to fresh synthetic state. Real profiles, server-level first-message
handling, normal SDK-only shutdown, approvals, budgets, browser integration
and unattended coding remain unqualified. Nothing was deployed.

## Previous bounded runtime evidence - SAT-B01m2c (November 20, 2026)

The [terminal-backend qualifier](agent-canvas/TERMINAL-BACKEND-QUALIFICATION.md)
has now verified genuine installed tmux auto-detection and **real pool startup**
inside an owned, network-none, nonroot CPU-only container. The final native
trial created one tmux server, called SDK close, and verified **zero surviving
tmux/shell processes and sockets** after a strictly ownership-checked extra
server kill and stale socket removal. The [sanitized result](agent-canvas/terminal-backend-owned-lifecycle-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-TERMINAL-BACKEND.md)
preserve the negative trials and the cleanup limitation. Linux offline:
541/541 passed; Windows: 525 passed, 16 platform-specific skips.

**SDK-only shutdown did not qualify:** unmodified close left an owned tmux
server/socket. The passing result depends on explicit test-only recovery.
No agent shell command, model request or SDK tool action was submitted.
Final initialized agent tools, first-message persistence, approvals, inference
accounting, normal interpreter shutdown and unattended coding remain BLOCKED.

## Previous bounded runtime evidence — SAT-B01m2b (November 20, 2026)

Three genuine installed-SDK boundaries passed in fresh, isolated CPU-only
containers: [ambient plugin discovery](agent-canvas/AMBIENT-TOOL-BOUNDARY.md),
user/project file-agent registration, and actual terminal-tool resolution.
The configured terminal executor was **trapped before creating a shell backend**.
Its [fixed-field evidence](agent-canvas/ambient-tool-boundary-qualification-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-AMBIENT-TOOL.md)
record zero model requests, zero agent tool actions, no persisted user message,
and exact container/conversation cleanup. Linux: 519/519 offline tests passed;
Windows: 504 passed, 15 explicit platform skips.

**Application admission remains BLOCKED.** The final initialized tool map,
terminal backend, full first-message workflow, inference budgets, approvals,
normal SDK shutdown and unattended coding are **not** qualified.

## Previous bounded runtime evidence — SAT-B01m2a (November 20, 2026)

The [guarded first-message entry check](agent-canvas/FIRST-MESSAGE-ENTRY-BOUNDARY.md)
called the real installed SDK `LocalConversation.send_message` in a new owned,
network-disabled, nonprivileged container. A one-shot safety sentinel stopped
the call **before ambient plugins/hooks or tools initialized**. The fifth final-source
native attempt passed this deliberately narrow boundary: one observed entry,
zero model requests and tool executions, no persisted user message, and
confirmed conversation/container cleanup. See the [sanitized result](agent-canvas/first-message-entry-boundary-20261120.json)
and [engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-ENTRY.md).
Final offline validation: 496/496 Linux tests passed; Windows 481 passes
and 15 platform-specific skips.

**Application admission remains BLOCKED.** The effective tool map, real
ambient loading, a complete first message, server-level `run=False`,
inference accounting, individual approvals and ordinary SDK shutdown are not
qualified. No live model or deployment was activated.

## Previous source preflight — SAT-B01m slice 1 (November 20, 2026)

The [first-message source preflight](agent-canvas/FIRST-MESSAGE-SOURCE-PREFLIGHT.md)
checks eight exact public source files from the pinned installed SDK and
server against explicit SHA-256 identities and fixed AST call paths. It
establishes that a regular OpenHands agent may load ambient plugins, hooks,
skills, file agents and tools **even when a first message uses run=False**.
[Source-only result](agent-canvas/first-message-source-preflight-20261120.json)
and [checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-SOURCE.md)
record the exact evidence and boundaries. Linux: 478/478 offline tests passed;
Windows: 464 passed and 14 platform skips.

**This is NOT runtime tool-map or first-message qualification.** No message,
tool, SDK service or model was executed by this preflight. Application
admission remains BLOCKED, Gate 3 is unqualified and unattended coding is
not approved. A guarded native first-message/tool-loading observation is next.

## Previous engineering qualification — SAT-B01l (November 20, 2026)

The [application/session qualification](agent-canvas/APPLICATION-SESSION-QUALIFICATION.md)
exercised the real installed in-process ASGI app in a separate network-none,
CPU-only test container. All nine startup/shutdown/inventory stages and 22
authentication/workspace request cases passed in 47.203 seconds, with exact
owned-container and input cleanup. The [sanitized native summary](agent-canvas/application-session-qualification-20261120.json)
records 153 source pins and zero model requests, SDK tool executions or public
listeners. Linux validation passed 456/456 tests; Windows passed 443 with 13
explicit platform skips. See the [B01l engineering checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-APPLICATION-SESSION.md).

**Application admission remains BLOCKED.** Cookie deletion did not revoke a
retained session key; the tested cookie has a ten-year configured lifetime.
Browser/TLS, tool initialization, first-message behavior, leases, cumulative
inference accounting, approvals, normal SDK shutdown and compiled Canvas remain
unqualified. Gate 3 and unattended coding are not approved.

## Previous engineering state — SAT-B01k (November 20, 2026)

SAT-B01k qualifies the [real installed service factory](agent-canvas/SERVER-WORKSPACE-QUALIFICATION.md)
in a separately owned CPU-only container. The actual `ConversationService`
entered, created one fresh conversation without a message, and completed explicit
service, executor and event-loop cleanup. The first guarded native trial passed
in 35.781 seconds against 80 source/metadata/executable pins, with one genuine
Git repository check and a bounded Unix socketpair. The
[actual report](agent-canvas/server-workspace-qualification-20261120.json)
records zero model requests, SDK tool executions and unexpected guard denials,
plus confirmed owned-container and input cleanup. The full offline suite passed
364/364 on Linux; Windows recorded 352 passes and 12 explicit platform skips.
See the [server-workspace checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-SERVER-WORKSPACE.md).

Application admission remains **BLOCKED**. This is the direct dataclass service
factory, not qualification of `get_instance`, FastAPI, HTTP authentication, lease
lifecycle, lazy tool initialization, first-message behavior, inference or normal
SDK shutdown. The compiled Canvas route and unattended operation remain
unqualified.

SAT-B01j retains the earlier [installed Python SDK evidence](agent-canvas/INSTALLED-RUNTIME-QUALIFICATION.md)
in a separately owned CPU-only container. Real imports, full request validation,
launch resolution, Agent construction and an empty LocalConversation with
explicit close passed against 67 source/metadata pins. The probe observed the
required kernel boundaries and the host confirmed exact container/input cleanup.
The [actual report](agent-canvas/installed-runtime-qualification-20261120.json)
records zero model requests, SDK tool executions and unexpected guard denials.
Its independent default launcher retains the original direct-conversation scope
and unrun server stage. See the
[installed-runtime checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-INSTALLED-RUNTIME.md).
Application admission remains **BLOCKED**.

SAT-B01i implements the [offline pilot constructor and guarded reference-function
harness](agent-canvas/OFFLINE-PILOT-BUILDER.md). It constructs explicit public
inline settings and an owned four-file corpus, then exercises pinned upstream
launch, constructor and selected lazy-discovery functions with named synthetic
dependencies. It retains the terminal specification and built-in Finish control,
rejects candidate drift and records bounded guard evidence. That historical
reference-function evidence does not itself qualify installed validators,
runtime behavior, actual tool materialization or platform isolation. See the
[pilot-builder checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-PILOT-BUILDER.md).
Startup admission remains **BLOCKED**.

SAT-B01h adds a [joint saved-policy preview](agent-canvas/JOINT-POLICY-PREVIEW.md)
and an [isolated pilot construction plan](agent-canvas/ISOLATED-PILOT-PLAN.md).
The preview combines 32 dated Boolean/null comparisons into 16 historical
matches, 11 mismatches and 5 unknowns, with fixed public policy intentions.
It reads a pinned public ledger, refreshes no private observation, and emits no
replacement settings or launch request. The plan isolates future home, state
and workspace construction from existing profiles and ambient discovery.
See the [joint-policy checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-JOINT-POLICY.md).
Startup admission remains **BLOCKED**.

SAT-B01g adds a [bounded saved agent-profile catalog observer](agent-canvas/AGENT-PROFILE-OBSERVATION.md).
It validates the complete accepted catalog before resolving the settings UUID,
compares the selected agent's LLM reference with the saved top-level selection,
and projects fifteen saved controls without filling defaults. Paired in-memory
directory captures preserve existing state; skill discovery and effective
conversation policy remain unqualified. See the
[agent-profile checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-AGENT-PROFILE.md).
Startup admission remains **BLOCKED**.

SAT-B01f adds a [bounded saved LLM-profile observation](agent-canvas/LLM-PROFILE-OBSERVATION.md).
It derives one canonical filename from the verified settings snapshot, checks
the fixed parent directories, and requires matching source/settings/profile
observations from the stopped target. Selected flat-profile fields are compared
without loading application code or decrypting credentials. Evidence at the
captured state-volume root does not establish the effective runtime profile.
See the [profile checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-LLM-PROFILE.md).
Startup admission remains **BLOCKED**.

SAT-B01e adds a [reviewable new-conversation policy proposal](agent-canvas/POLICY-PROPOSAL.md)
and a bounded background-control projection. The proposal simulates six fixed
control groups while preserving both saved profile references. It emits no
settings replacement or executable launch request. The background diagnostic
separately resolves selected Git-sync, stream and retention controls, with an
optional stopped-container re-observation against the existing private snapshot.
See the [policy checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-POLICY-PROPOSAL.md)
for actual results. Startup admission remains **BLOCKED**.

SAT-B01d adds a [bounded offline saved-state collector](agent-canvas/OFFLINE-ADMISSION.md)
for the stopped Canvas container. It verifies installed source fingerprints,
checks all observed containers sharing the state volume, and requires two
matching exact-file captures before projecting selected settings and automation
database fields. The diagnostic always reports startup admission as **BLOCKED**:
conversation/action evidence, complete retention effects, effective runtime
policy, cumulative accounting and exact-instance cleanup remain unqualified.
See the [offline admission checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-OFFLINE-ADMISSION.md).

SAT-B01c prepared a [bounded live qualification plan](agent-canvas/LIVE-QUALIFICATION.md),
a [machine-readable scope and budget](agent-canvas/qualification-plan.json), and
a [read-only development prompt](agent-canvas/prompts/SUPERVISED_QUALIFICATION_READONLY.md).
The first proposed task reads contributor guidance and proposes one README link
improvement in the conversation; it applies no edit. The plan is not released
for execution. The partial offline report does not close its release gates.
See the [plan checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-QUALIFICATION-PLAN.md).

SAT-B01b makes supervised startup and verification report checked evidence.
A shared guard validates the exact Compose and runtime configuration before
model startup or commands inside the container. Native command failures stop
verification, and initialization requires `/ready` with the expected JSON.
All 142 offline guard cases passed on Windows after reproducing the original
failures. The actual stopped configuration passed read-only checks; the real
verifier correctly refused to report success while the container was stopped.

SAT-B01a's managed model key, unique instance and reported context/parallel
checks remain in place, including native readback after loading. These repairs
are verified development code; existing desktop shortcuts still invoke older
checkouts. See the [supervised preflight guide](agent-canvas/PREFLIGHT.md).

SAT-A02 adds a bounded, read-only report for LM Studio, supervised Canvas and
hardened management:

```powershell
python -B satelligence/runtime_status.py --json
```

The report distinguishes loaded-instance evidence, route availability, server
startup signals and checks that remain untested. It contacts five fixed loopback
GET endpoints without starting services or loading a model. Exit 0 means a
report was produced; it does not mean the deployment is ready. See the
[runtime report guide](satelligence/RUNTIME-STATUS.md).

Server-workspace development uses `satelligence/server-workspace-20261120`
on published installed-runtime commit `87d8ab0b2adb7188e0f007c056c7f3d8ba4cc16d`.
The earlier development branches and historical evidence remain separate.
The executable launch source remains pinned to verification commit
`8fa49d1c7fcbab9303c22eb3f654f1a39d6d7cd0` and its separate Windows checkout. Main and recovery remain at
`6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463` and
`e8e552c2a9f424eda4f6cee58b185704aa01529b`; PR #1 stays draft and unmerged.
Historical Gates 0–2 remain recorded; Gate 3 is **not certified**.
The dated setup sections below describe prior delivery and tests, not current
service readiness.

See the [supervised verification checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-VERIFICATION.md),
[managed-model preflight checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-20-PREFLIGHT.md),
[runtime diagnostics checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-19-READINESS.md),
[previous controller-status checkpoint](satelligence/ENGINEERING-CHECKPOINT-2026-11-19.md)
and [prioritized engineering backlog](satelligence/ENGINEERING-BACKLOG.md).

## Satelligence supervised local prompt interface (November 16, 2026)

For the **supervised workflow delivered November 16**, open
http://127.0.0.1:18330/canvas using the **Satelligence - Prompt Studio**
desktop shortcut. The pinned OpenHands frontend uses local LM Studio Qwen and
now mounts only the clean development MTerm-CLI clone, not the parent folder
containing Satelligence recovery worktrees. Begin with the
[reusable supervised engineering prompt](agent-canvas/prompts/SATELLIGENCE_LOCAL_ITERATION.md).
Tool confirmations and human review are required; this interface is not
certified for unattended coding, cloud publishing or deployment. See
[supervised Canvas instructions](agent-canvas/README.md) and the [verified Prompt Studio delivery report](agent-canvas/PROMPT-STUDIO-DELIVERY-2026-11-16.md).

The hardened Gate 2 read-only continuity qualification passed, but the first
Gate 3 coding task remains recorded as blocked after a verifier handoff issue.
Its independently GREEN one-line credential-filter change was separately
preserved as a local MTerm commit
`6df495494a6f7b3ef6cfec5093f9d3344e86b9e7`. Do not requeue the failed
task or claim unattended coding certification based on that salvage.

## Qwen coding agent (November 13, 2026)

An isolated OpenHands Agent Canvas installation now lives under [agent-canvas/](agent-canvas/README.md). Its image, Compose settings, launcher, verification scripts and bounded prompts are versioned. The working copy of MTerm-CLI in the agent's Docker mount is **separate** from the developer's existing production/dirty checkout. The agent is configured with local-only `openai/mtech-local` through LM Studio; no hosted API billing key is supplied. Default agent runs have 12 iterations and ask for confirmation.

The managed model context was raised from 8,192 to **24,576** tokens after a successful memory estimate, load, and a live 4+4 inference check. The tested older 8,192-token measurements below remain historical. If VRAM pressure becomes disruptive, unload the model via **Local AI - Release GPU** and reduce context deliberately. This context increase does not establish correctness for large autonomous tasks.

Start the agent with the **Start Qwen Engineering Agent** desktop shortcut, use http://127.0.0.1:18330/canvas, and stop its container separately with **Stop Qwen Engineering Agent**. Nothing starts at boot. Model weights are still local and outside Git.


## Current verified setup - November 13, 2026

Use **M-TechLabs Local AI** on the desktop to start, and **Local AI - Release GPU** before gaming. Keep the **M-TechLabs - Balanced (Recommended)** preset. The model stays local; it is not GPT-5.6 and no cloud fallback is configured.

The latest revalidation kept LM Studio and the existing 27B model, verified old-download cleanup, corrected excessive resident system-memory use, and passed 16/16 final-profile inference checks plus six launcher safety tests. The launcher requires at least 8 GiB available physical RAM before loading. Model-memory locking and mmap are explicitly disabled for this tested Windows/Vulkan configuration. These are not universal settings for other hosts.

[Read the current validation and cleanup report](docs/revalidation-2026-11-13.md). The older November 12 measurements below are historical. API sensitive-data and verbose logging are now disabled. The model and API are left unloaded/stopped after validation, so nothing starts consuming GPU memory at boot.

For a read-only repeat inventory: `python scripts/inventory_models.py --summary`. Reports are timestamped under ignored `.state`. For launcher safety tests without loading a model: `python scripts/test_launcher.py`. Configuration scripts require PowerShell 7 (`pwsh`).


On-demand local inference for the gaming PC now, with versioned configuration for a future homelab host. This is a local chat/model-serving deployment, not a replacement for Codex, AGY, Antigravity, or an autonomous agent fleet.

## Daily use

Double-click **M-TechLabs Local AI** on the desktop. It opens LM Studio and loads the managed model. Select the loaded **mtech-local / Qwen3.8 27B** model in Chat if it is not already selected. **M-TechLabs - Balanced (Recommended)** is the everyday preset; the same settings are installed as per-model defaults. Start a new conversation when switching modes.

Before gaming, double-click **Local AI - Release GPU**. It unloads only this deployment's model and stops the local API if no other models remain. It does not close coding tools, stop Docker, or touch tunnels. Closing the LM Studio window alone is not a reliable way to unload a model. There is **no idle unload timer**; use the Release GPU shortcut to reclaim VRAM.

**Balanced** enables thinking with a 1,024-token thinking budget and a 3,072-token overall output cap. **M-TechLabs - Quick (No Thinking)** is an optional faster mode with a 2,048-token output cap. Quick mode passed one smoke run but failed a decimal comparison on a repeat run, so it was rejected as the default. For numerical and logical work, use Balanced and verify important results. Neither profile guarantees correctness or GPT-5.6 parity.

## Installed baseline

| Component | Configuration |
|---|---|
| Application | LM Studio 0.4.28 build 2; official signed Windows installer |
| Model | Qwen3.8-27B, LM Studio Community Q4_K_M GGUF |
| Weight file | 16,810,714,336 bytes; revision and SHA-256 in `config/model-manifest.json` |
| Runtime | llama.cpp Vulkan, Windows x86-64 AVX2, tested 2.73.0 |
| Hardware | Radeon RX 7900 XTX 24 GB; 64 GB system RAM |
| Load | Maximum GPU offload, GPU KV cache, 8,192-token context, one parallel slot |
| Ordinary responses | Bounded thinking on; thinking budget 1,024, output cap 3,072 tokens |
| Flash Attention | Explicitly off: this tested Vulkan/model combination reported an unsupported operation |
| Network | `127.0.0.1:1234` only; no CORS option, public listener, tunnel, MCP, or cloud fallback |
| Startup | On demand; no startup service or scheduled task |

Inference stays on this machine. The application can still contact its vendor for update/catalog operations, and model installation requires downloading weights. Text chat is configured; vision files were not installed. No cloud API key is needed.

## Files and reproduction

Configuration is tracked; weights, logs, local inventories, backup settings, and conversations are not. Model files live under `%USERPROFILE%\.lmstudio\models`, outside this repository. The installer-created **LM Studio** shortcut remains available for the unwrapped application.

Prerequisites for another Windows host: PowerShell 7, Python 3.12 or newer, `curl.exe`, and supported GPU drivers. No global Python packages are installed by this repository.

```powershell
winget install --id ElementLabs.LMStudio --exact --version '0.4.28+2' --source winget --scope user --silent --accept-source-agreements --accept-package-agreements --disable-interactivity
# Launch LM Studio once, then quit it before applying configuration.
& "$env:USERPROFILE\.lmstudio\bin\lms.exe" bootstrap -y
.\scripts\Download-Model.ps1
.\scripts\Apply-Configuration.ps1
.\scripts\Create-Shortcuts.ps1
python .\scripts\local_ai.py start --console
python .\scripts\smoke_test.py
python .\scripts\local_ai.py stop --console
```

The selected Vulkan engine must be installed in LM Studio; validate the engine version on a new host. Runtime auto-updates are disabled after applying configuration so an untested engine is not silently substituted. Update deliberately, rerun tests, and record the new version. Installer availability and runtime compatibility can change.

The download script uses an immutable model revision, checks byte count and SHA-256, supports resuming a partial file, and refuses to overwrite a different complete file. It does not delete old models. `Apply-Configuration.ps1` refuses to edit settings while LM Studio is running and backs up settings locally under ignored `.state`.

## Verification and troubleshooting

See `docs/validation-2026-11-12.md` for measured results. Repeat the smoke suite after changing models, quantization, runtime, drivers, or context size. The suite covers elementary arithmetic, decimal comparison, logic, JSON, Python comprehension, and a tightly validated arithmetic-only generated function. It is not a comprehensive reasoning benchmark.

Launcher errors appear in a dialog; diagnostic output is in `.state/launcher.log`. If another LLM is loaded, the launcher refuses to pile this model into VRAM. Unload the other model in LM Studio first. Long chats and games competing for VRAM can increase latency; release the model before gaming. Native model prompt templates are preserved.

Do not add agents, automatic retries, external tools, public access, or background workloads until the workload and resource limits have been explicitly reviewed. No CI workflow or recurring job is included.

## Migration

See [homelab migration](docs/homelab-migration.md), [cleanup scope](docs/cleanup-2026-11-12.md), and [security boundaries](SECURITY.md).

## Primary references

- https://lmstudio.ai/docs/cli/local-models/load
- https://lmstudio.ai/docs/app/presets
- https://lmstudio.ai/docs/app/advanced/per-model
- https://lmstudio.ai/docs/developer/rest/chat
- https://huggingface.co/Qwen/Qwen3.8-27B
- https://huggingface.co/lmstudio-community/Qwen3.8-27B-GGUF

Third-party model/runtime/application licenses remain their respective owners' licenses. Model weights and application binaries are not redistributed here.

## Satelligence recovery and bounded controller

The explicitly authorized Satelligence recovery is documented in [the November 15 recovery record](satelligence/RECOVERY-2026-11-15.md), [operations and recovery](satelligence/README.md), and [machine-readable acceptance](satelligence/acceptance-summary.json). Phase 01 installation and the complete repository check passed (1,570 tests passed, 12 skipped). The isolated controller, relay and runtime boundary checks are implemented and tested.

The [progress recovery record](satelligence/PROGRESS-RECOVERY-2026-11-15.md) adds host-owned milestone receipts and approval decisions that survive conversation condensation and controller interruption. A live read-only qualification completed four inspections, crossed two actual condensations, survived a killed controller process and reached FINISHED after recorded development corrections.

**Satelligence remains NOT READY for unattended coding.** In the November 15
recovery record, the separately released smaller helper task failed its first
GREEN check and then hit the repeated-inspection guard in its second attempt.
Those two coding task records remain blocked, with their histories and budgets
preserved; that checkpoint produced no MTerm source commit or PR. The later
[November 16 verifier recovery](satelligence/GATE3-VERIFIER-RECOVERY-2026-11-16.md)
separately preserved the reviewed credential-filter edit as local MTerm commit
`6df495494a6f7b3ef6cfec5093f9d3344e86b9e7`, while leaving its original Gate 3
task blocked. That salvage does not certify the autonomous coding loop. No
production deployment, automatic merge, unrestricted host execution or Windows
startup task was added by these recovery steps.
