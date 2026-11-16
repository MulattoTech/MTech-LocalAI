# Qwen Engineering Agent — local OpenHands deployment

This is a small, **on-demand, locally hosted** engineering agent for isolated MTerm-CLI development. The agent uses OpenHands Agent Canvas 1.40.0 in Docker and your existing LM Studio Qwen model. This does **not** retrain Qwen's neural weights.

## Satelligence Prompt Studio (supervised, locally hosted)

This is the **first usable prompt interface**, not the hardened Satelligence
Gate 2/3 controller. It allows local Qwen development inside a separate,
clean MTerm-CLI clone with visible, manually approved tool actions.

- Open on this PC: http://127.0.0.1:18330/canvas
- Use desktop **Satelligence - Prompt Studio** to start and open it, and
  **Satelligence - Stop Prompt Studio** to stop it without unloading LM Studio.
- Open **Satelligence - Starter Prompt.txt** from the Desktop, or copy the
  [versioned local iteration prompt](prompts/SATELLIGENCE_LOCAL_ITERATION.md)
  into a fresh Canvas conversation.
- Replace the final task line with one small improvement. With no task specified,
  it proposes a narrow read-only plan and asks for approval.
- Review its plan, then reply **Yes, I approve, continue** for that one change.
  Approve individual tool actions in OpenHands when required.
- Review actual Git diff and test evidence before authorizing any commit.

The **only writable Windows project bind** is
`C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI` to
`/projects/MTerm-CLI`. The OpenHands image also declares a Docker-managed
anonymous scratch volume at `/projects`; this is NOT a bind of the Windows
parent projects directory. Conversation/settings data remains in the named
`mtech-qwen-agent-state` volume.

The UI binds to Windows loopback only. Its Docker bridge network is **not**
egress-blocked, however, and this supervised UI is **not** governed by the
host-owned Gate 2/3 action admission and independent test contract. Never
paste secrets, allow network deployment, grant broad host folders, or trust
unreviewed model edits. Use the separate authorized controller for hardened
bounded engineering. Do not publish port 18330 through Cloudflare without a
separate authentication and isolation review.

Check the UI's selected model is `openai/mtech-local` and the base URL is
`http://host.docker.internal:1234/v1` if any older saved settings appear.
Keep confirmations on and never supply a real OpenAI billing key.

## Open it
- UI: http://127.0.0.1:18330/canvas (accessible on this Windows computer only)
- Desktop: **Start Qwen Engineering Agent** (launch/opens UI)
- Desktop: **Stop Qwen Engineering Agent** (stops only this Docker container)
- Verification: `pwsh -File .\agent-canvas\Verify-Qwen-Agent.ps1` from repository root
- Manual start: `pwsh -File .\agent-canvas\Start-Qwen-Agent.ps1`
- Use **Local AI - Release GPU** separately to unload the Qwen model before gaming.

## Verified components
- Qwen3.8-27B Q4_K_M, loaded as `mtech-local` on LM Studio localhost:1234; context **24,576** tokens, no idle timeout.
- OpenHands provider is `openai/mtech-local`, base URL `http://host.docker.internal:1234/v1`, placeholder key `local-llm`. Initial hosted-model default was replaced and read back. No hosted provider key or cloud fallback was added.
- Dedicated container `mtech-qwen-agent-canvas` on Docker's default bridge, host port **127.0.0.1:18330**, CPU cap 2, memory cap 4 GiB; no Docker socket, privileged mode, or host production source mount.
- The only writable HOST project bind is the clean `MTerm-CLI` checkout at `/projects/MTerm-CLI`; the image-managed anonymous scratch volume at `/projects` is not a Windows host bind.
- Persistent Docker volume `mtech-qwen-agent-state` holds OpenHands settings and conversations; do not commit or publish this volume.

## First real tool test
A read-only Phase 00 agent conversation was created with a six-step cap and risky-action confirmation. Qwen invoked a genuine terminal tool, and its initial `pwd/ls/git` command executed with returned evidence. Its next read-only directory command was waiting for confirmation; an attempted remote approval was blocked and intentionally not bypassed. Open the Agent Canvas UI and review the pending confirmation yourself. The pilot conversation ID is recorded locally in ignored `.state/qwen-agent-pilot-id.txt`.

The small initial prompt is `prompts/00_READ_ONLY_PRECHECK.md`. For later phases, use `prompts/01_TINY_PATCH.md` and `prompts/02_REVIEW_HANDOFF.md`. Paste one prompt at a time.

## Security and GitHub policy
1. The older Windows checkout `C:\Tools\Dev\MTerm-CLI` is dirty and **not** mounted. Production MTerm and unrelated MJobs/Cloudflare services are outside the sandbox.
2. No Github credentials, browser secrets, cloud tokens, or Docker daemon socket were mounted inside the agent. Git inside the sandbox can inspect and prepare local changes, but cannot automatically publish private GitHub changes. Use a reviewed, owner-authorized PR workflow later.
3. Git `safe.directory` is configured for **only** `/projects/MTerm-CLI`, not wildcard directories.
4. Each agent run should select exactly one small scoped task, with an iteration cap, confirmation for risky actions, exact HEAD and test evidence, and a durable handoff. Never automatically merge or deploy.
5. This container has regular network access and a writable **sandbox copy** of MTerm source; it is not a hardened security boundary for arbitrary untrusted code. Do not mount your home directory, secrets, Docker socket, or production services.
6. Avoid automatically starting multiple Qwen workers. GPU inference is shared with the gaming PC and other local applications.

## Networking
Docker's automatic subnet pool was exhausted by existing Docker networks. The Compose service therefore reuses Docker's existing default `bridge` rather than creating or pruning networks. The Windows Docker host's `host.docker.internal:1234` path was tested successfully (HTTP 200) with LM Studio still bound to 127.0.0.1. The Agent Canvas web UI is likewise published to loopback only; do not expose it through Cloudflare without a separate authentication and isolation review.

## Operational status and limits
- Initial OpenHands settings now use a local Qwen model and a 12-iteration default with confirmation enabled. The pilot was individually capped at 6.
- OpenHands can issue shell/editor tool calls, but this **does not** prove it can reliably complete the entire 1,190-line Astra Pro engineering mission.
- No agent training/fine-tuning, automatic GitHub publishing, production MTerm source edits, CI schedule, autonomous unattended fleet, or Cloudflare deployment has been performed.
- If the first-run UI displays a different model, open Settings, select the custom OpenAI-compatible model `openai/mtech-local`, and set the base URL above. Never enter a real OpenAI API key for this local model.

## Sources
- https://github.com/OpenHands/OpenHands/blob/main/README.windows.md
- https://github.com/OpenHands/OpenHands/blob/main/README.md
- https://docs.openhands.dev/openhands/usage/llms/local-llms
- https://lmstudio.ai/docs/developer/core/server
