# Slice 07 — local reasoning profiles and routing qualification

Date: 2026-11-24 UTC. Satelligence baseline ab41f0d56f711fd6ca255576b3056581a2124f0b. Native GUI e53a3ca6267581d245a488218b8a29c400806302 unchanged. Existing MTerm CLI and separate authority workstreams untouched. No cloud inference, billing changes, API keys, tool activation, weight changes, deployment or merge.

## Implementation and policy

scripts/satelligence_reasoning.py implements explicit Fast, Balanced, Deep and Intensive profiles with input serialized-byte budgets of 4096/8192/12000/16000, maximum generated-token budgets of 256/768/1536/3072 and direct-client deadlines of 20/45/90/180 seconds. Guidance is a host-owned system message, preserving the supplied alternating user/assistant conversation and existing transport/template. No hidden reasoning requested or returned. Profiles are instructions and bounded resources on the same model, not distinct trained models or native provider reasoning-effort controls.

Auto routing uses deterministic task-kind minimums, a small keyword heuristic and full conversation serialized size. Explicit profiles are never silently downgraded; owner profile ceilings, capability, model readiness, context proxy and output bounds are checked. No history trimming. Only text requests supported. A trusted local-only candidate manifest determines eligibility. An alternate local candidate can be selected before dispatch only with an explicit owner fallback policy, with deterministic ordering and no tier reduction. Actual execution binding remains exactly the reviewed mtech-local deployment. Cloud candidates, unsupported tools/vision, unbound model aliases, unreviewed source/config pins and malformed plans are denied. The byte-based context proxy and template headroom are deliberately conservative estimates, not an exact tokenizer or provider token accounting.

The private isolated Python worker reconstructs the exact canonical request plan; both sides verify pinned local deployment and existing transport bytes. Fixed IPv4 loopback endpoint, no proxy/redirect/network fallback, no user-selected executable, credential environment, tools or automatic startup. Parent enforces a subprocess wall deadline, no retry; worker bounds visible text and event count, validates the normalized terminal and exact request digest. Usage remains null when unavailable. Worker emits a final normalized result, not a replacement GUI streaming path. Client termination does not independently guarantee server-side cancellation. Local installation trust and same-user file-race/impersonation limits remain. No new production authority or autonomous tool execution.

## Validation

Expected red: missing reasoning module, exit 1. Final offline suite: 13 new substantive methods passed; separate managed live test skipped by default. Cases exercise four monotonic budgets, explicit/automatic routing, host ceilings, pre-dispatch fallback, malformed conversations and model manifests, unsupported capabilities, context limits, immutable request digest, terminal/visible output checks, timeouts, no retry and denial of unbound execution aliases.

Real opt-in managed local smoke, Qwen3.8-27B Q4_K_M, existing 24,576 context and 3,072 output ceiling. Before test: zero loaded models, server stopped, no 1234 listener, available RAM 24.13 GiB. Verified canonical launcher and companion deployment identity matched, transport/config SHA-256 unchanged. Managed START_OK and sole model/loopback listener verified. Same synthetic dependency-ordering question in each profile; objective exact-match expected A,B (either order). No private prompts.

| Profile | First visible text ms | Local transport elapsed ms | Worker wall ms | Outcome | Exact match |
| --- | ---: | ---: | ---: | --- | --- |
| Fast | 2250 | 2328 | 2484 | complete | yes |
| Balanced | 5766 | 5813 | 5922 | complete | yes |
| Deep | 3562 | 3641 | 3750 | complete | yes |
| Intensive | 4187 | 4250 | 4360 | complete | yes |

Live test passed 1/1, 4/4 profile calls complete and exact-match; 16.513 s test, 16.655 s invocation. STOP_OK, independently verified zero loaded models, server stopped and no 1234 listener; pre-test runtime state restored. These are one sample per profile on one simple synthetic question, not a comparative intelligence benchmark or evidence that higher tiers improve accuracy. No actual token-count measurements; no paid API request.

Regression: reasoning 13, MTerm bridge 11, OpenAI adapter 19, credit gate 24, legacy budget 9, local transport 8 and launcher 7 = 91/91 offline methods passing. Two explicit live cases intentionally skipped during offline suite; previous real MTerm smoke preserved and new real profile smoke passed separately. AST syntax and staged diff checks.

Source SHA-256:
- scripts/satelligence_reasoning.py: 8f5e1086f9aaa9bd92c96c4d91766d2d44c7f9e8091f168a3ecf2452031dcd99
- scripts/test_satelligence_reasoning.py: 1ce8203ed59fd7cd1f545a25f342754921f6bb559d4c51d5e4fe91965536e966

## Boundaries and next step

Routing and bounded worker are callable host-side candidates; not yet wired to a GUI profile picker or a native model dispatcher. One reviewed actual model binding, no actual native reasoning-effort setting, no concurrent runtime scheduler, no server cancellation proof or multi-model live qualification. The existing native streaming chat and scoped read-only MTerm bridge are preserved. No release/cross-platform/general intelligence or actual cloud entitlement claim. Financial gate remains blocked and current account settings untouched. Known initiative API expenditure $0.

Next proposed Slice 08: scoped local persistent conversation memory and retrieval, with explicit opt-in retention, workspace isolation, provenance, bounded storage/search, deletion/export controls, deterministic tests and optional local embedding validation only if safe. Preserve existing user data and do not ingest private conversations automatically. No cloud calls, credential changes, unrestricted tools, production deployment or merge.
