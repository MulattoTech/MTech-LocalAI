# SAT-B01i — offline pilot construction and reference-function qualification

**Recorded November 20, 2026, America/Chicago.** This implements the offline
constructor and guarded harness specified by B01h. The candidate and selected
upstream reference functions are qualified within the synthetic boundary below.
**Startup admission remains BLOCKED; full SAT-B01, Gate 3 and unattended coding
remain pending.** No application, container, model or conversation was started.

## Source and ownership

The native development branch is
`satelligence/offline-pilot-builder-20261120`, based on published B01h commit
`25b287b9265fd712ae9c0534098ae7720b31a7cb`, tree
`56b1bc022479d9da019f0bd7c951e699e9212b46`. Its isolated Windows worktree is
`C:\Tools\Dev\MTech-LocalAI-PilotBuilder-20261120`. Scratch history is synthetic
and is not the publication history. The native candidate tree and commit are
verified before a normal push and draft PR; no older branch is rewritten.

The continuation instruction authorizes this offline implementation,
deterministic validation, scoped artifact writes and draft publication. It does
not release a real pilot. The builder, harness, source bundle and independent
tests had separate implementation/review owners. Root reviewed the combined
source, actual reports, native preservation and publication identities.

See the [operator guide](../agent-canvas/OFFLINE-PILOT-BUILDER.md) for interfaces,
source semantics and limitations. Concrete outputs are the
[fixed candidate](../agent-canvas/offline-pilot-candidate-20261120.json),
[Linux report](../agent-canvas/offline-pilot-reference-linux-20261120.json) and
[Windows report](../agent-canvas/offline-pilot-reference-windows-20261120.json).

## Implemented behavior

The standard-library-only constructor returns a new deterministic public test
object. Its exact-type/value validator refuses unknown or missing fields,
Boolean/numeric coercions, alternate identities, profile sources, capability
additions and changed roots. The CLI emits to stdout and has no path, apply,
start or submission operation. Both tools now suppress rejected argument values
in error messages.

The inline candidate explicitly supplies all annotated fields in the selected
reference models: 33 request fields, 15 agent-settings fields, 57 LLM fields,
13 context fields, two no-op condenser fields and eight verification fields.
This is a source field-name check, not full Pydantic/model validation. Supported
`kind` discriminators identify `LocalWorkspace` and `AlwaysConfirm`. Saved-only
LLM schema and computed subscription state are not transplanted into fresh input.

The candidate disables retries, fallback, subscription/provider lookup,
condensation, critic/refinement, classifier/meta routing, skill/memory loading,
MCP, hooks, explicit plugins, client/delegate tools, title generation and an
initial message. Local-model/context/output intent is explicit. Its UUID is a
fixed synthetic fixture identity that must never be submitted. Fresh private
session authentication and a fresh real identity remain unresolved requirements.

The harness verifies its adjacent source bundle, starts one owned Python child
with `-I -S -B`, explicit environment and isolated fixture roots, and executes
original selected upstream bodies with named substitutes for application
models, registries, stores, parsers and effectful services. It bounds captured
output, checks its deadline, rejects stderr, and cleans up only its captured
child and owned temporary directory. Subprocesses attempted by the tested source
are denied. This is a cooperative regression guard, not an OS security sandbox.

The source bundle pins SDK commit
`504a88cab0fb48ee5226238ad7b8f1d865fa84a8`: 42 exact definitions, 10 constants,
12 AST field manifests and 19 full-file records. Root independently compared all
42 definitions and 10 constants with the pinned full sources; only common
method indentation is removed. The original MIT license is included.

The actual reports distinguish **35 invoked definitions from 42 bundled
definitions**. They cover inline source selection, finalization, settings
construction, direct API-key handling, disabled condenser/critic, context and
confirmation, tool-spec resolution, and selected lazy plugin/file-agent paths.
The constructor retains the requested external terminal spec and built-in
`FinishTool`. The complete later initialized tool map remains unqualified.

Each actual report records **11 expected guard denials and zero unexpected
denials**. The cases check outside reads/writes/metadata, corpus writes, socket
creation, subprocess creation, unapproved imports, ambient plugin and file-agent
content, hook setup and saved-profile lookup. Each expected refusal is tied to
its particular denial code. The independent latch retains caught refusals, so
an upstream loader returning an empty collection cannot erase an unexpected
boundary attempt. A memory-overlay control also demonstrates the relevant
upstream override rather than assuming that initial input wins.

## Task corpus and prompt

Construction uses precisely four public MTerm-CLI files from commit
`15dd5de8387507774f6471e4b34d108a492393dc`, totaling **54,404 bytes**. The original
checkout is not mounted. Member SHA-256, byte length and Git blob checks precede
materialization; readback verifies exact layout, ordinary nonlinked files,
read-only bits and no enclosing Git entry. Only an already created empty owned
directory is accepted by the helper. Windows ACLs and runtime read-only mounts
are not qualified by chmod or this Python guard.

The new [corpus prompt](../agent-canvas/prompts/PILOT_CORPUS_READONLY.md) identifies
a four-file source-derived fixture instead of asserting a full clean checkout.
It is **7,751 characters / 7,761 UTF-8 bytes**, within the configured
8,000-character message intent. All seven fenced blocks, including the four
approved read commands, are unchanged from the earlier supervised prompt.
No model has received it. The future task remains an unapplied README-line
proposal, with individual approvals and no source edit, test, Git or network.

## Actual validation

| Validation | Result | Observation |
|---|---|---|
| New Linux fixtures | **45/45 pass** | 23 builder, 22 harness; final focused run 1.116 s |
| Full Linux offline suite | **293/293 pass**, no skips/errors | Python 3.12.14, 10:34:32–10:34:36 UTC; 3.574 s |
| Full Windows offline suite | **290 pass, 3 skip, 0 failures/errors** of 293 | Python 3.12.10, 10:35:52–10:36:02 UTC; 9.703 s |
| Python syntax | **57 files parse** on each platform | Includes both new modules and both new test files |
| PowerShell syntax | **16 files, 0 parse errors** | PowerShell 7.6.10, 10:25:00 UTC; existing source only |
| Actual Linux harness | **exit 0, no stderr** | 10:35:49 UTC; 0.343 s; 64 observed bootstrap files |
| Actual Windows builder and harness | **both exit 0, no stderr** | 10:34:36–10:34:37 UTC; 1.125 s combined; 70 observed bootstrap files |
| Public-source/prompt consistency | **42 definitions, 10 constants and all seven fences match** | Independent receipt at 10:27:18 UTC |
| Actual report agreement | **Every non-bootstrap field matches** | Separate platform interpreter/manifests retained |

Times above are UTC; the final full native suite finished at approximately
04:36 CST. These short durations describe deterministic CPU-only fixtures,
not inference speed or model capability.

Windows could not create real symlinks for three tests: the two existing
admission/state fixtures and the new corpus root/member symlink fixture. All
three pass on Linux. No elevation or platform-policy change was made. The
existing 131 PowerShell fixture cases were not rerun; no PowerShell source was
changed in this slice. The 16-file syntax parse is reported separately.

The observed bootstrap manifests enumerate interpreter/module file hashes.
They are not complete native-library, frozen-module or bytecode dependency
closures, and do not bind a full installed SDK or the operating system.

## Failures retained and corrected

1. **Rejected CLI values appeared in stderr.** Two dedicated tests failed before
   the parser correction. Both pass unchanged afterward. The application action
   was already refused; the defect was value reflection in an argument error.
2. **A legitimate empty bootstrap module was rejected.** After the expanded
   bootstrap report, the 43-method Linux run recorded four failure events and
   ten error events, including cascaded subtest errors from the failed positive
   child. These event counts are not counts of distinct failed methods. The
   source incorrectly required every enumerated module file to be nonempty;
   `urllib/__init__.py` can be empty. Module files now permit zero bytes with
   their hash/identity/caps intact; the interpreter must remain nonempty.
3. **Windows executable metadata differed across APIs.** Two native attempts
   failed closed. The second attempt was diagnosed in owned public copies,
   printing only fixed exception type/frame information. Actual `python.exe`
   path metadata reported mode 33279 while handle metadata reported 33206;
   shared device/inode/link-count/size/mtime/birth information matched. A faithful
   eight-subcase regression failed on the unchanged Windows pair and passed its
   seven drift/Linux negatives. The fix masks only execute bits across Windows
   lstat/fstat; read/write/type/other identity checks and full same-API before/
   after comparisons remain strict. The unchanged regression and actual native
   harness then pass. Linux behavior is unchanged.

There was one separate **fixture expectation correction**: after the empty-module
code fix, the unchanged 43-method suite had one remaining assertion requiring
all module sizes to be positive. That assertion was corrected to the role-specific
bound, and a separate empty-interpreter refusal case was added. The original
real-child positive method and the CLI regressions were unchanged. This is not
presented as another production defect or a fully unchanged 43-case GREEN.

The initial native connection call also returned a transport error. A bounded
metadata/readback check confirmed that no new worktree had been created before
the setup was retried. No connection configuration or authorization setting was
changed.

## Preservation and durable evidence

The native baseline was captured at **10:17:25 UTC**. The post-validation check
at **10:37:12 UTC** confirmed all **32 protected files, 15 existing checkout
records and four stopped container records unchanged**. Existing dirty and
untracked work is preserved. No old private catalog/settings were reread for
this slice, and no service/model activation, database migration, profile write,
SDK tool execution or inference occurred. The native model loaded-state was not
queried; no model was loaded or unloaded by this iteration.

Scoped receipts are retained under the new worktree's
`.state\offline-pilot-builder-20261120`. Forty-four Linux logs, receipts and
source/test snapshots were copied into its `linux` subdirectory and verified
byte-for-byte; native failure/diagnostic/success receipts are retained separately.
The publication receipt subsequently binds the committed tree, file hashes,
remote branch, draft PR and issue readback. These receipts stay outside Git.

| Evidence | SHA-256 |
|---|---|
| Final Linux suite receipt | `f97bd5527b31282df14e2b1d9c60e5cf3bf6920ba9829f90094d5907daa02655` |
| Final Windows suite receipt | `51a89dc8c7ca825a7cc61d96cc9f6d6404bcda53a57f5e0182a1f3e951d9c740` |
| Actual native constructor/harness receipt | `7b65cfc0a7ab3ad6b30762c683274443eacd793834da0140b4110f3e7c262037` |
| Actual Linux harness receipt | `22fe17a040cb54c15fa40587d33cf1e45f0cc5063da62898864cac4dc9e8da12` |
| Baseline receipt | `f3e68980d02bb8ea42e4fe9790320c2426db22b4cba9dfc00f679ea886aaea4a` |
| Preservation receipt | `7191d2455fb4809e5e17aa0a791b8586754b030282cf7999906e89b9c310dea1` |
| Copied Linux evidence receipt | `bb4e6e7fc1ea22b2e820c297f41a327e4af8959dc5a3bfb0d4080396b19feb37` |

The [acceptance summary](acceptance-summary.json) adds only
`offline_pilot_builder_20261120`. All 39 previous top-level values are preserved.
The resulting total is 40. Earlier dated observations and blocked task histories
retain their original meaning. Hosted checks for the resulting immutable commit
require a separate post-publication readback; local tests do not imply hosted CI
success or integration/merge acceptance.

## Remaining construction and release work

The installed SDK and its validators, complete package startup, actual terminal
implementation, server no-message persistence/notification behavior, full lazy
agent initialization, and final materialized capabilities still require an exact
owned-runtime qualification. Python interception and synthetic path roots do
not prove actual filesystem, network, process or resource isolation.

A real pilot also needs fresh private authentication and conversation/runtime
identities, effective-policy readback, an exclusive model/resource window,
all-attempt inference accounting, individual approvals, bounded abort and exact-
instance cleanup. Limits remain one attempt/conversation, eight cumulative agent
iterations, ten inference requests, four external-read approvals, six approvals
overall, 900 active seconds and 300 cleanup seconds. Their runtime enforcement
is not established here. The prompt is ready for later qualification, and has
not been sent. No model-quality, source-editing, Gate 3 or unattended-operation
acceptance is awarded by this checkpoint.
