# Slice 13B — native local controls companion

Date 2026-11-24 UTC. Backend baseline 4c40abc084bb56ddd5a53c17d3b92c849a5eb083. GUI draft #2 checkpoint 5ce270ff72d82ec17c9ff5537764baf474fad49c. [Native validation](https://github.com/MulattoTech/MTerm-GUI/blob/5ce270ff72d82ec17c9ff5537764baf474fad49c/docs/validation/2026-11-24-satelligence-local-controls.md).

Fixed desktop control worker verifies reviewed sibling source pins and strict host-owned scope and action envelope. Only owner-approved system.info and explicit memory enable/save/search/clear. Existing read-only MTerm bridge and memory store reused. Atomic exact-session erase prevents stale session deleting a renewed workspace. No model-facing worker or tool authority, arbitrary shell, private automatic ingestion, cloud calls, or retained real user records. GUI has separate workspace/epoch grants, one-use proposal and inline 30-second erase confirmation. Memory capture derives from completed bounded native turn; explicit save required. Search is review-only, not automatic context. Interrupted memory mutation may have committed; no auto retry. Plaintext memory, trusted local installation/ACL and per-instance limits; no OS sandbox or secure physical erase guarantee.

Five new worker methods and prior 170 offline methods passed, total 175/175. Native full build and final 13/13 CTest passed (22.26 s). Actual pinned CLI system.info and synthetic chat/memory through native controls passed 3.798 s including diagnostic 2326 ms and memory search 97 ms, explicit save/erase and scope reset. Initial offscreen modal confirmation stalled; stopped only the identified synthetic test, changed to inline confirmation and reran successfully. No LM Studio inference required; no real private retention, paid requests, keys, billing changes, deployment or merge. Historical evaluation evidence unchanged. Memory implementation hash changes legitimately; old evaluation is historical, not a fresh measurement. Model-driven tool selection, approved-file operations, memory export/edit and automatic context remain disconnected.

Source SHA-256:
- scripts\satelligence_desktop_controls.py: 1e916a9cf27b0d2e36e4e629e16a0897d5179d341f7a939c5efa2db7a2740702
- scripts\satelligence_memory.py: 2c23e96cd878b3f891842ce6741f257072c50843e0f684bd62c057e9fde301b3
- scripts\test_satelligence_desktop_controls.py: 3ab85e67aa342ac26ee4e82d0bafca9b0fae429e1203b94ae09cca89f6af8fa1

Next 13C: native owner-gated creative/document intake, with bounded synthetic qualification. Cloud remains disabled.
