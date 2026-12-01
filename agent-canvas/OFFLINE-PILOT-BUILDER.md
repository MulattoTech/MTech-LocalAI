# SAT-B01i — offline pilot constructor and reference-function harness

This slice constructs a deterministic pilot test object and exercises selected
upstream OpenHands functions in a disposable, guarded Python process. It does
not start OpenHands, submit a conversation, load a model, or release startup
admission. **Admission remains BLOCKED.**

The input is the public [B01h specification](isolated-pilot-plan.json), not the
user's saved profiles. The constructor, source fixture, task corpus and harness
are reviewable in this repository:

- [Constructor](../satelligence/offline_pilot_builder.py)
- [Reference-function harness](../satelligence/offline_pilot_harness.py)
- [Pinned upstream definitions and provenance](../satelligence/pilot-reference-functions.json)
- [Upstream MIT license](../satelligence/PILOT-REFERENCE-LICENSE.txt)
- [Four-file task corpus](../satelligence/pilot-task-corpus.json)
- [Corpus-specific future task prompt](prompts/PILOT_CORPUS_READONLY.md)
- [Constructor tests](../satelligence/test_offline_pilot_builder.py)
- [Harness tests](../satelligence/test_offline_pilot_harness.py)
- [Generated fixed candidate](offline-pilot-candidate-20261120.json)
- [Actual Linux reference-function report](offline-pilot-reference-linux-20261120.json)
- [Actual Windows reference-function report](offline-pilot-reference-windows-20261120.json)

## Use the offline tools

From the repository root, with Python 3.12:

```sh
python -B satelligence/offline_pilot_builder.py --json
python -B satelligence/offline_pilot_harness.py --json
python -B -m unittest discover -s satelligence -p 'test_offline_pilot*.py' -v
```

The constructor emits public test data to stdout. It has no input-file,
destination, profile-selection, apply, start or submission option. Its Python
API returns a fresh independent object on every call. Validation requires exact
builtin JSON types, fields and values; it rejects unknown keys, missing fields,
numeric/Boolean coercions, a different identity and any capability addition.

The harness accepts only that fixed candidate. It creates an owned temporary
fixture, prepares a separate Python child, collects a bounded report, and
removes only its owned fixture. The child uses isolated Python mode, disables
site startup and bytecode writes, and receives explicitly prepared environment
and roots. The harness's child creation is its own test operation; subprocess
creation by the tested functions is denied.

The child qualification budget defaults to 10 seconds and accepts at most
30 seconds. Output is capped at 64 KiB per captured stream; stderr is a failure.
The parent terminates its captured child on timeout or overflow. Setup,
preflight, cleanup and operating-system overhead mean this is not a hard
whole-command wall-clock guarantee. The bootstrap manifest describes locally
observed interpreter/module bytes, without attesting to the installed SDK or
the operating system. The enumerated module `__file__` records are not a
complete native-library, frozen-module or bytecode import closure.

A completed offline report is evidence about these particular reference
functions and test boundaries. It is not a service-readiness result, a model
benchmark, a full SDK schema acceptance, or authorization to execute the JSON
against an application endpoint.

## What the constructor makes explicit

| Area | Fixed test intent |
|---|---|
| Source selection | Inline schema-10 OpenHands settings; no saved profile ID, prebuilt agent or launch additions |
| LLM route | `openai/mtech-local`, local Docker-host base URL, chat API, direct API-key mode, no provider connection or subscription vendor |
| Request controls | 24,576 input tokens, 4,096 output tokens, 8,000 message characters, 180-second timeout, zero normal retries, no stream or prompt cache |
| Existing inference intent | Preserve the tracked temperature `0`, reasoning effort `low`, native tool calling, and the existing reasoning/sampling capability declarations |
| Other LLM inputs | Explicit absent AWS/alternate-provider configuration, fallback, retry listener, custom tokenizer and extra transport data; disabled completion logging and image URL fetching |
| Agent | `CodeActAgent`, one external `terminal` specification, sequential tools, no MCP servers, classifier, meta-profile selection or persona override |
| Condenser/critic | Disabled no-op condenser, disabled critic and iterative refinement |
| Agent context | Empty skills, marketplaces, secret map and suffixes; user/public/project skill loading and memory loading disabled |
| Conversation intent | Explicit `AlwaysConfirm`; null initial message and analyzer; no title generation, worktree, parent, client tools, supplied agents, plugins or hooks |
| Server intent | Local runtime, one concurrent run, no webhooks, browser, editor, broad tool preload or configured telemetry exporter |
| Isolation intent | Separate home, persistence, cache, temporary, service and corpus roots; no inherited state mount or original MTerm checkout |
| Future resource ceilings | 2 CPUs, 4 GiB RAM and 256 PIDs; nonroot, no added privileges, all capabilities dropped, restart disabled |

The candidate carries a fixed **synthetic** conversation UUID. It must never be
submitted. A real run still requires a newly captured identity and fresh private
authentication. The server dictionary deliberately does not contain an empty
authentication-key list. Neither credentials nor an operational runtime/model
identity are generated by this slice.

The LLM object's `is_subscription` property is not an ordinary annotated input
field. Upstream validators can restore it from serialized input, so the fixed
fresh input omits it. The API-key helper returns its input unchanged; it does
not clear a previously set subscription flag. The harness separately records
the fresh synthetic flag and does not claim that it executed all LLM validators.

## Exact source execution and named substitutes

The adjacent source bundle is bound to OpenHands software-agent-sdk commit
`504a88cab0fb48ee5226238ad7b8f1d865fa84a8`. It contains 42 selected definitions,
10 source constants, 12 AST field manifests and 19 full-file provenance records.
Every definition records its original path, source line range, full-file hash
and Git blob, extracted-definition hash and compilation treatment. The upstream
MIT license is retained verbatim.

The executable harness uses original function bodies. It does not implement a
second hand-written version of the launch algorithm. It supplies named synthetic
models and dependencies at the boundaries where the full application would
otherwise validate objects, access stores, instantiate an SDK Agent, load a
plugin, parse an agent file, register controls or execute hooks/tools.

The source coverage includes inline launch selection, finalization helpers,
settings construction, disabled condenser/critic handling, the direct API-key
branch, tool-spec resolution, confirmation, and selected lazy plugin/file-agent
paths. The report distinguishes bundled/compiled definitions from functions
actually invoked and records the exercised cases. A function's inclusion does
not imply every branch was executed.

This boundary matters for tools. The upstream settings constructor includes
`FinishTool` even when the external requested spec is only `terminal`. A later
full `AgentBase` initialization may also add a skill-invocation or vision tool
under its own conditions. The harness therefore records terminal plus Finish
at the selected constructor boundary and leaves the complete materialized SDK
tool map unqualified.

Similarly, an explicit empty plugin list and disabled skill flags do not prevent
all ambient discovery. Selected lazy functions still inspect user/project
plugin and file-agent roots. The harness exercises those original paths with
fresh owned fixtures and denied activation boundaries; it does not call the
full first-message initialization or run a real hook.

The source `Path` dependency uses a declared fixture-root view when code walks
Git ancestors. This makes the synthetic namespace end at its owned root instead
of probing the workstation's unrelated ancestors. It models an isolation
boundary; it does not establish a real container or mount boundary.

## Guard evidence and its limits

The child guard intercepts reviewed Python file, import, network and process
operations. Its report records the enumerated interpreter/bootstrap file hashes and
synthetic dependencies. Controlled negative cases check that prohibited
operations are refused, including attempts that upstream loaders might catch.
An unexpected denied operation invalidates a positive result even if the
upstream function returns an empty collection afterward.

This is a cooperative test guard for fixed, hash-checked source, **not an OS
sandbox for arbitrary or hostile code**. Python's
[audit-hook documentation](https://docs.python.org/3.12/library/sys.html#sys.addaudithook)
explicitly warns against using Python audit hooks as a security sandbox.
Successful interception tests establish only the operations and paths actually
exercised. They cannot qualify native extensions, full package startup,
container isolation, network policy or arbitrary code execution.

No OpenHands SDK, agent-server, tools package or LiteLLM installation is required
for this harness. Synthetic model boundaries do not execute Pydantic coercion,
post-validation, telemetry initialization, transport metadata discovery, complete
SDK Agent initialization or actual terminal-tool creation. Installed-source and
whole-runtime binding remain separate unresolved gates.

## The real four-file corpus

The fixture contains precisely four public files from MTerm-CLI commit
`15dd5de8387507774f6471e4b34d108a492393dc`, totaling 54,404 bytes. It has no `.git`,
plugin, hook, agent, skill or other inherited tree. The constructor helper only
materializes it in an already existing empty owned directory; it never writes
to the original checkout or accepts a command-line destination.

| Relative path | Bytes | Intended future task access |
|---|---:|---|
| `AGENTS.md` | 5,783 | Full bounded read, separately approved |
| `docs/OWNER_AUTHORIZATION.md` | 4,331 | Full bounded read, separately approved |
| `README.md` | 17,123 | Bounded read; emit only lines 80–90, optionally repeat line 85 |
| `docs/TESTING.md` | 27,167 | Regular-file metadata only during the task |

Construction verifies each member's byte count, SHA-256 and Git blob. Readback
checks exact layout, regular nonlinked files, read-only file bits and absence
of an enclosing Git entry. The host constructor reads all four public bodies to
construct and hash them; that preparation is distinct from the future model's
more limited read permissions.

Read-only permission bits support the fixture guard; they do not establish
Windows ACL enforcement, a privileged-process boundary or a read-only runtime
mount. Those remain requirements for an actual pilot.

The new corpus prompt is 7,751 characters, below the fixed 8,000-character
per-message input intent. Its four fenced read commands are unchanged from the
previous supervised prompt. Its prose identifies a source-derived corpus
instead of asserting a full clean checkout. The task remains one unapplied
README line proposal, with no edits, tests, Git, installs, network, extra paths
or background work. No model has received this prompt.

## What remains before a real pilot

The next construction gate must qualify an exact installed interpreter/package
set and application factory in a genuinely isolated runtime, including full
model validators, server persistence and no-message creation, lazy startup,
tool materialization, session authentication and all ambient state boundaries.
It must establish actual resource/network/write enforcement and effective-policy
readback before the first model request.

The one-attempt workload ceilings remain 8 cumulative agent iterations, 10 total
inference requests, at most 4 external-read approvals and 6 total tool/control
approvals, 900 active seconds and 300 cleanup seconds. These are policy inputs,
not newly qualified transport or runtime enforcement. Per-run iteration limits
and post-step cost accounting do not prove cumulative request bounds.

A later activation gate also needs an exclusive model/resource window, native
model and prompt-template identity, observed request accounting, bounded abort,
and cleanup by exact captured runtime/model identities. SAT-B01 as a whole,
Gate 3, model-quality claims and unattended operation remain pending.
