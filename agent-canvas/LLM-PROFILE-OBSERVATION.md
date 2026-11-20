# Observe one saved LLM profile

[offline_llm_profile.py](../satelligence/offline_llm_profile.py) observes the LLM
profile named by an existing, integrity-checked settings snapshot. It reads one
bounded file from the pinned stopped deployment and reports selected saved-field
comparisons. **Startup admission always remains `BLOCKED`.**

This adds evidence about a referenced saved LLM profile. It does not apply the
[policy proposal](POLICY-PROPOSAL.md), change settings, resolve an agent profile,
load a model, perform inference, start or execute a container, or qualify an
effective conversation. There is no profile-name override, arbitrary-root option,
apply operation, catalog search, or private output-file option.

## Run the observation

Use the reviewed profile checkout and keep its code path separate from the
existing B01d snapshot:

```powershell
$SatelligenceProfileRoot = 'C:\Tools\Dev\MTech-LocalAI-Profile-20261120'
$SatelligenceCapturedSnapshot = 'C:\Tools\Dev\MTech-LocalAI-Admission-20261120\.state\offline-admission-20261120\snapshot-v2'

python -B (Join-Path $SatelligenceProfileRoot 'satelligence\offline_llm_profile.py') `
  --snapshot $SatelligenceCapturedSnapshot `
  --observe-stopped-container --json
```

The explicit `--observe-stopped-container` flag is required. This CLI has no
snapshot-only observation mode: the existing snapshot selects and binds the
reference, while the profile itself is read from the stopped container. The
default time budget is 120 seconds. `--timeout-seconds` accepts a finite positive
value no greater than 300 seconds.

| Exit code | Meaning |
| --- | --- |
| `0` | The observation produced a report without operational errors. Its selected comparisons can still be blocked or unknown, and the profile can be absent. |
| `2` | Invalid CLI options, including a missing explicit observation flag. |
| `3` | The report contains an acquisition, provenance, integrity, schema or other observation error. |

No exit code means that startup or a conversation is approved. Read `errors`,
`stopped_observation_complete`, `settings_binding_verified`, the component
results, and the explicit `admission` field. Without `--json`, the CLI prints a
short summary of the same component statuses and fixed codes.

## Exactly which reference is selected

The input must satisfy the B01d manifest/member checks, declare the supported
source contract and coherent capture, and contain supported saved settings:
envelope schema 7, agent schema 10 and conversation schema 1. Selection comes
only from the saved top-level `active_profile` field. The agent-profile UUID is
not used to guess a filename.

The reader removes **one case-sensitive trailing `.json` suffix**, then requires
an ASCII canonical name matching `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` in full. It
accepts no whitespace, controls, path separators, leading dot or Unicode folding.
It does not repeatedly strip suffixes. The resulting leaf is the canonical
name plus `.json` beneath the fixed reference directory:

```text
/home/openhands/.openhands/profiles/<canonical-name>.json
```

This follows the pinned [LLM profile store's filename mapping](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/llm/llm_profile_store.py),
with a stricter full-string name check. Private names and the resulting private
leaf path are used internally and are not placed in the public report.

### Reference root is not an effective runtime path claim

The server's reference factory uses `OH_PERSISTENCE_DIR` when nonempty;
otherwise it uses the user's home directory plus `.openhands`. Empty override
strings are ignored. Nonempty relative overrides are anchored to the SDK's
import-time working directory. See the pinned
[store factory](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/persistence/store.py)
and [path utility](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/utils/path.py).

The diagnostic does not run that application resolver. It compares observed
configuration with the reviewed reference root and never searches another root.
When both `HOME` and `OH_PERSISTENCE_DIR` are absent from captured configuration,
`configured_base_matches_reference_root` remains `null`. The result is explicitly
an observation at the fixed reference root, not proof of the path a launched
process would use. Python's Unix home resolution can use the password database
when `HOME` is absent; captured Docker configuration does not establish that
runtime result. See [Path.home](https://docs.python.org/3.13/library/pathlib.html#pathlib.Path.home)
and [expanduser](https://docs.python.org/3.13/library/os.path.html#os.path.expanduser).

Even a matching configured-base comparison leaves
`effective_runtime_base_attested: false`. The active compiled agent-server
semantics remain unqualified.

## Acquisition and preservation

Before the first new private read from the stopped container, the diagnostic
requires the existing B01d
captured-container, image, daemon/context, volume/path and stopped shared-writer
checks. It qualifies the local HEAD helper and the public source contracts.
An uncertainty or mismatch does not trigger startup, container exec, a recursive
copy, or a search for an alternative profile.

Two public-source passes must match **19 pinned files: the original 11 B01d
files plus eight profile-related sources totaling 243,264 bytes**. The added
sources establish the store factory and paths, LLM profile storage, flat LLM
serialization, provider connections, secret serialization/cipher boundaries,
and provider-specific payload normalization. Exact installed paths, sizes,
SHA-256 values and immutable source links are in
[offline-llm-profile-contract.json](../satelligence/offline-llm-profile-contract.json).
This contract is linked to the original
[source contract](../satelligence/offline-source-contract.json); matching these
Python files does not attest to the compiled server binary.

The private acquisition has two rounds. Each round checks directory metadata
for the fixed state root and its `profiles` directory before and after the read.
The [HEAD helper](../satelligence/Get-DockerProfileMetadata.ps1) accepts only those
fixed directory kinds or one validated profile leaf. Directory observations
must describe ordinary directories without link targets; the profile must be
an ordinary bounded file.

Each round freshly reads the known `settings.json` and requires it to match the
existing snapshot. It then checks the selected profile's metadata, accepts
profile content up to **64 KiB** through the exact-member archive decoder, and
checks the metadata again. The settings metadata is also rechecked. Both rounds
must agree in bytes, metadata and presence/absence. Four matching Docker guard
passes and repeated configured-environment observations bracket the work.

A stable absent directory or file produces
`SELECTED_PROFILE_ABSENT_AT_REFERENCE_ROOT`, not a fabricated empty profile.
Copy failures, invalid metadata or inconsistent observations are errors. A
final check also requires the original snapshot's members to remain unchanged.
These repeated observations are not an atomic filesystem snapshot or a lock
against every possible host writer.

Only the known settings file and the selected profile are freshly copied as
private content. Existing database and sidecar members are integrity-checked as
part of the old snapshot, but no database is opened or freshly copied. No
provider-connection file, agent profile, profile catalog, conversation, event
directory or workspace catalog is requested.

The new profile bytes remain in the diagnostic's memory. It creates no private
profile file or new snapshot, and emits no raw JSON, stored profile name, secret,
private URL, private-file hash or underlying exception text. Public output is
restricted to fixed codes, counts and selected Boolean observations. Preserve
the existing private snapshot and keep private application data out of commits.

The bounded native runner uses separate capped output streams, fixed deadlines,
closed stdin and no shell. The command limit remains 256. Individual profile
HEAD calls have a configured eight-second timeout within the remaining shared
budget. Parsing checks are cooperative; OS creation/cancellation and filesystem
operations have their ordinary overhead, so the budget is not a hard real-time
guarantee for a stalled syscall.

## Flat schema 1 and the selected comparisons

The profile is a **flat LLM JSON object with integer `schema_version: 1`**, not
the saved-settings envelope. It must include an explicit nonempty string
`model`. The adapter supports this reviewed subset only and never calls the
application's loader, migrator or validators.

The reference serializer omits fields whose value is `None`. Such omission is
normal, but the direct comparison still stays **unknown** when a selected field
is missing; the diagnostic does not insert a default or copy a value from
current global settings. It also requires the expected types rather than
coercing strings, numbers or booleans into each other. Duplicate keys, invalid
UTF-8, nonfinite JSON values and excessive size/depth are rejected by the bounded
strict parser. See the pinned [LLM model and persistence methods](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/llm/llm.py).

| Saved field | Fixed pilot comparison |
| --- | --- |
| `model` | `openai/mtech-local` |
| `base_url` | `http://host.docker.internal:1234/v1` |
| `api_mode` | `chat` |
| `auth_type` | `api_key` |
| `provider_connection_id` | Explicit `null` |
| `subscription_vendor` | Explicit `null` |
| `is_subscription` | Boolean `false` |
| `max_input_tokens` | Integer `24576` |
| `max_output_tokens` | Integer `4096` |
| `max_message_chars` | Integer `8000` |
| `num_retries` | Integer `0` |
| `timeout` | Integer `180` |
| `stream` | Boolean `false` |
| `caching_prompt` | Boolean `false` |
| `native_tool_calling` | Boolean `true` |
| `extra_headers` | Explicit `null` or an empty object |
| `litellm_extra_body` | An empty object |

These are 17 selected comparisons. The agent-kind/class, tools, condenser and
confirmation checks from the saved-settings proposal are not LLM-profile
fields. A non-null explicitly serialized `fallback_strategy` adds an adverse
comparison; its normal absence is not counted as proof that runtime fallback
is disabled. The reference model excludes that field from ordinary serialization.

Any known mismatch makes the saved-field component `blocked`. With no known
mismatch, missing or unverifiable fields make it `unknown`. Only all matching
selected comparisons produce `SELECTED_SAVED_LLM_FIELDS_MATCH`. This does not
validate the complete profile, establish actual request limits, show that the
model is loaded, or qualify effective routing.

## Provider and secret dependencies

Provider-reference observations are deliberately separate from direct field
comparisons:

| Saved representation | Direct pilot comparison | Provider-dependency observation |
| --- | --- | --- |
| Key absent | Unknown | `PROVIDER_REFERENCE_ABSENT_FROM_SAVED_FILE`; no value is inserted |
| Explicit `null` | Matches | `NO_PROVIDER_REFERENCE_UNDER_REFERENCE_MAPPING` |
| Nonempty string | Does not match | `LINKED_PROVIDER_CONNECTION_UNINSPECTED` |
| Empty string or a non-string, non-null value | Does not match the explicit-null target | `PROVIDER_REFERENCE_NONCANONICAL` |

The reference loader treats a missing/null ID as no connection and also skips
lookup for an empty string. The diagnostic nevertheless retains the empty-string
case as noncanonical and unresolved. A linked provider can supply both the URL
and key when the application loads the profile; normal linked-profile saving
removes inline credentials and URL. This observer does not follow the link,
decrypt anything or infer effective endpoint/credential validity. See the
[LLM profile store](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/llm/llm_profile_store.py)
and [provider-connection store](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/llm/provider_connection_store.py).

Saved secret fields can be absent/null, masked, plaintext or encrypted-looking
strings. A string's shape is not proof of a valid credential or decryptable
token. The diagnostic neither renders nor validates those values and keeps
`CREDENTIALS_NOT_DECRYPTED_OR_VALIDATED` and whole-profile loadability unresolved.
The relevant boundaries are defined by the pinned
[secret serializer](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/utils/pydantic_secrets.py)
and [cipher implementation](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/utils/cipher.py).

Application store constructors create directories/lock objects, reads acquire
locks, and application loaders can instantiate LLMs, resolve linked credentials
and normalize provider-specific payloads. They are not used for this observation.
The adapter also does not normalize a stored cloud/proxy configuration into a
favorable local comparison; the reference normalization behavior is separately
pinned in [openhands_provider.py](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/llm/utils/openhands_provider.py).

## Remaining release gates

The report leaves `effective_profile_verified: false` and admission blocked even
when the selected saved values match. The agent-profile UUID resolves through
separate, renameable files and is not inspected here. A matching saved LLM file
therefore does not establish the effective model selected by Canvas, runtime
tools or confirmation behavior, credentials, hooks/fallbacks, all-request
accounting, retained conversation/workspace effects, or scoped cleanup.

Native execution receipts and observed private-file comparison results belong
in the dated engineering checkpoint. This guide describes the supported
interface and its limits; it is not a new live acceptance record. The
[live qualification plan](LIVE-QUALIFICATION.md) remains the release boundary
for any later activation.
