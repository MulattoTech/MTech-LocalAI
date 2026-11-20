# SAT-B01k — owned server workspace qualification

This command qualifies the installed `ConversationService` factory before any
message is submitted. It deliberately creates one disposable CPU-only test
container, reuses the B01j construction checks, and creates a fresh service-owned
conversation in a separate inert workspace. **Application admission remains
BLOCKED.** The command does not start the Canvas application or its HTTP server,
load a model, submit a task, or execute an agent tool.

## Observed native result — November 20, 2026

The [native receipt](server-workspace-qualification-20261120.json) records
`SERVER_FACTORY_NO_MESSAGE_QUALIFIED` on the first guarded native trial. It ran
from **06:25:27 to 06:26:02 CST** (12:25:27–12:26:02 UTC). Host elapsed time was
**35.781 seconds**; the shared in-container probe took 33.967 seconds.

| Observation | Recorded result |
|---|---|
| Source and executable pins | All 80 files matched; 5,795,781 bytes. |
| Baseline | Ten executed stages passed; its separate server stage retained `NOT_RUN`. |
| Server extension | All nine stages passed, including actual creation, service cleanup and event-loop cleanup. |
| Git prerequisite | One genuine repository-validation subprocess; exit zero and the expected `.git` output. |
| Asyncio wakeups | One Unix socketpair, two wrapped sockets, eleven one-byte sends, eleven received bytes and 22 read attempts; descriptors and loop closed. |
| Executor cleanup | One default-executor thread observed joined; no pending asyncio tasks. |
| Prohibited work | Zero recorded model requests, SDK tool executions or unexpected guard denials; no application listener. |
| Captured Python output | Zero bytes in both baseline and extension captures. |
| Host cleanup | Exact owned container and input-directory cleanup both confirmed. |

This is evidence for the installed service-factory route described below. The
report keeps FastAPI/authentication, tool initialization, first-message behavior,
inference, lease lifecycle, compiled Canvas and normal SDK shutdown unqualified.
Application admission remains blocked. Full-suite and deployment-preservation
receipts are separate from this native constructor observation.

## Components and relationship to B01j

| Component | Responsibility |
|---|---|
| [New host launcher](../satelligence/server_workspace.py) | Selects the fixed server-workspace recipe, binds staged inputs and validates the complete report. |
| [New installed probe](../satelligence/server_workspace_probe.py) | Runs the real baseline and service factory, observes the two additional effects, and checks service and loop cleanup. |
| [Extension contract](../satelligence/server-workspace-contract.json) | Pins twelve additional source files and the image's Git executable. |
| [Shared host lifecycle](../satelligence/installed_runtime.py) | Creates, inspects, starts and removes only the captured owned container; verifies inputs and daemon identity. |
| [Baseline installed probe](../satelligence/installed_runtime_probe.py) | Preserves the original request, Agent and direct `LocalConversation` checks and effect refusals. |
| [Baseline source contract](../satelligence/installed-runtime-contract.json) | Retains the original 67 source, metadata and generated-version pins. |
| [Fixed public candidate](offline-pilot-candidate-20261120.json) | Supplies the explicit request and four-file source-derived corpus. |

The [B01j launcher and its recorded result](INSTALLED-RUNTIME-QUALIFICATION.md)
remain independently usable. Its default command and qualification scope are
unchanged. The new launcher supplies an internal fixed recipe to the shared
lifecycle; the CLI cannot select a different recipe or inject a command.

The new report nests a fresh baseline result under `baseline` and records the
additional work under `server`. The baseline's own
`server_no_message_creation` stage remains `NOT_RUN`: the separate extension is
where the additional Git prerequisite and real service construction are tested.
This distinction preserves the meaning of the earlier launcher.

## Explicit invocation

The dedicated native checkout is
`C:\Tools\Dev\MTech-LocalAI-ServerWorkspace-20261120`, on branch
`satelligence/server-workspace-20261120`. From that checkout:

```powershell
python -B satelligence/server_workspace.py --json
```

This is an active qualification command, not a read-only status query. It creates
and starts a new test container from the already installed exact image. It never
pulls an image, installs packages, starts the existing Canvas container, or uses
an existing deployment volume. There are no CLI overrides for the image,
workspace, candidate, endpoint, environment, executable, budget or saved state.
Rejected arguments produce a fixed error without reflecting their values.

The host uses the verified `desktop-linux` endpoint with an owned empty Docker
client configuration. It clears image environment values and supplies the fixed
process environment through `env -i`. The Python entry command includes
`-I -S -B -X pycache_prefix=/pilot/cache/pyc` before the new probe path.

The `-X` setting takes effect before the entry module imports `socket` and other
non-frozen standard-library modules. The native entry verifies both the startup
option and the resulting `sys.pycache_prefix`; it does not silently repair a
missing startup setting. The cache directory starts absent, is subsequently
created within the fresh owned root, and `-B` prevents cache writes. Installed
SDK imports use the same fresh prefix. This does not attest frozen interpreter
code or a complete native-library dependency closure.

### Reading exit codes and results

Exit zero means the host completed a valid reporting lifecycle and confirmed
container cleanup. A completed report can still say
`qualification_result: CONSTRUCTION_BLOCKED`. Exit three indicates an invalid
invocation or a host lifecycle/reporting failure. Neither exit code grants
application admission.

For a qualified host result, require all of the following together:

- `qualification_result` is `SERVER_FACTORY_NO_MESSAGE_QUALIFIED`.
- `completed`, `cleanup_confirmed` and `input_cleanup_confirmed` are true, and
  the host `error_code` is null.
- The `server` stages and the three final factory/service-cleanup/loop-cleanup
  qualification flags passed, with no unexpected effect refusal.
- The actual Git result and asyncio socketpair observations completed and their
  allowances closed.

The host checks those conditions before retaining its final qualified result.
If a later exit, preservation, daemon, container-cleanup or input-cleanup check
fails, the new recipe reports `CONSTRUCTION_BLOCKED` while preserving the inner
probe evidence for diagnosis. A successful constructor cannot override a failed
host cleanup.

## Fixed boundaries and budgets

The container is created and fully inspected before it starts. It uses numeric
UID/GID `10001:10001`, networking `none`, a read-only root filesystem, no
published ports, all capabilities dropped, and no new privileges. Its fixed
resource limits are two CPUs, 4 GiB RAM with no additional swap allowance, and
256 PIDs. Restarts and health checks are disabled. No GPU, added device, Docker
socket, existing home or saved-state mount is included.

Only the staged public input directory and four-file public corpus are bind
mounted, both read-only. Fresh bounded tmpfs mounts cover `/pilot`, `/tmp`, and
the image's two declared volume destinations. No existing state volume is
inherited. The probe independently checks its actual process and mount
boundaries; the Docker configuration is not substituted for running readback.

| Budget or limit | Meaning |
|---|---|
| 60 seconds | One cooperative in-container budget shared by the baseline, extension, inventories and explicit cleanup; it is not reset for the service phase. |
| 120 seconds | Default host qualification budget covering its bounded Docker operations. The Python API permits 30–180 seconds; the CLI exposes no timeout option. |
| 30 seconds | Separate host cleanup reserve after qualification finishes or fails. |
| 128 KiB | Accepted canonical probe-report limit, including the nested baseline. |
| 256 KiB | Combined captured Python stdout/stderr budget across the baseline and extension. Prefix hashes, observed counts and overflow flags must agree. Raw captured text is not emitted. |
| One Git process | The exact source-bound repository-validation command described below. |
| One asyncio socketpair | Two observed wrapped sockets; at most 256 wakeup-send attempts and 512 wakeup-read attempts. |

These are explicit operation budgets with ordinary process, cancellation and
scheduling overhead. They are not a hard whole-command wall-clock guarantee.
The host retains its independent deadline and cleanup obligation if cooperative
Python checks cannot finish. Python interception is a diagnostic layer, not an
operating-system sandbox or complete interception of native subprocess internals.

## Source and executable provenance

The image remains fixed to
`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`.
The two contracts require **80 distinct files totaling 5,795,781 bytes**:

| Contract portion | Files | Provenance |
|---|---:|---|
| Original B01j contract | 67 | Sixty immutable full source files, five installed metadata files and two generated version files. |
| Additional OpenHands sources | 6 | `pub_sub.py`, managed-key refresh, three telemetry modules and SDK async utilities at commit `504a88cab0fb48ee5226238ad7b8f1d865fa84a8`. |
| Additional CPython sources | 6 | Five asyncio modules and `socket.py` at Python 3.13.15 commit `4061bc4c35f7c26f25264666d4ba083b93d2f6f9`. |
| Image Git executable | 1 | Exact observed `/usr/bin/git` bytes from the fixed image; no upstream reproducible-binary or queried Git-version claim. |

Thus the combined set comprises 72 immutable source files, five metadata files,
two generated version files and one image executable. The extension's twelve
text files were independently matched to immutable Git blobs and to the public
files copied from a newly created, never-started source container. The source
extraction receipt also records that container's removal. The probe must compare
the pins again in its own actual runtime before exercising the extension.

The installed `bash_service.py` was also observed as a reference, but is not an
additional extension pin: this route does not intentionally call its methods.
Observed package-tree and imported-module inventories remain separate evidence.
The pin list is a reviewed subset, not a claim to have pinned every transitive
module, native library or operating-system input. The compiled agent-server
executable and default Canvas entrypoint remain outside this qualification.

## The owned workspace and exact Git operation

The original corpus remains mounted read-only at `/projects/MTerm-CLI`. The
probe copies its four exact public files into a new `/pilot/workspace`:
`AGENTS.md`, `README.md`, `docs/OWNER_AUTHORIZATION.md` and `docs/TESTING.md`.
Their combined size is 54,404 bytes, and their hashes remain bound to the
candidate. This is a source-derived fixture, not a checkout of the complete
MTerm repository or a mount of the user's working tree.

The probe creates a minimal real `.git` structure directly in that owned
workspace. It contains `HEAD`, a small fixed configuration, and empty `objects`,
`refs` and `refs/heads` directories. `HEAD` refers to the unborn `pilot` branch.
No commit, remote, index, hook or credential is added; `git init` is not called.
The six files are made read-only, and the Git directories are made read-only.
The parent workspace remains an owned writable directory. Exact member sets,
file hashes and directory names are checked before and after the service work.

The derived request changes only `workspace.working_dir` to `/pilot/workspace`.
Every other public candidate field, including the fixed test UUID, stays the
same. The UUID is a fixture identity and is not submitted to an application
endpoint.

The pinned [`EventService.start`](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/event_service.py)
always checks whether its workspace is a Git repository. Its real
[`validate_git_repository`](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-sdk/openhands/sdk/git/utils.py)
calls the exact argument list `['git', 'rev-parse', '--git-dir']`. The extension
allows that one subprocess from the exact source/caller chain, in the exact
owned directory, with the inherited protected environment rechecked.

The guard verifies that fixed `PATH` resolves `git` to the pinned ordinary,
root-owned, mode-0755 image executable under a read-only mount. It requires the
genuine zero exit status, stdout `.git` followed by a newline, and empty stderr.
A caught Git error cannot turn into a passing observation. Any attempted
`git init`, other Git command, shell, or unrelated process remains refused.
This SDK repository check is reported separately from agent-tool execution.

## Genuine asyncio wakeups

The real service uses asynchronous callbacks and `asyncio.to_thread`. Its
[`BaseSelectorEventLoop`](https://github.com/python/cpython/blob/4061bc4c35f7c26f25264666d4ba083b93d2f6f9/Lib/asyncio/selector_events.py)
creates a Unix-domain socketpair and uses it for cross-thread wakeups. The new
guard allows one real pair owned by the one observed loop. It binds creation,
send, read and close observations to the pinned functions and actual objects.

The [`socket.socketpair`](https://github.com/python/cpython/blob/4061bc4c35f7c26f25264666d4ba083b93d2f6f9/Lib/socket.py)
implementation creates the native pair before wrapping the descriptors in
Python sockets. Because native pair creation has no corresponding Python audit
event here, the extension guards that actual primitive call as well as the two
wrapper-creation events. It preserves the genuine descriptors and results;
it does not fabricate a successful socketpair.

Only the exact loop write socket may send a single NUL byte from the reviewed
`_write_to_self` function. Only its paired read socket may receive through
`_read_from_self`, with the source's 4,096-byte buffer. Received data must contain
only those wakeup bytes. Arbitrary socketpairs, connections, listening, DNS,
socket endpoints and other transmission remain refused. Both descriptors and
the loop must be observed closed. These operations are local IPC, not an
application listener or model connection.

The original bounded urllib3 IPv6 create/bind/close check, filelock temporary
hard-link check and literal kernel boot-identity read remain separately recorded
baseline effects. The new allowance does not broaden them.

## Real service construction and its limits

The probe constructs the actual
[`ConversationService` dataclass](https://github.com/OpenHands/software-agent-sdk/blob/504a88cab0fb48ee5226238ad7b8f1d865fa84a8/openhands-agent-server/openhands/agent_server/conversation_service.py),
enters its async context, calls `start_conversation` once, obtains the actual
`EventService` and `LocalConversation`, and closes the service. There are no
synthetic application models, extracted function replacements or successful SDK
result stubs in this path.

This route intentionally does **not** call `ConversationService.get_instance`,
run the FastAPI lifespan, call an HTTP endpoint, or exercise session
authentication. Those paths additionally configure providers, broader services
and application startup effects. Successful service construction does not
qualify those unexecuted paths.

The new service uses a separate fresh conversation directory, one permitted
concurrent run, no webhooks, no browser, no credential bindings or MCP provider,
and no idle-eviction timer. `lease_ttl_seconds=0` is the source's explicit
single-instance mode; no lease is claimed, so lease acquisition, renewal and
recovery remain unqualified. The central renewal task still exists and must be
cancelled during service cleanup.

The owned settings file must be absent, and the real settings store must return
no saved settings. The real `PersistedSettings` default is checked for
`load_memory=False`. That default can construct a temporary LLM configuration
and metadata objects; it is not an inference request and does not replace the
explicit inline candidate's model. The final constructed agent is checked
separately. No saved settings are written to manufacture the expected policy.
The process telemetry sink must be the actual disabled sink; managed key-refresh
environment variables are omitted.

The request has `initial_message=None`, `autotitle=False`, no parent
conversation, no worktree operation, no explicit plugins or hooks, and no client
tools. The service therefore does not send a message or start an agent run. The
readback checks `AlwaysConfirm`, no security analyzer, eight configured
iterations per run, stuck detection, one terminal specification, the expected
Finish control, and the selected candidate LLM controls.

Readback also requires no active run or goal task, an empty event log, an agent
that is not ready, an uninitialized tool map, unloaded plugins and no constructed
hook processor. The four skill/memory flags and explicit skill/context-secret
values are observed as configured. They are **not** proof that first-message
ambient plugin, file-agent or skill discovery is safe or disabled in every
runtime path. Those lazy behaviors are not exercised here. Eight configured
iterations are not an observed cumulative request or token budget.

The service must create bounded JSON objects in `meta.json` and `base_state.json`
within its fresh owned directory. Their contents are not returned in the public
report. No previous saved profile, conversation, automation database, model or
credential store is mounted or inspected. Loaded model state remains
`NOT_QUERIED`.

## Cleanup, failure and remaining acceptance

The actual service exit must clear its maps, cancel its central task, release
its run executor and close the created `EventService` and `LocalConversation`.
The probe attempts service cleanup after a partial context-entry failure too;
partial failures cannot acquire final qualification flags.

The real loop must have no remaining application tasks. Async generators and
the default executor are shut down within the remaining cooperative budget,
observed executor threads must have joined, and the real `Runner.close()` must
close the loop and wakeup descriptors. These are explicit observed cleanup
steps, not a claim about all SDK threads or interpreter exit callbacks.

The probe then emits bounded JSON and uses `os._exit` so unobserved SDK or
interpreter callbacks cannot execute after the final report. Normal interpreter
and SDK shutdown remain unqualified. The host independently checks, stops if
necessary, removes and confirms absence of only its captured labelled container.
It also verifies public input preservation and removes its owned staging
directory after container cleanup. It retains recoverable inputs when cleanup
cannot be confirmed.

Reports contain fixed codes, bounded public frame locations, Boolean readbacks,
counts and provenance hashes. They do not include arbitrary SDK exception text,
raw process output, captured Python logs, persisted state contents or kernel
boot identifiers. Effect refusals remain latched if upstream code catches them.

A successful result advances the service-factory construction evidence only.
FastAPI lifespan, HTTP/session authentication, full tool initialization,
first-message behavior, compiled Canvas startup, live model identity and
inference, cumulative accounting, inference-time abort/model release and normal
SDK shutdown retain separate acceptance states. No result from this command
awards full SAT-B01, Gate 3, unattended operation or application activation.
