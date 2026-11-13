# Security boundaries

This deployment serves local inference on 127.0.0.1 only. It does not provide a hardened multi-user service. Other software running as the same Windows user can reach localhost. No inference API authentication is configured; do not change the bind address or expose a proxy without adding authentication and network policy.

No MCP plugins or autonomous shell/file tools were connected. The language model's text is untrusted output. The smoke test accepts only a tiny AST allowlist for one arithmetic function; it is not an arbitrary-code sandbox.

Do not commit .state, API tokens, local app credentials or chat history. The downloader checks the exact manifest size and SHA-256. Downloaded binaries and third-party applications still carry their own supply-chain risk. Revalidate model output and runtime behavior after updates.
