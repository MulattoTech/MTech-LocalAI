# Satelligence Prompt Studio ` local supervised launch

**Verified running November 16, 2026 UTC.** Open on the Windows host:

http://127.0.0.1:18330/canvas

This is the first working, prompt-driven local Qwen/OpenHands coding workflow.
It is **supervised and manually approved**, not the hardened Satelligence
Gate 2/3 controller and not a general unattended agent certification.

## Start and submit a prompt

Double-click **Satelligence - Prompt Studio** on the Windows Desktop.
Or use the existing versioned PowerShell launcher:
`pwsh -NoProfile -File .\agent-canvas\Start-Qwen-Agent.ps1 -OpenBrowser`

Open **Satelligence - Starter Prompt.txt** on the Desktop, or copy
`agent-canvas/prompts/SATELLIGENCE_LOCAL_ITERATION.md` into a NEW OpenHands
conversation. Write one small MTerm-CLI improvement at its end. If omitted,
the agent proposes a small read-only task and asks for approval. After reviewing,
reply `Yes, I approve, continue` for that task, and approve individual
tool actions inside the Canvas UI. Require real tests and review the diff.
Do not push, merge, deploy, or commit automatically.

## Actually verified security boundary

- HTTP 200 from both `/alive` and `/canvas` at Windows loopback port 18330.
- Pinned image `ghcr.io/openhands/agent-canvas:1.40.0` (digest-locked).
- The single writable Windows host project bind is the clean
  `C:\Tools\Dev\MTech-Qwen-Agent\projects\MTerm-CLI` clone, mounted at
  `/projects/MTerm-CLI`.
- The image itself declares an ANONYMOUS Docker scratch volume at
  `/projects`. This does NOT mount the Windows parent projects directory.
  The previous recreation had inherited a parent Windows bind; it was
  stopped and corrected by recreating only the supervised container
  without deleting the named state volume.
- The named `mtech-qwen-agent-state` volume keeps prior Canvas settings and
  conversations. No Docker socket is mounted, privilege escalation is
  disabled, all Linux capabilities are dropped, 4 GiB memory and 2 CPU
  limits apply, and browser port publication is loopback-only.
- The container can reach the local LM Studio endpoint using
  `host.docker.internal:1234`. The local API lists the loaded `mtech-local`
  model with 24,576 context. This validates connectivity; the saved
  per-conversation selected model should still be reviewed in the UI.
- The existing operator start and verification scripts passed without
  touching Satelligence's separate Gate 2/3 worker or task database.
- Five policy regression tests passed. Startup now verifies actual bind
  mounts and allowed port *after* Docker starts, failing closed if a parent
  Windows project bind returns. Startup health polling accommodates
  first-run backend initialization. Desktop icons and a local prompt copy
  were created and verified.

## Explicit limits

This supervised legacy OpenHands container uses Docker's default bridge
network, so it is **not egress-blocked**. The prompt's no-network rule is
a user instruction, not an enforced network sandbox. Never paste secrets,
grant broad host directories, or expose this UI via Cloudflare without
a separate authenticated, security-reviewed deployment.

The hardened Satelligence Gate 2 read-only continuity remains PASS.
The first Gate 3 automated coding task remains `blocked_isolation` following
a verifier handoff error. Its exact model-authored one-expression source edit
was independently GREEN and salvaged as a separate LOCAL MTerm commit
`6df495494a6f7b3ef6cfec5093f9d3344e86b9e7`, not as a successful
task-owned commit. The controller parser fix was separately committed and
tested, but Gate 3 end-to-end automatic coding/commit is NOT yet certified.
No previous task was reset or requeued, and no production changes were merged.

## Future direction

Use this local supervised interface now. To enable prompt-driven improvements
to Satelligence's **controller itself**, provision a separate clean development
clone or an authenticated project-selecting UI. Do not mount the hardened
controller worktree, task SQLite or relay signing key into Canvas.

After the local prompt experience is proven, a remote interface on
M-TechLabs.com needs authentication, per-user authorization, origin/CSRF
protection and an independently reviewed restricted network path. No public
tunnel or remote browser service has been enabled by this delivery.
