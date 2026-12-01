# SAT-B01m2a — guarded direct SDK first-message entry

This command tests one intentionally limited boundary: it calls the **real installed** `LocalConversation.send_message` on a new, empty, owned conversation and deliberately refuses the first ambient/plugin-initialization step. It does **not** send a message through the server's `EventService.send_message(run=False)`, initialize tools, execute a hook, persist a user message, or invoke a model.

The [sanitized public result](first-message-entry-boundary-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-FIRST-MESSAGE-ENTRY.md) contain the exact native findings, source hashes, limitations, preserved negative attempts and final offline suites.

## Scope and security

- Exact pinned image `sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`; no image pull or build.
- New, collision-checked owned Docker container with `--network none`, read-only root and three-file public-input mount, no Docker socket/host projects, nonroot user, dropped capabilities, no-new-privileges, and fixed CPU/memory/PID limits.
- Fresh home, temporary workspace and persistence under container-owned tmpfs; no existing saved profiles or conversations mounted.
- A source-pinned, single IPv6 loopback capability bind from `urllib3` is permitted, and its socket must close. Other process/network audit events are refused.
- The SDK's `_ensure_plugins_loaded` is replaced for **this test only** with a one-shot sentinel; no ambient discovery or tool initialization is exercised. It is restored before cleanup.
- A passing return proves only the call entered that method and SDK cleanup completed; it does **not** imply that `run=False` is safe or the final tool map is restricted.

## Reproduce

The current fixed probe is `satelligence/first_message_entry_probe.py`. It accepts no run/model/task arguments. For native reproduction, use only the host-owned, ignored `.state/b01m-native/run_native.py` driver and three fixed public inputs defined in the checkpoint. The driver rechecks the parent Git HEAD, exact image ID and unique container name, stages the public inputs by SHA-256, runs an owned container with network and privileges removed, and confirms its removal. Its log and receipts remain ignored; the tracked source file alone is not a general deployment launcher.

Run the offline fixtures without a model:

```powershell
Set-Location 'C:\Tools\Dev\MTech-LocalAI-FirstMessageRuntime-20261120'
python -B satelligence/test_first_message_entry_probe.py -q
python -B -m unittest discover -s satelligence -p 'test_*.py' -q
```

Native attempt 5 passed against the final published source bytes; attempt 4 passed against the earlier pre-normalization source version. Attempts 1–3 remain blocked and preserved. Linux offline tests passed 496/496; Windows recorded 481 passes and 15 platform-specific skips with zero failures. None of those tests certifies live release or a compiled Canvas instance.

## Operator decision

**Application admission stays BLOCKED.** Do not submit `run=True`, enable model inference, execute an initialized terminal tool, or treat this probe as qualification of ambient hooks, server message handling, credentials, cumulative inference accounting or unattended coding. The next guarded slice must actually observe safe tool initialization with a bounded effective tool map before any live message workflow can be considered. The earlier cookie/key-revocation limitation remains open.
