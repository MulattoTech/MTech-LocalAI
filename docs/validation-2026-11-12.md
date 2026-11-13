# Validation — November 12, 2026

## Final result

The final Balanced profile passed all eight smoke tests in **two consecutive runs (16/16)**. Five additional numerical probes also passed. A request omitting the reasoning override still used bounded thinking and answered 4+4 correctly, demonstrating that the installed model defaults apply.

The actual desktop shortcut was tested from a closed application after fixing a cold-start readiness race. Manual GPU release was tested and the loaded-model list became empty.

## Important failed experiment

Quick mode (thinking off) initially passed one eight-case run but failed the decimal-comparison case on a repeat run: it answered **9.11** instead of **9.9**. The failed run is retained in the evidence JSON. Quick mode is not the recommended default. These are diagnostic tests, not a statistically controlled comparison; sampling settings and reasoning mode both changed.

## Warm-request measurements

Times include the local request/response wall time after loading and warm-up. They do not include cold application/model startup.

| Test | Expected / observed result | Balanced run 1 | Balanced run 2 |
|---|---|---:|---:|
| addition-1 | `8` | 1.231 s | 1.158 s |
| addition-2 | `8` | 1.279 s | 1.074 s |
| multiplication | `391` | 1.053 s | 1.463 s |
| decimal-comparison | `9.9` | 1.318 s | 1.701 s |
| logic | `No` | 1.642 s | 3.025 s |
| json | `{"answer":8,"verified":true}` | 3.163 s | 3.385 s |
| code-reading | `[1, 2, 3]` | 4.735 s | 3.090 s |
| code-generation | `Generated clamp function passed 4 checks` | 6.124 s | 4.789 s |

Generation throughput during these tests was 41.1–42.6 tokens/second. This includes thinking tokens, not just visible answer text. The separate default-settings request completed in 2.302 seconds. The initial model load reported 12.97 seconds; full cold desktop startup can take longer.

## GPU and deployment checks

The selected runtime and running llama-server executable were Vulkan 2.73.0. A Windows GPU Process Memory sample reported 16,433.9 MiB dedicated and 72.4 MiB shared memory for that runtime process. This is a short-context sample, not a worst-case peak or a promise that a game can share the GPU safely.

The final loaded-model API readback confirmed context 8,192, parallelism one, GPU KV cache enabled, Flash Attention disabled and a 300-second TTL. Flash Attention was explicitly disabled after the engine reported that an operation was unsupported. The API listener was verified at 127.0.0.1:1234. No matching startup entry or scheduled task was found.

The 16,810,714,336-byte GGUF passed the manifest SHA-256 check before loading. Python syntax checks, PowerShell parser checks and JSON parsing passed. The installer signature was valid for Element Labs Inc.

## Scope and limitations

This validates a useful local baseline, not frontier-equivalent reasoning, autonomous engineering reliability, worst-case latency, long-context accuracy, tool use or vision. The model still needs independent checking for important mathematics and code. Idle TTL was configured and read back; manual unloading was observed, but a five-minute idle eviction soak was not used as the acceptance test.

Full synthetic evidence is in `validation-evidence.json`. Raw machine logs, full paths, application settings, inventory and model weights remain outside Git.
