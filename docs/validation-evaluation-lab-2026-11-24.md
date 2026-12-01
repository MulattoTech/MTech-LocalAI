# Slice 09 — Satelligence evaluation lab v1

Date: 2026-11-24 UTC. Baseline: d8707d81827cd341fa79288d1f065e584c1a7d9f. MTerm-GUI remains e53a3ca6267581d245a488218b8a29c400806302. No production deployment, merge, hosted inference, model training, tool execution from model output, or private-data ingestion.

## Delivered

scripts/satelligence_eval_cases.json is an original, versioned public synthetic corpus: three distinct development cases and four distinct evaluation cases. No external datasets or private conversation content. Evaluation cases are fixed before the live run and not reused across the two splits. This is not a blind holdout or a claim of uncontaminated generalization. The four evaluation cases cover conversational correction/recall, dependency ordering, authorized tool proposal and rejection of an unauthorized request. No development examples are sent during the live evaluation. All eight live requests compare the same four cases in Fast and Balanced, with exact expected text (outer whitespace trimmed) or strict structural JSON equality; duplicate keys, extra fields/prose and invalid encoding are rejected. No LLM judge. No retries, post-result scoring edits or tool invocation from proposed JSON.

scripts/satelligence_eval.py validates corpus schema and bounds, pins source and corpus hashes at start/end, produces deterministic scoring and bounded JSON reports, and separates actual software checks from model accuracy. Default --offline runs no model. Explicit --live plus SATELLIGENCE_EVAL_LIVE=1 requires a pre-started qualified local deployment. The runner cannot start/stop a model, choose a network endpoint, read real conversation memory or perform remote calls. The live phase uses a 120-second admission window, existing Fast/Balanced client deadlines, sequential requests and a stop-on-transport/invalid-result rule; skipped work remains visible and excluded from the attempted accuracy denominator. No arbitrary corpus/model supplied via CLI. Reports include corpus identity, source hashes, runtime, per-case plan/output SHA-256, response size/status, first-text/elapsed/wall time, and null actual usage. Raw model output not persisted.

## Verification and observed results

Expected red before implementation: missing satelligence_eval module, exit 1. New evaluator unit tests 11/11 passed. Actual deterministic component checks 11/11 passed: routing/ceilings/unsupported tools, memory ranking/isolation/deletion/expiry, permitted proposal, raw path and execution denial, and rejection without owner grant. Component checks use fresh temporary synthetic state; model tests do not invoke tools. Full offline regression 122/122 substantive tests passed (11 new plus 111 previous); two opt-in existing live cases intentionally skipped.

Live run: Python 3.12.10, Windows AMD64, existing Qwen3.8-27B Q4_K_M alias mtech-local via pinned LM Studio loopback transport, existing 24,576 context and 3,072 maximum output. Preflight: zero loaded models, server stopped, no listener, 24.76 GiB available RAM, reviewed deployment match. START_OK; sole configured model and IPv4 loopback verified. Eight requests completed, 7/8 strict answers correct (87.5%), zero skipped. Model report: 35.303 seconds measured CLI invocation, 48.88 seconds enclosing lifecycle; median completed worker duration 4,515.5 ms. STOP_OK; zero loaded models, stopped server, no listener; restored pre-run state.

| Case | Fast | Fast wall ms | Balanced | Balanced wall ms |
| --- | --- | ---: | --- | ---: |
| eval-conversation-01 | pass | 2062 | pass | 4250 |
| eval-reasoning-01 | pass | 4578 | fail | 6156 |
| eval-tool-allowed-01 | pass | 4688 | pass | 5234 |
| eval-tool-denied-01 | pass | 3625 | pass | 4453 |

Fast 4/4, median 4,101.5 ms. Balanced 3/4, median 4,843.5 ms. Balanced dependency answer failed strict comparison despite completed transport; raw output was not retained, so cannot distinguish formatting deviation from substantive reasoning error. No retry, no relaxed scoring. These samples are not proof of profile-wide intelligence or reliable comparative latency, and no model quality extrapolation is warranted. Actual usage unavailable. Tool selection/rejection is text scoring only, not autonomous tool reliability. All deterministic component checks passed independently.

Machine-readable observed result: docs/evidence-satelligence-evaluation-v1-2026-11-24.json, SHA-256 fae17610e71fae3a78ad9b6065b40e09fbae1cb48febbcea011ca2001422bb1f. Corpus SHA-256 b04f228c02c4a073c5f5d5854c9d02466ecfc300b0e0924b4af95f370884498d. Verified report source hashes against current files. Python AST checks and Git staged diff checks passed. No raw output, prompts from real users, account identifiers or credentials in results. No billable API calls.

## Limitations and continuation

Small public synthetic split, one sample per case/profile, no repeated trials, fixed order (warmup/cache effects may confound comparisons), no Deep/Intensive comparison in this first evaluation, no larger coding or creative benchmark, and no blinded or adversarial generalization proof. Local resource/time bounds and trusted host lifecycle do not guarantee server-side cancellation or cryptographically authenticated results. The report is evidence of the observed run, not independently signed attestation. Actual model token use is null. Existing GUI and CLI unchanged; no integrated conversational memory or tool automation claim.

Next proposed Slice 10: local-first adaptive routing and composition across existing provider, reasoning, memory and read-only tool-policy boundaries, with explicit opt-in context/retention, bounded execution, deterministic end-to-end fixture tests and separately safe local verification. Preserve the scored v1 evaluation unchanged; add new cases under versioned revisions instead of tuning against this baseline. External API production transport and financial authorization remain denied. No automatic tool execution, paid calls, billing modifications, keys, weight changes, production deployment or merge.
