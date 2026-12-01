# Slice 05B — authenticated read-only financial verification

Date: 2026-11-24 UTC. Prior Satelligence checkpoint 5049627935f0345cf97c5992edb2fed698fdbb5e. GUI checkpoint e53a3ca6267581d245a488218b8a29c400806302 unchanged. Decision: live account evidence substantially improved; production cash-safety and independent dispatch authority remain blocked. This is a time-specific observational report, not an authorization token.

## Authenticated observations

The owner authenticated normally in the connected Brave browser. Read-only Platform billing, credit, limits, project and analytics pages were inspected, including all-project month-to-date usage through November 24 at 15:14 UTC. Sanitized observations only; no account IDs, payment card identifiers, credentials, raw page captures, or private prompts are committed.

| Item | Observed result |
| --- | --- |
| Receiving organization | M-TechLabs, ChatGPT subscription benefit linked |
| API credit balance | $100.00 |
| Active promotional grant | $100.00 / $100.00 available |
| Earlier grant | $0.00 / $19.00, inactive |
| Grant dates | Dashboard received Nov 4 and expires Dec 4; issuance email Nov 5 UTC and scheduled expiration Dec 5. Exact cutoff timestamp/time zone not verified. Treat Dec 4 as the conservative date; no work may rely on an assumed later cutoff. |
| Billing plan | Pay as you go |
| Automatic reload | Off; overview says requests stop at zero balance |
| Wallet balance | $0.00 |
| Payment methods | Two attached, including a default payment method |
| Billing history | No invoices found |
| Organization spend enforcement | Hard limit $0.02, accrued $0.00; resets in seven days as displayed; alerts at $0.01 and $0.02 |
| Active projects displayed | Default project only; no separate project spend limit |
| Model access | Organization Launch tier lists GPT-6.2 Sol and Astra, each 4,000,000 TPM and 10,000 RPM. Default project model-selection controls visible; actual model-specific restrictions and project credentials were not inspected or qualified. |
| All-project reported November spend | $0.00, Nov 1–24, all API sources |
| All-project reported November usage | Zero total tokens; zero Responses/chat requests and other displayed request counters; vector-store usage unavailable |

The credit-grants page also displayed an aggregate $19.00 / $119.00 without a clear label establishing its interpretation. Do not infer remaining balance from that summary; the explicit available grant row and billing overview agree on $100.00. The all-project zero-spend and usage views establish reported totals only, not absence of pending activity, lagged costs or future consumers. The $19 and $100 notices do not imply $119 is available.

## Decision and residual blockers

The existing organization hard cap is two cents, not two dollars. It prevents substantial use of the $100 allocation even if credit is available. Preserve it until separately authorized; do not raise any cap, remove payment methods, create keys/projects, enable reload, purchase credits, or send inference in this slice. A separate project boundary and verified exclusive consumer governance are not established. Attached payment methods plus non-instantaneous enforcement mean absolute zero cash exposure has not been demonstrated. Absence of invoices is not proof that charges can never occur.

Public policy verified 2026-11-24:
- https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions
- https://developers.openai.com/api/docs/guides/spend-limits
- https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing

Promotional credit may be used without an API payment method, and purchased credits can be consumed after promotional credits. Provider hard-limit enforcement can lag; the currently enforced $0.02 limit is not a guarantee of an exact maximum charge. The internal $10 protected reserve is an allocation, not a provider guarantee.

To qualify a real cloud path, separately establish current exact expiry, no-cash exposure consistent with owner's requirements, all-consumer control, project/credential/model permissions, real input-token bounds and current pricing, authenticated billing evidence, protected independent accounting/enrollment, and production transport. The Slice 03/04 fixture gates and their production denial remain unchanged. Live account observations cannot be converted into signed synthetic evidence or treated as a live dispatch permit. Further account changes require separate explicit authorization and consideration of effects on other consumers. If the no-cash boundary cannot be independently established, keep paid execution disabled.

## Validation and continuation

Documentation-only qualification checkpoint. All 67 existing offline tests passed; no production code changed, no billable inference or actual reservation was made, no payment or billing configuration changed, no API key created. Known initiative expenditure remains $0.00; independently observed organization month-to-date reported spend also $0.00 as of the above snapshot.

Proposed next Slice 06: bounded read-only MTerm-CLI tool contract and deterministic schema/permission fixtures, isolated source and policy verification, synthetic/live-local read-only diagnostics where authorized; preserve existing CLI worktrees and unrelated projects. Cloud blocked independently pending financial and real-dispatch qualification; no API usage, keys, billing changes, unrestricted tools, merge, or deployment. No automatic paid smoke. Any future financial remediation or configuration change is separately scoped.
