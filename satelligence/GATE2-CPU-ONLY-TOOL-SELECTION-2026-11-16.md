# Satelligence Gate 2 ` CPU-only read-only tool-selection recovery

**Status: OFFLINE FIX VERIFIED; GATE 2 BLOCKED; GATE 3 NOT STARTED.** On November 16, 2026 the user unloaded their gaming GPU's local Qwen model. This engineering turn deliberately did not reload it, query LM Studio, start any Satelligence worker/relay, or issue another model request or task budget.

## Last real live failure

The last distinct read-only qualification `architecture-automation-continuity-v1` ended in `blocked_progress_unsupported`. It accumulated two verified file inspections (docs/REPOSITORY_SPLIT.md and docs/automation/README.md), two genuine OpenHands condensations, one rejected deliberate duplicate read, and a real host-controller kill/restart. Its relay had reserved **6 of 16** requests. The next inspection (docs/ARCHITECTURE.md) was not completed, and it did not FINISH normally.

The final proposed tool was a combined terminal command containing workspace cd, pwd, git rev-parse, git branch, ls, shell redirects, semicolons and operators. The pre-execution host action grammar correctly refused it with `Shell operators are outside the progress grammar`. It was NOT executed. Source remained untouched, worker stopped, and all historical task receipts/budgets were preserved.

## Narrow mitigation

1. For `inspection_probe` tasks only, the per-conversation tool list exposes just `file_editor`; it does NOT expose terminal. Coding tasks continue to offer both terminal and file_editor and retain `AlwaysConfirm`. The pinned SDK source separately supplies its default finish tool.
2. Qualification prompts now specify a single full-file `file_editor` view for the exact first unfinished reviewed path, without a view_range. No git, cd, pwd, ls, terminal, shell or unrelated diagnosis is requested or permitted by the model-facing instructions.
3. On a resume, the first allowed file is derived from persisted, host-verified receipts. A prior duplicate-read challenge is never re-issued once its rejection was recorded. After all inspections, the only requested action is the normal finish handoff.
4. The terminal action parser, shell-operator refusal, host observation checks, immutable receipts, gateway, original task attempts, model budget, and sandbox isolation remain unchanged. No executable permission or wider shell allowance was granted.

## Evidence and CPU-only regression tests

New tests deliberately failed before the tool-selection patch and passed afterward. A regression reproduces the exact rejected combined terminal command and verifies it remains prohibited. Another covers the saved host checkpoint, genuine file-editor observations, a deliberate duplicate refusal and correct resumption to the next unverified file without reissuing the challenge.

| Environment | Controller | Isolation |
|---|---:|---:|
| Windows, below-normal process priority | 186/186 PASS | 66/66 PASS (one Windows symlink privilege skip) |
| Pinned Linux verifier, network disabled, CPU <= 0.5 core | 186/186 PASS | 66/66 PASS (no skips) |

Neither pinned container received GPU privileges. Neither Docker-based verifier had network access. No inference endpoint or model server was contacted.

Original eight task records and 13 relay/grant-state JSON files were hash-snapshotted before changes. Private evidence and CPU-only logs are under:
C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate2-cpu-only-tool-surface-20261116

- final-windows-controller SHA-256: 1d58be19131bbc038327ff332da54c2f22ccdf5ec277c0a84509454736201fdd
- final-windows-isolation SHA-256: d625019fddf7865dfd0d3f3655aab929712b5fe6bfe336c0e97b23e8d2ac1861
- final-pinned-controller SHA-256: 9ed3123b8cc1884d64890971ee3dfbcfda639e4299425560f0a4dca91d122367
- final-pinned-isolation SHA-256: c9f7ec1f32716cbd71658b43a73d64bf8db195cd0dce3b60a299f559c2b6ad96

## Next release gate (deferred while gaming)

Only once the owner says GPU/model use is available again: verify the local model by a fresh signed, bounded sandbox attestation, create a **new materially distinct read-only Gate 2 task with its own hard relay budget**, then demand real file-editor-only observations, actual condensation, a rejected duplicate, a controlled controller restart, all receipts and a normal FINISHED. No prior blocked task is reset or requeued. If anything fails, stop and preserve the record. Only an independent Gate 2 pass can permit a separately authorized Gate 3 coding task.

This report documents a verified offline mitigation, NOT a successful live Qwen qualification.
