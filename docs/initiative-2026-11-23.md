# Satelligence / MTerm intelligence initiative — first verified vertical slice

Date: 2026-11-23. AI provenance (self-reported): OpenAI / GPT-6.2. Base: c5a764681867a884a008976725eaf3d9ad247a90. Branch: satelligence/local-chat-transport-20261123. Worktree: C:\Tools\Dev\MTech-LocalAI-LocalChat-20261123. Not a production release or evidence of frontier-model equivalence.

## Scope and concurrency

Canonical MTech-LocalAI main was at 6e90491, one behind origin/main, with untracked agent-canvas files. 40 worktrees and at least 20 open Satelligence PRs were observed before this isolated branch. The recovery branch e8e552c contains the supervised Prompt Studio and explicit unattended-coding blocker. Preserve all those branches and worktrees. MTerm-CLI was on feat/codex-parity-foundation-20261005 at 1d90046 with eight modified and three untracked files. MTerm-GUI migration checkout and origin/main were b5c4df5. Its README identifies MTerm-GUI as the source of truth; historical handoff paths still refer to legacy MTerm. Do not overwrite either checkout. No edits to MJobs, Tacticus, MTerm-CLI, MTerm-GUI, legacy MTerm, Cloudflare, Tailscale, or their deployments.

## Delivered components

- scripts/satelligence_local_chat.py: explicit loopback IPv4 streaming transport for caller-owned text conversation; JSON lines delta/result/error contract; bounded request/output and cooperative timeout; no proxy, redirects, cloud fallback, tools, key lookup or automatic startup. Provider reasoning metadata is ignored; visible model text remains untrusted. The model field is the requested local alias, not a proof of underlying model by itself. external_api_used=false refers to this client transport, not a device-wide traffic audit. Cancellation closes the transport; backend cancellation is not verified. The protocol has no persistent memory, multimodal support, tool execution, GUI integration, or token-usage accounting yet.
- scripts/test_satelligence_local_chat.py: eight synthetic HTTP fixture tests. Initial red import failure followed by 8/8 pass.
- scripts/satelligence_budget.py: offline credit reservation candidate, integer microdollars, $90 total cap, $45/$30/$15 categories and $10 reserve; missing, stale, expiring, non-promotional or insufficient evidence denies; requires explicit evidence of cash blocking and governed consumers; transactions reserve atomically and unknown holds persist. Reconciliation requires trusted usage, duplicate requests rejected, breaches stop further admission. Explicit initialization cannot overwrite a ledger; ordinary missing-file recovery fails closed. This is not a provider-authoritative verifier. Evidence and pricing must originate in a trusted owner/billing adapter; never accept model or GUI assertions. Trusted storage ACLs, backup/rollback/tamper resistance, process-kill/crash tests, provider-side controls and all-consumer reconciliation remain required. Refreshed balances are conservatively double-counted against ledger costs; intentionally may underutilize credits.
- scripts/test_satelligence_budget.py: nine synthetic tests including thread contention, restart, missing file, duplicate initialization and breach. Red import and explicit-initialization failures reproduced before fixes; 9/9 passed.
- scripts/satelligence_blender_probe.py: fixed synthetic Blender CPU render, creates editable .blend and PNG in a fresh ignored .state directory, reopens scene and verifies mesh/material counts and PNG header. Not an unrestricted model-driven creative adapter.
- scripts/satelligence_image_probe.py: fixed synthetic nondestructive edit; two editable OpenRaster layers, preserved source bytes, recomposed image verified exactly. Requires existing Pillow. No Photoshop/Krita/GIMP UI interoperability claim.

## Live evidence

Host MULATTOTECHBOX, Windows build 26300, 16 logical processors, RX 7900 XTX. Model initially unloaded and server stopped. Qwen3.8-27B 16.81 GB and Nomic Embed Text v1.5 84.11 MB installed. Original managed launcher start succeeded; LM Studio reported mtech-local / qwen3.8-27b, local device, 24,576 context, one parallel slot. No configuration or model weights changed.

| Synthetic live prompt | Expected/observed | First visible text ms | Total ms |
|---|---|---:|---:|
| 17 times 23 | 391 | 1625 | 1688 |
| Multi-turn synthetic color recall | blue | 1360 | 1375 |
| Python sorted(set([3,1,3,2])) | [1, 2, 3] | 1860 | 2063 |

All three transport invocations exited 0; no external paid API request was initiated. These are warm loaded-model samples, not pre/post controlled performance or comprehensive benchmark results. Model stopped after confirming only managed mtech-local was idle; launcher stop returned STOP_OK and LM Studio verified no loaded models/server stopped.

Blender 5.3.0, build hash 02f0899d78e3: exit 0; 3 editable meshes and 3 materials; .blend 111058 bytes; PNG 89796 bytes, 320x240; Pillow decoded 7950 unique colors. Probe reported 0.896s internal duration, remote command 3.08s. Deprecation warning for use_nodes expected in Blender 6.0; upgrade compatibility not qualified. Local artifacts: .state/blender-probe-cb70dbb2564e40c48f81ecd48e1ed3e5/synthetic-studio.blend and preview.png.

Pillow 13.0.0: image probe exit 0, two layers 320x240, ORA 7789 bytes, elapsed 35ms; source SHA256 6fe2a556efd8503fec78548618f7e8f625b94806de4c7acd09c3f55a5debca3c. Local artifacts: .state/image-probe-bf82b1bb69ab41bd92a26ce3b7d68750/synthetic-edit.ora, source.png, preview.png. Generated artifacts excluded from Git.

## Reproduction

From this isolated worktree using PowerShell and Python 3.12:

    python -B scripts/test_satelligence_local_chat.py
    python -B scripts/test_satelligence_budget.py
    python -B scripts/test_launcher.py

If the owner explicitly wants to load the model, use the canonical managed launcher (avoid separate worktree launcher locks). Once ready:

    '[{"role":"user","content":"What is 17 times 23? Reply with only the integer."}]' | python -B scripts/satelligence_local_chat.py --max-tokens 512

To reproduce synthetic creative probes, no model load required:

    & 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --factory-startup --disable-autoexec --background --python-exit-code 1 --python scripts/satelligence_blender_probe.py
    python -B scripts/satelligence_image_probe.py

## API preflight and infrastructure

Actual grant balance, expiration, organization, project and rate/model permissions remain unverified. Available OpenAI Platform connector only exposes secure key setup, not billing verification. No new key, billing settings, payment method, cash charge or billable request initiated. Do not enable cloud provider without independently verified billing evidence, permitted features, pricing and protective controls. Current official docs: https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions ; https://developers.openai.com/api/docs/guides/spend-limits ; https://developers.openai.com/api/docs/guides/reasoning ; https://developers.openai.com/api/docs/guides/migrate-to-responses ; https://openai.com/policies/services-agreement/ . Pricing and project-specific access still need complete verification before use. Local API compatibility: https://lmstudio.ai/docs/developer/openai-compat .

Cloudflare read-only discovery: m-techlabs.com active on Free Website; mtechlabs-access-codes Worker reported invocation logs enabled, log sampling 100%, traces sampling 1%; mterm-gateway-staging exists. Historical duplicate-logging ratio not revalidated. No claim about traffic reduction or current quota consumption. Tailscale 1.104.7 reported running, local node online, 12 peer entries; no network or ACL changes. Primary RDC device listing showed MulattoTechBox offline under that linked account; working MTerm Live Connection remained authoritative. No connector reconfiguration.

## Next exact integration gates

1. Review this independent candidate against the active Satelligence PR stack. Preserve execution-authority qualification, do not auto-merge or activate unrestricted tools.
2. In canonical MTerm-GUI, read repository docs/ROADMAP.md, docs/roadmap/METRICS.md and UI design contract; select appropriate REQ IDs. Native Qt ProcessRunner provides bounded asynchronous QProcess output. Build a trusted local provider adapter (fixed installed executable and script, not model-supplied paths) consuming UTF-8 JSON lines with chunk/reassembly tests, workspace generation/run IDs, explicit cancel and exit verification. No GUI model call until the user initiates it. Never display hidden reasoning metadata. Existing MTerm-GUI checkout has no local node_modules or native toolchain directory; restore build dependencies only by documented project bootstrap with permission.
3. In MTerm-CLI, review execution/master prompt and metric policies before changes; bind narrowly scoped read-only tool contracts with authorization and allowlisted schemas. Do not use unmerged Satelligence agent authority experiments as release proof. Test a real GUI-initiated local conversation and deterministic diagnostic before enabling model-proposed actions.
4. Build trusted promotional-grant verification and cloud adapter with project hard spend limit, all-consumer governance and bounded text-only requests. Test cash-blocked state and accounting under crashes/clock rollback. Remain local-only if evidence unavailable.
5. Extend creative probes into bounded, schema-validated asset tools with workspace grants, explicit preview/execute, artifact verification and GUI attachment. Do not allow arbitrary generated Blender Python. Reuse local embedding model after retrieval/privacy qualification.
6. Measure equivalent MCP workloads and actual Cloudflare invocation/log/byte counts before any optimization; preserve Access/D1 revocation/audit. No production deployment from this branch.

## Acceptance status

Local text streaming: implemented and live verified (three small prompts). Offline financial reservation: implemented and fixture verified; production cloud blocked. Blender/ORA: implemented as synthetic artifact probes, verified on workstation; conversational control and GUI presentation not implemented. GUI/CLI provider wiring, advanced reasoning, memory/RAG, vision/OCR, model routing, cloud acceleration, production tool registry, infrastructure optimization, and comprehensive benchmarking remain open. No MJobs or Tacticus work was performed.
