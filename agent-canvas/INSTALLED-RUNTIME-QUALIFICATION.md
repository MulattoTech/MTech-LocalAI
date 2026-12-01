# SAT-B01j — installed Python runtime qualification

This launcher performs a deliberate CPU-only qualification in a new, disposable
container. It uses the existing local image and the fixed B01i public candidate.
It does not start the Canvas application, publish a listener, connect a model,
send a task, or release application admission. **Admission remains BLOCKED.**

## Observed result — November 20, 2026

The [native receipt](installed-runtime-qualification-20261120.json) records
`DIRECT_CONVERSATION_QUALIFIED` in **19.953 seconds** using CPython 3.13.15 and
installed SDK/server/tools version 1.62.0. All 67 source/metadata pins matched.
Real request validation, launch resolution, Agent construction and direct
empty-conversation construction/explicit close passed. Both import capability
checks returned true and cleaned up; the report records zero unexpected guard
denials, subprocess attempts, model requests or SDK tool executions. The host
confirmed removal of the exact test container and its owned input directory.

Full server creation was not run because of the pinned Git/workspace prerequisite
described below. Lazy tool initialization, first-message behavior, inference and
normal SDK/interpreter shutdown remain unqualified. The
[engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-INSTALLED-RUNTIME.md)
records the failed attempts, repairs, independent tests and preservation checks.

## Components

- [Host lifecycle and boundary verifier](../satelligence/installed_runtime.py)
- [Installed Python probe](../satelligence/installed_runtime_probe.py)
- [Pinned source and metadata contract](../satelligence/installed-runtime-contract.json)
- [Independent lifecycle tests](../satelligence/test_installed_runtime.py)
- [Notices for copied dependency test helpers](../satelligence/INSTALLED-RUNTIME-REFERENCE-LICENSES.txt)
- [Fixed candidate](offline-pilot-candidate-20261120.json)
- [Prior reference-function qualification](OFFLINE-PILOT-BUILDER.md)

The important change from B01i is that this probe imports the installed packages
and exercises their real models and constructors. B01i's source excerpts and
synthetic application models remain separate historical evidence. Each observed
stage receives its own result; successful input validation does not establish
that the complete server or a fully initialized agent is ready.

## Explicit invocation

From the dedicated native checkout, with the already available local Docker
engine and Python:

```powershell
python -B satelligence/installed_runtime.py --json
```

This command creates and starts one owned test container. It is not a status-only
command. It uses no existing deployment container, Compose project or state
volume, and never pulls an image or installs a package. Its CLI accepts no image,
endpoint, path, command, environment or application-payload overrides. Rejected
arguments produce a fixed error without reflecting their values.

Exit zero means the host obtained a valid staged report and confirmed container
cleanup. That report can still have `qualification_result: CONSTRUCTION_BLOCKED`.
Inspect `qualification_result`, the individual stages and qualification flags;
exit zero alone does not establish successful SDK construction or admission.

The qualification budget is 120 seconds by default, with a separate 30-second
cleanup reserve. Process creation, cancellation and operating-system scheduling
can add overhead; these are observed deadlines rather than a hard whole-command
wall-clock guarantee. The Python API accepts a bounded 30–180 second budget.

## Installed identity

The image is fixed to
`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`.
The source contract ties explicitly reviewed full SDK/server files to upstream
commit `504a88cab0fb48ee5226238ad7b8f1d865fa84a8`, with original Git blob, byte
count and SHA-256 evidence. Package metadata is checked independently.

The executable route is explicit:

```text
/usr/bin/env -i <fixed environment>
  /usr/local/bin/python3.13 -I -S -B /opt/pilot/installed_runtime_probe.py --json
```

The probe adds the fixed installed site-packages location after its standard
library setup. Site startup files and inherited Python paths are not used.
An empty, owned bytecode-cache prefix prevents an existing cache from replacing
the source being compared; `-B` also prevents new bytecode writes.
The runtime report records observed interpreter/package/module provenance.
Source pins and observed file manifests do not constitute a complete operating
system, native-library or supply-chain trust attestation.

The default Canvas entrypoint and compiled agent-server executable are not the
tested route. Evidence about the explicit installed Python route must not be
renamed as qualification of those binaries or the existing Canvas deployment.

## Actual container boundaries

The host checks the `desktop-linux` context's endpoint, then uses that exact
endpoint with an owned empty Docker client configuration. This prevents the
normal client proxy configuration from being applied to the test. Image
environment values are cleared, and `env -i` establishes the reviewed process
environment before any SDK import.

The container is created first and inspected before it can start. Required
controls include:

| Boundary | Fixed requirement |
|---|---|
| User | Numeric UID/GID `10001:10001` |
| Networking | `none`; no published ports, extra hosts, links or relay network |
| Privileges | All capabilities dropped; no new privileges; no added devices or GPU request |
| Root filesystem | Read-only |
| Host inputs | Only the owned public probe/configuration directory and four-file corpus, both read-only |
| Existing state | No inherited home, profile, conversation, model or Docker-socket mount |
| Temporary state | Fresh bounded tmpfs mounts; private children created by the test user |
| Resources | 2 CPUs, 4 GiB RAM, no additional swap allowance, 256 PIDs |
| Restarts/health checks | Disabled |
| Output | Bounded process streams and bounded Docker log rotation |

Both image-declared volume destinations are explicitly covered by temporary
mounts. Any additional volume or mount invalidates the pre-start check. The
running probe independently observes its process and filesystem boundaries;
configuration alone is not substituted for that readback.

Installer-created hardlinks in public image files are accepted only beneath the
fixed Python image root after the running mount namespace has been observed.
The longest matching mount must be read-only. Exact source hashes, size bounds,
ordinary-file checks and stable file/handle identities remain required. Copied
inputs and task-corpus members retain their single-link requirement.

Docker's `none` network provides only the loopback interface. The in-process
guard additionally records prohibited operations and keeps a refusal latched
even when an upstream function catches its exception. Internal Python guards
are diagnostic controls; the container supplies the outer tested boundary.
See Docker's [none network documentation](https://docs.docker.com/engine/network/drivers/none/)
and [container creation controls](https://docs.docker.com/reference/cli/docker/container/create/).

The source-bound urllib3 import check has one specific allowance: it may create
one IPv6 stream socket, attempt a bind to numeric `::1` on port zero, and close
that exact socket. The guard preserves the real kernel result, including a false
capability result when IPv6 is unavailable. It verifies the helper source, stage,
caller and socket identity, records attempt counts, and closes the allowance
before the next stage. Connections, listening, DNS and transmission remain
forbidden. This local capability bind is reported separately from application
listeners and outbound connections.

The pinned filelock import also reads the single public kernel path
`/proc/sys/kernel/random/boot_id` for its internal lock-owner identity. The
allowance is read-only and does not include adjacent kernel files or arbitrary
process paths. The boot identifier, its derived value and a hash of that value
are not emitted in the public report. This allowance does not qualify lock
recovery, process signalling or later lock-owner inspection.

A second filelock import helper checks hard-link support. It may create one
fresh private temporary directory directly under `/pilot/tmp`, touch an empty
`probe-source`, and attempt one link to its absent sibling `probe-link`. The
guard checks the exact pinned helper/frame, ordinary source identity and owner,
parent permissions, names, device and directory-FD restrictions. It leaves the
original `os.link` function intact and preserves the helper's genuine success
or unsupported-operation result. The temporary directory must be absent before
the helper can qualify. No other hard link or symlink is permitted by this
exception; copied inputs and task files still require a single link.

## Scope of construction

The probe separates installed imports, full request/settings validation, launch
resolution/finalization, real agent construction, and direct no-message
conversation construction. It records explicit effective-policy observations.
It never calls the model, sends a message, runs an agent turn or executes an SDK
tool to obtain a passing construction result.

The server path has an additional concrete requirement: its pinned
`EventService.start` calls `_ensure_workspace_is_git_repo`, which can invoke
`git init` for a directory without `.git`. The B01i corpus intentionally has no
Git repository and is read-only. Full server construction therefore requires a
separately reviewed compatible route; a caught Git refusal does not qualify it.

Lazy tool initialization, full server persistence/notification behavior, fresh
session authentication, effective live policy, cumulative inference accounting,
model identity and inference-time abort/cleanup remain separate gates unless
specifically established by a later observed test. The fixed synthetic fixture
identity must never be submitted to an application endpoint.

## Cleanup and evidence

Every container operation is tied to a captured ID, an exact owned name and two
run labels. On a timeout, overflow or failure, terminating a Docker client is
not treated as terminating its container. The host inspects and, when necessary,
kills that exact owned container, verifies its stopped state, removes it, and
confirms absence. It never stops or removes an unrelated container.

If cleanup cannot be confirmed, the run fails and its owned input directory is
retained for recovery. A successful earlier SDK stage cannot override a cleanup
failure. Rejected metadata, SDK exception text, private environment values and
arbitrary package output are not copied into public errors.

The direct conversation must explicitly close before it can qualify. The
one-shot probe then emits its report and uses `os._exit` to avoid unobserved SDK
or interpreter exit callbacks after reporting. Normal interpreter/SDK shutdown
is therefore not qualified. Exact container termination and removal remain the
host's responsibility even when the probe fails or exceeds its deadline.

The native results and source identities are recorded in the engineering
checkpoint and [acceptance entry](../satelligence/acceptance-summary.json).
Local fixtures and hosted CI retain separate statuses. No construction result
awards full SAT-B01, Gate 3 or unattended-operation acceptance.
