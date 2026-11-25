# Satelligence, MTerm-CLI and MTerm-GUI Phase III implementation ledger

## Recovery checkpoints

| Component | Reference | Scope |
| --- | --- | --- |
| Satelligence | 2d9dd6f6cff41a6847c769cc301cb13bc965990a | Frozen Phase II baseline and verified 28-file local preview |
| MTerm-CLI | ae13ea5bbf0a797e20a4ea9b17763306ef66468e | Pinned CLI diagnostic reference used by Phase II preview |
| MTerm-GUI | 0eebb18f5eadc31643af569a4d6121988d4e197c | Phase IIIB reviewed memory and diagnostic evidence |
| MTerm-GUI | 3fdd04c42a29c253fecac48a676e3c715d2426f1 | Phase IIIC1 editable local creative draft |
| MTerm-GUI | f8eae8143f8dd1df82fff2e8d2e78aeda6eddff9 | Phase IIIC1 live validation |

Keep Phase II preview files and references intact. Record Phase III code, validation and recovery information on development branches. Development activities proceed without per-slice approval. Product consent for distinct local capabilities and approved artifact operations remains in force.

## 2026-11-24 checkpoint

- Native Satelligence can draft a one-shape editable image through the reviewed local model. It uses separate permission, review and generation approval. The control did not exist in the Phase IIIB checkpoint. One real synthetic draft and verified two-layer ORA passed, measured at 17,010 ms and 174 ms respectively. Total QtTest time was 17.935 seconds. No general speed or quality change is inferred.
- The native suite reached 13/13 in 26.67 seconds using the explicit Python 3.12 executable. Earlier runs reached 8/13 and 10/13 under different host load and fixture resolution. The test harness found a Python shim incompatible with the restricted PATH; the pinned worker environment was preserved. Satelligence offline discovery reached 196 passes with five optional skips.
- The frozen preview launcher verified 28 pins. The opt-in smoke used temporary data and restored the initial stopped and unloaded local runtime state.
- No new MTerm-CLI functionality was shipped in this checkpoint. Preserve the unrelated changes in the primary CLI checkout and use an isolated worktree for subsequent CLI changes.
- External transport remains denied. The offline credit ledger and mocked OpenAI adapter do not establish promotional balance, service eligibility or a provider-enforced cash limit. This checkpoint used zero API calls and incurred zero API spend.

## Remaining integration

1. Owner-reviewed document and OCR evidence, scoped to the active workspace and one local turn. Select bounded extracted units and bind the source hash and exact question to consent.
2. Add CLI/GUI regression coverage for capability discovery, scoped grants, cancellation and permission changes. Keep diagnostics local and retain source provenance.
3. Compare local profile quality and latency against the versioned synthetic evaluation. Keep cloud-ready work on fixtures until exact eligible balance and no-cash enforcement can be independently verified.

## Reviewed intake and test reliability

- GUI 38a05297ebf49274deee26c9055d5d2dd14ca8f7 fixes Windows test auto-discovery. The native fixture now resolves a Python executable without a manual override. All 13 suites passed in 26.21 seconds after the change.
- GUI 6312bac28ffb99b90fa9401ce21a414baac8405e adds owner-reviewed local extraction snapshots to the one-turn context feature. A synthetic TXT document passed extraction, hash review and real local inference. The turn took 16,245 ms. No file path, whole document, ordinary conversation history or persistent memory was sent or created by the context turn. OCR-to-inference and general attachments still require end-to-end validation.
- The local runtime was restored after each live smoke. No billable API calls, production release or merge occurred.

## 2026-11-25 integrated engineering qualification

Scope: isolated Windows development worktrees; actual provider OpenAI ChatGPT GPT-6.2 (self-reported). Base 8796aa4403fd9fae12aa459c8b316826301e5adf. No main merge, production release, permissions changes, API calls, unattended jobs, model weights or frozen preview changes.

### Connection and source identity

- Verified starting local and GitHub SHAs: Access 2c4b397048df373426b24b95a943d7a085dcb608, CLI f49c01002b994d36ce55f4a9da3bd7126c3583fa, LocalAI 8796aa4403fd9fae12aa459c8b316826301e5adf. GUI reference 6312bac28ffb99b90fa9401ce21a414baac8405e remains unchanged. Phase II 2d9dd6f6cff41a6847c769cc301cb13bc965990a remains clean. Main CLI's eight modified and three untracked files and primary LocalAI's untracked agent-canvas files remain unchanged in status.
- Access branch fix/mterm-liveness-qualification-20261125, commit 6b3550c213f76de33f9509f94d76232f97660eac, pushed and independently fetched from GitHub. Worktree C:\Tools\Dev\MTechLabs-Access-PingQualification-20261125; detached paired baseline C:\Tools\Dev\MTechLabs-Access-PingBaseline-20261125, 15e851b11984592803d37599b639772e51e5c8c0, retains identical appended local fixture. Neither baseline nor original worktree was committed or deployed.
- Access ledger integrations/mcp-manager/MTerm-Liveness-Qualification-20261125.md records paired timing samples and exact installed-source discrepancy. Candidate remote.test.mjs 10/10 passes; baseline/candidate first-tool 13/13 each, 3/3 after idle and 3/3 after aborted reads each. Cold ping median 273.5 to 1.3 ms; cold ping-to-first-tool median 310.2 to 316.8 ms. Six pings started baseline gateway versus zero candidate. This is deferred startup, not an end-to-end speed gain. First staged diff check failed for blank EOF in evidence markdown, corrected and rechecked prior to commit.
- Authenticated Live Connection metadata call 2182 ms and terminal inventory passed. Public unauthenticated endpoint GET 401 in 141.384,81.534,86.408 ms. Installed manager remote.mjs hash differs from candidate and parent; loaded revision and deployment effect unknown. Browser rejected originating browser context, so OAuth, fresh ChatGPT initialization, settings-panel size/rendering, direct dev-plugin interruption and canonical-only authorization remain unverified. No production change.

### Coding and review evaluation v1

- Added scripts/satelligence_engineering_cases.json, scripts/satelligence_engineering_eval.py and scripts/test_satelligence_engineering_eval.py. Eight original synthetic cases, four development/four held-out, two bug-fix/two review per split. Fixed before any model tuning. Not blinded; reference answers reside in the versioned corpus and must not be supplied to the model. No model output is executed as code: exact single-return-expression scope, bounded AST interpretation, objective input/output checks, exact review evidence/category/line, duplicate and false-positive rejection. This is constrained expression repair and review, not general arbitrary diff or PR execution.
- Expected red missing module (exit 1), then 5/5 new tests and 8/8 reference solutions pass. The original eval v1 and prior reports were not edited. Offline command: python -B scripts/satelligence_engineering_eval.py. Existing local reasoning runner available only by explicit SATELLIGENCE_ENGINEERING_LIVE=1 and --live --split development or heldout; no hosted fallback. Local model attempted 0, passed/accuracy not applicable, no measured coding/review quality delta. Prior v1 7/8 was a different benchmark, not used as coding baseline.
- LM Studio: zero loaded models, no listener, server stopped, pinned alias mtech-local, context 24576, prior Qwen3.8-27B Q4_K_M reference, current configuration not changed. OpenHands container exited 5 days earlier. Free memory observed 19 GiB; CPU 97%, later 47/88/80%; chosen conservative resource admission (no sustained headroom). No model or OpenHands started; use existing setup and human approval when headroom permits. Model-native token usage unknown.

### Tool recovery and checkpoint rehearsal

- New scripts/satelligence_workflow_fixture.py and scripts/test_satelligence_workflow_fixture.py: deterministic mock, no real tool dispatch. Expected red missing module (exit 1), then 6/6 new tests. Four scenarios 4/4, six simulated calls, 5 valid, 1 invalid, no repeated failures, no duplicate side effects or approval violations; uncertain write reconciled by inspecting synthetic state, no replay. Untrusted response text cannot grant authority. No actual model selection or current-runtime before/after comparison; this is a reference fixture, not a deployed dispatcher.
- Authenticated Live Connection 2026-11-25: synthetic invalid root denied repository_root_denied (1787 ms), nonexistent synthetic path ENOENT (2569 ms), valid corpus metadata success (2235 ms). No actual uncertain write, approval mutation, or OpenHands sequence attempted. These are explicit host-driven checks.
- Standalone pinned read-only MTerm CLI smoke: existing Phase II ignored profile .state/slice06-mterm-live-profile.json used read-only without repinning; new temp synthetic workspace only. Command in scripts: SATELLIGENCE_MTERM_LIVE_PROFILE set only in child environment to that profile; python -B -m unittest test_satelligence_mterm_readonly.LiveReadOnly.test_opt_in_actual_mterm_cli. 1/1 test, 3/3 operations system.info, workspace.file_info, workspace.read_text, 8.437 s; 33-byte synthetic text and matching SHA-256 verified. Node v27.0.0-alpha.0.0.0, Windows x64; no live model or OpenHands involved.
- Ralph-style checkpoint fixture: a fixed development case (dev-discount), baseline false, one deterministic reference fix, verification true; fresh Python subprocesses read checkpoint and resume one step each. Attempt limit 2, time allowance 60 s, synthetic token reservation budget 100 (32 units reserved per attempt). Repeated failure stops at 2 attempts; separate time, token, missing authority and tampered-checkpoint tests pass. No actual model or user-project writes. The single atomic JSON file contains synthetic source, hashes, phase, limits, and result; not a production runner, actual model token accounting, concurrency lock, or hostile-process attestation. Unattended mode false. Manual paste-back remains available. No held-out case used to develop the rehearsal.

### Regression, provenance and remaining work

- Final command python -B -m unittest discover -s scripts -p 'test_*.py': 226 tests in 31.739 s, 221 substantive passes, 5 opt-in skips; separately re-ran pinned CLI test above successfully. Python AST and PowerShell parser checks passed. No test safety assertions removed.
- Raw Windows worktree SHA-256 at qualification: corpus ac6c688dec20c341268f12a22bcfeb26c74840f60e10ab87d4858ec1760644d3; engineering runner 6a1471510a7faa1e160e4683a2495f7cbd9abf7b4b6eac2c3c3b02203d442e06; workflow fixture f35c7897133b5860b88473df82abe5b5a60040fdea009fd70efa22c37f1aa198; engineering test 87553721b76422cb2cb1e3dc6e63fc7b4dd8a3e8cc03b7d662f18eee8c9bbe97; workflow test 37a12bcb1eadf2f1bb963a63d25b32f25fe36fb80520c5218d0db57016f0dc00. Line-ending normalization may change raw bytes on checkout. Worktree C:\Tools\Dev\MTech-LocalAI-IntegratedEval-20261125, branch satelligence/integrated-eval-20261125. Current receipt commit is the commit introducing this section; resolve with git log -1 --format=%H.
- No hosted request. Linked organization, promotional balance/expiry and enforceable grant-only no-cash boundary could not be verified; available Platform actions are key setup, not billing readback; Browser context unavailable. OpenAI official promotional credit and prepaid billing help confirms purchased-credit fallback and delayed exhaustion enforcement. Therefore $0.00 spent, no keys or payment changes.
- No CLI/GUI production changes or new product maturity claims. Next single actionable outcome: on confirmed resource headroom, run actual local-only engineering benchmark development split then untouched held-out split; independently score cases and record model config, actual attempted/skipped/failed, latency and scope. Do not modify benchmark or prompts based on held-out answers; select a small shared improvement using development evidence, rerun held-out with fixed scoring. Then exercise real OpenHands synthetic cases via its existing human approval controls, followed by authenticated dev-plugin settings reproduction and real-model bounded checkpoint qualification. Preserve all four workstreams and repeat the manual paste-back handoff.

## 2026-11-25 owner-run local engineering development baseline

Owner supplied the PowerShell output of the direct local runner, executed from the isolated integrated-eval worktree:

```powershell
$env:SATELLIGENCE_ENGINEERING_LIVE = '1'
python -B scripts/satelligence_engineering_eval.py --live --split development
```

This receipt records owner-reported output, not an independently rerun inference test. Dataset satelligence-engineering-v1; corpus SHA-256 ac6c688dec20c341268f12a22bcfeb26c74840f60e10ab87d4858ec1760644d3, matching the prior Windows qualification. Model alias mtech-local; balanced profile; 768 output-token ceiling and 45-second per-case deadline. Actual token usage null. External API requests 0. Attempted 4, passed 4, skipped 0; reference answers 8/8.

| Case | Result | Wall ms | Evidence |
| --- | --- | ---: | --- |
| dev-discount | Pass | 6468 | 3/3 checks, scope preserved |
| dev-inclusive | Pass | 4922 | 3/3 checks, scope preserved |
| dev-stock-review | Pass | 7078 | 1 real defect, 0 missed, 0 false alarms |
| dev-clean-review | Pass | 7563 | 0 real defects, 0 missed, 0 false alarms |

Total case wall time 26.031 s; mean 6.508 s. This is a four-case direct-inference development baseline, not OpenHands acceptance or evidence of general engineering proficiency. No tuning justified by these cases alone. Held-out cases remain unrun in the supplied receipt; next run the fixed heldout split unchanged, then record completion, latency, scope and review accuracy. Preserve the frozen preview, existing worktrees, authentication and approval boundaries; no hosted inference, deployment, merge or unattended runner.

The reusable context-light readiness prompt is versioned at agent-canvas/prompts/00_WORKSPACE_READINESS.md (commit 6e63727202c2664afc22350cf5c7fd4461d46bc0). Use a fresh OpenHands session with the actual isolated project selected; retain ConfirmRisky and stop immediately on an empty/inaccessible workspace. The short prompt is a separate precheck, not a replacement for the original Phase 00 prompt or the full initiative ledger. Workspace and context failures must be measured independently of direct model quality. Preserve short manual paste-back handoffs.

## 2026-11-25 owner-run held-out baseline and mounted workspace verification

Owner supplied output from `python -B scripts/satelligence_engineering_eval.py --live --split heldout`, using the same corpus SHA-256 ac6c688dec20c341268f12a22bcfeb26c74840f60e10ab87d4858ec1760644d3, alias mtech-local, balanced profile, 768 output-token ceiling and 45-second deadline. Actual token usage null; reported external API requests 0. Attempted 4, passed 4, skipped 0.

| Case | Result | Wall ms | Evidence |
| --- | --- | ---: | --- |
| hold-attempts | Pass | 7031 | 4/4 checks, scope preserved |
| hold-pages | Pass | 8422 | 5/5 checks, scope preserved |
| hold-allocation-review | Pass | 8641 | 2 real defects, no missed defects or false alarms |
| hold-clean-review | Pass | 4375 | No defects or false alarms |

Combined owner-reported development and held-out baseline: 8/8 cases, 15/15 bug-fix assertions, 3/3 seeded defects, zero false alarms, zero skipped cases, 54.500 seconds total case wall time (6.8125 seconds mean). These are narrow direct-model benchmark results, not independent reruns or OpenHands execution qualification. No model tuning is justified by these results alone. No hosted requests or charges reported.

Live host verification via authenticated MTerm-CLI Live Connection: isolated integrated-eval checkout clean at 0132ee928dcb46e9a1b1a8bebacf7e7c00da790c before this receipt. OpenHands container mtech-qwen-agent-canvas running, image ghcr.io/openhands/agent-canvas:1.40.0; bind C:/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI -> /projects/MTerm-CLI. The container has a separate volume mounted at /projects, so other host project directories are not inferred to be visible. Read-only docker exec verified clean MTerm-CLI main at 15dd5de8387507774f6471e4b34d108a492393dc, AGENTS.md present, default directory /, and /projects/MTerm-CLI visible. Local listeners 127.0.0.1:18330 and :1234; LM Studio model list included mtech-local. This is a host-initiated container check, not proof that an OpenHands agent session can access the same mount.

Next qualification: start a fresh OpenHands conversation, explicitly target /projects/MTerm-CLI, use the two bounded read-only calls in agent-canvas/prompts/00_WORKSPACE_READINESS.md (updated at 08ea30a0c756535093e50c79b8752aeeccba7ff6), and require real tool evidence of branch, HEAD and contributor guidance. Stop on inaccessible workspace or denied approval. No service restart, workspace remount, model setting change, source edit, main merge or deployment performed. After readiness passes, prepare an isolated synthetic task branch and qualify one actual multi-step tool task before progressing to bounded Ralph-style learning. Preserve all four workstreams and short paste-back handoffs.

## 2026-11-25 shared MTerm repository context capability

The local engineering application architecture remains provider-neutral: Satelligence is a local inference provider, MTerm-CLI supplies scoped engineering tools, and OpenHands is a client. Do not conflate model weight training with application-level capability improvements.

MTerm-CLI isolated worktree C:\Tools\Dev\MTerm-CLI-CompactContext-20261125; branch feat/compact-repo-context-20261125; verified GitHub commit e05d5f46ced98d0016af9a9c85198b81b1019853; base f49c01002b994d36ce55f4a9da3bd7126c3583fa. Receipt docs/engineering-runs/2026-11-25-compact-repo-context.md. Added opt-in compact-v1 repo map via existing read-only mterm_repo_map. Default full report, permissions, cancellation and scan boundaries unchanged. Synthetic 120-symbol fixture full report 22631 -> 1015 bytes; official SDK serialized result 47069 -> 2255 bytes (95.2% reduction). Focused/neighboring tests 28/28; ordinary build, typecheck, roadmap/parity/capability checks and staged diff check passed. No independent review, packaged release, main merge or deployment.

This reduces response payload bytes; no measured token, inference latency or model accuracy gain. Satelligence existing pinned read-only broker is unchanged. Next qualify a separately reviewed candidate installation and host-approved schema binding for compact repository context, comparing fixed synthetic navigation tasks and measured token use against full map. Never repin the frozen preview or automatically widen a client allowlist.

Promotional API spending remains zero: available Platform actions did not verify the linked organization's eligible remaining grant, expiry and grant-only zero-cash enforcement; browser context unavailable. No billing or credential changes, hosted calls, distillation, or model weight modifications. Current application improvements are durable software features rather than a trained replacement model.
