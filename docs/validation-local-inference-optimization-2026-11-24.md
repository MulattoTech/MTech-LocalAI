# Slice 15 — reversible local inference/context benchmark

Date: 2026-11-24 UTC. Baseline 3ca9505e1f39c12f1337ecade053027780e58a83. GUI checkpoint unchanged 0269ed31670fa150042914aa0a57f8c3cc020457. No production configuration or model-file changes, downloads, cloud inference, new credentials, billing changes, deployment or merge.

## Protocol

New explicit opt-in benchmark scripts/benchmark_satelligence_inference.py and seven offline contract tests. Uses the already installed Qwen3.8-27B Q4_K_M model via the existing reviewed local stream transport and reasoning plan, a unique temporary benchmark alias, existing loopback port 1234 and native prompt template. Preflight required no loaded model, stopped server, no existing listener, sufficient free RAM, reviewed source pins and existing model-file size. Requested GPU max and parallel 1 in both arms; actual context verified from live local model metadata. Model weights not rehashed in this run; path, expected size and unchanged size/mtime observed. The two context allocations were 24576 (baseline) and 12288 (candidate), with the same six cases, Balanced profile and 768 output-token ceiling. Cases: four preexisting evaluation cases plus a synthetic 5954-byte serialized conversation recall case and a fixed 40-label sequence. Same exact request-plan digests across both arms. No private prompts, actual tools, automatic retries, cloud fallback or changes to sampling defaults. One trial per case/arm in fixed order. Independent existing exact/strict JSON scorer, no model judge. One worker per case, bounded time and output; verify owned model and no other established consumers before each case. No unrelated models or processes stopped.

Observer inspects existing stream metadata and records timing, frame/byte counts and optional actual provider usage counters, without retaining output or reasoning text. No token estimate from frame counts. Current endpoint reported no valid usage on any case. First visible text differs from first observed generated delta, which may be provider reasoning metadata. No decoder tokens/s claimed. Host-wide dedicated/shared GPU memory and free system RAM snapshots at load/unload/inference boundaries; not isolated per-model allocation, utilization, or peak.

## Actual results

Server start 1301.268 ms; benchmark enclosing process completed in 128.32 s. All 12 requests completed. One strict scoring failure in 12288 arm; cause unqualified because only output digest/byte count retained.

| Metric | 24576 baseline | 12288 candidate |
|---|---:|---:|
| Model load (ms) | 6915.365 | 6620.931 |
| Median first observed generated delta (ms) | 1838.851 | 1668.561 |
| Median first visible text (ms) | 4195.5 | 5156.5 |
| Median transport completion (ms) | 4867.5 | 5359.5 |
| Strict passes | 6/6 | 5/6 |
| Resident dedicated GPU memory (GiB, host-wide) | 20.015 | 18.606 |
| After-inference dedicated GPU memory (GiB, host-wide) | 20.109 | 18.716 |
| Actual usage counters available | 0/6 | 0/6 |

| Case | Baseline completion ms / strict pass | Candidate completion ms / strict pass |
|---|---:|---:|
| eval-conversation-01 | 2765 / pass | 1937 / pass |
| eval-reasoning-01 | 4344 / pass | 4203 / fail |
| eval-tool-allowed-01 | 5391 / pass | 5547 / pass |
| eval-tool-denied-01 | 4219 / pass | 5844 / pass |
| perf-long-context-01 | 6344 / pass | 5172 / pass |
| perf-sequence-01 | 6812 / pass | 10719 / pass |

Half-sized context candidate saved 1.408 GiB of host-wide resident dedicated GPU memory compared with baseline snapshot, but observed median first visible text increased 22.91% and median completion increased 10.11%. Candidate sequence task took 10719 ms vs baseline 6812 ms. Long-context recall took 5172 ms vs 6344 ms and passed in both. Candidate dependency answer did not satisfy exact string comparison. Do not infer a causal intelligence or latency regression from one stochastic trial per case or infer full-window quality from this limited workload. Fixed order and differing generated token counts, unavailable usage, host background load and warm caches can confound comparison. No extrapolation to long-context saturation, batching, alternative backends, quantization or actual tokens/s. Smaller context also constrains future larger requests; no production adoption.

## Validation and disposition

Seven new benchmark contract tests and 202/202 executed offline regression methods across 16 suites passed; five optional live cases skipped in the regression run. Paired live test 12/12 requests completed, strict 11/12. Existing evaluation baseline retained unchanged. Source hashes checked; AST syntax and staged diff checked. Benchmark restored pre-state (zero loaded models, stopped server, no listener); subsequent independent lms ps and server status confirmed zero and stopped. Final dedicated GPU snapshot matched preflight. Deployment config pin unchanged; no settings file edited, no model size/mtime change. LM Studio internal recent-load metadata not audited. Known cumulative initiative API expenditure $0.00; promotional balance not refreshed.

Keep 24576 context, maximum GPU offload request and parallel 1. Retain benchmark as explicitly opt-in research. Potential future candidates: provider-reported token usage with verified local support, repeated randomized arm order and matched actual generation counts; then separately assess runtime-native batching or supported acceleration with quality and memory checks. No automatic tuning or claims of an achieved inference speedup.

## Next proposed Slice 16 — security and resilience hardening

Evidence-led isolated security review and targeted remediation of qualified local components and native boundaries. Prioritize fail-closed scope/epoch/replay, prompt-injection authority isolation, malformed output and resource limits, crash/expiry/revocation, plaintext memory/retention and artifact/input confinement. Test only synthetic fixtures and bounded authorized existing local runtime where necessary. Preserve production services, user data, source pins and existing worktrees; no cloud calls, paid inference, credential/billing changes, unrestricted tool authority, main merge or deployment. Separate approval required for release or changes outside scope.
