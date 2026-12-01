# SAT-B01m2c — installed terminal backend, tmux lifecycle and owned recovery

## Verdict and scope

**A real, installed tmux-backed `TerminalExecutor` initialized inside a separately owned network-disabled container. Its SDK close call did not fully remove the tmux server/socket. An explicitly owned, post-close recovery was subsequently qualified and left zero running tmux/shell processes and zero tmux socket objects in that container.**

This is **bounded, container-only startup-and-recovery evidence**; it is **not** qualification of normal SDK-only terminal shutdown, the final initialized agent tool map, actual first-message persistence, a tool command, model inference, full SAT-B01, Gate 3 or unattended coding. `application_admission=BLOCKED` and `ready_for_unattended_coding=false` remain authoritative.

Parent commit: `bc283e02dc190dd001108b4842ac43fffc8fd2d8`, SAT-B01m2b ([draft PR #19](https://github.com/MulattoTech/MTech-LocalAI/pull/19)). Separate worktree `C:\Tools\Dev\MTech-LocalAI-TerminalBackend-20261120`, branch `satelligence/terminal-backend-20261120`.

The fixed-field [public result](../agent-canvas/terminal-backend-owned-lifecycle-20261120.json), SHA-256 `3769f82a6c024c219eaf5bc75c11bb049de62536a4322206381a39cdde15441a`, and [operator guide](../agent-canvas/TERMINAL-BACKEND-QUALIFICATION.md) preserve the precise gate boundary. All raw test output, failures, synthetic inputs and native receipts remain ignored under `.state/`.

## Source identities and isolation

Pinned installed image: `sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`. The public [source contract](terminal-backend-source-contract-20261120.json) records ten exact installed public Python sources, their sizes/hashes, and the installed `/usr/bin/tmux` binary (1,094,216 bytes, SHA-256 `2967b531cb415b19afbc153bc19eff1c2e461726781a36c27c855a166bb36d4b`). Contract SHA-256: `1dc1d9dd972b25f13a3719e80871d448459c361d53c586803d1ac8d2f17664f9`.

The owned recovery also pins `/usr/local/lib/python3.13/site-packages/libtmux/server.py` (89,346 bytes, SHA-256 `ad56040e6aed1bc48d9b80f9f6f14361475427e4b62c8fabc7540218f477ff1b`). Prior pinned `urllib3` IPv6 capability-check source is retained. All source/binary snapshots were obtained through a **created but never started**, separately named source-only container, then that source container was removed. No private profile, task corpus, user conversation or model artifact was copied.

Native probes use **only two fixed public files** mounted read-only at `/opt/b01c-input`: the qualifier itself and its fixed source contract. Their test container is `--network none`, `--read-only`, `--cap-drop ALL`, `--security-opt no-new-privileges`, numeric nonroot UID/GID 10001, 2 CPU, 3 GiB RAM, 128-PID ceiling and private `/tmp` tmpfs; no Docker socket, outside checkout, public listener or cloud fallback is available. The final owned-session attempts add Docker `--init` solely to reap exited tmux child processes. The only allowed network-related operation in the Python audit guard is the previously reviewed one-shot IPv6 loopback `("::1",0)` capability test, with socket closure confirmed.

A Python audit allowlist accepts only the installed pinned tmux program, reviewed tmux subcommands and their exact `subprocess.Popen`/`os.posix_spawn` pairing. Unsafe commands such as `send-keys`, `run-shell`, arbitrary shells, networking, and agent tool actions remain denied. This is a complementary process diagnostic, **not complete kernel-level attestation**. tmux itself creates an internal default shell window at startup, but the probe does not check out a terminal pane, transmit an agent command, or submit a user task.

## Successful native evidence

| Owned trial | Observation | Result |
|---|---|---|
| Pre-session attempt 1 | Genuine default terminal auto-detection executed one pinned `tmux -V` child and reached `TmuxPanePool._new_owned_session`; a sentinel stopped before any tmux server or shell started | `TMUX_VERSION_AND_PRESESSION_BOUNDARY_QUALIFIED`; container removed |
| Pool attempt 12 | Genuine `TerminalExecutor` completed the default tmux-pool initialization, created one tmux session, called SDK `close()`, required an additional exact owned `Server.kill()` and owner-checked stale socket removal after proving all tmux/shell processes had exited | `REAL_TMUX_POOL_WITH_EXPLICIT_OWNED_SERVER_KILL_QUALIFIED`; zero processes/sockets remain; container removed |

Pre-session receipt: `.state/b01m2c-presession/attempt-01.json`, SHA-256 `12fe35ad33a824b0835fabf9f7f5c7ff2c4f9241d8e15699e8f13a5391bebc99`; source SHA-256 `32995d7862ae1f0f716689bc5755611ab4360500f64487aa536c26f87caac2b0`.

Final pool receipt: `.state/b01m2c-pool/attempt-12.json`, SHA-256 `6d4fb057ab4383cfb14927654bcee693ab95a1c2c8202d762a97458a88b2db2e`; source SHA-256 `6d89129ba9d83786a8a1f1548d7d370bb891c47a8ee47d949def3dfe581b8d10`.

The passing pool trial observed **43** source-bounded tmux subprocess command calls and **42** reviewed lower-level POSIX-spawn calls. All intended subcommands remained confined to the version check, session inspection/creation, environment/options configuration, session close and owned-server kill; no `send-keys` or `run-shell` was permitted. Zero LLM requests, zero SDK tool actions, zero user shell commands and zero unexpected audited process/network events occurred.

## Critical cleanup finding and negative evidence

The original SDK `TmuxPanePool.close()` calls `self._session.kill()`. In this pinned environment, that left a tmux server and its socket behind for more than the two-second observation window. An additional `libtmux.Server.kill()` killed the server, but without Docker `--init`, the process appeared as a zombie (`tmux: server`, state `Z`) and the socket file persisted. With Docker `--init`, zero tmux/shell processes remained, but the stale Unix socket file still existed.

Only after all of these checks did the final successful probe delete **the exact uniquely owned stale socket**: its path had to match the created server's unique socket name under the dedicated tmux tmpfs, be a Unix socket with the expected UID and link count, have a secure parent directory, and have no remaining tmux/shell processes. It did not remove another socket or any parent directory. The owned container was removed after the probe. This recovery is a test-fixture safety procedure, **not yet integrated into the deployed Satelligence runtime**.

Pool attempts **1–11** all remained blocked or incomplete; their raw logs/receipts and exact source versions are retained separately. Early trials exposed a fixture-local name/scope error, tightened tmux argument and spawn audit checks, identified repeated read-only version probes, and demonstrated the server/zombie/stale-socket cleanup gaps. None of those failures is retroactively counted as passing. The successful attempt 12 uses precisely its published LF source bytes; no production file or existing stopped container was changed.

## Final independent regressions

The final ignored evidence report is `.state/b01m2c-final/final-validation.json`, SHA-256 `f3e455932414f57c2b67a78afb1f34a2b229dd489c5493d9f47b9fc06914286d`. It verifies both positive native receipts, all 11 blocked pool receipts, associated raw-log hashes, pinned source/binary hashes, and source integrity before/after its offline suites.

| Environment/check | Verified result |
|---|---|
| Windows complete offline suite | 541 tests: 525 passed, 16 explicit platform skips, zero failures/errors |
| Linux complete offline suite | 541/541 passed; zero skips/failures/errors |
| Python syntax | 77 Python source/test files parsed |
| Source/binary verification | 10/10 terminal source pins + exact tmux binary + independent libtmux cleanup pin |
| Linux test isolation | Fresh owned network-disabled, read-only, nonroot container with init; removed |
| Historical preservation | Prior worktrees and deployed containers not restarted, reset, or reconfigured |

The original application/authentication limitation from SAT-B01l also remains unresolved: deleting the workspace-session cookie does not revoke a retained session key. The model's loaded state was **not queried**.

## Next engineering gate

**SAT-B01m2d:** integrate a source-bound, owned tmux cleanup policy suitable for later supervised runtime use; separately qualify it on failure paths. Then construct the genuine agent terminal/Finish tool map and read it back **without sending an initial message, invoking an agent command or making an inference request**. The terminal backend's normal SDK-only shutdown remains **UNQUALIFIED** until no extra recovery is needed or an explicitly deployed safety wrapper is independently qualified.

Server `EventService.send_message(run=False)`, nonempty installed plugins/hooks, cumulative inference accounting, individual tool approvals, exact-instance model release, ordinary SDK/interpreter shutdown, compiled Canvas, full SAT-B01, Gate 3 and unattended readiness remain blocked. Hosted CI has not been inferred from local test success.
