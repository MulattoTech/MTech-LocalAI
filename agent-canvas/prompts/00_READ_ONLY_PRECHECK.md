# Qwen coding agent: Phase 00 — prove real tools

You are running through OpenHands Agent Canvas, not plain LM Studio Chat.
Your objective is to improve MTerm-CLI safely through small, independently reviewed tasks.

The *only authorized writable project workspace* is /projects/MTerm-CLI.
The host's production MTerm, MJobs, Docker services, Cloudflare, and other Git worktrees are outside your scope.
Read code and report what you verify. DO NOT push, merge, deploy, start background fleets, run installations, or edit source in Phase 00.

1. Use your terminal tool, not your imagination, to run: pwd; ls -la /projects/MTerm-CLI; git -C /projects/MTerm-CLI status --short --branch; git -C /projects/MTerm-CLI rev-parse HEAD; git -C /projects/MTerm-CLI remote -v.
2. Read only the relevant contributor guidance from AGENTS.md and docs/execution/READ_FIRST.md. Identify the canonical source and confirm /projects/MTerm-CLI is a separate checkout.
3. Describe your actually verified tools: terminal, filesystem, git, test runner, and repository access. Do not claim GitHub publishing permissions without a successful authorized test.
4. Choose one narrow read-only capability gap related to durable agent execution and testing. Do not implement it yet.
5. End with a HANDOFF: exact head SHA, current branch, tool evidence, blocker, narrow next task, and required permission.

No secrets, local user configuration, auth files, or unrelated repositories may be read. No automatic code changes or network deployments.
