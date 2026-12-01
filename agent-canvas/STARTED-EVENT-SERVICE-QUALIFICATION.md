# SAT-B01m2f-a — started EventService no-run qualification

The [public result](started-event-service-qualification-20261120.json) and [engineering checkpoint](../satelligence/ENGINEERING-CHECKPOINT-2026-11-20-STARTED-SERVICE.md) report a real, started OpenHands EventService with an owned synthetic conversation, a claimed and released lease, and a durable no-run synthetic user message.

The fixture performed the installed EventService.start(), genuine read-only Git repository validation, a lease-protected write, EventService.send_message(run=False), independent disk EventLog readback and EventService.close(). The effective agent tool map was finish and terminal. The server run branch was never entered; no SDK tool action or model request occurred.

The native container had no network, public listener, host Docker socket or private mounts. It was nonroot and read-only with private tmpfs state, dropped capabilities and bounded resources. The fixture-only tmux cleanup policy confirmed zero residual tmux/shell processes and sockets. The normal SDK-only cleanup path remains unqualified.

## Reproduce the offline checks

Use the dedicated source checkout:

    C:\Tools\Dev\MTech-LocalAI-StartedEventService-20261120

Run:

    python -B satelligence/test_started_event_service.py -q
    python -B -m unittest discover -s satelligence -p 'test_*.py' -q

The recorded final offline suites passed 607/607 on Linux and 584 passes plus 23 platform-specific skips on Windows. The native probe and all raw receipts remain in ignored .state and must be run only with uniquely named, disposable owned containers. Source hashes and the fixed Git binary are in the [source contract](../satelligence/started-event-service-source-contract-20261120.json).

## Decision

A genuinely started EventService and a **single-owner lease lifecycle** are qualified only in the synthetic fixture. A competing lease owner, HTTP message authentication, the full ASGI lifecycle, real saved profiles/plugins, live tool approvals, inference budget accounting and normal interpreter/model shutdown remain separate gates. Do not call run=True, send an agent shell command, or enable live/autonomous operation. Application admission stays BLOCKED.
