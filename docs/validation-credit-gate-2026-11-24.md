# Slice 03 — offline API credit-protection qualification

Date: 2026-11-24 UTC. Previous Satelligence ledger head: 2eb16436311a085d7f7b9999c98117001402b720. MTerm-GUI remains at e53a3ca6267581d245a488218b8a29c400806302. All production cloud execution remains disabled. No live billing data, keys, payments, paid calls, or provider configuration changed.

## Delivered

The new scripts/satelligence_credit_gate.py is an intentionally synthetic-only model of a future finance admission gate. FixturePolicy requires fixture-prefixed identities; authorize_production always denies. The earlier scripts/satelligence_budget.py is retained for regression compatibility and explicitly marked legacy, not safe for live dispatch. No caller or model may turn synthetic evidence into real spending authority.

The fixture ledger uses HMAC-authenticated scoped evidence and snapshots, strict integer microdollar prices and request bounds, conservative reservation of input and output including the declared maximum token budget, per-category caps ($45 Satelligence, $30 MTerm, $15 creative), $90 initiative cap, and a $10 protected floor. Synthetic rate values are arbitrary test inputs, not current provider pricing. The gate rechecks the signed quote, conservative observed balance, expiry, exact request digest, scope and price immediately before the single-use synthetic dispatch transition. An older or contradictory evidence snapshot cannot restore budget. Evidence freshness is bounded to 300 seconds; grant headroom is at least 360 seconds and the price window must cover the request deadline plus 60 seconds. No automatic repricing, unpriced endpoints, tool surcharges, retry authorization, or live dispatch is provided.

Reservation, dispatch and settlement are distinct durable transitions. Unclaimed reservations may be cancelled but request IDs cannot be reused. Unknown dispatched holds never expire or silently release, including after a process crash or grant expiry. Only signed, matching synthetic receipts can reconcile claimed requests. Exact non-disputed settlement is idempotent; duplicated receipt IDs across requests, contradictory receipts, overages, revoked safety evidence, and backward clock observations engage a durable breaker. Confirmed contradictory larger costs are retained conservatively.

Two SQLite stores model the ledger and separately protected monotonic checkpoint. Both are opened without create during ordinary operations, validated against expected schema, and locked in a fixed order. The anchor is committed first while the ledger remains locked. A process interruption between commits produces a detectable mismatch: all subsequent operations deny, with no automatic repair or reset. Missing files, unexpected schema, invalid MACs, and rollback of one store relative to the other deny. Explicit fixture enrollment cannot overwrite either existing store.

## Actual test evidence

Initial red run: missing satelligence_credit_gate module, exit 1. First implementation run: 20 tests, 19 clean and one Windows temporary-directory cleanup error from test-owned SQLite connections not being closed. Explicitly closed those connections, separated independent tamper checks, strengthened individual safety-flag tests, added anchor rollback, refreshed allowance/zero-receipt and concurrent single-use claim checks. Also retained dispute/overage denial on identical receipt replay.

Final run on MulattoTechBox, Python 3.12.10 / SQLite 3.49.1:

- python -B scripts/test_satelligence_credit_gate.py: PASS 24/24, 2.010 s
- python -B scripts/test_satelligence_budget.py: PASS 9/9, 0.179 s
- python -B scripts/test_satelligence_local_chat.py: PASS 8/8, 3.578 s
- python -B scripts/test_launcher.py: PASS 7/7, 0.001 s

Total: 48/48 tests, zero failures/errors/skips. Thread and actual subprocess contention both permit only one $40 synthetic reservation under a $45 category cap; four competing claim processes produce one synthetic dispatch and three denials. Real subprocess termination after a committed claim preserves its hold; separate termination between anchor and ledger commits causes a persistent mismatch and denies further admission. Tests use temporary fixture files, no real account or network inference. Syntax parsed and Git diff checks passed.

Source SHA-256 at validation:
- scripts/satelligence_credit_gate.py: 6a988fcb827b6167cb74af2640e507fb94b2113ae0ffbdb20a27bb02ef8b9a9b
- scripts/test_satelligence_credit_gate.py: 35b40a7372a9d383e669176d44ddee003e818a53ba7c9f4c104ad59431b8c270

## Trust boundaries and remaining blockers

HMAC and the separate SQLite anchor demonstrate a proposed trust boundary, not independently verified billing evidence. The test key is public synthetic data. A principal who controls both stores and the key can rewrite state; rolling back both stores together cannot be detected by this local model. Losing both stores and explicitly enrolling a new fixture is also not an independent continuity guarantee. Real deployment needs protected authority/key custody, a genuinely independent rollback-resistant anchor and enrollment registry, protected storage/ACLs, trusted clock and audited recovery, plus process/network isolation. A two-store interrupted commit intentionally makes the gate unavailable until trusted reconciliation; this slice does not implement automatic repair.

The request digest and token/pricing bounds are fixture inputs; a future adapter must prove the real serialized request and total billable usage fit them, including reasoning tokens and any other charges. No real usage retrieval, grant balance, eligibility, exact expiration, pricing schedule, all-consumer usage, provider-enforced cash blocking or production dispatch verification was performed. The conservative remaining-balance floor can underutilize credit. Real provider budgets must not be assumed hard cash caps. No actual balance is inferred from the $100 planned allocation.

Next Slice 04: research current official API/SDK documentation and prepare an optional mock-qualified OpenAI adapter with credential isolation, explicit default-disabled external transport, exact request/cost contracts and robust response normalization. No paid requests or key provisioning; Slice 05 requires separately verified financial facts and explicit approval.
