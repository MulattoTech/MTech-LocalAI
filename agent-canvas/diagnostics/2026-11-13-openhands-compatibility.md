# Qwen / OpenHands local compatibility investigation — 2026-11-13

## Environment and isolation

- Host: MulattoTechBox, Windows 11; AMD RX 7900 XTX 24 GiB.
- LM Studio serves `mtech-local` (Qwen3.8-27B Q4_K_M) on `127.0.0.1:1234`, context 24,576 tokens, `ttlMs: null`.
- OpenHands Agent Canvas container: `mtech-qwen-agent-canvas`, image `1.40.0`; bundled OpenHands SDK v1.62.0.
- Canvas UI: `http://127.0.0.1:18330/canvas`; container-to-host inference `http://host.docker.internal:1234/v1`.
- Authorized sandbox repository: `/projects/MTerm-CLI`, clean main at `15dd5de8387507774f6471e4b34d108a492393dc` during tests. Host development checkout `C:\Tools\Dev\MTerm-CLI` remained dirty and untouched.
- Remote Desktop Commander was offline. Authenticated MTerm-CLI metadata and terminal calls worked.

## Observed behavior, not speculation

The original Phase 00 session ran terminal and file tools, including a 26/26 passing self-contained Node test, but its final response was truncated. A later follow-up produced repeated “Your last response did not include a function call or a message” nudges. Evidence is in OpenHands conversation events, prior chat transcript, and the original screenshots.

An upstream OpenHands SDK bug report describes two independently relevant response-dispatch behaviors: an EMPTY output triggers a corrective nudge; a content-only output can prematurely mark the conversation FINISHED. On the installed SDK v1.62.0, `openhands.sdk.agent.response_dispatch.ResponseDispatchMixin._handle_content_response` still sets `ConversationExecutionStatus.FINISHED`. This confirms the relevant code path exists locally; it does not, on its own, prove which branch each failed user turn took.

LM Studio's public bug tracker documents reasoning-only output with empty final content on some Qwen-family templates; it is a plausible related trigger, not verified as the root cause on this specific Qwen3.8 model/build.

References:
- https://github.com/OpenHands/software-agent-sdk/issues/3992
- https://github.com/lmstudio-ai/lmstudio-bug-tracker/issues/1602
- https://github.com/OpenHands/docs/blob/main/openhands/usage/llms/local-llms.mdx

## Settings read back during this investigation

The existing persisted OpenHands profile (already present when investigation began) uses:
- Model `openai/mtech-local`, OpenAI-compatible local URL
- `native_tool_calling=true`, `api_mode=auto`
- `max_output_tokens=4096` (previously 2,048)
- `reasoning_effort=low`, `temperature=0`
- `confirmation_mode=true`, `max_iterations=12`

These settings predated this investigation; do not attribute the change to the present work. No hosted model key, Cloudflare endpoint, production MTerm service, or LM Studio model replacement was introduced. No agent permissions were globally relaxed.

## Results

| Test | Verified outcome |
| --- | --- |
| A: direct arithmetic | PASS, answer 8, finish_reason stop |
| Direct model function-call payload | PASS, tool name get_project_status, finish_reason tool_calls |
| No-think attempt through chat-template extra-body | Same model output characteristics as default; not proof that thinking was disabled |
| D1: short OpenHands completion | PASS, fresh conversation FINISHED with exact marker |
| D2: second short OpenHands completion | PASS, separate fresh conversation FINISHED with exact marker |
| D3: longer OpenHands completion | PASS, 260 words/1,579 characters, required ending marker, FINISHED |
| B: actual OpenHands terminal action | Model emitted a genuine TerminalAction(`pwd`); execution pending approval, not counted as pass |
| C/E: new agent read-file / multi-step workflow | NOT RUN to completion: bounded approval gate not cleared |
| F: repeatability | PASS for 2 independent short final responses; insufficient evidence for repeated tool-driven workflows |

The newer OpenHands profile demonstrably finishes simple and longer responses, but **reliable autonomous multi-step development has not yet passed acceptance**. Its security analyzer marks a harmless `pwd` action UNKNOWN, so ConfirmRisky asks for approval. A programmatic approval attempt from ChatGPT was blocked by the client; do not circumvent that restriction or disable the safeguard to improve apparent test scores.

## Follow-up and safe reproduction

Run `python agent-canvas/tests/qwen_agent_smoke.py direct`, then `short`, and optionally `long` from the configuration checkout while local services are up. The script creates only bounded test conversations; it does not run shell tools, write project code, approve actions, access GitHub credentials, or modify production services.

The pending tool test is conversation `604ea900-e789-4f52-bfce-88d5886f75e2`. An owner may inspect and approve only the exact harmless `pwd` call in the Canvas UI, after which the resulting event and final message can be independently audited.

Next, run a fresh read-only two-tool handoff under human approval. If successful, install locked npm dependencies inside the isolated MTerm-CLI clone; do not use the original dirty host checkout. Review the pre-existing local untracked `agent-canvas/Configure-Qwen-Agent.ps1` and `agent-canvas/scripts/install_mterm_dependencies.py` in the main configuration checkout before incorporating them; this diagnostic branch intentionally did not touch or commit either file.

Do not treat a successful response test as evidence for full autonomous coding, GitHub publishing, CI acceptance, or production deployment.
