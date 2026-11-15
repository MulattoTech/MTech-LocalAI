# Satelligence isolated worker gateways

This directory is an opt-in, one-worker foundation. Configuration and local tests
do not establish live isolation; use the host boundary reports for the deployed
state. Keep the existing `mtech-qwen-agent-canvas` and its conversations unchanged
while validating this separate deployment.

## Components

- `satelligence-worker`: pinned existing Agent Canvas 1.40.0 image; only the active
  task clone is host-mounted, at `/projects/MTerm-CLI`. Its OpenHands state uses a
  fresh named volume. It has a read-only root, bounded tmpfs directories, no Docker
  socket, no added capabilities, and no direct external network.
- `satelligence-inference-relay`: same pinned image, with Python stdlib gateway
  entrypoint. It has a fixed host LM Studio destination, accepts text and native
  function messages only, and forces model `mtech-local`. It rejects streaming.
- `satelligence-api-ingress`: same Python gateway in ingress mode, published only
  at `127.0.0.1:18331`. It forwards an explicit subset of the OpenHands control API
  to the fixed worker address. It rejects requests from the isolated worker subnet.

The new ingress is for the host controller. **Canvas UI/WebSockets are not
implemented through this ingress.** The existing Canvas UI remains separate.
No remote deployment, source merge, or automatic startup is enabled here.

## Owner-managed inputs

Set these Compose environment values to absolute Windows paths before validation:

| Variable | Required value |
| --- | --- |
| `SATELLIGENCE_TASK_CHECKOUT` | Dedicated disposable task clone, not the original checkout or its parent |
| `SATELLIGENCE_GATEWAY_CODE` | This directory, readable but not writable by the worker |
| `SATELLIGENCE_RELAY_CONFIG` | Owner-managed copy of `relay.example.json`, outside worker mounts |
| `SATELLIGENCE_RELAY_STATE` | Writable trusted directory outside worker mounts for relay budgets |

Choose a unique `run_id` in the relay configuration for each owner-authorized task
budget. Do not generate a new ID automatically after an error or restart.
The default grants **16 actual upstream requests and 900 elapsed seconds**, with
one inference request at a time and at most 4,096 output tokens per request.
Host requests are capped at 2 MiB; upstream responses at 8 MiB. Each request has a
deadline of the smaller of 180 seconds and the run's remaining time.

The relay's run clock starts at the first admitted inference request. Attempts
reserve and persist a request before contacting LM Studio, so upstream failures
also consume budget. The budget survives relay restart. Changed configuration
with the same run ID refuses startup; a lock rejects concurrent processes using
the same budget. `/v1/models` returns only the configured model without consuming
inference or claiming the model is loaded. `/health` only checks the relay process.

Budget file: `<SATELLIGENCE_RELAY_STATE>/<run_id>.json`:

```json
{"version":1,"run_id":"owner-issued-run-001","fingerprint":"sha256...",
 "model":"mtech-local","max_requests":16,"max_seconds":900,
 "max_output_tokens":4096,"started_at":null,"last_seen":0,"reserved":0}
```

The fingerprint is SHA-256 of `json.dumps(values, sort_keys=True).encode()` using
Python's default separators. `values` contains `run_id`, `model`, `max_requests`,
`max_seconds`, `max_output_tokens`, `upstream_host`, and `upstream_port`. Timestamps
are Unix seconds. Writes are atomic and flushed before forwarding. Host controller
state, checkpoints, Git credentials, and signed isolation attestations must remain
outside **all** worker mounts. OpenHands' own same-UID state is not authoritative.

The relay does not expose a general proxy, CONNECT, redirect following, arbitrary
URLs, provider plugins, multimodal URL fetches, external schema references, or
arbitrary model selection. Inference credentials/headers are not forwarded. The
ingress forwards the caller's session header only to the fixed worker, without
logging it. Logs contain mode/status/error code/request number/duration, never
prompts, response contents, headers, query strings, or session credentials.
SDK 1.62's observed `prompt_cache_key` is accepted only as a UUID-shaped string
and removed before forwarding. All other unknown request fields remain rejected.

## Local validation

```sh
python -m py_compile relay.py test_relay.py
python -m unittest -v test_relay.py test_boundaries.py test_attestation.py
```

The test suite uses a genuine local HTTP fake upstream, and covers forwarding,
native function payloads, header stripping, SSRF/proxy routes, malformed JSON,
nonfinite/duplicate data, unsupported methods/content, output/body limits,
concurrency, budget restart/failure/exhaustion, persistent-config drift, process
locking, redirect refusal, ingress allowlists, and ingress subnet denial.

## Deployment gates

The host-only observer is available as:

    python verify_boundaries.py --output C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\controller\boundary-report.json

Add `--inference` to spend one relay request on a 256-token exact-marker check.
It executes only fixed `docker inspect` and `docker exec` invocations against
`satelligence-worker`, never signs an attestation, and never changes approval
settings. Its only probe write is a uniquely named workspace sentinel that it
removes; the `/etc/passwd` probe opens for writing without writing any bytes.
The expected task source defaults to the dedicated `MTerm-CLI-Satelligence-20261114`
clone and can be specified with `--workspace-source`. The report must be outside
the worker's only host bind. Verifier regression checks use
`python -m unittest -v test_boundaries.py`.

The observer uses the corrected deployed subnet `10.254.250.0/29`. Keep Compose,
relay/ingress configuration and the observer synchronized if changing that subnet.
It expects an explicit long-syntax `volumes: [{type: tmpfs, target: /projects, ...}]`
mount in addition to the three ordinary tmpfs mounts. A short `tmpfs: /projects`
entry can cover the directory while Docker still allocates an anonymous volume
from the image's `VOLUME /projects` declaration. The explicit mount registers that
destination before image-volume allocation. The verifier requires its configured
size/mode, actual kernel tmpfs mount, and absence of any extra anonymous volume.
The worker's `/projects` parent is an authorized **16 MiB temporary filesystem
with mode `01777`**. Canvas's entrypoint requires creating a startup probe there;
a root-owned `0755` parent prevents startup. The sticky bit preserves ownership
protection. This does not add a host mount or expand access beyond the dedicated
task bind. The gateways do not run the Canvas entrypoint and retain `0755` parents.
Both gateways likewise explicitly override the image's `/projects` and
`/home/openhands/.openhands` volumes with small temporary mounts; the worker keeps
its designated named OpenHands state volume. Root deployment review must inspect the
network's `internal`/isolated flags and the dual-network gateways separately.

1. Check Docker Engine support for `gateway_mode_ipv4: isolated` and ensure
   `10.254.250.0/29`, `10.254.251.0/29`, and `10.254.252.0/29` do not overlap existing
   networks. If changed, update Compose, relay bind address, ingress destination,
   and ingress denied subnet together.
2. Check the pinned image really has UID/GID 10001 for `openhands`. Prepare bind
   paths and confirm the relay can write its trusted state directory. Run
   `docker compose -f compose.isolated.yaml config` before starting anything.
3. Start only this separate project. Check `/health` and `/ready` through localhost
   18331. Read-only-root startup compatibility must be observed; do not silently
   remove hardening to claim a pass. No deployment gate is satisfied by YAML alone.

   **First migration from containers that already have anonymous image volumes:**
   Compose can carry those volumes into a normal recreation and override the new
   explicit tmpfs intent. Recreate only this project's owned services with:

       docker compose -f compose.isolated.yaml up -d --force-recreate --renew-anon-volumes worker inference ingress

   This renews anonymous volumes while preserving the explicitly named
   `satelligence-worker-state`. Verify actual `HostConfig.Mounts`, runtime mounts,
   and the boundary report afterward. Do not waive the anonymous-volume check,
   delete the named state volume, or apply this migration to other Docker projects.
4. Read the new worker's session key through trusted host Docker access and retain
   it only in the controller process. Do not print it. Apply the already-verified
   local chat profile, pointing to `http://10.254.250.2:8080/v1`. Set its requests
   to nonstreaming. Do not disable confirmations before the gates below pass.
5. Inspect the live container identity, mounts, network attachments, DNS settings,
   read-only flag, resource caps, effective UID/capabilities/no-new-privileges.
6. From the actual worker user, verify approved task reads/writes and dependency
   use succeed. Verify host production paths, credential stores, authoritative
   controller state, Docker sockets/pipes and host namespaces are absent.
7. Verify sockets cannot reach host.docker.internal, gateway.docker.internal,
   their resolved IPs, bridge gateway addresses, host LAN addresses, production
   MTerm/MJobs ports, other Docker service addresses, public IPs or external DNS.
   Check the actual `/etc/resolv.conf`: Docker Desktop's embedded DNS behavior
   must be tested, not inferred from `dns: 127.0.0.1` alone.
8. Verify the fixed relay request succeeds and forbidden paths/models, image URLs,
   CONNECT and absolute-form URLs fail. Verify direct worker access to ingress is
   denied. Verify IP forwarding is off on both dual-network gateways.
9. Exercise count/time exhaustion and restart with the same run ID: no extra
   inference allowance appears. Have the host controller stop the worker when
   blocked or expired; the relay alone stops inference, not existing shell jobs.
10. Only sign a fresh trusted isolation attestation and permit bounded unattended
    actions when every required probe passes. The external controller must keep
    checking identity/configuration and enforce its own wall-clock/process stops.

## Explicit host attestation

`attest_boundaries.py` verifies the current worker, both gateways, and all three
networks before producing a controller-compatible HMAC proof. It invokes the
actual worker observer, checks fixed gateway entrypoints, mount scope and modes,
live cgroups and privilege controls, fixed endpoints, network membership, and
reviewed source hashes. It rejects gateway source/config changes made after the
gateway process started. Restart the two owned gateways after a reviewed relay
change; preserve the same run ID and budget state.

Run from the trusted infrastructure checkout while the controller is idle:

```powershell
python .\attest_boundaries.py --state-root C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery --workspace-source C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI-Satelligence-20261114
```

Add `--inference` only when intentionally spending one approved relay request on
the marker test. Default proof lifetime is 1,800 seconds; `--ttl-seconds` permits
60 through 3,600. Initial controller use still requires an observation no older
than five minutes. The attestor locks the controller's state lock so it cannot
probe while that controller is running. It does not start a task, alter approval
settings, or reset a relay budget.

`--state-root` must be outside the task mount, with `relay-config.json` and the
`relay` state directory beneath it. The key is created once at
`controller/attestation.key`, never printed or mounted into containers. The proof
defaults to `controller/sandbox-attestation.json`; `--output` must remain under
the same state root. Existing proof files are archived with each probe attempt.
A failed probe produces evidence under `attestations/<timestamp-id>` and issues
no replacement proof. Reports include `hard_disk_quota: false`.

`reviewed-code.json` records the approved SHA-256 of the attestor, worker observer,
relay, ingress configuration, and Compose configuration. Review source changes
before updating that manifest; regenerating hashes alone does not constitute
review. The manifest and key depend on trusted host filesystem access. Host
administrators and processes with equivalent access remain trusted. This helper
does not configure Windows ACLs or claim a hard disk quota. Never place the key,
manifest, controller state, or gateway source beneath the model's task bind.

## Known limits

- **Hard disk quota remains unmet.** The Windows task bind and persistent state
  volume can grow beyond the tmpfs limits. A host size/free-space watchdog can
  stop growth after detection, but it is not an atomic filesystem quota.
- CPU/memory/PID caps are configured; actual enforcement and exhaustion recovery
  require live tests. The LM Studio process is on the host; this relay limits
  requests/output/time, not its VRAM allocation.
- The HTTP body cap is not a tokenizer-based input cap. Keep the independently
  verified 24,576-token loaded model context and a conservatively bounded SDK
  input budget. For a conservative total-token reserve, account for at most
  `max_requests * (24576 + max_output_tokens)` until exact input limits are added.
- Canvas and model tools still share a container user. Tools can alter their own
  Canvas state. External budgets/checkpoints, isolated networking, and mount
  boundaries prevent that state from being trusted as permission or completion.
- Root/Docker administrators can change these boundaries. This is containment
  for model-generated commands in the worker, not a defense against host admins.
- No Docker deployment, actual model call, full Canvas UI test, or workstation
  reboot test is claimed by the local gateway unit/integration suite.

## Rollback

Stop this project's three named containers only. Keep the dedicated checkout,
relay budget files and `satelligence-worker-state` for evidence/recovery. Do not
use `down --volumes` or remove the existing agent's container or state. The old
Canvas on port 18330 and production services were never part of this Compose file.

## Primary references

- https://docs.docker.com/engine/network/port-publishing/
- https://docs.docker.com/engine/release-notes/28/
- https://docs.docker.com/reference/cli/docker/network/create/
- https://docs.docker.com/reference/compose-file/services/#volumes
- https://github.com/moby/moby/blob/master/daemon/create_unix.go
- https://github.com/moby/moby/blob/master/daemon/volumes.go
- https://github.com/OpenHands/software-agent-sdk/blob/v1.62.0/openhands-sdk/openhands/sdk/workspace/local.py
- https://github.com/OpenHands/software-agent-sdk/blob/v1.62.0/openhands-workspace/openhands/workspace/docker/workspace.py
