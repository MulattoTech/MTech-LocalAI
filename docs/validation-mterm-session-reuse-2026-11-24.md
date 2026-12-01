# Slice 14B — experimental integrity-preserving local diagnostic batch

Date: 2026-11-24 UTC. Base: dd35405d7f45f5fc429ff4660904b192c19ffb0d. GUI checkpoint unchanged: 0269ed31670fa150042914aa0a57f8c3cc020457. No production activation, CLI source/installation changes, cloud requests, new credentials, billing changes, service reconfiguration, model load or merge.

## Delivered

New host-only DiagnosticBatch prototype (scripts/satelligence_mterm_session.py), with no registration in the production dispatcher, native GUI, or model tool list. One workspace/epoch/root identity and one owned direct MCP child, at most five system.info operations, exact host-minted one-use grants, 30-second grant expiry and batch lifetime, bounded child RPC deadline, fresh full cryptographic verification before every dispatch, and final full verification after clean child EOF. Only initialize and child ownership are reused; full tool catalog and read-only capability validation are repeated per dispatch using the original handshake validator. No timestamp-only trust, cached authority, arbitrary tool, fallback, or automatic retry. Each staging acknowledgement contains no diagnostic values; results are published together only after final verification and clean exit. Revocation, error or uncertainty discards staged results and closes the owned child. Explicit context manager cleanup and expiry timer are limited to this batch.

Bounded parallel hashing (up to four threads, at most 32 pending files per directory group) computes the same v1 fingerprint using the same full-byte checked hash routine, ordered digest reduction, bounds and link checks. The original bridge source and production behavior are unchanged. The runtime is a mutable trusted local installation, not a qualified immutable release. This prototype intentionally does not skip runtime verification.

## Actual paired benchmark

Reproduce explicitly using python -B scripts/benchmark_satelligence_mterm_session.py --live --profile [previously reviewed local installation profile]. It runs two hash trials per worker count (reverse order on second round), selects the fastest median, and compares five original one-shot system.info operations with five operations staged in one diagnostic batch, same pinned installation and synthetic temporary workspace. Actual RPC calls, frame counts and bytes are instrumented in memory. Normalized inventories matched exactly; no private diagnostic data, paths, account details or tokens in the evidence.

| Metric | Original | Prototype |
|---|---:|---:|
| Completed results | 5 | 5 |
| Total time to publish five results (ms) | 10252.662 | 8588.550 |
| Amortized time per result (ms) | 2050.532 | 1717.710 |
| MCP process spawns | 5 | 1 |
| Initialize exchanges | 5 | 1 |
| Tool catalog exchanges | 5 | 5 |
| Capability exchanges | 5 | 5 |
| Outbound frames | 25 | 17 |
| Inbound frames | 20 | 16 |
| Request bytes | 2420 | 1531 |
| Response bytes | 67790 | 66053 |

Total measured publication time reduced 16.23%. Original per-call median 2030.434 ms; candidate staging median 1446.038 ms; warm staging median 1439.537 ms, final clean-exit/verification phase 1308.274 ms. Staging latency is NOT published-result latency. First result is held until all five results are published, unlike original per-call publication. The amortized comparison includes the final additional integrity check. This paired comparison mixes parallel full hashing and child reuse; it cannot attribute the full speedup exclusively to either optimization. Only one five-call comparison, no population/p95/long-duration or concurrent load inference.

| Full verification workers | Two-trial median (ms) |
|---:|---:|
| 1 | 2078.927 |
| 2 | 1522.283 |
| 4 | 1454.497 |

Four-thread verification selected from the measured trials, 30.04% lower median vs sequential. The 350 ms target was not achieved, even at the staging boundary. No unsafe omission of hashes or capability checks was accepted to meet the target.

## Validation and decision

14 new session tests passed: identical v1 fingerprints, same-mtime content changes, link/root replacement rejection, exact per-call approvals, foreign/replayed/expired grants, denied extra operations, full pre-dispatch and final checks, second-call schema/capability/ID drift, clean-exit requirement, cancellation, bounded batch lifetime and size. Full regression: 195 passed across 15 suites, five opt-in live cases skipped. Actual isolated paired benchmark: 10/10 operations complete, identical normalized inventory. Python AST parse and staged diff checks. Prior native 13/13 results historical; GUI unchanged, not rerun.

Keep original production one-shot dispatch unchanged. The candidate is a bounded batch experiment, not evidence of equivalent security against hostile same-user modification, transient filesystem races, process tampering, DLL/module loading changes, or descendant-process behavior. All checks assume a reviewed trusted local runtime; repeated hashes do not create immutability. Timers and cancellation bound result admission; an OS-blocked I/O or hashing operation may exceed the nominal lifetime. No proof of immediate termination in every failure mode. The prototype does not cover approved file operations, streaming tool results, or general MCP session reuse. Stronger immutable/versioned packaging and separate security qualification would be required before caching integrity decisions. Do not activate the prototype in production or trade away authorization to hit a latency target. Known cumulative initiative API expenditure $0; provider promotional balance not refreshed.

## Next proposed slice

Slice 15: controlled local inference performance baseline and optimization experiments on the already-installed qualified local model and existing isolated development harness. Measure startup, first visible text, completion latency, available actual usage/throughput and resource impact; compare bounded settings only when reversible and quality/permission checks are preserved. Use synthetic prompts and the prior evaluation corpus where appropriate. No new model downloads, permanent runtime changes, cloud inference, new API keys, billing changes, production deployment or main merge. Restore initial runtime/model state, preserve existing jobs and document any unverified or unavailable metrics. Separate approval required.
