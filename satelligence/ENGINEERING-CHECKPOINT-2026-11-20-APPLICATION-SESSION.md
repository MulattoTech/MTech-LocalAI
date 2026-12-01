# SAT-B01l — owned application startup and session-authentication qualification

## Outcome and scope

**The real installed agent-server ASGI application completed startup, twenty-two fixed HTTP session/workspace cases, shutdown, and final import inventory in an owned CPU-only test container. The application is not approved for live or unattended use.** The seventh native attempt completed all nine application stages in 47.203 host seconds on November 20, 2026 (approximately 08:06:38–08:07:25 UTC, as recorded by the native receipt). All 22 actual route observations passed. The container and staged inputs were removed. Earlier six failed/blocked native attempts remain retained; none is counted as success.

[Public fixed-field result](../agent-canvas/application-session-qualification-20261120.json) (7,802 bytes, SHA-256 `9771de6494bfcff0da3419052126a9ceb28d28898a2848701ac8ce91d957ae8f`) contains only explicit nonsecret observations. The unredacted native receipt stays ignored under `.state/application-session-20261120/native-attempt-07.json`, SHA-256 `36f12f3eec7d056a94063d0da16ec07557b2fe0e50544c34f8789381f747b02c`. The [operator guide](../agent-canvas/APPLICATION-SESSION-QUALIFICATION.md) explains how to reproduce the bounded qualification and interpret its gates.

This qualifies installed in-process ASGI lifespan and selected authentication behavior beyond SAT-B01k's no-message service factory. It does **not** establish browser behavior, TLS, public listeners, model requests, a complete initialized tool map, first-message ambient behavior, leases, cumulative inference accounting, ordinary SDK/interpreter shutdown, compiled Canvas, full SAT-B01, Gate 3 or unattended release.

## Worktree, source, and operational boundary

- Parent: `d630606db4f5541d025bd7ef234a90489537d133` (draft PR #15, SAT-B01k). Branch: `satelligence/application-session-20261120`. Dedicated Windows checkout: `C:\Tools\Dev\MTech-LocalAI-ApplicationSession-20261120`.
- Main and the recovery checkout remain unchanged. Existing desktop shortcuts and stopped Canvas/worker components were not activated or redirected.
- `application-session-contract.json` binds the extension to the same pinned image and the B01j/B01k contracts; all 153 distinct pinned source, metadata and executable inputs are required before installed application execution. The extension contract's SHA-256 is `b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad`.
- `application_session.py` is a no-listener host qualifier; `application_session_probe.py` executes the installed application and actual route/dependency code in fresh owned state. A fresh credential is generated within the disposable probe and is never emitted in the public report.
- Docker boundary: a pinned image, no network, no published ports, read-only root and source mounts, separate tmpfs state, numeric nonroot user, all capabilities dropped, no-new-privileges, 2 CPUs, 4 GiB memory, and a 256-PID limit. The Python guard is an additional diagnostic, **not** a replacement for that operating-system boundary.
- Actual in-process ASGI messages are used; no outside connection is accepted. The local candidate is not a release configuration and the probe does not call an LLM or execute SDK tools.

The implementation retains startup's observed legitimate dependency effects, including bounded tmux metadata, an installed browser display-library lookup, sixteen absent graphics-device checks and the browser-use import's two logging-environment variable changes. Allowed operations are source/phase/argument bounded, checked against pinned code, and restored where owned. Unrelated process, filesystem, network and environment effects remain disallowed. The final import inventory still hashes every accepted imported file and checks module origins within its fixed deadline.

## Successful installed behavior

All **nine** named application stages passed: preimport source/config, owned workspace, actual application import, event-loop creation, lifespan startup, 22 authentication/no-message HTTP requests, lifespan shutdown, event-loop cleanup and imported-module inventory.

The actual application created a fresh in-process service/conversation with no initial message. Verification exercised missing, wrong, and correct session keys on session and conversation routes; cookie-only access was denied on the ordinary count route; a valid cookie was accepted on the workspace route. The fixed 22-case set includes readiness states (503 before, 200 after startup), session-key minting, no-message creation, workspace read, deletion, and retained-credential behavior. The case ID, observed status and pass Boolean are recorded in the public result; raw keys, cookies, request bodies and user workspace state are not.

**Authentication security finding:** the observed workspace-session cookie was issued with `HttpOnly`, `Secure`, `SameSite=None` and `Partitioned`, and has a configured `max_age` of **315,360,000 seconds (ten years)**. The deletion response cleared the browser cookie, but a retained cookie and a retained session-key header were still accepted by the tested routes. **Server-side key revocation is not qualified.** A browser logout UI or deleting a cookie cannot be assumed to revoke credentials. Browser enforcement, HTTPS/TLS and reverse-proxy behavior were not tested by this in-process fixture.

Reported guard denials were zero and the expected route calls completed. All nine application stages, actual cleanup and the final import inventory passed within the fixed 60-second in-container cooperative budget. Host work has its distinct 120-second limit and owned cleanup reserve. Zero model requests, SDK tool executions, public listeners, live service activations, model loads/unloads and remote fallback requests were observed or authorized by this qualification.

## Preserved failures and regression evidence

Attempts `native-attempt-01.json` through `native-attempt-06.json` each remain classified `CONSTRUCTION_BLOCKED`. Their cleanup confirmations were preserved separately; the sixth attempt completed startup, the 22 cases and cleanup but exceeded the probe deadline during import inventory, so it did **not** qualify. Attempt seven improved only the redundant inventory/path overhead while retaining file hashing, origin checks, deadlines and scope.

Retained development receipts describe narrow fixes for the CPython subprocess-spawn path, tmux query behavior, display library lookup, absence checks, unexpected browser-use environment writes, log-limit/response-error latching and import-inventory overhead. Regression evidence distinguishes actual earlier guard refusals from fixture corrections and a corrected Boolean test assertion. The historical receipts are not retroactively rewritten or presented as passing.

Source SHA-256 values matched the native transfer and the retained Windows validation receipt:

| Tracked file | SHA-256 |
|---|---|
| `installed_runtime.py` | `4bda9c284c7e4eca1703d4a7e2c616f60ccb37e0f06aea2cbab966b961d26f25` |
| `installed_runtime_probe.py` | `a296a12ec04a6d24e0364728f3a03a43d235b4ea1ec78f27210925b8cd4751a1` |
| `application-session-contract.json` | `b1c5b71a0052bc70385fde206742e5c47e2a2e8148d9735ed198e2fb55b842ad` |
| `application_session.py` | `cb23e58cebd1d9069ac96ddd7c7b9df906a0f5173bfa9154bfbcebbc0f6dba01` |
| `application_session_probe.py` | `69e4ed668cb2fad59bbf692dc86bbf4c1b09697f7a9c3ab2ae937c2b643c215d` |
| `test_application_session.py` | `d7adfae8241d1fff57ab5f68b8cde15db0fb8942b6ee570b353cb45fc78c3183` |

## Validation and preservation

| Evidence | Result | Receipt SHA-256 |
|---|---|---|
| Native attempt 7 | `APPLICATION_SESSION_ASGI_QUALIFIED`, 47.203 seconds; 9 stages and 22 cases passed; cleanup confirmed | `36f12f3eec7d056a94063d0da16ec07557b2fe0e50544c34f8789381f747b02c` |
| Final Linux offline suite | 456 passed, zero skips/failures/errors, 66 Python AST parses | `7eaf2934d253cc1189c355031ed34f8719d1305284c12c7742e9b822fb9c1a56` |
| Final Windows offline suite | 443 passed, 13 explicit platform skips, zero failures/errors, 66 Python AST parses | `425a368b9fb55a070cb7e962230a73c5611180770a6ba895328b9887b46546b2` |
| Transferred Linux evidence archive | All 236 archive members independently compared against recorded sizes and SHA-256 values | `f782f35914bbda750ea5d3bf0170095d4249b8cb8f1a73b064ad11ef0d11bf37` |

The 13 Windows skips are platform-specific and do not count as passes; their Linux counterparts are covered in the complete Linux run. An additional current Windows rerun again completed 456 tests with 13 skips and no errors. All 16 PowerShell files were previously reported parsed; no PowerShell production file is changed in this slice.

Final preservation evidence records **59 protected file records, 18 existing checkout records and four original stopped containers unchanged**. All 15 test containers created during this milestone had been removed, and the staged native inputs were cleaned up. No prior checkouts were reset or rebased, and no private conversation/settings/model content is committed. The model's current loaded state remains **NOT_QUERIED**, not `unloaded`.

The ignored evidence bundle includes source snapshots, seven distinct native-attempt receipts, Linux/Windows regression receipts, source and transfer manifests, and preservation data. The published JSON is a reduced fixed-field projection, not a copy of private runtime state.

## Remaining acceptance requirements

SAT-B01l covers *in-process* application startup, authentication and owned no-message lifecycle only. Explicitly unqualified: full lazy tool initialization; initial-message ambient discovery and hooks; conversation leases and recovery; total inference-request accounting (retries and auxiliary calls included); individual tool approvals; cancellation/abort and exact-instance model cleanup; live model quality; normal SDK/interpreter shutdown; compiled Canvas delivery and TLS/browser behavior. Credential revocation needs a separately scoped security decision and implementation/qualification.

Next: **SAT-B01m — initialized-tool and first-message qualification**, still CPU-only and without inference, followed by bounded all-attempt accounting and exact-instance stop/release before any authorized model request. Historical Gates 0–2 are preserved records, **Gate 3 is unqualified** and `ready_for_unattended_coding=false`. Hosted CI and merge acceptance are not established by local tests.
