# Satelligence engineering backlog

Reconciled November 20, 2026 (America/Chicago). Source of current implementation and preservation observations:
[started EventService and lease checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-STARTED-SERVICE.md).
The preceding [server no-run message checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-SERVER-NO-RUN.md)
preserves the earlier attached-real-conversation method test.
The preceding [owned terminal/tool-map checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-OWNED-TOOLMAP.md)
preserves the two-tool initialization and reusable fixture cleanup evidence.
The preceding [terminal backend lifecycle checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-TERMINAL-BACKEND.md)
retains the original SDK-only cleanup limitation and recovery observations.
The previous [ambient discovery/tool boundary checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-AMBIENT-TOOL.md)
retains the separate plugin/agent/terminal-constructor observations.
The prior [guarded first-message entry checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-ENTRY.md)
retains the first direct-SDK message-entry observation.
The earlier [first-message source checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-SOURCE.md)
records the pinned static call-path preflight.
The preceding [application/session checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-APPLICATION-SESSION.md)
retains the installed ASGI/session evidence.
The earlier [server-workspace checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-SERVER-WORKSPACE.md)
retains the separately qualified no-message service factory.
The [installed-runtime checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-INSTALLED-RUNTIME.md)
retains the earlier direct-conversation qualification and its independent default launcher.
The [pilot-builder checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-PILOT-BUILDER.md)
retains the prior offline constructor and reference-function evidence.
The [joint-policy checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-JOINT-POLICY.md)
retains the prior preview and construction specification. The
[saved LLM-profile checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-LLM-PROFILE.md)
retains the dated selected LLM-profile observation.
The [policy-proposal checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-POLICY-PROPOSAL.md)
retains the in-memory proposal and selected background-control evidence.
The [offline admission checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-OFFLINE-ADMISSION.md)
retains the initial stopped-container capture.
The [qualification-plan checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-QUALIFICATION-PLAN.md)
retains the unreleased live plan.
The [supervised verification checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-VERIFICATION.md)
retains SAT-B01b's implementation and test evidence.
The [managed-model preflight checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-PREFLIGHT.md)
retains SAT-B01a's evidence.
The [runtime diagnostics checkpoint](ENGINEERING-CHECKPOINT-2026-11-19-READINESS.md)
retains SAT-A02's evidence; the
[prior controller-status checkpoint](ENGINEERING-CHECKPOINT-2026-11-19.md)
retains SAT-A01's evidence. Satelligence /
MTech-LocalAI is the primary project; MTerm is an integration dependency.
GitHub tracker: [issue #2](https://github.com/MulattoTech/MTech-LocalAI/issues/2).
Historical Gates 0–2 remain recorded; Gate 3 is not certified. Recovery PR #1
remains draft. Implementation, deterministic tests, real sandbox/model tests,
independent acceptance, and release must be reported separately.

## Immediate work

### SAT-A01 — Make controller status read-only — implemented and verified; integration pending

- **Problem / outcome:** The prior status command initialized missing state and took the controller execution lock. The repair reads existing task state without task, schema, or budget mutation; SQLite coordination sidecars may be maintained.
- **Acceptance:** Existing state is inspected without that lock; missing state does not create directories or a database; focused regression tests prove both behaviors and preserve mutation-command protection.
- **Dependencies:** Existing recovery branch; CPU-only implementation and independent review. Final controller suites passed 216/216 on Windows and Linux, with independent review and a preserved-state live read. See the prior controller-status checkpoint for source hashes and integration state.

### SAT-A02 — Bounded runtime readiness diagnostics — implemented and verified; integration pending

- **Problem / outcome:** Stopped or unreachable components make availability unclear; provide a read-only report distinguishing LM Studio, supervised Canvas, and hardened management.
- **Acceptance:** Bounded probes classify refusal, timeout, malformed responses, and usable endpoints; failures identify an actionable next step without exposing credentials. HTTP health is never reported as inference acceptance.
- **Implementation:** Standalone `runtime_status.py`, five fixed loopback GETs, finite per-probe/shared deadlines, bounded wire/body/configuration reads, native loaded-instance identity checks, and safe next steps. Independent review and all 28 fixtures passed on Windows and Linux. The ten-second live report recorded five timeouts and unknown model state; protected files and stopped containers were unchanged. See [the report guide](RUNTIME-STATUS.md) and runtime diagnostics checkpoint for exact tested hashes and results. No automatic startup, loading, or state repair.

### SAT-B01 — Recover the supervised development workflow — startup and verification repairs verified; live acceptance pending

- **Problem / outcome:** Prior inspections found unreachable endpoints and stopped containers; establish the on-demand startup prerequisites and restore a usable supervised local session during an approved workload window. A stopped service alone does not establish a defect.
- **Acceptance:** Scoped mounts and local-only model configuration verified; start/stop and conversation recovery checked; one authorized supervised task completes with receipts and manual tool approvals.
- **Dependencies:** SAT-A02, observed runtime diagnostics, available GPU and approved inference workload. Preserve existing conversations and unrelated containers.
- **SAT-B01a completed:** Native model key/type/unique alias and reported context/parallel settings now gate reuse and post-load success. PowerShell delegates once before Compose. Thirty Python tests passed on Windows and Linux; two offline PowerShell guard cases passed after reproducing the old bypass. Fresh stopped-container configuration, exact supervised workspace, local image and shortcut targets were inspected. Existing shortcuts still point to older code; no runtime was started. See [the preflight guide](../agent-canvas/PREFLIGHT.md).
- **SAT-B01b completed:** Shared checks enforce the full allowed host path, exact volumes/ports, pinned local image, effective environment and configured security/resource constraints. Startup validates before model/Compose mutation, forbids image build/pull, and waits for initialization. Verify checks each captured-ID Git/curl result and HTTP response before its scoped PASS. All 142 offline Windows guard cases passed; the original source failed 138 of those cases. Four Windows policy checks passed. The reviewed helper matched actual stopped metadata; real Verify exited 1 without a PASS because Canvas was stopped. These results do not qualify live inference or a supervised task.
- **SAT-B01c completed:** Prepared an exact-source [runbook](../agent-canvas/LIVE-QUALIFICATION.md), [structured plan](../agent-canvas/qualification-plan.json), and [read-only prompt](../agent-canvas/prompts/SUPERVISED_QUALIFICATION_READONLY.md). The first probe reads bounded contributor/README content and proposes a one-line link improvement without applying it. One attempt/conversation, cumulative operator ceilings of eight agent steps, ten inference requests, four external reads, six approvals overall, and twenty minutes including five for cleanup are explicit; runtime enforcement and all-attempt accounting remain unqualified. No live execution or source-editing acceptance was awarded.
- **SAT-B01d implemented partial evidence; complete admission pending:** The [offline collector](../agent-canvas/OFFLINE-ADMISSION.md) pins installed public code, the stopped target and local state volume; inventories observed shared writers; and requires two matching bounded captures of settings, automation DB and sidecars. Conditional selected-field/table projections reject unknown schema and preserve source files while reading WAL through an owned disposable copy. The report always remains BLOCKED. Installed package/source evidence does not attest to the compiled agent server, and a known-file HEAD interface does not enumerate unknown conversation/workspace children.
- **SAT-B01e implemented partial policy/background evidence:** The [policy review](../agent-canvas/POLICY-PROPOSAL.md) proposes six fixed control groups through seven in-memory assignments, preserves both saved profile references, and emits no settings replacement or launch request. The separate background diagnostic projects bounded private overrides and selected configured environment values under pinned public mappings. Optional stopped-container observation rechecks nineteen public files and requires two fresh private-file passes to match the earlier snapshot under four guards. Automatic Git-sync eligibility, stream-supervisor selection and retention settings remain separate from startup effects and full runtime qualification.
- **SAT-B01f implemented partial saved-profile evidence:** The [LLM-profile observer](../agent-canvas/LLM-PROFILE-OBSERVATION.md) derives exactly one canonical filename from the verified settings reference and inspects it at the captured state-volume root. Separate metadata-only parent-directory checks, four matching guards and paired source/settings/profile reads constrain acquisition. Seventeen core flat-profile comparisons preserve missing-field uncertainty; provider connections, credentials, agent-profile catalog resolution and effective runtime selection remain separate. No profile-store import, secret decryption, catalog search, private profile artifact or application occurs.
- **SAT-B01g implemented partial saved agent-profile evidence:** The [agent-profile observer](../agent-canvas/AGENT-PROFILE-OBSERVATION.md) reads a bounded directory archive into memory, validates every accepted schema-4 identity and resolves the saved UUID uniquely. It compares the selected LLM reference with the existing settings selection and projects fifteen saved controls. Fixed parent-directory HEADs, four guards and two matching catalog/source/settings observations constrain acquisition. No catalog is extracted or persisted, and no profile store is imported. Public/user/project skill discovery, whole-profile loadability and effective conversation behavior remain unqualified; null resource selectors and empty exclusion lists never count as disabled resources.
- **SAT-B01h implemented offline joint review and isolated construction specification:** The [joint preview](../agent-canvas/JOINT-POLICY-PREVIEW.md) reads a pinned public ledger derived from the two prior safe receipts and pairs 32 dated comparisons with explicit public intentions. The historical total is 16 matches, 11 mismatches and 5 unknowns, with no current joint binding or simulated-after score. The [isolated plan](../agent-canvas/ISOLATED-PILOT-PLAN.md) separates saved-schema targets from future inline construction, stored memory, ambient plugins/hooks/file agents and cumulative accounting. No private observation is refreshed or runtime created.
- **SAT-B01i implemented offline constructor and selected reference-function qualification:** The [builder and harness](../agent-canvas/OFFLINE-PILOT-BUILDER.md) produce strict explicit public inputs, materialize the exact four-file corpus in owned test storage and execute pinned upstream launch/finalization/settings plus selected lazy plugin/file-agent bodies in a fresh guarded Python child. Named synthetic models replace full SDK construction; terminal plus Finish is constructor intent, not a fully initialized tool map. The new corpus prompt replaces full-checkout assumptions while preserving the prior read commands. No SDK server, model or conversation is activated.
- **SAT-B01j implemented and qualified the guarded installed direct-conversation route:** The [installed-runtime qualifier](../agent-canvas/INSTALLED-RUNTIME-QUALIFICATION.md) verifies 67 pins, imports actual packages, validates the real request, resolves/finalizes the inline launch and constructs/closes a fresh empty LocalConversation. A separately owned network-none, read-only, nonprivileged CPU container supplies observed kernel boundaries; exact-ID cleanup is confirmed. Source-bound IPv6 and disposable hard-link capability checks preserve real results and cleanup. Its historical native report has zero model/tool requests, subprocess attempts or unexpected guard denials. Its independent default launcher retains an unrun server stage because that original corpus requires a Git prerequisite; SAT-B01k qualifies a separate owned-workspace route below. Its historical 336-test suite passed on Linux; Windows recorded 332 passes and four explicit platform skips.
- **SAT-B01k implemented and qualified the installed no-message service factory:** The [server-workspace qualifier](../agent-canvas/SERVER-WORKSPACE-QUALIFICATION.md) preserves the B01j baseline and adds an owned four-file workspace with a minimal real Git repository. The actual `ConversationService` dataclass entered, created one conversation without a message, and completed explicit service, executor and event-loop cleanup. The first guarded native trial passed in 35.781 seconds, verified all 80 pins, performed one genuine Git check and one bounded Unix socketpair, and confirmed exact container/input cleanup. The [native report](../agent-canvas/server-workspace-qualification-20261120.json) records zero model requests, SDK tool executions or unexpected guard denials. Final offline suites recorded 364/364 passes on Linux and 352 passes with 12 explicit platform skips on Windows. `get_instance`, FastAPI, HTTP authentication, lease lifecycle, lazy tools, first-message behavior, inference, compiled Canvas and normal SDK shutdown remain unqualified; application admission stays **BLOCKED**.
- **SAT-B01l implemented and qualified the owned in-process ASGI/application-authentication boundary:** The [application-session qualifier](../agent-canvas/APPLICATION-SESSION-QUALIFICATION.md) runs the genuine installed application lifespan and 22 fixed session/workspace HTTP cases without a public listener. The seventh native trial passed nine stages and all 22 cases in 47.203 seconds, with exact container/input cleanup and zero model or tool requests. The [sanitized result](../agent-canvas/application-session-qualification-20261120.json) retains 153 pins; Linux 456/456 tests passed, Windows 443 passed with 13 platform skips, and all 236 transferred Linux evidence files matched their hashes. Cookie deletion did not revoke a retained session key; the cookie lifetime is configured for ten years. Browser/TLS, key revocation, lazy tools, first-message behavior, leases, cumulative inference/approval budgets, compiled Canvas and normal SDK shutdown remain unqualified. Admission stays **BLOCKED**. See the [B01l checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-APPLICATION-SESSION.md).
- **SAT-B01m source-only preflight implemented; actual tool/message runtime pending:** The [source preflight](../agent-canvas/FIRST-MESSAGE-SOURCE-PREFLIGHT.md) checks eight exact installed SDK/server source hashes and AST call ordering without executing those paths. It confirms regular send_message(run=False) may eagerly initialize the agent, discover ambient plugins/skills/file agents/hooks, and resolve default/runtime tools. Source-only review has seven passing stages; Linux offline suite 478/478 passed and Windows 464 passed with 14 platform skips. No tool or model was executed, the compiled runtime remains unqualified, and readiness stays BLOCKED. See [the checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-SOURCE.md).
- **SAT-B01m2a guarded entry boundary qualified; full first-message and tool map still pending:** The [direct SDK entry probe](../agent-canvas/FIRST-MESSAGE-ENTRY-BOUNDARY.md) constructed a genuine owned no-message conversation and called real `LocalConversation.send_message` with a one-shot test sentinel at `_ensure_plugins_loaded`. The fifth final-source native attempt passed; three blocked attempts and one earlier successful source version are retained: one pre-ambient trap, one source-pinned local IPv6 capability bind with observed close, no unexpected process/network audit events, no persisted user message, zero model/tool requests and exact owned container cleanup. Linux offline 496/496; Windows 481 passes and 15 platform skips. This **does not** qualify actual ambient loading, initialized tools, effective tool map or server `run=False`. [Evidence checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-ENTRY.md).
- **SAT-B01m2b three bounded native discovery/tool-constructor stages passed; full tool map pending:** The [ambient/tool qualifier](../agent-canvas/AMBIENT-TOOL-BOUNDARY.md) exercised genuine installed `load_available_plugins` and `register_file_agents` against fresh owned state and confirmed each returned empty. The third stage reached the configured terminal-tool `TerminalExecutor.__init__` through real `AgentBase._initialize`, then trapped before any tmux or subprocess session started. All three native stages passed with no model/tool action, no persisted first message and exact cleanup. Linux offline 519/519; Windows 504 passes plus 15 platform skips. Source review: seven added exact installed files. See [checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-AMBIENT-TOOL.md). Full effective tool map, nonempty plugin/hook behavior and server `run=False` remain unqualified.
- **SAT-B01m2c real tmux pool startup and owned recovery verified; normal SDK cleanup remains BLOCKED:** The [terminal-backend qualifier](../agent-canvas/TERMINAL-BACKEND-QUALIFICATION.md) exercised exact-image tmux version detection and a real `TerminalExecutor` default tmux-pool startup in owned network-disabled state. The final pool trial required `Server.kill()`, a container init process for zombie reaping, and removal of the exact verified stale socket after no live tmux/shell process remained; SDK-only `close()` left those resources behind. All 11 previous blocked pool trials remain retained. No agent shell action, model call or first message was sent. Linux offline 541/541; Windows 525 passes plus 16 platform skips; 10 source pins, exact tmux binary and independent libtmux cleanup source checked. See [checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-TERMINAL-BACKEND.md). The effective agent tool map and ordinary SDK/interpreter shutdown are not qualified.
- **SAT-B01m2d synthetic owned tool map qualified:** The [owned cleanup and toolmap qualifier](../agent-canvas/OWNED-TERMINAL-TOOLMAP.md) verifies pinned tmux sources, exact UID/root/server/socket identity, source-bound server termination, child process reaping and exact stale socket removal. A real installed OpenHands agent then initialized two tools, finish and terminal, in owned CPU-only state. No user message, agent run, tool action or model request. Linux 572/572; Windows 554 passes plus 18 platform skips. The reusable recovery remains fixture-only; SDK-only close did not qualify and the live deployment was not modified. [Checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-OWNED-TOOLMAP.md).
- **SAT-B01m2e actual server method and durable message passed in owned synthetic state:** The installed EventService.send_message(run=False) method delegated into a genuine initialized LocalConversation and saved one synthetic user MessageEvent. A separate EventLog/LocalFileStore independently reloaded the event from disk; no server-run branch, agent run, tool action or model request occurred. Source-pinned event-loop self-pipe sockets closed; the known owned tmux recovery left zero residual resources. Native attempt 4 passed, with three earlier blocked attempts retained. Linux 589/589; Windows 567 passes plus 22 platform skips. This did not call EventService.start() or test an HTTP message request, leases or real-user profiles. [Checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-SERVER-NO-RUN.md).
- **SAT-B01m2f-a real EventService.start and owned lease qualified in synthetic state:** One synthetic owner claimed a generation-1 lease, delivered a no-run message under real installed EventService, verified the disk event through a new EventLog, used a lease-protected write, then released the lease and cleaned up the owned terminal pool. The source-bound Git repo validation ran only git rev-parse --git-dir against a fresh synthetic repository. Native attempt 6 passed; all five earlier refusals were retained. The effective tools were finish and terminal; no SDK action, agent run or model request. Linux 607/607 passed; Windows 584 passed with 23 platform skips. One intermittent earlier Windows timing-test failure was preserved rather than silently changed. [Checkpoint](ENGINEERING-CHECKPOINT-2026-11-20-STARTED-SERVICE.md).
- **Next bounded preparation:** SAT-B01m2f-b should qualify competing lease owner rejection and authenticated HTTP run=False message delivery under the actual owned ASGI lifecycle, without model inference or tool actions. Nonempty real-user plugins/hooks, retained-key revocation, per-action approvals, cumulative accounting, normal SDK shutdown, compiled Canvas, exact model release and Gate 3 remain blocked.
- **SAT-B01d/e/f/g/h/i/j/k/l remaining:** For reuse of the existing Canvas deployment, qualify conversation catalog, interrupted-state/pending-action associations and workspace retention effects. The isolated direct-conversation and service-factory boundaries and the installed in-process application/selected authentication cases are now observed; initialized tools, first-message behavior, long-lived key revocation and old-state exclusion through later branches remain unqualified. Both paths still require effective live policy, cumulative all-request accounting, individual approvals and exact-instance cleanup before live release. No service boot, model load, database migration, settings repair or job clearing is authorized merely to complete an inspection.
- **Later live acceptance:** After release prerequisites and a fresh authorized GPU/workload window are satisfied, execute the read-only probe with model/profile readback, real per-action approvals, passive conversation recovery, unchanged source and confirmed stop/release receipts. A later applied development task must separately satisfy MTerm provenance/handoff/roadmap policy. The read-only proposal does not substitute for source-editing acceptance; full SAT-B01 remains pending.

## Capability acceptance

### SAT-C01 — Prove actual read-only Qwen/OpenHands MCP integration — pending

- **Problem / outcome:** SDK-client compatibility does not establish local-model interoperability; connect the installed OpenHands MCP client to scoped MTerm tools.
- **Acceptance:** A real Qwen session discovers tools, completes an allowed read, receives an outside-root denial, and records truthful tool/error receipts without source changes.
- **Dependencies:** SAT-B01, installed-client transport verification, a qualifying MTerm version and clean allowed root. Writes and execution remain separately controlled.

### SAT-D01 — Certify a distinct complete Gate 3 pilot — pending

- **Problem / outcome:** The prior model edit was salvaged after `blocked_isolation`; the complete autonomous verification/commit path remains unproven.
- **Acceptance:** A new independently reviewed task on a pinned baseline demonstrates RED, bounded model edit, external GREEN, independent diff review, host-controlled local commit, and restart handling without duplicate commits or reset budgets.
- **Dependencies:** Fresh sandbox attestation, exact edit scope, finite time/inference budgets, authorized GPU availability. Preserve all old terminal task records; do not reuse the credential-filter task as proof.

### SAT-E01 — Extend bounded autonomy and then self-improvement — pending

- **Problem / outcome:** Broader unattended work needs reliable task ownership, persistence, interruption, and acceptance before Satelligence edits its own source.
- **Acceptance:** Queue/checkpoint/retry behavior survives bounded failure tests; a later non-critical self-improvement runs in a separate clean clone, passes external review, and never gains access to trusted live controller state or credentials.
- **Dependencies:** SAT-D01 and sufficient distinct pilot evidence. Independent review is required for controller, isolation, relay, and authorization changes.

## Independent preparation and later deployment

### SAT-G01 — Reproducible model and tool-calling benchmarks — pending

- **Problem / outcome:** Performance and quality comparisons need repeatable evidence on this hardware.
- **Acceptance:** Offline fixtures define coding, tool-call, arithmetic, retention, latency, and token-throughput measurements; live results name model, runtime, settings, resource use, and limitations.
- **Dependencies:** Offline preparation can proceed now; measurements require available GPU and approved workload. No silent model replacement, large download, or cloud fallback.

### SAT-H01 — Truthful read-only observability — pending

- **Problem / outcome:** Operators need component readiness, task phase, budgets, stale workers, and real tool activity in one understandable view.
- **Acceptance:** Every displayed metric identifies its source and freshness; unknown usage stays unavailable; MCP calls are not presented as tokens, cost, GPU use, or task completion.
- **Dependencies:** SAT-A01/A02 and supported controller interfaces. Reuse MTerm fleet work only after verifying its current source and qualification; keep the interface local and read-only.

### SAT-J01 — Authenticated remote access — deferred

- **Problem / outcome:** Remote status and bounded approvals need a separate, scoped control plane.
- **Acceptance:** Reviewed authentication, authorization, revocation, origin protection, auditability, and bounded operations; explicit release decision before activation.
- **Dependencies:** Reliable local operation and verified current Cloudflare capabilities. Never directly publish ports 1234, 18330, 18331, or 18735.

### SAT-K01 — Reproducible homelab migration — deferred

- **Problem / outcome:** A dedicated host needs portable configuration, durable storage, recovery, and resource planning.
- **Acceptance:** A reviewed migration/rollback plan and tested backup restoration support a separate deployment without disrupting existing M-TechLabs services.
- **Dependencies:** Stable local baseline, suitable target hardware, and an explicit deployment decision. Documentation and offline recovery fixtures may advance earlier.

Advance independent deterministic work when a live-model dependency is blocked.
Do not convert backlog entries or historical test passes into fresh acceptance.
