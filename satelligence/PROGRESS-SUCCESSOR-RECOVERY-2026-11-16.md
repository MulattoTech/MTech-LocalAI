# Satelligence Gate 2: condensation successor-feedback repair ? 2026-11-16 UTC

**NOT READY FOR UNATTENDED CODING.** Gate 3 is not started. Neither blocked coding task may be restarted.

## Reproduced live failure

The separate policy-authority-continuity-v1 probe ended in blocked_progress_repeated after one attempt, three verified file inspections, three genuine condensations, a verified controller kill/resume, and one rejected duplicate read. Qwen proposed another read of AGENTS.md rather than the fourth expected file docs/roadmap/METRICS.md. Host action ID: b712ca8f-5fe6-482f-9a1e-845d94a50e39. It was refused before execution, and the worker was stopped. No FINISHED handoff occurred.

The controller had posted a host checkpoint BEFORE each admitted inspection, so the third pending file still appeared as the next file, even though the successful tool observation subsequently advanced the durable receipt. The third condensation retained completed milestones but did not explicitly name the fourth successor. This establishes a real stale-instruction ambiguity, not definitive proof of the model's sole cause for repetition.

The earlier Windows/Linux Git executable-mode discrepancy was separately fixed using core.filemode=false in the dedicated MTerm-CLI clone's local Git config only. No file bytes or Git commit changed.

## Controller-only correction

A new ProgressGuard.conditional_inspection_successor method derives the conditional next step from the reviewed, immutable file order, the actually admitted pending inspection, and previously verified receipts. The controller delivers it in both its marked checkpoint message and the supported tool confirmation reason.

The instruction is conditional: only IF the pending read succeeds AND the host independently verifies its full observation may the model proceed to the named next file, or finish normally after the final file. For rejected duplicates it predicts no advancement. It does not itself write a receipt, modify approval policy, relax scope, reset attempts or inference budgets, or allow an unverified step to pass.

The actual tool observation, file hashes, ordered path, action identity and controller checkpoint remain authoritative. This is a narrow feedback fix, not an SDK alteration or a guarantee that Qwen will now behave correctly.

## Verified tests

- Focused new successor regression: RED before fix; GREEN after fix.
- Windows controller regressions: 174 passed, 0 failures.
- Windows isolation regressions: 38 passed, 0 failures.
- Separate pinned offline verifier, network disabled, read-only code mount, nonroot, capabilities dropped: 174 passed, 0 failures.
- Git whitespace diff check: PASS.

Private verification logs and immutable pre-repair hashes are under:
C:\Tools\Dev\MTech-LocalAI\.state\satelligence-20261114-recovery\gate2-feedback-repair-20261116

Log hashes (SHA-256):
- controller-tests.log: 73a4ebd908f37f41d430f6a332ab94a4b29f396641e859d9891bf4d4f7338fd2
- isolation-tests.log: c859a34f2752fd55321e79352157b456d0f6043d147e86649effd61d9eb2abd6
- offline-verifier-controller.log: fab764101364d77af68ad221ac3531370194e0c192fcf84f84da73eb0d40a99a

## Remaining gate

Gate 0 and Gate 1 remain passed from previous checks. Gate 2 requires an entirely new, reviewed read-only task and distinct persistent relay budget, fresh real host isolation attestation, actual Qwen/OpenHands condensation, a refused duplicate, host-controller kill/restart, every inspected file verified, normal FINISHED, and preserved original tasks. Do not reuse the old failed probes or their budgets. Only then consider an independently authorized Gate 3 coding task.
