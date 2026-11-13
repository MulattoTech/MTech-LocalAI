# Homelab migration plan — not yet deployed

The Windows desktop is the verified host. No homelab host, Cloudflare hostname, container, or remote inference gateway was provisioned by this deployment.

## Move the existing baseline before increasing model size

Clone this private configuration repository to the intended host. Provision one GPU with sufficient dedicated memory for the measured baseline, adequate system RAM and local NVMe storage. Do not assume a Linux driver/runtime or a multi-GPU topology behaves like the tested Windows/Vulkan combination.

Re-download the pinned GGUF revision and verify the manifest SHA-256. Keep weights in a dedicated model volume, outside Git. Install a supported LM Studio/llmster runtime on the destination or deliberately port to a compatible llama.cpp server. The Windows launcher is Windows-specific; do not run it unmodified on Linux. Preserve the native template, context limit, single-slot concurrency, bounded-thinking default and output limits.

Run the same smoke prompts on the destination. Record cold-load time, warm first-token latency, sustained generation throughput, dedicated/shared memory, and release behavior. Compare against `validation-2026-11-12.md`. Increase context or concurrency only after memory and latency testing. More workers sharing one model do not become additional GPUs or independent frontier-level agents.

## Access and integrations

Keep inference bound to loopback initially. A future authenticated private gateway or VPN can provide access from the desktop. Require authentication and restrict source networks; do not expose an unauthenticated LM Studio endpoint through a public tunnel. TLS, identity checks, request-size limits, maximum output length, queue depth, cancellation, and rate limits belong at the gateway. Cloudflare configuration requires a separate reviewed deployment; none was changed here.

MJobs can later consume a configurable OpenAI-compatible endpoint. Start with bounded, non-destructive tasks, concurrency one, and no hidden cloud fallback. Code execution and repository writes need separate tool permissions and validation. Do not replace Codex/AGY/Antigravity settings as a side effect of moving inference.

## Persistence and recovery

Track configuration and scripts in Git. Keep conversations, authentication material, runtime logs and local inventories outside Git. Back up selected private application data locally, then use an encrypted off-machine backup with an explicit retention policy. Model binaries can be downloaded again from the pinned revision; optionally cache them on a NAS with a verified checksum.

After migration is verified, update the desktop entry point to the private service and unload the gaming-PC model. Retain rollback instructions until the destination passes real coding tasks, not only the elementary smoke suite. No backup or sync automation has been created by this repository.

## Latest Windows memory findings

Review `revalidation-2026-11-13.md` before migration. Explicitly disabling memory locking and mmap reduced observed resident host RAM on this Windows/Vulkan host. Do not assume the same tradeoff on Linux, ROCm, CUDA, or a different driver. Retest model integrity, memory headroom, correctness, latency, and GPU release on the destination. The launcher safety tests are Windows-specific.

## November 13 GUI usability fix

The original five-minute idle eviction caused the model to disappear from the Chat view after the desktop launcher had successfully loaded it. The managed launcher and LM Studio JIT defaults now use 30 minutes (1,800 seconds), while retaining manual GPU release before gaming. The desktop shortcut opens LM Studio and loads the model; the user still creates or selects a chat and chooses the loaded model. The GUI can remain open after an idle eviction.

## November 13: indefinite manual model lifetime

The user explicitly chose manual unloading. The managed CLI load omits `--ttl`, and the LM Studio JIT idle timer is disabled. Models loaded by the managed desktop launcher stay resident until manually unloaded or the serving process is stopped. Closing the chat window alone is not a guaranteed unload. Use `Local AI - Release GPU` before gaming. The previous 30-minute setting is historical.
