# Docker mount inspection source-binding correction

This note records a static-review correction to the fixture helper
`satelligence/controller_tool_uid_policy.py`. The original verifier checked
read-only bind types and destination basenames, but did not bind each exact
container destination to its expected host source path.

The helper now requires an absolute `source_root`, validates the exact set of
container destinations, and checks each inspected `Source` resolves to the
corresponding `source_root/satelligence/<filename>`. Unit fixtures now include
source paths and reject wrong sources, missing source paths, and nested
destinations that merely reuse an allowed basename. The existing three-argument
call shape remains supported by defaulting the source root to this module's
checkout. Source normalization recognizes the repository's retained Docker
Desktop forms (`C:\...`, `/run/desktop/mnt/host/c/...`, and `/host_mnt/c/...`)
and rejects relative paths, dot segments, and malformed mount rows.

The historical SAT-B01m2f-f-e receipt and native logs are unchanged. They pin
the pre-correction policy SHA-256
`7eb6b28fc9e2abd44708fc2e5a29e675567707cd55c31bca2e295e1208b1d03b` and remain
evidence only for those original bytes. The updated policy SHA-256 is
`f48427a8fbdefba5200a416ec90a1a9d2a654337872ddcefe826a48d3aa62761`; the
updated source-contract SHA-256 is
`87eacc5377c7d1b82e465f3685e66d304179e18290c68012fbf8689de78dcd26`.

Local source-only verification:

```powershell
python -B -m unittest satelligence.test_controller_tool_uid_policy.ContractTests -v
```

The 25 source-only contract checks passed. No container, Docker command, SDK,
model, or native qualification was run. This correction does not change the
historical fixture's admission status or establish production isolation.
