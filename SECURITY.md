# Security boundaries

This deployment serves local inference on 127.0.0.1 only. It does not provide a hardened multi-user service. Other software running as the same Windows user can reach localhost. No inference API authentication is configured; do not change the bind address or expose a proxy without adding authentication and network policy.

The original inference-only deployment had no MCP plugins or autonomous shell/file tools connected. The separately authorized Satelligence pilot is described below. The language model's text is untrusted output. The smoke test accepts only a tiny AST allowlist for one arithmetic function; it is not an arbitrary-code sandbox.

Do not commit .state, API tokens, local app credentials or chat history. The downloader checks the exact manifest size and SHA-256. Downloaded binaries and third-party applications still carry their own supply-chain risk. Revalidate model output and runtime behavior after updates.


## Authorized Satelligence development pilot

The November 15 recovery explicitly authorized local tools and bounded unattended work in a dedicated development checkout. This scope is separate from production MTerm, MJobs and other Docker workloads. The worker has one task-checkout bind, its own conversation volume, bounded tmpfs mounts, a read-only root, nonroot UID 10001, no capabilities, no Docker socket and no host credentials. It has no default route or public DNS access. A fixed inference relay and authenticated loopback-only management ingress provide the required local services. Actual negative-access probes and gateway/network checks are required before unattended use; disabling confirmations is not an isolation boundary.

The host controller has no model-supplied Windows shell interface, automatic push, merge or production deployment. It retains task state outside the worker. A separate network-disabled verifier must bind tests to a frozen candidate before a local development commit. The first live coding pilot did not reach that commit path and remains blocked; its worker was stopped after qualification.

This is a cooperative bounded pilot, not a hardened multi-user service or a guarantee against hostile tests or host administrators. The disk watchdog is not a hard quota; automatic Windows restart recovery is not qualified. The current open gate is progress preservation across condensation: exact command-pattern detection did not stop all semantically repeated inspection. See [the acceptance record](satelligence/RECOVERY-2026-11-15.md), [isolation controls](satelligence/isolation/README.md), and [controller limits](satelligence/controller/README.md). Keep failed tasks and their evidence; do not reset budgets or relabel a failed attempt to evade retry limits.
