# Slice 04 — offline OpenAI Responses adapter qualification

Date: 2026-11-24 UTC. Previous Satelligence head afe45180ffef6e3a6c09ee6f0deb2637e38c99ba. MTerm-GUI remains e53a3ca6267581d245a488218b8a29c400806302. No production inference, billing modifications, API-key creation, credential retrieval, SDK installation, or deployment.

## Official documentation reviewed

Reference data checked on 2026-11-24 (not account-specific eligibility or a live pricing attestation):

- https://developers.openai.com/api/docs/models/gpt-6.2-sol
- https://developers.openai.com/api/docs/models/gpt-6.2-astra
- https://developers.openai.com/api/docs/pricing
- https://developers.openai.com/api/docs/guides/prompt-caching
- https://developers.openai.com/api/docs/guides/reasoning
- https://developers.openai.com/api/docs/guides/token-counting
- https://developers.openai.com/api/reference/resources/responses/methods/create
- https://developers.openai.com/api/reference/resources/responses/streaming-events
- https://developers.openai.com/api/docs/guides/streaming-responses
- https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions
- https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform

Standard short-context rates per million tokens: Sol input $2/output $10, Astra input $8/output $40. The 30-minute prompt-cache write rates are $2.50 and $10 per million input tokens respectively; those are total write rates, not extra surcharges. The conservative fixture reference estimate charges every bounded input token at the applicable 30-minute write rate and every bounded output token at the standard output rate, with integer microdollar rounding. No discounts assumed. The reference excludes longer context, higher processing tiers, regional uplifts, tools, storage, background, and other charge classes. Real pricing, tier and token evidence must be refreshed and authenticated before any actual dispatch. Output bounds include reasoning and nonvisible tokens. An independently established input-token upper bound is needed for real requests; fixture input values are not tokenizer measurements or live billing guarantees. Published hard spend-limit enforcement can lag, so even an enabled platform limit is not sufficient proof of zero cash exposure. Credits apply to their linked organization; purchased credits may be consumed after promotional credits; confirm actual billing and recharge settings separately.

## Delivered

- scripts/satelligence_openai_adapter.py: fixed allowlist of two model profiles and four effort levels (low/medium/high/xhigh), exact canonical immutable serialized text request and SHA-256 binding, strict bounded message and token/deadline validation. Fixed default service tier, no tools/background/storage, disabled truncation and 30-minute cache-write option. No API key, endpoint, environment-derived transport, provider override, or network/SDK client.
- Incremental bounded synthetic Responses SSE decoder, UTF-8/fragmentation/CRLF, duplicate JSON key and sequence checks, response identity and service-tier checks, opaque reasoning item lifecycle, assistant text/item/part finalization, terminal-to-stream consistency and clean EOF. Only visible text is exposed; unsupported reasoning summary/refusal/tool/audio/unknown event families deny rather than fabricate a result. Completion requires valid usage; bounded token counts include reported reasoning tokens; unavailable usage remains null. Status/reason normalized to complete/incomplete/failed/cancelled; fixture results are explicitly testOnly with external_api_used false.
- Concrete in-memory fixture exchange only. Before simulated dispatch, reference pricing must match the authenticated synthetic credit quote, exact request bytes/digest and fixture model identity are bound to the existing Slice 03 ledger, a reservation is committed, and a single-use durable claim consumed. Duplicates and altered body/pricing/identity are denied. Unknown/failure/cancel/HTTP-error holds survive; even a successful response never automatically settles spend. Only independently signed synthetic settlement from the fixture authority can release/reconcile a dispatched hold. No retries.
- production_transport unconditionally denies even if environment or supplied arguments contain a key or enable flag. Existing GUI remains local-only, with no OpenAI provider selection or real network dispatch. This is a mock-qualified offline adapter contract, not a functioning hosted inference integration.

## Validation evidence

Initial expected red test: module absent, exit 1. First implementation run 16/17 passed; the one failed assertion attempted to replace a medium effort string in an xhigh request and thus changed nothing. Corrected the mutation, added rehashed policy-override and contradictory terminal-item-status checks, and retained stricter item finalization. Final regression on MulattoTechBox (Python 3.12.10):

- python -B scripts/test_satelligence_openai_adapter.py: 19/19 passed, 0.194 s.
- python -B scripts/test_satelligence_credit_gate.py: 24/24 passed, 1.929 s.
- python -B scripts/test_satelligence_budget.py: 9/9 passed, 0.168 s.
- python -B scripts/test_satelligence_local_chat.py: 8/8 passed, 3.559 s.
- python -B scripts/test_launcher.py: 7/7 passed, 0.001 s.

Total 67/67, zero failed or skipped; AST syntax and staged diff checks. Tests use only synthetic input, receipts, SQLite stores, in-memory SSE and pre-existing local transport fixtures. No real promotional reservations or API calls.

Source SHA-256 at validation:
- scripts/satelligence_openai_adapter.py: e707dafc002fe6904e7710464975a784056661d9176217e085b3060ec8117ff6
- scripts/test_satelligence_openai_adapter.py: 72a8bf77b5531cfc4a1e8f8bb38c5fe204844b757455340311d295ef1b2f4104

## Remaining blockers and safety boundary

The fixture parser supports a deliberately narrow event subset. A real adapter needs current official SDK/API conformance, model availability, exact live service tier and token pricing, timeout/disconnect/cancel behavior, verified usage reconciliation, independent cash-protection and token-count authority, protected monotonic storage/enrollment and real credential custody outside model/UI/log context. The existing public synthetic key and local two-file anchor cannot establish genuine billing evidence. A user controlling both files/key can defeat fixture integrity. No full API compatibility, remote cancellation, production credential isolation, or no-cash guarantee is claimed. Setting store=false is not a guarantee of zero provider retention; actual data controls require separate verification. No hosted runtime or GUI provider changes, release or merge.

Next Slice 05A: read-only financial eligibility and risk qualification. Independently verify linked organization/project, actual grant balance/expiry/time zone, purchased credits/payment and auto-recharge status, all-consumer usage, model/endpoint/tier eligibility, current price limits, and the real evidence/cash-protection boundary. No keys, billing writes, or paid inference in that increment. If evidence or enforceable cash protection is unavailable, document the blocker, leave external execution disabled, and proceed only with separately approved local work. Any actual live request must be separately authorized after all gates pass; no automatic paid smoke.
