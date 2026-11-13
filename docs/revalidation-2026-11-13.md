# Local AI revalidation - November 13, 2026

## Outcome

Kept the existing LM Studio installation, pinned Qwen3.8-27B Q4_K_M download, native chat template, and private configuration repository. No replacement application or additional model was downloaded. The desktop start and release shortcuts were exercised. The final state is LM Studio available, zero loaded models, no llama-server worker, and no listener on port 1234.

## Cleanup verification

A new read-only filename/size scan covered 507,408 accessible directories on C:, D:, E:, and H: in 302.97 seconds. It found the retained 27B chat model plus the LM Studio Nomic embedding and shared MiniLM embedding file; no additional old chat-model weights or matched legacy installers were found. Ollama was absent from installed-app records and standard runtime/model paths. No Ollama environment overrides or matching legacy Docker images/volumes were returned. Docker Model Runner is disabled/not running; its internal stored-model inventory could not be queried without enabling it, and it was not enabled.

The three artifacts removed during the earlier pass (old FortniteStudio Qwen3-4B GGUF, runner archive, and extracted runner; 2,640,895,991 bytes total) were verified absent. No additional files were deleted in this revalidation. Directories named ollama within source trees or package manifests were not treated as installed runtimes.

The scan had 304 access/read errors and deliberately skipped protected coding-tool directories, dependency caches, games, junctions, and system areas. It did not inspect archive contents, WSL/VHD interiors, or inaccessible locations. This is scoped cleanup evidence, not a forensic guarantee that no model byte exists anywhere. MiniLM/Nomic embeddings and previously preserved audio assets are intentionally not removed. Codex, AGY, Antigravity, MJobs, MTerm, Docker workloads, and Cloudflare resources were not modified.

## Memory issue found and corrected

The first fresh eight-case test passed, including 4+4=8 in 0.665 seconds. With that model loaded, MTerm twice refused a new process because available memory was below its launch-admission threshold. The inference worker showed 18,136,424 KiB resident memory (about 17.3 GiB). Only this test worker was terminated to release memory; unrelated processes and MTerm's protection settings were left alone.

The final load defaults explicitly disable `llm.load.llama.keepModelInMemory` and `llm.load.llama.tryMmap`. The same model, quantization, GPU offload, context, and runtime were retained. A bounded retest observed a minimum of 14.716 GiB available system RAM and a later worker working set of 3,146.3 MiB. GPU counters showed 16,435.4 MiB dedicated and 754.7 MiB shared. Private committed memory was 20,031.8 MiB; this is not resident physical RAM. These are point-in-time measurements under a changing desktop workload, not peak guarantees or proof of which individual setting caused the improvement.

The managed launcher now refuses a new model load below 8 GiB available physical RAM and explains the problem rather than closing other applications. Direct manual loads inside LM Studio are outside that launcher check. Windows commit/pagefile limits and GPU capacity still matter. Release the model before gaming.

## Final inference tests

The revised profile passed two consecutive eight-case suites: 16/16. Reasoning was on, context 8,192, concurrency one. Timing is warm request wall time and includes thinking.

| Test | Run 1 | Run 2 | Result |
|---|---:|---:|---|
| addition-1 | 1.210 s | 1.214 s | Both passed |
| addition-2 | 1.123 s | 1.131 s | Both passed |
| multiplication | 1.619 s | 1.490 s | Both passed |
| decimal-comparison | 1.694 s | 3.290 s | Both passed |
| logic | 2.918 s | 2.445 s | Both passed |
| json | 3.150 s | 1.855 s | Both passed |
| code-reading | 4.607 s | 4.721 s | Both passed |
| code-generation | 7.699 s | 5.794 s | Both passed |

Generation throughput ranged from 40.3 to 42.8 tokens/second, including reasoning tokens. The generated clamp function was checked against a restricted AST allowlist before its four numeric unit checks. No unrestricted generated program was executed. These elementary tests demonstrate a working setup, not frontier-model equivalence, broad coding ability, or immunity to wrong answers.

## Operational verification

The start desktop shortcut loaded the original profile from a stopped application in 6.19 seconds. The revised memory profile's console launcher loaded in 12.01 seconds; these are different conditions and not a controlled speed comparison. The same desktop target invokes that launcher. The release desktop shortcut subsequently confirmed zero models, zero worker processes and no API listener in 3.54 seconds.

The five-minute idle TTL is configured but was not validated with a full five-minute idle soak. The manual release path was tested instead. No boot task, automatic agent loop, public listener, tunnel, paid API, cloud fallback, or model tool integration was added.

SHA-256 matches the pinned manifest: `e00082f779fa385cee8c68a3ec8833a75778cc87272240b942f74e0b8243e520`. LM Studio's executable signature is valid for Element Labs Inc. Six launcher safety unit tests passed, all Python scripts compiled, all three PowerShell scripts parsed, and all five configuration JSON files parsed.

## Privacy and reproducibility

`Apply-Configuration.ps1` now backs up and configures the separate HTTP server settings: loopback only, CORS off, automatic server startup off, sensitive-data logging off, incoming-token logging off, and verbose logging off. Existing conversations were not deleted. These controls do not promise zero application metadata or chat history on disk.

The inventory now writes timestamped private reports rather than overwriting the original evidence, and `--summary` avoids printing the full local path list. Model binaries, private app settings, local inventories, backups, logs, and chat history remain outside Git under the existing ignore rules.

See `revalidation-evidence-2026-11-13.json` for sanitized test evidence and `homelab-migration.md` for the migration plan. The Windows/Vulkan memory settings must be benchmarked again rather than copied blindly to a different OS/runtime.

## References

- https://lmstudio.ai/docs/typescript/api-reference/llm-load-model-config
- https://github.com/lmstudio-ai/lmstudio-js/blob/main/packages/lms-kv-config/src/schema.ts
- https://lmstudio.ai/docs/cli/local-models/load
- https://lmstudio.ai/docs/developer/core/ttl-and-auto-evict
- https://huggingface.co/lmstudio-community/Qwen3.8-27B-GGUF
