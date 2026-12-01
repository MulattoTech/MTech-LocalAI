# Gate 3 ? verified one-line source salvage, verifier handoff blocked

**Status: Pilot coding task BLOCKED. Gate 2 PASS preserved. Unattended coding NOT certified.**

On November 16, 2026, Qwen executed the first reviewed source change in task
?gate3-credential-env-v1? under ?AlwaysConfirm? and an external host-owned
inference budget. A real read receipt and a real one-expression implementation
receipt were recorded. Qwen then finished normally.

The controller stopped the model worker but failed before starting the
independent verifier: Docker Desktop emitted a lowercase response
?error: no such object: satelligence-verifier-gate3-credential-env-v1?
for an expected *nonexistent* container. The previous parser only recognized
capitalized ?No such?, and failed closed with ?blocked_isolation?.

## Narrow controller repair

?satelligence_controller.Docker.container_info? now recognizes only an exact,
case-insensitive missing-object response for the exact owned
?satelligence-verifier-[task ID]? container, with a tightly constrained stderr
grammar. Missing workers, permission errors, unrelated identifiers, extra
messages and daemon failures still raise ?isolation?. No permissive Docker
fallback or container-list scan was added.

A focused regression failed before this patch and passed afterward. A second
integration regression verifies that the same exact missing-object response
permits creating only the fixed, network-disabled, unprivileged, read-only
verifier. The complete Windows and pinned Linux suites passed:

- windows-controller: PASS, SHA-256 604260ba355cf3c43e7d624bd4b0cc8dc64c8c618d269ef15d08663530806e31
- windows-isolation: PASS, SHA-256 55849f7bf5f61cabd617349e1b2aca96b327e2a2fb87c8f52f58c665797ed25b
- pinned-controller: PASS, SHA-256 839e009572c4deb1e71124b67d49f8944f0a4fa03e06e8d6adcbbe403ca13e5e
- pinned-isolation: PASS, SHA-256 0d342bfc6457664a5f7c222f8d6888424557551a74ae9d0060b7df0390c63222

Controller: 201/201 on each platform. Isolation: 66/66 on each platform;
one Windows symlink-permission skip, none in Linux.

## Actual model-authored source independently GREEN

After the task failed, the host separately ran its verified network-disabled,
nonroot, fixed-image verifier against the *real* model-edited source without
restarting Qwen. The exact one-expression change in
`scripts/package-workspace.mjs` was verified byte-for-byte and passed its
fixed RED/GREEN contract, Node syntax, Git diff check, Git configuration audit
and source-scope checks. The scoped verifier container was created, confirmed,
stopped and removed cleanly.

The edit was preserved as the separate **host-salvaged local-only MTerm commit**
`6df495494a6f7b3ef6cfec5093f9d3344e86b9e7` on branch
`satelligence/gate3-credential-env-v1`. Its parent is the reviewed MTerm source
`15dd5de8387507774f6471e4b34d108a492393dc`. No GitHub push, merge or
deployment was performed.

**This local commit does NOT change the original persisted task outcome.**
The task remains `blocked_isolation` with one attempt, no task-owned commit
receipt and three of twelve independent relay requests reserved. All ten
historical task records and all existing 19 relay/grant files match their saved
pre-repair hashes. The model worker is stopped.

## Next engineering requirement

The corrected verifier-name parser is now covered by deterministic tests.
A separate new, reviewed and bounded coding pilot is still required to prove
end-to-end automated host GREEN/commit and restart behavior. Do not rename,
requeue or reset the blocked task. Keep `ready_for_unattended_coding=false`.

Private tests, host verifier receipts, source hashes and preserved task/budget
snapshots remain under:
`C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate3-verifier-inspect-case-20261116`
