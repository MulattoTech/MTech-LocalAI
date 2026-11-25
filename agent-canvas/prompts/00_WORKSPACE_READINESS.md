# OpenHands workspace readiness — context-light precheck

Perform a read-only readiness check of /projects/MTerm-CLI.
Do not use the default working directory as the repository.

Use at most two terminal calls:

1. Run:
   pwd; git -C /projects/MTerm-CLI status --short --branch; git -C /projects/MTerm-CLI rev-parse HEAD

2. If the first call succeeds, run:
   git -C /projects/MTerm-CLI show HEAD:AGENTS.md | head -n 12

If the repository is inaccessible, a command fails, or approval is
denied, stop and report the blocker. Do not search other directories.

No edits, installs, network calls, environment inspection, credentials,
commits, pushes, or services. Preserve existing approval requirements.

Report under 150 words:
WORKSPACE:
BRANCH:
HEAD:
GUIDANCE:
BLOCKER:
RESULT: PASS or FAIL

End with "Paste back into OpenHands" and one short next-task prompt.
Stop.
