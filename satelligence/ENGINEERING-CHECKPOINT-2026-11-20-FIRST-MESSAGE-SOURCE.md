# SAT-B01m, slice 1 — exact installed-source first-message preflight

## Outcome

**The source-only preflight is implemented and tested. The effective initialized tool map and first-message runtime remain UNQUALIFIED; application admission stays BLOCKED.** This is a bounded prerequisite to, not acceptance of, the next real SDK/tool-loading trial. No first user message was submitted, no tool was initialized or executed, no installed application was imported by the checker, and no model request was attempted.

The prior SAT-B01l application/authentication milestone remains [draft PR #16](https://github.com/MulattoTech/MTech-LocalAI/pull/16) at `9cddd29b7904958ceaa4393925698e6af589d12e`. This slice starts from that exact parent in its own isolated Windows worktree:
`C:\Tools\Dev\MTech-LocalAI-FirstMessage-20261120` on `satelligence/first-message-preflight-20261120`.

The [public fixed-field review](../agent-canvas/first-message-source-preflight-20261120.json) is 3,393 bytes with SHA-256 `61dcc2bc9897c108d568530a69c4045d57523fdb373dc7870684d10a5189adfc`. The [source contract](first-message-source-contract-20261120.json) is SHA-256 `f61efc62c4643c4e778b7f950afbecfd30219301e0855a882362cd4f8cfda584`. The [operator guide](../agent-canvas/FIRST-MESSAGE-SOURCE-PREFLIGHT.md) explains how to prepare the ignored source snapshots and rerun the safe check.

## Fixed source evidence

Eight exact public-source files were copied by `docker cp` from an owned, **created but never started** source-only container using the existing pinned image:
`sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1`.

The source-only container was removed after all eight copies. Its name was distinct from all existing Satelligence containers. No existing volume, private state, network listener or live SDK process was accessed. The 8 snapshots are retained only under ignored `.state/b01m-source-inspection`, not committed. The public contract records exact size, SHA-256, installed path and reviewed parent for each file; all 8 source fingerprints also match the previously published source contracts. No source bodies are published or reconstructed from private data.

Files covered: the OpenHands SDK agent, agent base, local conversation, tool registry, default tools and built-ins, plus the installed agent-server event and conversation services. The source is from the pinned installed image, not a statement about future package versions or the compiled Canvas binary.

`first_message_preflight.py` reads only that fixed, single-link, regular-file set. It checks its own exact-hash JSON contract and the complete eight-file manifest, uses bounded reads with before/open/after identity checks, verifies every size/hash, parses the code without importing it, and checks named AST methods and structural call ordering. It rejects missing, added, changed, symlinked or hardlinked source snapshots and unsafe or unknown CLI arguments. Source and private input text are not emitted; output is limited to fixed roles, hashes, public line positions and blocked/readiness flags.

## Verified call-path findings

The matched installed source establishes **why `send_message(run=False)` is not a no-effects qualification route**:

1. Regular `LocalConversation.send_message` calls `_should_initialize_agent_on_send_message`, which returns true for a non-ACP agent, and invokes `_ensure_agent_ready` **before** persisting the user `MessageEvent`.
2. `_ensure_agent_ready` calls `_ensure_plugins_loaded` and `_register_file_based_agents` before `agent._initialize`. The plugin path can discover enabled installed/user/project plugins, project skills and stored memory; it can build hook callbacks and execute session-start hooks, subject to the actual runtime configuration. File-agent registration reads project/user agent definitions.
3. `AgentBase._initialize` resolves configured tools via `ThreadPoolExecutor`, creates the selected default tools, and may automatically attach `InvokeSkillTool` or `VisionInspectTool` depending on available context and vision profiles. Default built-ins are not filtered by `filter_tools_regex`. Dynamic MCP tools may be added after base initialization. Source configuration alone cannot certify the final effective tool map.
4. `EventService.send_message` delegates to `LocalConversation.send_message` before checking its `run` flag. With `run=True`, the installed service can schedule an agent run; `ConversationService._launch_prepared_conversation` sends a nonempty initial message and then calls `event_service.run`. The subsequent `LocalConversation._run` path can reach `agent.step` (an inference/tool-execution boundary).

These are **source-structure findings**, not executed traces or effective tool permissions. Their practical consequence is that even a queued-but-not-run first message needs real ambient-resource and tool-construction guards; a `run=True` path additionally needs finite cumulative inference accounting, per-action approvals and reliable abort/cleanup before activation.

The preflight itself recorded seven fixed verification stages. All seven passed. It always returns `actual_tool_map_qualified=false`, `first_message_runtime_qualified=false`, `model_requests=0`, `gate_3_qualified=false`, `runtime_admission=BLOCKED` and `ready_for_unattended_coding=false`. Its exit zero means the **source review** passed, not that the runtime is safe to run.

## Regression validation

The final independently captured receipt remains ignored in `.state/b01m-validation/final-validation.json`, SHA-256 `16e0d6287baec8dd3377ee4a046dade49191d59f4221c4a8b12958cf70438821`.

| Environment | Actual result |
|---|---|
| Windows focused tests | 22 executed; 21 passed, one real-symlink privilege skip |
| Windows full offline suite | 478 executed; 464 passed, 14 platform-specific skips; zero failures/errors |
| Linux full offline suite | 478/478 passed, no skips/failures/errors |
| Python AST parsing | 68 source/test files parsed |
| Exact source verification | 8/8 public installed snapshots matched contract hashes |
| Fixed structural review | 7/7 stage predicates satisfied |
| Linux test isolation | New owned network-none, read-only, nonroot, no-new-privileges, CPU-only test container; removed after completion |
| Source integrity | All four tracked preflight source/report files matched hashes before and after validation |

The test harness covers missing, mutated and extra files; symlink/hardlink/reflection refusal; exact manifest binding; AST call-path mutations; and success-report assertions that live gates remain false. During implementation, a platform-type fixture assumption (`Path` versus its concrete Windows subclass), a source AST distinction (`resolve_tool` passed to a thread-pool `submit` rather than called directly), and the actual `_launch_prepared_conversation` method boundary were corrected. Each incorrect expectation failed closed before passing verification; no reported native tool/inference result was inferred from those corrections.

Linux tests ran on the existing pinned image using a read-only bind of this new worktree, `--network none`, no Docker socket, a separate tmpfs for test output, a nonroot user, dropped capabilities and fixed CPU/memory/PID limits. They ran only the Python offline unit suite; they did not import the installed application as a service or request a model.

## Preservation and outstanding work

The development branch is separate from the 18 previously present checkouts. Existing `main`, recovery and all earlier draft-PR heads were not modified by this slice. Both owned disposable containers used for the source read and Linux test were verified absent afterward. The original four stopped deployment containers, private state, existing desktop shortcuts, model selection, model residence, and existing cloud tools were not operated on; actual loaded-model state was **not queried**.

The prior authentication finding from SAT-B01l also remains unresolved: cookie deletion does not revoke a retained session key in the tested installed implementation. This preflight does not change session credentials or authentication behavior.

**Next bounded engineering task:** qualify a truly owned, network-none, first-message **no-run** fixture with runtime file/agent/plugin/hook discovery and effective initialized-tool-map readback, while refusing any unapproved external process or tool action. The test must distinguish actual reads/initialization from side effects and must prove complete cleanup. Do not submit `run=True`, enable model calls, or treat the CLI's exit zero as live admission. Cumulative all-attempt request accounting, individual tool approvals, exact-instance release, compiled Canvas, normal SDK shutdown, full SAT-B01, Gate 3 and unattended coding remain separate, blocked gates.

Hosted CI is not established by these local tests. No PR merge, deployed change or automatic job is authorized by the static preflight.
