# M-TechLabs Intelligence Transformation Initiative — Phase II ledger

Checkpoint: 2026-11-23 Central / 2026-11-24 UTC. AI provenance: OpenAI GPT-6.2 (self-reported).
Purpose: local-first Satelligence (brain), MTerm-CLI (hands), MTerm-GUI (interface).
Controlling requirements: owner Phase II execution directive, approval-driven increments, no MJobs/Tacticus or unrelated projects, no paid API request until independent financial qualification. Do not merge or deploy without separate approval.

## Recovery and evidence

Slice 00: Locally verified recovery and reconciliation baseline; publication of this ledger on isolated branch is the durable checkpoint. Recovery is not a merge of the experimental PR stack. Canonical repos and current observed revisions:

| Repo / checkout | Observed baseline | Notes |
| --- | --- | --- |
| MTech-LocalAI canonical C:/Tools/Dev/MTech-LocalAI | local 6e90491aaf4e79d54f4c57b4e69dc6f5eb15c463; remote main c5a764681867a884a008976725eaf3d9ad247a90 | Untracked agent-canvas files preserved. 41 worktrees at initial read, before adding this ledger worktree. |
| Satelligence previous worktree C:/Tools/Dev/MTech-LocalAI-LocalChat-20261123 | local 8712a8193876b2ec0ccd38e0ab7af62e260b1445; published eb3d862e3d6c5aa0b8de2730ec3e675d2ab6466c | Exact source tree d83ff9e1b1093caf63f060718e3b79757c9ba271 matched. Draft PR #40 open, unmerged: https://github.com/MulattoTech/MTech-LocalAI/pull/40 |
| MTerm-CLI C:/Tools/Dev/MTerm-CLI | local 1d900464ba8a36a1121e2ae51ea65c14c3ee41c1 on feat/codex-parity-foundation-20261005; remote main ae13ea5bbf0a797e20a4ea9b17763306ef66468e | 8 modified + 3 untracked files observed; preserve. No open PRs at recovery check. No CLI source edits. |
| MTerm-GUI C:/Tools/Dev/MTerm-GUI | migration checkout b5c4df53febb8b4f9425e40fafb3fd35b375a787; fetched remote main 10eb2826df79301aa75029fa88c2b754a05698b7 | Canonical desktop repo; legacy MTerm is archive/reference and existing toolchain source. Intervening commit adds guarded PR triage workflow/script only. |

Read previous handoff in full at docs/initiative-2026-11-23.md (PR #40). Satelligence open PR inventory: 38 at recovery check including #40 and earlier supervised-runtime/deny-only authority stack (#1, #3–#34 excluding absent numbers, #36–#39). The stack is experimental and not proof of tool authorization. Keep independent local text work isolated; inspect exact diffs/ancestry before any future reconciliation or authority integration. No changes to these prior PRs. No automatic merge requested. All existing worktrees and unpublished work preserved.

Revalidated 8 transport + 9 offline budget + 7 launcher tests = 24 passing; git diff check clean at previous isolated source. Hardware: Ryzen 7 7800X3D, RX 7900 XTX, observed RAM 67,767,586,816 bytes. LM Studio had Qwen3.8-27B (16.81 GB) and Nomic Embed Text v1.5 (84.11 MB) installed, no models loaded at recovery. Previous config Q4_K_M, mtech-local, 24,576 context is historical; verify active configuration before live inference. Previous three local streaming prompts and Blender/ORA outputs are historical, not rerun this increment.

MTerm-GUI AGENTS, README, STATUS, HANDOFF, ROADMAP, METRICS, UI contract, source-project matrix, ProcessRunner, JobService and JSONL implementation reviewed. MTerm-CLI AGENTS read, execution-policy files located; read those fully before CLI source edits. Working MTerm Live Connection and GitHub access verified. No connector reconfiguration. Current Qt 6.8.3 / MinGW 13.1.0 / existing bootstrap reused from C:/Tools/Dev/MTerm/.tools, not installed or changed. No model load, no other process termination.

## Slice 01A: Locally verified, published draft (not integrated)

GUI worktree C:/Tools/Dev/MTerm-GUI-Satelligence-20261123, branch satelligence/native-chat-protocol-20261123.
Base 10eb2826df79301aa75029fa88c2b754a05698b7; local and published commit 4060b169e3e7ad434dd387b846bb43d14e7c540e; tree f162e2e858b7f647b9c17b7fb997af8726b6532d.
Draft PR #2: https://github.com/MulattoTech/MTerm-GUI/pull/2 (head and base verified; open, draft, not merged, auto-merge null).
Validation: https://github.com/MulattoTech/MTerm-GUI/blob/4060b169e3e7ad434dd387b846bb43d14e7c540e/docs/validation/2026-11-23-satelligence-native-protocol.md

Native runtime decoder accepts bounded UTF-8 JSONL, provisional visible text only, terminal result with expected local alias/provider and no external API flag, compatible actual child exit required. Reject malformed/oversized/unexpected events, terminal duplicates, contradictory status/exit/timing and missing terminal. Explicit cancellation is not success. Limits 64 KiB per line, 2 MiB cumulative, 128 KiB text, 8192 events. Existing ProcessRunner capture limit 256 KiB per channel means otherwise valid long streams can fail safely. No UI wiring, process launch adapter, workspace grant, hidden reasoning display, or tool invocation. Qt parser canonicalizes duplicate JSON object members; decoder validates decoded fields, not lexical duplicates. Trusted executable/script identity, process ownership, provisional text handling and backpressure remain gates.

Red: missing decoder header compile failure, exit 1. Green: Qt test methods 18/18 protocol and 13/13 runtime, lifecycle-inclusive counts 20 and 15, both CTest suites passed (0.67 s total). Protocol fixture suite 26 ms, not model benchmark. Roadmap Python 25/25, roadmap refresh/check, provenance and diff checks passed. Five requirements reviewed without advancing stages: REQ-77DD9168E925, REQ-733FA77799A4, REQ-069B7E982D6B, REQ-60C2851BA675, REQ-8C6B40682759. Weighted GUI delivery maturity remains 17.78% (not overall initiative completion). No full native desktop/release/hosted CI qualification. Draft is a review candidate only.

## Dependency-aware implementation queue

| Slice | State | Dependencies / acceptance and next action |
| --- | --- | --- |
| 00 Recovery and ledger | Locally verified | Prior transport/budget/launcher 24/24; preserve branches and publish this checkpoint. No integration of deny-only experiment stack. |
| 01A Native decoder | Locally verified | Published GUI draft #2. Fixture-qualified only. |
| 01B Fixed command + owned native runner | Locally verified (synthetic subprocess integration) | Published GUI draft #2 at c3dcbea; default desktop remains disabled. |
| 01C Native chat UI | Integration verified (Windows local live smoke) | GUI draft #2 at 0ee5fc5; native UI, bounded session history and real two-turn local model test passed. |
| 02 Provider abstraction | Next proposed slice | Provider-neutral contract, local and deterministic mock adapters, normalized events/capabilities and bounded lifecycle. Preserve tested local path; no cloud requests. |
| 03 API credit protection | Partially implemented; fixture verified previous prototype | 02; harden accounting, trusted evidence, concurrent/crash/clock/tamper behavior. No billable calls. |
| 04 Optional OpenAI adapter | Not started | 02/03; current official docs and pricing, credentials outside context, mock qualification, disabled default. |
| 05 Controlled API qualification | Blocked | Verified org/project, grant balance/expiry/time zone, eligible endpoints/pricing, all-consumer usage and enforceable cash protection, explicit financial approval. |
| 06 Deterministic MTerm tools | Not started | 02/01B; read CLI policies, reconcile authority experiment stack only if appropriate, read-only schema/permission fixtures and real bounded diagnostics. |
| 07 Reasoning and verification | Not started | 02/06; bounded profiles, intent, plan, verify, corrective attempts, explicit uncertainty. |
| 08 Persistent memory and retrieval | Not started | 01C/02; scoped local history, retention, provenance, deletion, local embedding evaluation. |
| 09 Evaluation lab | Not started | 02; original/licensed fixtures, split datasets, deterministic scoring and reproducible baselines. |
| 10 Adaptive hybrid intelligence | Not started | 02/03/04/07/09; privacy, capability, bounded cost and fallback; cloud remains disabled unless 05. |
| 11 Creative tools | Partially implemented; previous synthetic probes verified | 06; schema-driven Blender and layered image operations; preview, execution grant, artifact verification. |
| 12 Multimodal | Not started | 02/06; local vision/OCR/document fixtures; optional cloud only if qualified. |
| 13 Advanced GUI | Not started | 01C/06/07/08/11; integrate approvals, memory, artifacts, profiles, budget, monitoring. |
| 14 Infrastructure efficiency | Not started | Measure scoped MCP/Cloudflare/Tailscale equivalent workloads; no production change without individually approved slice. |
| 15 Local inference optimization | Not started | Revalidate config and measure controlled comparisons; no new large downloads or runtime install without approval. |
| 16 Security/resilience hardening | Not started | Test across qualified components; offline, expiry, injection, restart and authority isolation. |
| 17 Golden-state reconciliation | Not started | Verified components, required review/CI, separate merge/release authorization, installation/recovery. |

No percentage assigned to the initiative. Lifecycle terms distinguish implemented, locally verified, integration verified, CI verified and release qualified. Independent local work can proceed while 05 remains blocked.

## API accounting and financial gate

Previous initiative: 0 billable requests observed/reported. Phase II through 01A: 0 new billable requests, $0 new reservations, $0 known initiative expenditure from requests initiated here, no unresolved request reservations initiated here. Total organization usage, actual grant balance, expiry and cash protection unknown; not a verified billing statement. Planned ceilings $45 intelligence/evaluation, $30 CLI/GUI, $15 creative, $10 protected reserve, $90 total eligible internal spending ceiling subject to verified grant. No financial authority to spend until independent evidence and approval; usable cloud budget now zero. Cloud disabled; no key provisioning, billing changes, paid model calls, or credential transfers. Permanent deliverables: local transport, fixture budget prototype, synthetic creative probes, native decoder and tests, this ledger. Hybrid/cloud capabilities not yet qualified.

## Rollback and continuation

Nothing deployed, no main merge. Leave both prior #40 and GUI #2 draft. To abandon this candidate, retain branch commits and close draft only with owner approval; use ordinary reviewed revert if later merged, never force push, reset/clean another worktree or remove unpublished work. Generated build outputs stay ignored. Existing checkout and model launcher unchanged. Work from the isolated GUI worktree; validate branch and head, read the validation/change records and recheck remote PR state. Next slice 01B: implement and test local-only fixed-command adapter and workspace-scoped owned runner using synthetic process fixtures; prove no shell/model-controlled program, no automatic launch, no late run contamination, cancellation/timeout/failure behavior and bounded input. Record evidence, commit/publish draft only. No new API expenditure, no LM Studio model load required for fixtures; any real model run requires appropriate scoped lifecycle validation. Do not begin unrelated API, MJobs, or infrastructure work.

This ledger is on satelligence/phase-ii-ledger-20261123, stacked on PR #40's published branch. Commit and PR numbers are resolved from Git history and branch/PR query rather than self-referencing this file. Update the ledger for every approved slice.

## Checkpoint 2026-11-24 — Slice 01B

State: locally verified backend integration with real synthetic Python child processes; published draft, not a live-model or desktop release. GUI worktree C:/Tools/Dev/MTerm-GUI-Satelligence-20261123, same branch satelligence/native-chat-protocol-20261123. Previous head 4060b169e3e7ad434dd387b846bb43d14e7c540e, new verified local and remote head c3dcbea90a61e0d7eb8eaaf586d441cd9f15ebb2, source tree 73f3e7f774fba515858f91b08bf7908ca7466f19. GUI draft #2 remains open, auto-merge null. Validation: https://github.com/MulattoTech/MTerm-GUI/blob/c3dcbea90a61e0d7eb8eaaf586d441cd9f15ebb2/docs/validation/2026-11-24-satelligence-native-runner.md

Implemented trusted constructor-supplied installation configuration (default disabled), SHA-256 pins of executable/script/config, canonical paths and loopback-only configuration, isolated Python flags, fixed arguments, bounded stdin and restricted child environment. Dedicated satelligence.chat permission with workspace/session epoch, conversation/run identifiers, one owned child, cancellation on workspace/profile change, terminal outcomes, sanitized audit and no transcript persistence in chat service. No model-controlled program, host or tool calls.

Evidence: expected initial missing-header red build; Windows stderr macro compile defect repaired. All 7 configured native non-desktop CTest suites passed (7.87 s), runner 14 substantive cases/data rows (16 QtTest totals including lifecycle), no failures/skips. Core 40, runtime 15, protocol 20, backend 22, runner 16, terminal resource 13, terminal 11 lifecycle-inclusive. Roadmap 25/25, refresh/check, provenance and staged diff gates passed. Twelve requirement IDs reviewed; local OpenAI-compatible provider, LM Studio provider and per-provider permissions advance to implementation only. Others unchanged. No actual LM Studio inference, full desktop build, hosted CI or release qualification this slice.

Limitations: default application has no configured trusted installation. Hash pinning is not hostile same-user tamper protection or a complete Python dependency/DLL trust chain; process ownership and filesystem race boundaries remain. Backend local API is not an authenticated remote service. Qt duplicate object member behavior and bounded capture limits remain; frontend must filter all four event identifiers and handle provisional text. No model backend cancellation guarantee. No permission expansion beyond dedicated local chat grant.

Accounting through 01B: zero new billable API requests, $0 new reservations, $0 known cumulative initiative expenditure for requests initiated in this initiative, no new unresolved reservations; actual promotional balance and cash protection unverified. Cloud disabled. No model loaded or production service changed. Permanent deliverable: native scoped process integration plus tests and docs.

Current next proposed slice 01C: build native conversational UI in existing approved desktop architecture. Bind explicit owner-controlled installation configuration at startup without accepting paths from requests; no auto-start or provider fallback. Implement per-conversation bounded in-memory history, streaming visible text, dedicated grant, four-identifier stale event filtering, cancel/timeout/incomplete/error states and workspace invalidation. First qualify synthetic GUI fixtures, then if runtime prerequisites and scope permit perform a bounded local LM Studio smoke with pre-test state preservation/restoration. Commit and publish draft changes only. No external API spending, tool authority, merges, production deployment, or unrelated project changes. This checkpoint supersedes the prior 01B next-step text above.

## Checkpoint 2026-11-24 — Slice 01C

State: native desktop candidate integration verified on MulattoTechBox with a controlled real local two-turn model test; not production deployed or release qualified. GUI draft #2 open, auto-merge null. Verified prior GUI head c3dcbea90a61e0d7eb8eaaf586d441cd9f15ebb2; published head 0ee5fc5e999941c10e00337682e76ab2b531b742; source tree 137a8e0fb7c5afe482435a4d8c734d0cfb5a51ac. Validation: https://github.com/MulattoTech/MTerm-GUI/blob/0ee5fc5e999941c10e00337682e76ab2b531b742/docs/validation/2026-11-24-satelligence-native-ui.md

Implemented lazy native Satelligence inspector preserving workspace Canvas/Project and existing tools, explicit Developer and local chat grant, visible streaming, cancellation, configurable token limit, eight isolated in-memory conversations, bounded input/context/output, four-identity filtering and exclusion of failed/incomplete/cancelled turns from subsequent context. Strict host-selected --satelligence-installation profile, rechecked hashes at each send; default disabled; no automatic model launch or cloud fallback. Plain text only, no persistent history or search yet.

Evidence: expected missing-header red build, then full Debug native desktop and 12/12 CTest suites passed (20.32 s); five synthetic UI methods, two intentional skips in normal full run. Separate opt-in live native UI test using pinned real transport and managed mtech-local / Qwen3.8-27B passed two turns, assistant answer prefixes ACK and BLUE verified; 3.522 s invocation, 3.481 s QtTest. Managed pre-state zero loaded models and stopped server, 23.67 GiB available RAM, loopback listener verified; START_OK and STOP_OK; independent restoration confirmed zero models, server stopped, no listener on port 1234. No model weights or runtime settings changed. Offscreen font warning means no visual-quality claim. Roadmap tests 25/25, review/check/provenance/diff checks passed. 13 requirements reviewed, two local provider requirements advance to integrated; weighted GUI roadmap maturity 18.27% (not overall initiative completion).

Machine-local preview: isolated GUI worktree C:/Tools/Dev/MTerm-GUI-Satelligence-20261123, executable out/satelligence-protocol/native/mterm.exe, pinned owner-local-profile.json in same ignored output directory. Start-Satelligence-Preview.ps1 in that output directory has syntax and prerequisite path checks passed, uses separate preview workspace/data and process-local Qt PATH. No production shortcut or configuration changed. Start the existing managed LM Studio model separately before sending; use existing release-GPU shortcut when finished. Helper was not launched interactively. Profile and helper remain ignored machine-local files; do not publish them.

Limits: current local chat is session-only and plain text. Eight-conversation cap, no automatic model startup, no model selector, rich Markdown, persistence, attachments, search or unrestricted tools. Grant expiry mid-run can suppress completion; reopening workspace resets the pane. Existing process ownership, same-user tamper and loopback impersonation limitations remain. No claim of OS sandboxing, general model correctness, hosted CI, packaging or release readiness.

Accounting through 01C: 0 new billable API requests, $0 new reservations, $0 known cumulative initiative expenditure for requests initiated here, no new unresolved reservations. Actual promotional balance and provider-enforced cash protection unverified. Cloud disabled. Permanent deliverable: locally verified native chat application candidate and tests.

Current next proposed Slice 02: unified provider contract, local LM Studio transport adapter preserving working behavior, deterministic mock provider, normalized visible response and terminal events, explicit capabilities and bounded request/cancel/error semantics, conformance tests. No external API spending or API key provisioning. Keep model lifecycle and permissions fail closed. Separate approval before merge, production deployment or any expanded financial authority. This checkpoint supersedes prior next-step text.
