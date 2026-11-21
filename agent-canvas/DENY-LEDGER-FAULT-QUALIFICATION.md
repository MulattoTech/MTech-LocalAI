# SAT-B01m2f-f-j — Durable deny-only ledger fault qualification

## Scope and result

This milestone tests the **actual source-pinned durable session-ledger implementation** from SAT-B01m2f-f-i. Its dedicated native test runs as UID 10002 / GID 10003 in one **owned disposable Docker container** using a read-only root filesystem, network none, dropped capabilities, no-new-privileges, CPU/memory/PID limits, private temporary mounts, and a read-only bind of the Satelligence source directory. Each synthetic case gets a fresh, randomly named owned directory below its *container-private* /tmp. After the test the parent deletes its exact owned case tree. Docker --rm removes the exact owned container.

The native fixture completed **16/16 bounded scenarios** with no SDK TerminalAction, other SDK tool action, agent run, user shell command, model request, or public listener. No real OpenHands AgentServerApp, live session, protected lease, LM Studio model, MJobs, Cloudflare deployment, or MTerm-CLI runtime was started or changed.

The result is an **assessment**, not a production security remediation.

## Corruption and recovery outcomes

| Category | Actual native observation | Security interpretation |
|---|---|---|
| Malformed/truncated UTF-8 and JSON, duplicate keys, nonfinite JSON | Refused | Fail closed for those tested encodings |
| Changed audit hash or sequence | Refused | Integrity check detects unauthenticated accidental changes |
| Invalid session expiry type | Refused | Strict schema protects that tested field |
| World-readable mode, symlink, hard-linked inode, oversized record | Refused | Tested file identity/size safeguards worked |
| Unkeyed semantic session rewrite by the *same backend UID* | **Accepted** | Critical limitation: hash-chain validity does **not** authenticate session contents |
| Injected backward wall-clock movement after recorded expiry | **Active deny-only status returned** | Expiry is **not** rollback-resistant; no action was ever enabled |
| Abrupt child exit immediately *before* atomic replacement | Old ledger readable; one temp file stranded | Detects recovery/cleanup hazard; no automatic temp cleanup established |
| Abrupt child exit immediately *after* replacement but *before* directory fsync | New ledger readable | Process-crash readback only, **not** physical power-loss durability |
| Abrupt child exit after completed write | New ledger readable | Process-crash readback only |

The 11 rejected corruptions are deliberately injected into owned synthetic files **after** an actual valid ledger was persisted using the original store. Three child processes use the Python fork and immediate-exit primitives at fixed persistence boundaries. The native parent waits for each exact exit code and reads the persisted ledger from disk. This is not a test of actual host shutdown, kernel crash, filesystem power failure, two-agent concurrency, or an uncooperative external writer.

**No production release gate is cleared.** In particular, the accepted same-UID edit and mocked backward wall-clock status explicitly demonstrate weaknesses requiring architectural remediation before executable capabilities can be considered.

## Source and evidence identity

- Parent draft: [SAT-B01m2f-f-i, PR #37](https://github.com/MulattoTech/MTech-LocalAI/pull/37), commit 1649dff9fc0ef88916f53bf3f1c7c95197936664.
- Installed ledger source reused unchanged: satelligence/deny_only_session_store.py, SHA-256 d1d5843e0cae1b331d450b173337bb5c642bbb38f41a0443360ef1aec59a1b96.
- Native probe: satelligence/deny_ledger_fault_probe.py, SHA-256 994ec1d48ed1e36a363fe2f32e1106d0a76521c6979328150e40400464f72cd7.
- Offline regression source: satelligence/test_deny_ledger_fault_probe.py, SHA-256 3353921f1fa7351ae08b9d1f97d07f4d676b10ea05f8e593482956148dbddd9f.
- Fixed source contract: satelligence/deny-ledger-fault-source-contract-20261120.json, SHA-256 41c96d854be91a0865772797ee8320744cae30428de9e0b604f33d95f00ea099.
- Pinned immutable local OpenHands test image: sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1.
- [Sanitized public native result](deny-ledger-fault-qualification-20261120.json), SHA-256 9ac5451b031aeec97f1599ca68c91705c05dd08c7aa7969ebc8bc0dea50bc106.
- Original native stdout under ignored .state/b01m2f-f-j-native/attempt-01.log, SHA-256 9c9fc670ac0ccab7781a89dcdc94d3d03aa50f576f5a4d0477e3df7e2e6c98d5.

The source contract and the 17 new offline regressions guard the exact test source, original ledger hash, no-action policy, expected corruption refusal categories, accepted insecurity findings and process-crash limitation markers. Audit evidence does not contain raw nonce/token values.

## Validation and follow-up

Full Windows offline validation: **984 total, 945 passed and 39 platform skips, zero failures in the qualifying rerun**. An intermediate repeat had one timing-dependent failure in existing test_runtime_status.test_total_network_budget_reports_every_unattempted_probe; three isolated retries passed and a complete rerun passed, with the nonqualifying failure log retained. Final full Linux validation: **984/984 passed, zero skips and failures**, using the fixture-required controller UID/GID 10001:10001. The prior Linux UID10002:10003 trial produced 980 passes and four explicit skips; a subsequent UID10001:10003 trial refused with one directory-GID mismatch. Both prior attempts remain in ignored evidence and were not counted as passing gates. The final Linux suite ran with network disabled, nonroot UID and read-only repository mount; all three exact test containers were removed. The new targeted fault regressions: **17 passed**.

**application_admission=BLOCKED; ready_for_unattended_coding=false; Gate 3 unqualified.** Neither the fail-closed OpenHands lease remediation nor authenticated action routing, per-action authorization, keyed/tamper-evident auditing, rollback-resistant expiry, actual full-application multiprocess fencing, retained-user-key revocation, inference budgeting, production shutdown or model-release controls are qualified.

Suggested next bounded milestone **SAT-B01m2f-f-k**: propose and test a *separate, opt-in* repair for session integrity and time handling, beginning with keyed audit authenticity or protected state integrity, plus a trusted monotonic/fencing model. Retain native no-action tests and exact source checks; do not merge as a live security fix without independent full-application validation.
