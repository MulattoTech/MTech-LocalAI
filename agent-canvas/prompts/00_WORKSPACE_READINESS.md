# OpenHands workspace readiness — context-light precheck

Perform a read-only workspace readiness check.

Use at most two terminal calls.

Check:

1. pwd
2. ls -la /projects
3. git status --short --branch
4. git rev-parse HEAD

Do not modify files, install packages, inspect environment
variables, access credentials, or start additional services.

Determine whether you have access to an existing Satelligence
or MTerm-CLI project.

If the workspace is empty or inaccessible, report that
immediately rather than searching the entire system.

Return a concise report under 200 words containing:

WORKSPACE:
REPOSITORY:
HEAD:
BLOCKER:
NEXT ACTION:

Preserve all approval requirements.

End your response with a section titled
"Paste back into OpenHands" containing one short prompt
for the next actionable task.

Stop after reporting.
