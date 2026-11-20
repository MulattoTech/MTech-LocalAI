# SAT-B01m2f-a — real started EventService, owned lease and no-run message

## Qualified boundary

The real installed OpenHands EventService.start() completed with a new synthetic StoredConversation and genuine SDK agent in an owned, CPU-only, network-disabled Docker container. It claimed a local conversation lease (generation 1, 60-second TTL), kept the lease during a lease-guarded write, and released it on EventService.close(). One synthetic user message was delivered through the installed EventService.send_message(run=False) method. A fresh EventLog/LocalFileStore independently reloaded the persisted message event from disk.

The server run method was explicitly trapped and observed zero calls. There were zero agent runs, model requests, SDK tool actions or user shell commands. The actual initialized tool map remained exactly finish and terminal. The prior fixture-scoped owned tmux recovery completed, leaving zero tmux/shell processes or sockets, and the disposable test container was removed.

**This is real EventService startup and a single-owner lease, not an authenticated HTTP test.** There was no ASGI application request, session cookie, HTTP message route, competing lease owner, user profile or active model. Application admission, Gate 3 and unattended coding remain BLOCKED.

Parent: f6d0137ed561ff7c0c164b3c0c29ed1100f4f5c2 (draft PR #22).
Development worktree: C:\Tools\Dev\MTech-LocalAI-StartedEventService-20261120, branch satelligence/started-event-service-20261120.

## Exact native evidence and source control

The passing result is owned attempt 6, REAL_STARTED_EVENT_SERVICE_LEASE_NO_RUN_QUALIFIED. Its receipt SHA-256 is 2f7025863382198a2d3bdc193409d43aa65eb084ebf66643cf1ab57c887e8ad9, passing probe source SHA-256 c853c9816ca8701c03cb40d0fbbe78704aafce6179f2bbc0844b731f97473baf. The raw log remains ignored. Attempts 1–5 remain blocked and separately retained, with their individual containers removed. They documented conservative Git/subprocess argument checks, type mismatch corrections, diagnostic guard behavior and a final audit-event expectation correction. None is represented as a pass.

[Sanitized public result](../agent-canvas/started-event-service-qualification-20261120.json), SHA-256 7b41747b1da84fabef5c386878efd7278d9cf0b9b0fd0403d38f073f9c8919a2.

The [additional source contract](started-event-service-source-contract-20261120.json), SHA-256 e7e0120e3171a4feecf6b699f1d310dbfb6016658759fe1f06fb3528c1bba1b3, pins five public installed sources: EventService, conversation lease, agent-server models, SDK Git utilities and async utilities; it also pins the exact /usr/bin/git binary. The inherited source contracts, tmux executable, cleanup source and Python asyncio self-pipe source pins remain unchanged. The pinned installed image is sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1.

The fresh synthetic workspace contains only the two minimal .git metadata files (HEAD and config) with no commits, remotes or hooks. EventService.start() performed exactly one Git validation subprocess call, strictly matched to git rev-parse --git-dir in the synthetic workspace and the pinned SDK caller. The lower-level os.posix_spawn audit event was *not* emitted for this Python subprocess path; no claim is made that it was. Arbitrary Git, shell commands and networking remain unapproved.

The real EventService claimed a synthetic-owned lease with generation 1 and a 60-second TTL. The test checked its lease file and owner identity before message delivery, used the actual lease guarded_write lock after durable persistence, and required the lease file to be absent after service close. A competing lease owner and lease-loss recovery remain untested.

## Preservation and safety

Native execution used a new collision-checked container with --network none, --read-only, nonroot 10001:10001, dropped capabilities, no-new-privileges, 2 CPUs, 3 GiB memory, 128 PIDs and a fresh tmpfs workspace/state. Docker --init reaped owned terminal children. Only fixed public source inputs were mounted read-only. No host Docker socket, saved profiles, existing project checkout, model artifacts, Cloudflare resources or prior conversation state were mounted.

The actual agent initialized terminal and Finish definitions; the test neither invoked an SDK tool nor started an agent run. The synthetic message was persisted to the owned EventLog and read back by a separately constructed EventLog. The run branch was explicitly denied. The tmux cleanup used the separately qualified fixture-only ownership policy; **normal SDK-only tmux shutdown remains unqualified**. All owned containers were removed; original stopped containers and existing jobs remained untouched. The loaded-model state was NOT_QUERIED.

## Final independent validation

The ignored final receipt is .state/b01m2f-final/final-validation.json, SHA-256 099f71604d2b7468f6f1f6dc890622d6cba8f62ac721e710cf894f81bdf76dae.

| Check | Final result |
|---|---|
| Linux offline Python suite | 607/607 passed, zero skips/failures |
| Windows offline Python suite | 584 passed, 23 explicit platform skips, zero failures |
| Python syntax | 86 Python source/test files AST-parsed |
| Native passing started-service observation | Attempt 6, source and receipt hashes independently checked |
| Earlier native attempts | Five blocked and retained, all owned containers cleaned |
| Added installed-source verification | Five exact source files plus pinned Git executable |
| Final Linux test isolation | New network-none, read-only, nonroot test container removed |

An earlier final Windows run reported one intermittent failure in a pre-existing 120-millisecond network-budget test; its exact log SHA-256 is 0ffea52a36267f2e4c665b59297cc72e42f35c5a04c3e58898a5a33ec83adc10, retained separately in ignored evidence. No unrelated source/test was silently modified. The subsequent complete Windows and Linux final runs passed; this does not prove the timing-sensitive test is free from flakes.

## Still blocked and next

SAT-B01m2f-b should independently qualify competing-owner lease refusal and an authenticated HTTP run=False first-message request under the actual ASGI application lifecycle, including real session authorization and durable event readback. This milestone did not execute the HTTP endpoint and must not be presented as doing so.

Nonempty real-user plugins/skills/hooks, cookie-deletion/retained-session-key revocation, per-action tool approvals, cumulative all-attempt inference accounting, shell-command execution, stop/cancel and exact-instance release, normal SDK/interpreter shutdown, compiled Canvas, full SAT-B01 and Gate 3 remain unqualified.

**Application admission remains BLOCKED. No model inference, live deployment or unattended coding is authorized.**
