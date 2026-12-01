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
`91c2ac5859e0f84785fcaa8d8c8ac35bb9d218d17b5d14766d1908a867a20598`; the
updated source-contract SHA-256 is
`4c8897f8ff536b69ed653b10daf3450e3e93dd3f603346fdbd5290d7290427d5`.

Local source-only verification:

```powershell
python -B -m unittest satelligence.test_controller_tool_uid_policy.ContractTests.test_mounts_exact_control_group satelligence.test_controller_tool_uid_policy.ContractTests.test_mounts_refuse_anonymous_and_wrong_controller_volume satelligence.test_controller_tool_uid_policy.ContractTests.test_mounts_refuse_writable_source_or_missing_source satelligence.test_controller_tool_uid_policy.ContractTests.test_mounts_refuse_unpinned_host_source satelligence.test_controller_tool_uid_policy.ContractTests.test_mounts_refuse_nested_target_with_expected_basename -v
```

The 23 source-only contract checks passed. No container, Docker command, SDK,
model, or native qualification was run. This correction does not change the
historical fixture's admission status or establish production isolation.
