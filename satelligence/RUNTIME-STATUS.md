# Satelligence runtime status

`runtime_status.py` produces a bounded, read-only snapshot of local endpoint
availability and the managed model's reported load state. It does not start
services or qualify inference, browser operation, sandbox isolation, or Gate 3.
Task history remains a separate [controller status](controller/README.md#queue-status-and-supervised-execution) query.

## Run from the repository root

```powershell
python -B satelligence/runtime_status.py
python -B satelligence/runtime_status.py --json
python -B satelligence/runtime_status.py --timeout 2 --total-timeout 10
```

The default output is human-readable; `--json` selects the machine-readable
report. `--timeout` defaults to two seconds per probe and `--total-timeout`
defaults to a shared ten-second network budget; their maxima are five and thirty
seconds respectively. Both must be finite and greater than zero. Configuration
reading and report formatting are outside the network budget. Independent
responses describe an observation window, not an atomic runtime snapshot.

Exit **0** means a report was produced, even if every endpoint is unavailable.
Exit **2** means invalid options or tracked deployment configuration. Scripts
must inspect the report's observations instead of treating exit 0 as readiness.

JSON schema version 1 provides `observed_at`, `collection`, `elapsed_ms`,
`limits`, `expected_model`, `probes`, and `verification`. Probe names are
`lm_studio`, `supervised_canvas`, `supervised_ready`, `management_health`, and
`management_ready`; each records its endpoint, outcome, HTTP status, signal,
elapsed time, and safe next step. Collection completion is not service readiness.
`verification` keeps inference, browser flow, sandbox isolation, and autonomous
coding explicitly `NOT_TESTED`. An `ok` probe means its response was interpreted:
HTTP 503 with `signal: initializing` still means startup is incomplete.

## Fixed probe scope

All requests are unauthenticated GETs to `127.0.0.1`; destinations cannot be
supplied on the command line.

| Endpoint | What its response can establish |
| --- | --- |
| `1234/api/v1/models` | Native model inventory and validated loaded-instance metadata |
| `18330/canvas` | An HTTP response from the configured supervised UI route |
| `18330/ready` | The supervised server's reported startup-readiness signal |
| `18331/health` | The hardened management route's reported health signal |
| `18331/ready` | The hardened management route's reported startup-readiness signal |

The Canvas page is not rendered or interacted with. A successful `/ready`
response does not verify the selected conversation model, tools, inference,
mounts, network isolation, or autonomous coding acceptance. The management
probes do not read API keys or authenticate to conversation endpoints.

## Model inventory is not proof of a loaded model

The expected model key and alias come from tracked
[`config/deployment.json`](../config/deployment.json), not application settings
or private state. A valid native response must establish the expected `llm`
entry and its `loaded_instances`; an instance must report the configured alias
before it can establish that the managed instance is loaded.

The LM probe's `model.state` distinguishes `unknown`, `not_listed`, `unloaded`,
`alias_mismatch`, `model_mismatch`, `ambiguous`, and `loaded`. Missing or invalid
responses leave model state unknown. A valid inventory can establish absence
or an unloaded model; conflicting identity evidence cannot establish the
expected loaded instance. `context_length` and `parallel` come only from valid
reported instance values, with configuration comparison `unknown`, `matches`,
or `differs`. Historical defaults are never substituted for observations.

The OpenAI-compatible `/v1/models` endpoint is deliberately not a probe here:
with just-in-time loading enabled, it may list downloaded models that are not
loaded. A loaded instance still does not establish successful inference.

## Bounds and side effects

Tracked deployment configuration is limited to 16 KiB. Each probe accepts at
most 128 KiB of wire data and 64 KiB of HTTP transfer-decoded body, in addition
to its timeout and the shared deadline. Bounded reads can consume one extra
byte to detect overflow. Oversized responses are unavailable evidence, never
partially accepted. Supported framing is `Content-Length`, connection-close,
or plain chunked with complete CRLF boundaries and trailer termination. Chunk
extensions, compressed content, and ambiguous transfer/length headers are rejected.
The narrow `http.client.HTTPResponse` chunk hooks target Python 3.12; record the
exact exercised builds in the checkpoint and rerun framing regressions before
changing interpreters. Invalid JSON, including nonfinite numbers, is rejected.

There are no automatic retries, redirect following, inherited HTTP proxies,
credential reads, Docker commands, model loads, chat requests, task resumes,
state writes, or fallback to a remote model. `-B` also suppresses Python bytecode
cache writes. Services may record ordinary access logs for received GETs.

## Interpreting an unavailable result

Connection refusal or a timeout establishes that the endpoint was not observed
responding successfully within this probe; it does not prove that its container
is stopped or identify a crash cause. Confirm stopped/running state separately
through an authorized operator inspection. These services use on-demand startup.

Probe outcomes distinguish refusal, timeout, exhausted budget, unreachable
destination, denied authentication/access, refused redirects, HTTP errors, and
malformed, truncated, or oversized responses. A skipped probe after the shared
deadline is not evidence that its service failed.

For refusal, inspect the intended launcher and service state. For timeout,
inspect existing service logs and configuration before retrying manually. For
authentication or schema failures, verify the installed endpoint contract and
access configuration; do not remove authentication or infer model state.
Start services or load a model only within the relevant approved workload
window, with GPU availability checked. Follow the [operations guide](README.md)
and [supervised Canvas guide](../agent-canvas/README.md) for that separate action.

Actual inference, browser behavior, and fresh isolation attestation remain
separate acceptance steps. See the [engineering backlog](ENGINEERING-BACKLOG.md)
and the dated checkpoint for verified progress rather than this command alone.

## Contracts and source references

- [LM Studio native model list](https://lmstudio.ai/docs/developer/rest/list): available models, loaded instances, and reported instance configuration.
- [LM Studio OpenAI-compatible model list](https://lmstudio.ai/docs/developer/openai-compat/models): why listed models may not be loaded.
- [Pinned OpenHands v1.62.0 server details router](https://github.com/OpenHands/software-agent-sdk/blob/v1.62.0/openhands-agent-server/openhands/agent_server/server_details_router.py): `/health` reports `ok`; `/ready` reports `ready` after initialization or HTTP 503 with `initializing` before it.
- [Restricted ingress routes](isolation/relay.py) and [ingress configuration](isolation/ingress.json): the separate hardened management boundary.
- [Host controller](controller/satelligence_controller.py) and [controller contract](controller/README.md): protected task state and independently enforced acceptance.
