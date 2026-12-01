# Phase II packaging review — 2026-12-01

Reviewed the packaging and recovery script at Satelligence commit
`2d9dd6f`. Its backend blobs and source revision identifiers were pinned, but
`prepare` accepted any `mterm.exe` present in the GUI build output. The
generated manifest then recorded that executable's hash as if it were part of
the reviewed preview. This left a gap between the recorded GUI source revision
and the executable actually staged.

The script now requires the native executable SHA-256 already recorded in the
sanitized Phase II reconciliation evidence
(`f338531f3c422c9d2210aba73e22ec223ab641f1ce2a32f6fbf50e701d97099a`). Both
fresh staging and later manifest verification enforce this pin, so recovery
also rejects a payload whose executable differs. The GUI, backend, CLI, and
external runtime revision/hash pins were not changed. Existing preview data
was not modified; mutable data, workspace, and output contents were not read.
No GUI or model was launched.

The integration regression builds a manifest fixture and confirms
`verify(external=False)` denies an unreviewed executable hash while admitting
the pinned hash. Four focused tests pass. Python syntax, PowerShell parsing,
and `git diff --check` pass.

## Existing primary and launcher

Using the exact pinned Python 3.12 interpreter, the updated script verified
the existing primary at
`C:\Tools\Dev\MTech-LocalAI-PhaseII-20261123\.state\phase-ii-preview-final-20261124`
as 28 pinned files. Its manifest remains
`c02324a9d10a68cecdface19abbf50640f0a0e3822e05ed6267850d8ab984d2c`; its
`app/mterm.exe` hash is the newly enforced reviewed pin. Recovery to the fresh,
ignored sibling `phase-ii-preview-packaging-review-20261201` succeeded and
verified 28 files with manifest hash
`8a9fd3be15333f1bc883a3bb7866829da12c860595956c05083f880297c0de12`. The
original primary was preserved. No GUI or model was started.

The installed primary wrapper pins the absolute helper path
`C:\Tools\Dev\MTech-LocalAI-PhaseII-20261123\scripts\prepare_phase_ii_preview.py`
and SHA-256 `83db3b8e502884e1e23e43e6a7e88a318913c2ec1ce7dd4a93a4d5f0abdfc8fa`.
That file still matches the hash, and the wrapper's `-Check` passed. Replacing
that helper in place with the new implementation would make this historic
wrapper fail closed before verification or launch.

Compatible rollout: leave the existing primary, wrapper, and old helper at
their pinned paths. Install the new helper at a versioned ignored path, for
example `.state/preview-tools-81c0c69/prepare_phase_ii_preview.py`, and pair it
with a versioned wrapper for the new generation that pins both the new helper
hash and that generation's manifest digest. Run the new wrapper's `-Check`
before use; retain the old wrapper/helper/generation as the previous version.
Do not overwrite the old helper path as part of updating the checkout.

No fresh `prepare`, GUI startup, or inference was performed; verification was
limited to package/runtime pin checks. The historical qualification evidence
remains tied to its original script and artifact bytes.
