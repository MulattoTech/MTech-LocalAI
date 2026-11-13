# Phase 02 — independent review and handoff (no publishing)

Read the current isolated MTerm-CLI worktree and the latest Phase 01 handoff.

1. Verify HEAD, branch, clean/dirty status and exact diff. Do not reset other work.
2. Critically review the patch for correctness, security, unexpected filesystem/network effects, and existing project policy violations.
3. Run the smallest relevant tests if tool access and resources allow; never mark skipped tests as PASS.
4. Confirm original target acceptance criteria and identify any regression risks.
5. Create a concise review report: ready for human-reviewed PR, changes required, or blocked.
6. Record the exact commands/results and outstanding issues. Do not push, merge, deploy, start services, or alter production.
7. If a human owner later authorizes publishing, use a separate verified GitHub workflow that never exposes persistent credentials to Qwen.

End with HANDOFF: timestamp, model/provider, base SHA, tested revision, files changed, tests run, confidence and caveats, proposed PR title/description, next action.
