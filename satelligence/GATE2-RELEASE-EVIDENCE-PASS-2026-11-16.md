# Satelligence Gate 2 ? independent live read-only qualification PASS

**Result: GATE 2 PASS (bounded progress continuity only). Gate 3 NOT STARTED. Unattended coding remains unqualified.**

On November 16, 2026 UTC, Satelligence passed an independently supervised, bounded Qwen/OpenHands qualification using the locally loaded ?mtech-local? model, the existing isolated one-worker deployment and the host-owned inference checkpoint barrier. Configuration code was ?719130728aa491e7e9e3b5ca7b6cd9967554812e? on ?satelligence/recovery-20261114?. The exact MTerm source HEAD remained ?15dd5de8387507774f6471e4b34d108a492393dc?.

## Verified scope and observed results

The unique read-only task was ?release-evidence-continuity-v1?. Its ?allowed_paths? for edits were empty and it offered only file_editor (plus the SDK's built-in finish). The existing AlwaysConfirm and external host checks remained enabled.

The host verified all four genuine full-file observation receipts, in order:

1. ?docs/SIZE_REPORT.md?
2. ?docs/ROADMAP.md?
3. ?docs/validation/2026-11-09-installer-review.md?
4. ?docs/validation/2026-11-09-git-boundaries.md?

The run crossed **two real OpenHands condensations** and advanced through verified receipts after condensation. A deliberately proposed equivalent duplicate read was **rejected once, before execution**. The independent harness interrupted the first host controller process and resumed a different controller process with the same conversation UUID, deadline, attempt count and original receipt digests. The single task attempt completed with the normal SDK final handoff, not a forced or fabricated completion.

The independent qualification harness reported **PASS**, and a separate postrun audit of host SQLite, source hashes and signed proof also returned PASS. Exactly **8 of 16** permitted relay requests were reserved, within the original **900-second** hard relay budget.

## Preservation and security

The fresh host-signed sandbox proof established the worker/network/gateway isolation, denied an ungranted model request, and independently tested the local model. The postrun audit verified the proof's HMAC signature. The worker stopped cleanly afterward.

All **8 historical task records and 13 prior relay, budget and grant files** matched byte-for-byte prequeue hashes; none of their attempts, budgets or blocked statuses was reset. The dedicated MTerm checkout stayed clean at the original source HEAD. No task code changes, MTerm commits, production deployments, cloud LLM calls or Git merges were performed.

The existing proof still discloses ?hard_disk_quota=false?: host disk monitoring is cooperative, not a hard independent quota. An administrator remains trusted.

## Private evidence

The full signed proof, actual controller kill/resume records, real SDK events, immutable file receipts and preservation review are kept outside worker mounts under:

?C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate2-release-evidence-20261116?

Private harness summary SHA-256: ?130e076f671568432412c4f1428c2cc23234649541bfe0c1749c37b9793088c9`.

Only the human-readable finding and test/implementation sources are published in Git. No raw conversations, credentials, SQLite data, signing keys or private relay contents are committed.

## Next: Gate 3 is separate and has NOT started

Gate 2 qualifies bounded **read-only progress continuity**, not autonomous code-writing reliability. The next independently reviewed task should be genuinely distinct from all historical blocked coding tasks, with tightly enumerated editable paths, finite inference budget, an external test contract, genuine RED/GREEN results, code-review evidence and safe commits only after tests pass.

**Do not reset or requeue the blocked npm coding tasks.** Keep the current draft PR unmerged and `ready_for_unattended_coding=false` until Gate 3 independently establishes actual coding reliability. Preserve one-worker isolation, AlwaysConfirm and strict host action approval.
