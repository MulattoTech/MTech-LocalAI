# Isolated pilot construction specification

**SAT-B01h prepares a policy review and a future construction specification.
It does not construct or activate a pilot. Startup admission remains BLOCKED.**
The [machine-readable plan](isolated-pilot-plan.json) is requirements data, not
a runnable launcher, a submit-ready API body or authorization to create runtime
state. It contains no launch command. Existing settings, profiles, conversations,
volumes and model state remain unchanged.

## What is usable now

The [joint policy preview](JOINT-POLICY-PREVIEW.md) combines fixed public
intentions with the independently recorded B01f and B01g Boolean comparisons.
Its [public evidence ledger](../satelligence/joint-policy-evidence-20261120.json)
has 17 LLM and 15 agent comparisons: **16 historical matches, 11 mismatches and
5 unknowns**. The observations occurred at different times. Neither a matching
comparison nor a shared saved reference proves the private value is current.

The [generated review artifact](joint-policy-preview-20261120.json) and this
plan make no fresh private reads, claim no joint snapshot binding and produce no
simulated-after score. Unknown historical values remain unknown. Public proposed
targets describe future policy intent; they are not a replacement settings file
or proof that applying them would produce a valid conversation.

Publishing this review does not depend on more private catalog reads, repairing
old settings, clearing historical conversations, starting services or loading a
model. The next bounded engineering step is the offline builder and factory
qualification described below.

## Minimal proposed route

Use a **separately owned runtime with a fresh standalone agent-server process**,
fresh HOME/persistence roots, and a small read-only task corpus. Supply explicit
inline agent settings rather than a saved agent-profile ID. Qualify the exact
standalone factory/import route before choosing any executable entrypoint.
Do not reuse the existing Canvas Compose/Start scripts or their state volume.

The pinned request schema permits an inline `agent_settings` source without an
`agent_profile_id`; a non-null profile ID is mutually exclusive with other
agent sources. The server maps inline settings directly into a resolved launch.
The normal Canvas route instead selects agent profiles and can perform profile
migration. This proposed route therefore cannot certify the existing Canvas UI
or its saved-profile behavior. Sources:
[request schema](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/conversation/request.py),
[server launch mapping](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/launch.py),
[Canvas launch resolution](https://github.com/OpenHands/OpenHands/blob/5095273deaddd77b3cf4ab252d6bdea3ec03ff6c/src/hooks/mutation/resolve-conversation-launch.ts).

Inline settings alone do not isolate the runtime. The reference conversation
service still reads stored preferences and can forward `load_memory` into
finalization. Conversation initialization discovers ambient plugins and file
agents. An empty explicit plugin list does not turn those scans off. Sources:
[conversation service](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/conversation_service.py),
[finalization](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/launch/finalize.py),
[LocalConversation](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/conversation/impl/local_conversation.py).

These additional sources are immutable public-reference evidence, **not a new
installed-source or compiled-binary attestation**. Their URLs and hashes are
recorded in the machine plan. The previous 25-pin stopped observation does not
qualify this new factory or its eventual process environment.

## Owned roots before imports

The following are proposed absolute paths inside a future separately owned
runtime namespace. No directory or volume is created by this plan.

| Purpose | Proposed logical path |
| --- | --- |
| `HOME` | `/pilot/home` |
| `OH_PERSISTENCE_DIR` | `/pilot/state` |
| Process working directory | `/pilot/service` |
| Read-only task corpus | `/projects/MTerm-CLI` |
| Temporary files / cache | `/pilot/tmp` / `/pilot/cache` |
| Conversation records | `/pilot/state/conversations` |
| Bash event records | `/pilot/state/bash-events` |

Set these roots **before the fresh process imports the SDK or server**.
Several home/plugin paths are module constants and registries are process-local;
changing environment variables on an already running server is insufficient.
Use a reviewed environment allowlist and explicit config path. The reference
server lets `OH_*` environment values override its JSON configuration, so both
must be bound together. No ambient proxy, cloud credential, extension source,
tracing exporter, unreviewed Python import path or unrelated server override
should be inherited. See [server configuration](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/config.py)
and [plugin discovery](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/plugin/discovery.py).

The future builder must prove ownership and ordinary-path boundaries, with no
symlink/hardlink escape or enclosing `.git` entry for the corpus. It must mount
no existing state/home/credential/profile/conversation store, broad host path or
Docker socket. The original MTerm checkout and model files stay outside this
runtime. Writable files belong only to the separately owned pilot areas.

The proposed server uses its local conversation runtime, with runtime selection
disabled, one concurrent run, no browser/VSCode service, empty webhooks and
disabled product-telemetry exporter. Other tracing/completion exporters require
separate environment/factory checks. Authentication must be fresh and run-scoped,
not an empty key list or an inherited secret. Do not exceed the existing
supervised allocation of **2 CPUs, 4 GiB RAM and 256 PIDs** without a separately
reviewed change. Actual privilege, mount, network and resource enforcement is
still to be qualified; this text is not an isolation certificate.

## Required request intent

These rows specify reference semantics for the future builder. They deliberately
do not form a request that can be submitted to an application.

| Surface | Required intent |
| --- | --- |
| Agent source | Explicit inline agent schema 10; no profile ID or preconstructed agent |
| Launch additions | None: no appended skills, suffix or LLM-profile override |
| Workspace | The new read-only corpus; `worktree=false`, no worktree options |
| Identity | Fresh captured conversation identity; no parent or existing conversation reuse |
| Confirmation | Explicit `AlwaysConfirm`, never the request's `NeverConfirm` default |
| Security analyzer | Explicit null; no LLM analyzer |
| First message | Explicit null during create-and-inspect; no task submission yet |
| Title generation | `autotitle=false`; no title LLM profile or custom title prompt |
| Run controls | `max_iterations=8`, stuck detection enabled; cumulative budget separate |
| Secrets | Empty request map, no encrypted input or inherited credential store |
| Plugins / hooks | Empty explicit plugin list and null hook config; ambient paths still isolated |
| Tools and delegates | No client tools, dynamic tool-module map or supplied agent definitions |
| Runtime | Local execution inside the separately owned runtime, no nested container request |
| Correlation/export data | No user ID or parent trace; empty optional metadata/tags |

The service's reference create path calls `send_message` and `run` only when an
initial message is present. Creation still persists records and can notify
configured webhooks. A null first message therefore does not make construction
side-effect-free. Likewise, title generation is separately enabled by default
and must be disabled explicitly. Factory qualification must demonstrate these
behaviors under the selected installed route before any real creation.

## Translate saved intentions instead of copying profiles

The preview describes saved-schema fields. A future inline builder must perform
an explicit translation, preserving the old saved objects untouched:

| Saved intention | Future inline construction requirement |
| --- | --- |
| Fixed LLM targets | Explicit supported `agent_settings.llm` values; no private profile copy or inferred missing historical value |
| Agent class, tools, concurrency | Exact `CodeActAgent`, one `terminal` specification with empty params, concurrency 1 |
| No LLM condenser | `condenser_kind: no_op` with `enabled: false`, validated as the inline schema requires |
| No critic/refinement/classifier | Explicit disabled Booleans in their supported inline fields |
| Empty MCP selector | Empty effective `mcp_config`, with no plugin, client or runtime additions |
| Empty secret selector | Empty request/context secret maps and no inherited credential source |
| Empty integration selector | No direct inline selector is established; prove that construction supplies no integrations/capabilities |
| No meta-profile reference | Explicit absent active/meta profile, empty meta-profile LLM map, classifier independently disabled |
| No public skills | Explicit empty AgentContext and all loading flags false; separate ambient-discovery proof |
| No custom persona/suffix | No persona override or context suffix; no appended deployment guidance |
| Saved UUID/name/revision | Do not transplant private saved identity into the new inline source |

The explicit context requires empty skills and marketplace registrations,
`load_user_skills=false`, `load_public_skills=false`,
`load_project_skills=false`, `load_memory=false`, empty context secrets and no
custom system/user suffix. An empty `disabled_skills` list is only an empty
deny-list. These controls require validation and effective readback, particularly
because the server can overlay stored memory preferences. See
[AgentContext](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/context/agent_context.py).

Profile selectors such as `integration_refs` and `secret_refs` are not invented
inline-settings fields. Supplying their names in a JSON object is not proof
that a factory accepts or enforces them. The builder must reject unsupported
translations instead of dropping unknown fields or silently invoking defaults.

## Discovery surfaces the builder must control

| Surface | Reference locations or behavior |
| --- | --- |
| User plugins | `HOME/.agents/plugins` and persistence-root `plugins` |
| Installed plugins | Persistence-root `plugins/installed` |
| Project plugins | Working directory and enclosing Git root: `.agents/plugins`, `.openhands/plugins` |
| File agents | Workspace `.agents/agents` and `.openhands/agents`; home `.agents/agents`; persistence-root `agents` |
| Hooks | Workspace `.openhands/hooks.json` and persistence-root `hooks.json`, plus explicit/plugin-provided hooks |
| Skills | Home `.agents/skills`; persistence-root `skills`/`microagents`; workspace/Git-root skill paths and third-party guidance files |
| Marketplaces | Explicit context registrations can fetch plugin/skill sources |

The [plugin loader](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/plugin/discovery.py)
scans both user and project sources when LocalConversation requests them;
[installed-plugin paths](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/plugin/installed.py)
are captured from persistence configuration. The
[file-agent loader](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/subagent/load.py)
and [hook service](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/hooks_service.py)
establish additional roots. Hook-service discovery is a distinct source; this
does not claim every request unconditionally invokes that service.

The [skill implementation](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/skills/skill.py)
can treat `AGENTS.md` as project guidance and detect an enclosing Git root by
walking ancestors. In this pilot, AGENTS remains an explicit manually approved
task read; it must not become evidence that automatic skill ingestion was
disabled. The offline factory test must check the actual read/discovery behavior.

## Small read-only task corpus

The future task uses a **source-derived four-file fixture**, not the original
full MTerm checkout. Its commit is `15dd5de8387507774f6471e4b34d108a492393dc`:

| File | Bytes | Agent access |
| --- | ---: | --- |
| `AGENTS.md` | 5,783 | One full bounded read |
| `docs/OWNER_AUTHORIZATION.md` | 4,331 | One full bounded read |
| `README.md` | 17,123 | Bounded read emitting lines 80–90; optional line-85 verification |
| `docs/TESTING.md` | 27,167 | Regular-file/non-symlink and containment check only; no content read |

The machine plan records all four source hashes, totaling **54,404 bytes**.
The future builder must verify exact copies and read-only mounting, with no
Git metadata or discovery trees. This plan copies nothing and mounts nothing.
The original checkout must remain unchanged.

The result is one **unapplied** README-line diff proposing a link to testing
guidance, plus a short rationale. Use the
[existing bounded-read prompt](prompts/SUPERVISED_QUALIFICATION_READONLY.md) only
after checking its commands and paths against the constructed corpus. There
are three planned terminal actions and one optional verification read. Every
action requires its own exact manual approval; a pending batch is rejected.
No writing, Git, tests, installation, extra path, model-initiated network,
browser, background task or commit is permitted. This task grants no source
editing or full-repository development acceptance.

## Budgets and confirmation limits

| Ceiling | Proposed limit |
| --- | ---: |
| Attempts / conversations / inference slots | 1 / 1 / 1 |
| Cumulative agent iterations across continuations | 8 |
| All inference requests, including internal attempts | 10 |
| External read approvals / total tool-control approvals | 4 / 6 |
| Output tokens per request | 4,096 |
| Active window / cleanup reserve | 15 minutes / 5 minutes |

These remain proposed operator-supervised ceilings, not qualified enforcement.
The SDK iteration limit applies per run/continuation. Its monetary budget is
checked after a step and can overshoot. Neither proves a cumulative request
ceiling. Count retries, transport fallbacks, titles, condenser/analyzer/classifier
requests and all continuations; disabling selected features does not replace
that accounting. No aggregate generated-token ceiling is certified.

[AlwaysConfirm](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/security/confirmation_policy.py)
controls the SDK's confirmation decision. It does not prevent startup hooks or
ambient side effects, turn a terminal into a read-only tool, or establish an OS
sandbox. The future operator path must show one exact action per approval and
enforce the four external-read ceiling. The request observer/interruption path
must be qualified before the first inference request. No automatic retry or
budget reset is allowed.

## Next bounded engineering output

The next slice can produce useful construction evidence without starting the
application or touching old private state:

1. Build a pure deterministic translator from this fixed public specification
   into an owned test candidate. Emit provenance, refusal and effective-policy
   expectations; provide no submit/start path.
2. Select and bind an exact factory/import route, interpreter/package identity,
   environment and owned resource manifest. Public source matching remains
   separate from installed-runtime qualification.
3. Test the factory in a guarded fresh-process fixture. Permit only declared
   read-only pinned interpreter, standard-library, package and bootstrap paths;
   deny application-state access outside owned fixtures and all unapproved writes.
   The harness owns fresh-process setup; network and subprocess calls made by the
   tested factory remain denied. Inject misleading environment, ancestor Git
   metadata, plugins/hooks/agents, unsupported fields and stale identities.
   Verify refusal rather than treating a loader error as evidence of absence.
   Exercise the lazy plugin-loading and file-agent-registration branches in
   guarded synthetic tests, without inference or actual hook/tool execution.
4. Read back effective confirmation, tools, MCP, hooks, skills, memory, title
   settings, paths and registrations without sending a first message. Preserve
   the exact construction/observation receipts for independent review. A
   pre-message object alone cannot qualify ambient behavior that is deferred
   until first use.

The factory may have legitimate writes inside its owned fixture; that test is
not an application startup or inference authorization. A successful builder
does not by itself qualify the later model route, request accounting or live
cleanup. Existing legacy conversation cleanup is not a prerequisite to this
offline work if the proposed runtime demonstrably cannot access old state.

## Later activation and scoped release

Any later pilot needs a fresh exclusive workload window and actual native
readback of `qwen3.8-27b`, unique `mtech-local`, context 24,576 and parallel 1.
The intended LLM route remains `openai/mtech-local` through the fixed local
host route; this plan tests neither connectivity nor inference and changes no
model/runtime/quantization setting. No cloud fallback or download is introduced.

Capture the **new owned runtime ID** and newly owned model-instance identity
before use. Stop only that runtime and independently confirm stable stopped
flags. Qualify exact-instance unload and absence readback; never use path-wide
`local_ai.py stop`, unload-all, or another session's instance. Preserve private
receipts and remove only proven owned disposable resources after the retention
decision. Cleanup ambiguity must be reported explicitly, not presented as a
successful stop.

Those are later qualification requirements. Current outputs are the historical
policy review and this construction specification. They create no pilot state,
provide no executable request, and leave startup admission BLOCKED.
