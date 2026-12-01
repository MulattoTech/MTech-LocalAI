# Satelligence bounded controller foundation

This is a standard-library Python host supervisor for one isolated OpenHands Canvas worker. It uses the supported conversation REST API and Canvas's persisted conversation UUID. It stores the authoritative task queue, verified Git checkpoints, command results and observed events in an independent host SQLite database. It does not execute model-generated commands on Windows.

## Scope and verification

The supervisor addresses the model worker `satelligence-worker`, its Canvas endpoint `http://127.0.0.1:18331`, and its workspace `/projects/MTerm-CLI`. For final validation it creates one ephemeral `satelligence-verifier-<task-id>` container whose exact ID and unpredictable ownership label are recorded before it is used. Its fixed local inference route is `http://10.254.250.2:8080/v1`, through the separate restricted relay. Infrastructure changes to these constants require review and fresh isolation verification.

The automated suite includes a local fake HTTP server, separate-process queue persistence, saved-conversation resumption, ambiguous POST readback, local commit reconciliation, and failure paths. Run it with:

```powershell
python -B -m unittest discover -v -p 'test_*.py'
```

These tests establish controller behavior against controlled fixtures. They do not establish live Qwen reliability, actual Windows reboot recovery, host auto-start, or a verified sandbox. Those require deployment evidence. No Windows startup task is installed by this component.

The previous checkpoint dated 2026-11-15 UTC recorded 122 passing tests on Windows and Linux: 55 original controller, 26 action-parser, 34 progress and 7 qualification-harness cases. The harness includes an actual child-process kill and restart against SQLite. That checkpoint's separate live qualification crossed two real condensations and reached FINISHED after recorded development corrections; the smaller coding task remained blocked. See [the historical acceptance and failures](../PROGRESS-RECOVERY-2026-11-15.md).

The 2026-11-16 UTC repair adds independent contract-checker and progress-integration regressions, including executable Node reference and negative controls. See [the contract-gate recovery record](../CONTRACT-GATE-RECOVERY-2026-11-16.md) for the current commands, counts and limitations. These Node controls execute deterministic fixtures; they are not Qwen/OpenHands qualification. The Windows LM Studio endpoint refused connections during this repair, so no new task or model worker was started. Deterministic success does not establish coding readiness.

## Host deployment

Keep these files in the private MTech-LocalAI configuration repository. Put authoritative state, the signing key and sandbox attestations in a separate host directory that is not mounted into the worker. The worker receives only its dedicated task clone and a dedicated persistent OpenHands state volume. Python and Docker CLI must be available on the host.

The expected worker profile uses Chat Completions, native tools, context metadata 24576, output limit 4096, one tool at a time, only terminal and file editor, and the verified proactive condenser. The supervisor refuses a changed API mode, context/output limit or inference route instead of silently rewriting that configuration. Settings must be established and tested by the deployment procedure first.

The worker API key is read directly with a fixed `docker exec --user openhands` command from the isolated worker's Canvas key file. The key stays in memory and is not logged. Canvas requests use the required `X-Session-API-Key` header, disable proxy environment use and refuse redirects. The separate ingress forwards this session header.

Canvas settings responses redact LLM API keys. When constructing a new conversation, the controller therefore restores the public `local-llm` placeholder for the primary and any explicitly configured condenser LLM, after checking that each uses `openai/mtech-local` at the exact isolated relay URL. This is a non-secret required by the OpenAI-compatible client, not an external account credential. An inherited condenser LLM remains inherited; other models or destinations block creation.

## Queue, status and supervised execution

The historical `first-task.example.json` and `next-task.draft.json` are records of tasks that have already been attempted. Do not enqueue or rerun their IDs. The exhausted `npm12-bootstrap-v1` and subsequent `npm-metadata-helper-v1` are blocked, and their complete histories and relay records must remain intact. The current recovery scope also prohibits releasing the same helper objective under a replacement ID or lightly rephrased specification. After the required live recovery gates pass, any new coding task must be genuinely different in behavior and scope, with a separately reviewed supported contract, explicit progress plan, fresh source receipt and its own finite budget. If that task needs a new plan kind, implement and test the narrow extension before queueing it. The contract-gate repair does not release a task or authorize rewriting either failed task.

From this directory:

```powershell
python .\satelligence_controller.py --state C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\controller\state status
```

`status` opens an **existing** `tasks.sqlite3` read-only. It does not create a
state directory, initialize or migrate a database, acquire the controller's
ownership lock, contact Docker/Canvas, or resume a task. It can inspect saved
state while the worker is stopped or the controller is running. The JSON array
retains task insertion order and the existing summary fields: `status`, `branch`,
`head`, `commit`, `conversation_id`, `usage_total`, `last_error`, `id`, and the
number of `attempts`. Optional absent fields remain `null`; a valid empty queue
returns `[]` with exit 0.

Missing state, an unreadable/corrupt database or unexpected task schema, and an
invalid stored task record return exit 2 with a bounded JSON error on stderr
(`status_missing`, `status_database`, or `status_record`). No partial summary is
printed, and status does not repair those failures. Check the selected state
directory and inspect preserved evidence before taking a separate recovery action.

The query uses normal SQLite snapshot isolation, including committed WAL data;
an uncommitted writer transaction is excluded. Task rows, schema, histories and
budgets are not changed. SQLite may maintain WAL/SHM coordination files while
reading a live database, so this is not a promise that every sidecar byte remains
unchanged. Do not substitute an `immutable` connection or copy only the main
database file to obtain live status: either can omit committed WAL records.
Run the focused non-inference regressions with `python -B -m unittest -v test_status`.

All newly created conversations use `AlwaysConfirm`. Without an explicit progress plan, a pending action produces durable `blocked_approval` state and requires supervised review. An unattended task without a supported reviewed progress plan is refused. With a plan, the host can automatically approve only the exact pending batch admitted by the next milestone after revalidating the sandbox, task identity, files and budget. This does not grant host execution.

Each task has one to three explicitly authored strategies. Strategies must be materially different approaches reviewed by the host operator; unique names alone cannot establish semantic difference. The program does not manufacture alternative prompts to spend another attempt. One strategy in the example means a failed implementation stops for review.

Task JSON cannot provide arbitrary command strings. After stopping the model worker, the program runs this fixed validator registry in its separate verifier:

| Validator | Fixed command inside verifier | Maximum command time |
|---|---|---:|
| `diff_check` | `git diff --cached --check` | 30s |
| `orchestration` | `node --test --test-concurrency=1 tests/orchestration.test.mjs tests/npm-runtime.test.mjs` | 90s |
| `typecheck` | `npm run typecheck` | 180s |
| `roadmap_check` | `node scripts/roadmap.mjs --check` | 60s |
| `build` | `npm run build` | 360s |
| `npm_metadata_contract` | Fixed embedded Node oracle for the flat npm metadata contract; never a task-supplied program | 30s |

The shorter remaining task deadline always wins. These validators execute only within the isolated verifier, with network access disabled. Standard output and error are streamed into separate buffers capped at 1 MiB each; the program does not collect unlimited output and truncate it afterward. Output overflow or timeout is an uncertain command outcome because terminating Docker CLI does not prove its in-container process stopped. The supervisor stops and removes its owned verifier and never replays the command automatically. Build/test baselines must be established separately so pre-existing failures can be distinguished from task regressions.

## Unattended gate

`--unattended` is accepted only with all of the following:

- A host-only HMAC key of at least 32 bytes.
- An externally signed sandbox attestation based on actual runtime and negative-access probes.
- An independently enforced relay budget state file whose run ID and request/time/output caps match the task.
- A live Docker inspection matching the worker identity and security fingerprint in the attestation.
- Authoritative state and proof/key paths outside the worker's mounts.
- An explicit supported `progress` plan with reviewed source hashes and the required prerequisite qualification.

`AlwaysConfirm` remains enabled on the bounded conversation. The trusted host admission layer handles routine approved work; the model cannot approve its own actions. A boolean option or a Compose file alone is insufficient. The external verifier must prove filesystem scope, absence of Docker socket/privileged execution/host secrets, production inaccessibility, restricted network reachability, resource controls and relay allowlisting with actual probes.

Inspect the current fingerprint for the separate trusted verifier:

```powershell
python .\satelligence_controller.py --state C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\controller\state fingerprint
```

The attestation envelope is:

```json
{
  "version": 1,
  "observed_at": "UTC timestamp with timezone",
  "expires_at": "UTC timestamp with timezone",
  "worker_id": "exact Docker container ID",
  "worker_fingerprint": "digest returned by fingerprint",
  "checks": {
    "workspace_scope": true,
    "no_docker_socket": true,
    "unprivileged": true,
    "no_host_secrets": true,
    "production_unreachable": true,
    "network_restricted": true,
    "resource_limits": true,
    "model_command_isolation": true,
    "relay_allowlist": true,
    "state_outside_worker": true
  },
  "signature": "HMAC-SHA256 hex over canonical payload excluding this field"
}
```

Canonicalization is the module's `canonical()` function: sorted keys, compact separators and ASCII JSON encoding. The verifier signs only after retaining the supporting probe evidence outside the worker. The first use must be within five minutes of observation; expiry must be at most one hour after observation. Every polling iteration rechecks live Docker identity/configuration. Restarting or recreating infrastructure requires fresh independent verification when its identity/fingerprint changes.

An invocation for an already reviewed, nonterminal task uses its original ID and existing relay record. Replace these placeholders only from the stored task specification; neither blocked coding ID is eligible:

```powershell
python .\satelligence_controller.py --state '<existing-host-state>' run '<reviewed-nonterminal-task-id>' --unattended --attestation '<fresh-proof.json>' --attestation-key '<host-only-key>' --relay-state '<existing-task-relay-state.json>'
```

The controller does not generate its own passing attestation. Signature validation authenticates the trusted external verifier; it does not replace the verifier's probes.

## Durable progress and action admission

Version 1 supports the read-only `inspection_probe`, the narrowly scoped `npm_metadata_helper`, and the fixed `gate3_env_pilot` plan. The later pilot is documented in [the Gate 3 verifier recovery record](../GATE3-VERIFIER-RECOVERY-2026-11-16.md); its blocked task remains immutable. A supported plan kind does not authorize replaying a failed task. The task contains a root-reviewed base revision, file hashes and bounded policy summary. Its authoritative SQLite `progress_state` records inspected ranges, original content, expected hashes, ordered receipts, action/observation IDs, approval decisions, conversation generations and condensation links. Model prose cannot mark a milestone complete.

The retained helper plan's sequence is fixed: inspect source/tests once, append and quarantine proposed tests, record independent host `contract_review`, observe RED, append the helper, observe GREEN on the same tests, create exact metadata and prepend the handoff, execute the exact roadmap sequence, then finish. Each stage verifies real observations and file bytes before admitting the next one. The historical failure showed why the separate review is necessary: a missing export made contradictory tests fail in RED without exposing their invalid expectations. The later frozen-candidate `npm_metadata_contract` oracle remains an additional implementation check before a commit; it does not replace the earlier test-contract gate.

### Independent generated-test contract gate

`contract_gate.py` is a host-owned checker outside the worker workspace. It accepts canonical JSON fixture data embedded in an exact reviewed JavaScript scaffold. The worker may propose fixture inputs and expected outcomes, but it cannot replace the scaffold, edit the host contract, supply a checker command, or approve its own proposal. Arbitrary JavaScript remains quarantined. The checker evaluates data in Python without executing the proposed JavaScript.

The reviewed `npm-metadata-flat-stable-v1` contract accepts a non-array object with its own `name: 'npm'` and string `version` fields. The complete stable ASCII `major.minor.patch` components must have no leading zeros except literal zero, whitespace, suffixes or unsafe integers. Unrelated own package-metadata fields are permitted. Required fixtures include the known npm 11/12 examples, zero, the safe-integer boundary in each component, and structural, malformed-version, inheritance and error-disclosure negatives. Every declared return or rejection is compared with the host's reference semantics. Equivalent fixtures cannot carry contradictory outcomes or inflate coverage. Duplicate JSON keys, unsupported values, missing coverage and changes to the scaffold are rejected. Proposals are bounded to 24 KiB and 64 cases, with bounded nesting and strings.

The `test_edit` receipt records only that the permitted append occurred. It preserves the original tests as an exact byte prefix and stores the proposal as `quarantined`; it grants no test-execution permission. The next phase is `contract_review`, during which no worker tool is admitted. `Store.review_test_proposal()` commits the host decision and `independent_test_contract_review` journal entry in a separate SQLite transaction. Acceptance creates a contract-review receipt; rejection remains durable before the task stops. A failed transaction restores the in-memory checkpoint, so an interrupted review cannot turn a quarantined proposal into an accepted one.

The release plan identifies the host contract and checker digest. Initialization binds the complete task specification, including scope and budgets, to a digest. The review links that specification and source baseline SHA to the exact implementation, original test, complete proposed test, appended proposal, fixture, contract and checker hashes, plus the original edit receipt. Later admission and completion checks revalidate this binding. A changed specification, checker, baseline or accepted test artifact invalidates the approval. These are host-state integrity checks; they do not let model-authored evidence authorize a stage or migrate an old failed task into the new contract.

The focused TAP command must report these four test names in this order:

| Test | Role |
|---|---|
| `npm resolver recognizes Windows adjacent and Unix lib installation layouts` | Preserved original control |
| `npm resolver gives actionable absence and respects an explicit existing npm_execpath` | Preserved original control |
| `npmMajorFromMetadata contract valid fixtures` | Reviewed positive fixtures |
| `npmMajorFromMetadata contract invalid fixtures` | Reviewed negative fixtures |

RED requires exit 1, exactly four tests, both original controls passing and both new tests failing: two passes, two failures, and zero skipped, cancelled or todo tests. Each new failure must be the scaffold's `SATELLIGENCE_EXPECTED_MISSING_NPM_METADATA_HELPER` existence assertion, reporting expected `function` and actual `undefined`; an import, syntax, environment or unrelated assertion failure cannot satisfy it. Implementation bytes must still equal the baseline. GREEN requires exit 0, the same four names, four passes and zero failures/skips/cancellations/todos, unchanged accepted test bytes, and an actual implementation change. Both receipts retain the command, exit code, counts, output digest and linked real action/observation IDs.

The deterministic regressions independently execute the accepted scaffold against a correct Node reference, a missing implementation, the exact historical failed suite, and incorrect implementations covering nested metadata, constant results, permissive acceptance, inheritance, leading zeros and error leakage. These controls check the checker and scaffold; they are not automatically executed for every proposal and do not constitute a live Qwen run. The gate validates this finite supported data contract, not arbitrary JavaScript semantics or all possible implementations. Independent diff review, relevant regressions, frozen-candidate verification and a normal live handoff remain required.

`progress_actions.py` parses only a finite command grammar. Equivalent bounded `cat`, `head`, single-file `sed`, and `file_editor view` operations are compared using path, source hash and observed line coverage. Unsupported shell syntax, arbitrary commands, substitution, pipes, redirects, interactive input, reset/undo and out-of-stage edits stop the task. This is not a general semantic analyzer; unsupported forms are refused rather than guessed equivalent.

Completed reads are rejected before execution. One rejected equivalent-read batch can receive a compact checkpoint; a subsequent proposal stops with `blocked_progress_repeated`. One final-stage extra-work batch may similarly be refused before requiring a final response. Those counters survive interruption, condensation and another reviewed strategy. Primary generations are counted durably per conversation because the installed SDK's `max_iteration_per_run` restarts on every confirmation. Global generation history, relay reservations, observed tokens and the original task deadline remain cumulative.

The installed confirmation endpoint approves all unmatched actions, with no action-ID parameter. The controller therefore persists its decision first and checks the exact pending batch again immediately before dispatch. It reconciles observations and its feedback markers before resuming; an ambiguous mutation is never blindly replayed. Events are stored idempotently, and receipt advancement, task state and journal entries are committed atomically. A failed transaction restores the in-memory checkpoint. Earlier-conversation condensation links remain historical evidence when a later conversation is examined.

The completion check requires genuine tool work and a normal FINISHED handoff after the last action, every required receipt, and current matching bytes. Finish/Think can bypass SDK confirmation, so their presence alone cannot advance a coding milestone. Progress is rechecked after the exact worker is stopped, before the existing frozen-candidate verifier can stage or commit.

`qualify_progress.py` is a host qualification harness. It launches only its reviewed sibling controller, kills its own child after a durable receipt, and resumes the same invocation once. It refuses the exhausted original task, refuses an existing evidence directory, preserves original-task/relay hashes and checks the same UUID, attempt, deadline and receipt prefix. It never queues tasks, changes the database, operates Docker or resets budgets. Use only a separately reviewed new inspection probe; the completed live probe is historical evidence, not a recurring run target.

## Boundaries, budgets and safe stops

The OS advisory lock prevents two supervisors from owning the same state directory. SQLite uses full synchronization and keeps a durable task queue, event table and command/checkpoint journal. Completed tasks return their saved result without starting or inspecting a worker again, after any recorded verifier cleanup has been reconciled. The model worker's only permitted persistent mounts are the workspace bind and the separate OpenHands state volume. Docker-reported tmpfs mounts are allowed only at `/projects`, `/tmp`, `/home/openhands/.cache`, and `/home/openhands/.config`, with no host source. The `/projects` tmpfs uses an explicit mount entry to override the image's otherwise automatic anonymous parent volume. The security fingerprint includes both `HostConfig.Tmpfs` and `HostConfig.Mounts`.

Each task is bounded by at most 8 primary generations per attempt, at most 3 explicit strategies, at most 2 identical failing outcomes, a persisted wall deadline, and configured observed request/token budgets. Actual `default` and `condenser` usage are both counted; reasoning tokens are not double-counted on top of completion tokens. The repeat guard can stop before all nominal attempts are consumed; unused attempts do not authorize overriding that stop.

A host-side disk watchdog checks free space on the exact workspace bind at every poll and between verification operations, requiring at least 8 GiB free. It measures workspace file size at startup and once per minute, with a 2 GiB ceiling. It does not follow symlinks or junctions beyond the bind. Inspection has its own bounded time/file-count limit; an incomplete measurement blocks operation. Docker Desktop's exact `/run/desktop/mnt/host/<drive>/...` form is narrowly translated to the corresponding Windows drive path for these checks and for private-state containment. **This is a watchdog, not a hard disk quota.** Writes can overshoot between scans; container filesystem or host storage quotas would be needed to prevent that entirely. Memory, CPU and process ceilings remain independently enforced by the container configuration and external sandbox verification.

**Budget limit:** the relay enforces request admission, per-response output cap and elapsed run time independently. The controller's total-token budget is measured from completed Canvas usage records. An already-running request can exceed that observed token threshold before polling can pause it. This foundation does not claim an exact pre-admission total-token quota. The separate relay protects the hard request/time/output bounds, including hidden condenser or retry calls. Neither budget is reset merely by restarting the controller.

Repeated empty/reasoning-only responses, malformed tools, repeated action/outcome pairs, nonzero terminal exits, unknown statuses, missing metrics, changed Git HEAD, out-of-scope changes and failed validators become durable blocked states. An ordinary single failing tool can be followed by a successful recovery; `exit_code` is checked independently because Canvas can report a nonzero terminal exit with `is_error=false`.

Terminal conversation failures use the latest `ConversationErrorEvent` code and a sanitized, bounded detail in their retry signature. Distinct causes therefore remain distinct; two generic `error` execution states alone do not prove an identical failure. Error details stored by the supervisor redact credential fields and URLs and retain a hash/length for evidence linkage. Existing failure classifications are not silently rewritten by a code update; an operator correction requires a journaled amendment that preserves the original attempts, evidence and execution budgets.

On a hard stop the supervisor requests pause and checks the observed execution state. If pause cannot be confirmed, it may issue a fixed `docker stop` only for the same recorded dedicated worker ID. A validator timeout or resource/budget exhaustion always invokes that same verified container stop, even if Canvas reports FINISHED: independent in-container commands and child processes can outlive the conversation. It refuses to stop a replacement container or any production service. Unconfirmed cessation remains explicit in the task record.

## Git and recovery

The initial checkout must be clean. The controller creates `satelligence/<task-id>`, records the initial HEAD and all original local branch refs, and requires those checkpoints throughout model execution. It detects mutation or deletion of `main` even when the currently checked-out development branch's HEAD is unchanged. The model is instructed not to commit; the host verifier owns commits. Changes outside exact declared file paths block completion.

After a genuine final handoff following the last tool work, the controller stops the exact model worker and verifies that it is no longer running. This terminates model-owned terminals and background writers before validation. The model worker remains stopped for the rest of the task.

The verifier uses the same immutable image ID and sole task-checkout bind. It starts a fixed bounded Python sleep process, with no Canvas or OpenHands startup, no network, no host or OpenHands credential mounts, the unprivileged `openhands` user, all capabilities dropped, no-new-privileges, a read-only root, 4 GiB memory, 2 CPUs, 256 processes and bounded temporary filesystems. Its live identity, labels, image, mounts and resource controls are checked after creation. The controller refuses a name collision instead of replacing another container.

Inside that quiesced environment, the controller rejects unexpected executable Git hooks, filters, includes, filesystem monitors and credential helpers. It stages the exact allowed changes and records the candidate tree **before** running validators. The index tree, working-tree bytes, untracked files, owned HEAD and protected refs are rechecked after every validator and immediately before commit. A passing candidate is committed locally with its durable parent/tree/message journal. The final commit must match the tested tree, and the workspace must be clean.

The verifier is stopped and removed in a `finally` cleanup guarded by its exact ownership label and ID. The model worker is not automatically restarted. A crash during verification is handled by cleaning only that recorded verifier and returning a durable blocked state for explicit reconciliation; the controller does not blindly create another verifier or repeat an uncertain commit. A completed commit/checkpoint can be returned without replay after cleanup. An interrupted pre-checkpoint commit preserves its candidate/tree/parent journal and blocks for inspection.

To recover after ordinary controller process interruption, rerun the same `run` command with the same state directory and task ID. It reads the saved UUID and checks the live conversation before acting. A running conversation is observed without a duplicate run request. Deliberately rerunning a task in `blocked_paused` state resumes its known paused UUID through Canvas's supported `/run` endpoint, with the original deadline and budgets unchanged. An interrupted `retry_ready` transition starts the next explicitly queued strategy instead of replaying the old failed conversation. A lost create response is reconciled by GET of the UUID saved before POST; an unobservable creation is never blindly repeated. Budget/resource/uncertain-mutation and interrupted-verification blocks remain stopped for explicit reconciliation rather than being reset by this recovery path.

For progress-gated tasks, these guarantees also cover admission of completed inspections recognized by the finite grammar: Qwen can propose a duplicate, but the host refuses it before execution. This was observed live. A completed or terminally blocked task returns its stored result without starting a worker or erasing its last error. An operator reconciliation is a separate evidence-backed amendment that must preserve before-images, attempts, counters and the original deadline; there is no general automatic repair/reset command.

Host evidence reads are capped at 2 MiB even if a file grows after the size check, and existing symlinks/junctions are rejected. Path checking and opening are separate operations; resistance to hostile concurrent path replacement is not established. The deployment remains a cooperative bounded pilot. Actual Windows isolation probes do not establish a general adversarial filesystem guarantee.

There is no automatic push, merge, deployment, task-budget reset, dirty-work discard, branch reset or production modification. Local commits remain reviewable. Passing deterministic tests does not replace independent review of the diff, particularly when the task is allowed to edit tests. Full Windows restart acceptance and automatic host startup remain separate deployment milestones until actually exercised.

## Primary interfaces

- [OpenHands conversation persistence](https://docs.openhands.dev/sdk/guides/convo-persistence)
- [OpenHands pause and resume](https://docs.openhands.dev/sdk/guides/convo-pause-and-resume)
- [OpenHands security and confirmation limitations](https://docs.openhands.dev/sdk/guides/security)
- [SDK v1.62.0 request model](https://github.com/OpenHands/software-agent-sdk/blob/v1.62.0/openhands-sdk/openhands/sdk/conversation/request.py)

The controller deliberately enforces its own retry/budget rules: SDK v1.62.0's server request model does not forward the configurable local stuck-detector thresholds, so remote configuration alone cannot prove the requested retry cap.
