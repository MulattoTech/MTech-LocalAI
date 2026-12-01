# Phase II packaging and transport review — 2026-12-01

The legacy preview script pinned backend blobs and source revisions but
accepted whichever `mterm.exe` happened to be in the GUI build output. Fresh
staging and manifest verification now require the executable SHA-256 already
recorded in the sanitized Phase II reconciliation evidence:
`f338531f3c422c9d2210aba73e22ec223ab641f1ce2a32f6fbf50e701d97099a`.

## Reviewed source pairs

Verification and recovery accept exactly two source/pin combinations:

- Legacy: Satelligence `b0a9786dae4ea69ec8690bc544df09f99f842d55`, original
  backend hashes and profile.
- Updated transport: Satelligence `faf285a3760ae51f73fd7463f5b7b7b7953536e9`,
  with `scripts/satelligence_local_chat.py` pinned to
  `871f367282f998e42c227d80695f907cedb2fa941225c953225c6af7d0d0e1f2` and all
  other nine backend pins unchanged.

The `upgrade-transport` action first verifies a legacy manifest, then reads
the ten backend blobs from the exact updated Git commit and checks every
expected hash. It copies the verified immutable app/backend inventory to a
fresh target, replaces only the chat transport module, creates fresh empty
data/workspace/output directories and a root-specific profile, and writes a
versioned helper and wrapper. The wrapper pins the interpreter, helper, and
new manifest. The old installed wrapper and helper remain at their historic
paths and hashes. Recovery preserves whichever reviewed source pair is in the
input manifest; mixed source/profile pairs are rejected.

Shared recovery/upgrade copying excludes the old profile and all mutable
source data. A destination must be new. Manifest cleanup is limited to the
exact regular file created by that invocation; an existing conflicting file
is preserved. `finish(p, e)` retains its digest-only return contract; the
private `_finish` carries the created-file identity for failure cleanup.

## Local validation

Ten focused packaging tests passed, including exact source/profile selection,
transport replacement, copy exclusion, existing-target/helper conflict
preservation, and failed-manifest cleanup. Python syntax and `git diff --check`
passed. The staged generation's versioned PowerShell wrapper passed `-Check`.
No GUI or model was launched by this packaging work.

Using the pinned Python interpreter, the historical generation
`<phase-ii-checkout>/.state/phase-ii-preview-final-20261124` verified with
manifest `c02324a9d10a68cecdface19abbf50640f0a0e3822e05ed6267850d8ab984d2c`.
Legacy recovery and verification passed with manifest
`556142341449abd27e65ad0470d71ba6a337ccfd1d9a2dd4cd1be2bcc879b8e4`.

The final updated generation is
`<phase-ii-checkout>/.state/phase-ii-preview-transport-final2-20261201`.
Upgrade and verification reported 28 pinned files; manifest SHA-256 is
`26258ca8a559249d3cfe5220672a21239e8bf91ce0cd7eaa772b41f87bc847d9`. Its
transport module is pinned to the hash above, and `app/mterm.exe` remains pinned
to the reviewed GUI executable hash. Recovery and verification of this updated
generation also passed with manifest
`ce238805f42d069720ce42d516e567b518651e3408a480d41d20975d9027dd83`.

App/backend trees were compared bytewise against the earlier staged updated
generation: 27 files totaling 67,822,998 bytes were identical. Profiles and
manifests are root-specific. The old primary and its installed wrapper were
not modified; the wrapper's historical helper hash remains
`83db3b8e502884e1e23e43e6a7e88a318913c2ec1ce7dd4a93a4d5f0abdfc8fa`.

Reproduce an upgrade with the pinned interpreter and a checkout containing
the reviewed commit:

```powershell
<pinned-python> -I -B scripts/prepare_phase_ii_preview.py upgrade-transport `
  --source <phase-ii-checkout>/.state/phase-ii-preview-final-20261124 `
  --manifest-sha256 c02324a9d10a68cecdface19abbf50640f0a0e3822e05ed6267850d8ab984d2c `
  --sat-repo <satelligence-checkout> `
  --target <phase-ii-checkout>/.state/<fresh-versioned-target>
```

Verify or recover by supplying the resulting manifest digest. No data migration
or existing-generation overwrite is part of these operations.
