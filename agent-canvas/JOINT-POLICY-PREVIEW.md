# Joint saved-policy preview

**SAT-B01h: review completed offline; startup admission stays BLOCKED.**
The [generated preview](joint-policy-preview-20261120.json) places fixed public
policy intentions beside the dated B01f LLM and B01g agent comparisons. The
[generator](../satelligence/offline_joint_policy.py) reads only a small pinned
[public evidence ledger](../satelligence/joint-policy-evidence-20261120.json).
The companion [isolated pilot plan](ISOLATED-PILOT-PLAN.md) describes how a future
new conversation could avoid inheriting the existing deployment's saved state.

## Historical evidence and current meaning

| Source | Observation window, November 20, 2026 (CST) | Comparisons | Matched | Mismatched | Unknown |
| --- | --- | ---: | ---: | ---: | ---: |
| [Saved LLM profile](LLM-PROFILE-OBSERVATION.md), SAT-B01f | 03:09:01–03:09:38 | 17 | 7 | 6 | 4 |
| [Saved agent profile](AGENT-PROFILE-OBSERVATION.md), SAT-B01g | 03:36:49–03:37:29 | 15 | 9 | 5 | 1 |
| Historical total | Two separate observation windows | 32 | 16 | 11 | 5 |

The native receipts' exact SHA256 values were verified before exporting the
ledger, and their original intervals, observer hashes, source-contract hashes
and immutable publication references are retained. The LLM receipt is
`1f08a4568c4b3bf2a86d8ff0d63d67eba2983fd190166fe626c77e71cca6b509`;
the agent receipt is
`72e4eff629ff71412c3aac3c47a9de4a894fe61f67bf69a96c96ed9ebda3d58c`.
The ledger's SHA256 is
`d1938e0ac039d19b52b47e757f848ee4ac1e1fcdf10c2bdc894b9f3922bac8ff`.

Running the preview again reads that public ledger. It does not refresh either
observation, read their private source files, or establish a common-time joint
snapshot. The original reports' positive settings-binding flags apply to their
respective observations. A matching saved agent-to-LLM reference does not make
the earlier LLM body current. Installed-source counts of 19 and 25 are historical
facts from those observations, not new attestations by this preview.

## Proposed LLM intentions

The field labels in both tables belong to the **saved schemas**: flat LLM
profile version 1 and agent profile version 4. They are not an inline
`AgentSettings` mapping, a JSON Patch, or a request to modify either saved file.
The plan calls for a later explicit translation to a new isolated conversation.

| Saved LLM field | Proposed public value | Historical comparison |
| --- | --- | --- |
| `model` | `openai/mtech-local` | Matched |
| `base_url` | `http://host.docker.internal:1234/v1` | Matched |
| `api_mode` | `chat` | Mismatched |
| `auth_type` | `api_key` | Matched |
| `is_subscription` | `false` | Matched |
| `max_input_tokens` | `24576` | Unknown |
| `max_output_tokens` | `4096` | Mismatched |
| `max_message_chars` | `8000` | Mismatched |
| `num_retries` | `0` | Mismatched |
| `timeout` | `180` seconds | Mismatched |
| `stream` | `false` | Matched |
| `caching_prompt` | `false` | Mismatched |
| `native_tool_calling` | `true` | Matched |
| `provider_connection_id` | Explicit `null` | Unknown |
| `subscription_vendor` | Explicit `null` | Unknown |
| `extra_headers` | `{}` | Unknown |
| `litellm_extra_body` | `{}` | Matched |

These are public intentions, not disclosed old values. For example, a failed
limit comparison says only that the selected value did not meet the comparator;
it does not reveal the saved limit. An unknown can receive an explicit proposed
value while its historical comparison remains unknown. The separate B01f
provider-reference observation reported an absent saved field and no lookup;
it does not turn the explicit-null comparison into a match.

The base URL is the existing Docker-side target. A future isolated host-native
runtime must qualify its own local transport and model-instance binding instead
of copying this URL mechanically. Context limits, no ordinary retries and a
request timeout do not establish a cumulative request ceiling or prove that
all fallback/auxiliary inference is absent.

## Proposed agent intentions

| Saved agent field | Proposed public value | Historical comparison |
| --- | --- | --- |
| `agent_kind` | `openhands` | Matched |
| `agent` | `CodeActAgent` | Matched |
| `tools` | Exactly `[{"name":"terminal","params":{}}]` | Unknown |
| `tool_concurrency_limit` | `1` | Matched |
| `enable_classify_and_switch_llm_tool` | `false` | Matched |
| `meta_profile_ref` | Explicit `null` | Matched |
| `mcp_server_refs` | `[]` | Mismatched |
| `secret_refs` | `[]` | Mismatched |
| `integration_refs` | `[]` | Mismatched |
| `persona` | Explicit `null` | Matched |
| `system_message_suffix` | Explicit `null` | Matched |
| `condenser` | `{"condenser_kind":"no_op","enabled":false}` | Mismatched |
| `verification.critic_enabled` | `false` | Matched |
| `verification.enable_iterative_refinement` | `false` | Matched |
| `public_skills` | `[]` | Mismatched |

`historical_comparison_matched` records the original predicate. Some predicates
accept several representations: the condenser comparison accepts known disabled
condensers or a no-op kind, and the empty-header comparator accepts a supported
null representation. A historical match therefore does not prove the exact
proposed JSON value was saved. `retain_policy_intent` means retain the intent,
not copy a private value or apply an assignment. The other action labels are
`propose_explicit_target` for an adverse comparison and
`explicit_target_before_unknown` for an unknown comparison.

For resource selectors, empty lists are intentional. A saved null selector can
select all supplied resources. The Boolean reports do not reveal whether an
adverse selector was null or nonempty. Likewise, an empty `disabled_skills`
list means no discovered-skill exclusions. Empty `public_skills` only addresses
the public tier; it does not disable project/user skills, ambient plugins,
hooks or file agents. Those construction paths belong in the isolated plan.

## Reproduce the review

From a checkout containing SAT-B01h:

```powershell
python -B satelligence/offline_joint_policy.py --json
```

JSON is also the default without `--json`. The only other operational option is
`--timeout-seconds`, greater than zero and at most 30; its default is five.
This is a cooperative processing budget, not a hard deadline on a stalled
filesystem syscall. There is no caller-selected input path, target override,
settings/apply option, request submission or output-file option. The published
JSON artifact was saved by the development wrapper from this stdout result.

The reader accepts only an ordinary, single-link, non-reparse leaf file of at
most 64 KiB, checks stable file identity before/after reading, and verifies the
exact pinned bytes before parsing. The tracked JSON uses LF line endings.
Unknown, extra or missing fields, wrong scalar types, contradictory counts,
unsupported provenance, duplicate keys and non-finite JSON numbers are refused.
Counts are recomputed from the 32 strict Boolean/null comparisons. Errors expose
only fixed public codes, including for unsupported command-line arguments.

The reader's requested path is the public ledger. If its bytes have been
replaced, bounded unexpected bytes can be read before the pin mismatch is
detected; they are never included in output. The generator imports no
application package, runs no native collector, and requests no private snapshot,
profile, credential store or catalog.

| Exit | Meaning |
| --- | --- |
| `0` | Historical review completed; admission remains BLOCKED |
| `2` | Invalid options or time budget |
| `3` | Public evidence unavailable, changed, unsupported or beyond budget |

On any evidence failure, historical rows, counts and source projections are
discarded; integrity/completion remain false. The fixed intended coverage of
32 comparisons is not an observed pass count. The generator does not claim that
the plan file was read or that its reference design matches installed runtime
semantics.

## What the preview establishes

It establishes a reproducible review of dated safe evidence and explicit public
intentions. It keeps `executable`, `runtime_freshness_verified`,
`joint_snapshot_binding_verified`, and `candidate_document_validated` false,
and leaves startup admission BLOCKED. Neither existing profile reference is
modified. No raw profile is reconstructed, no effective candidate is validated,
and no simulated-after score is produced.

B01e's earlier 37/8 to 43/2 calculation remains a separate private-settings
simulation. Its profile references were retained and it did not resolve the
selected profile bodies. Those counts cannot be combined with these 32 fields
as a new effective-policy score. Conversation controls, memory, discovery,
budgets, approvals and cleanup are separate unscored construction requirements
in the [isolated pilot specification](isolated-pilot-plan.json).

The next useful step is an offline constructor and factory-qualification
harness for that isolated design. It can prepare explicit settings, isolated
resource manifests and refusal/readback tests without starting the existing
Canvas deployment or clearing old jobs. A later live pilot must qualify its
own runtime and task boundary; it does not automatically qualify existing
Canvas behavior, full SAT-B01, Gate 3 or unattended coding.
