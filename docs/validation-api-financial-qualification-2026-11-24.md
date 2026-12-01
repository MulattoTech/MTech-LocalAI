# Slice 05A — read-only API financial qualification

Date: 2026-11-24 UTC. Prior Satelligence head 4592582ae9c78bdde0cc0148749625552668f746. GUI head e53a3ca6267581d245a488218b8a29c400806302 unchanged. Decision: partial historical grant evidence established; production authorization remains denied. No API requests, key creation, billing modifications, payment activity, real reservations, deployment or merge.

## Evidence and limits

Read-only review of three account-specific OpenAI notices through the user's connected mail source. Sanitized facts only; no mailbox identifiers, tracking links, recipient details, organization ID or raw notices committed. October 30 UTC enrollment notice confirmed link to the M-TechLabs API organization and initial $19 prorated grant expiring November 5. November 5 UTC issuance notice confirmed $100 promotional credits for the same organization with scheduled expiration December 5, 2026 (subscription billing-cycle renewal date, not calendar month-end). November 17 notice described the recurring $100 monthly benefit and no rollover or Codex API-key coverage. Historical notice supports issuance and scheduled date, not current available grant balance, exact UTC expiry time or current entitlement. The November 17 announcement is not a second grant. Targeted mail search for API billing/usage/auto-recharge/spend-limit/payment failure notices after November 4 surfaced the issuance notice only; absence of a matching notice does not establish zero spend or zero charges.

Available OpenAI Developers/Platform actions were inspected: exposed actions are key setup/creation, not account billing or usage retrieval. They were not invoked. Browser read capability listed the open tabs; no authenticated billing/usage/limits tab was available. Public platform pages do not expose authenticated account details to public web retrieval. No credentials, session cookies, payment data or unrelated projects were inspected. No attempt to bypass the browser capability boundary.

## Qualification matrix

| Evidence required | Outcome |
| --- | --- |
| Historical grant and receiving organization | Confirmed by issuance/enrollment notices |
| Exact current grant balance, status, grant identity and cutoff timestamp/time zone | Not independently verified |
| Current linked organization ID and intended project authorization | Historical organization identity corroborated; live account and project unverified |
| All-project/all-consumer usage, pending requests, delayed charges and stored-resource costs | Unverified |
| Payment method, prepaid/purchased credit, invoice billing, auto-recharge and any applicable taxes | Unverified |
| Organization/project hard enforcement, current month accrued spend and model entitlements | Unverified |
| Published Sol/Astra Standard short-context rates and 30-minute cache write rate | Rechecked: $2/$10 and $8/$40 per million input/output respectively; conservative cache-write input $2.50/$10. Actual account/tier eligibility unverified. |
| Provider-enforced no-cash exposure and bounded independent authoritative reconciliation | Not established |
| Real production transport and independent rollback-resistant financial authority | Not implemented; fixture-only gates remain |

Official sources rechecked 2026-11-24:
- https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions
- https://developers.openai.com/api/docs/guides/chatgpt-api-credits
- https://help.openai.com/en/articles/10478918-reviewing-api-usage-and-costs
- https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing
- https://developers.openai.com/api/docs/guides/spend-limits
- https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform
- https://openai.com/policies/service-credit-terms/
- https://developers.openai.com/api/docs/models/gpt-6.2-sol
- https://developers.openai.com/api/docs/models/gpt-6.2-astra
- https://developers.openai.com/api/docs/guides/prompt-caching

Promotional credits cover eligible API Platform usage billed to the linked organization, not Codex usage through API keys. Subscription and API billing are separate. Active promotional grants do not require an API payment method. Promotional balances are used before purchased credits, so exhaustion may lead to purchased-credit consumption. Prepaid and hard spend enforcement have processing delays. Promotional credits do not cover applicable transaction taxes under the service credit terms. Usage/Spend reporting is UTC, may lag and is not equivalent to grant balance or cash charged. Neither the internal $10 reserve nor a provider hard limit alone proves that unintended cash exposure is impossible.

## Read-only evidence acquisition (05B, conditional)

Owner opens authenticated Platform pages in the correct M-TechLabs organization, or supplies sanitized screenshots/exports:
1. Credit grants: active remaining amount, original amount, grant state and exact expiration.
2. Billing overview plus payment/recharge settings: promotional versus purchased balance, automatic recharge, billing model, outstanding obligations; only status, never card numbers.
3. Organization analytics Usage and Spend: all projects and consumers, November 5 through current UTC, no filters inadvertently excluding activity; identify in-flight/unreported usage and non-token charges. Verify the intended project's access and model/endpoint/tier limits.
4. Organization and intended project limits: current spend, configured monthly hard enforcement and alerts, model permission and rate limits.
5. Independent provider/account evidence of cash protection, including applicable tax exposure and delayed enforcement. No changes are authorized by this evidence review. Do not provision keys or send inference. Never paste secret keys or full payment details.

Manual dashboard views are observational evidence, not an authenticated dispatch-time attestation. If complete read-only evidence is unavailable, retain the blocker. Even if the dashboard confirms available credit, production remains disabled until protected independent accounting/enrollment, exact request/token bounds, real transport and separate explicit financial authorization are qualified. No automatic paid smoke or reset at grant renewal. A new grant requires its own verified enrollment. Independent local-only Slice 06 can continue under separate approval while 05 remains blocked.

## Validation and accounting

Rechecked both unconditional production-denial entry points and ran all existing offline suites: adapter 19, hardened credit 24, legacy budget 9, local transport 8, launcher 7; 67/67 passed. Documentation-only checkpoint. No real billing writes, reservations or paid requests. Cumulative known initiative API expenditure remains $0.00, not a claim about the account's total actual costs or remaining credits.
