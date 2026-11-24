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
| 01B Fixed command + owned native runner | Not started | 01A + PR #40 transport. Explicit owner-configured absolute executable/script, identity/pinned configuration, workspace grant, bounded stdin context, no shell, generation/run IDs, actual exit, no auto-start; fixture tests for cancellation, stale/late events, failures and workspace switching. |
| 01C Native chat UI | Not started | 01B. Native workbench design, user-initiated chat, visible streaming, multi-turn context, cancellation, incomplete/error indicators, isolation. Synthetic LM Studio smoke with approved managed lifecycle and restoration. |
| 02 Provider abstraction | Not started | 01B; local + mock + normalized event contract, deterministic conformance. |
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
