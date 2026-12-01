#requires -Version 7.0
[CmdletBinding()]
param([switch]$OpenBrowser)
$ErrorActionPreference = 'Stop'
$folder = Split-Path $MyInvocation.MyCommand.Path -Parent
Import-Module (Join-Path $folder 'PromptStudio.Common.psm1') -ErrorAction Stop
$projectDir = 'C:\Tools\Dev\MTech-Qwen-Agent\projects'
$repo = Join-Path $projectDir 'MTerm-CLI'
$compose = Join-Path $folder 'compose.yaml'
$env:MTECH_QWEN_PROJECTS_PATH = $projectDir.Replace('\', '/')
if (!(Test-Path (Join-Path $repo '.git'))) { throw 'The reviewed sandbox repository is missing.' }
if (!(Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker CLI is missing.' }
$null = Invoke-PromptStudioDocker -Arguments @('info', '--format', '{{.ServerVersion}}') -FailureMessage 'Docker Desktop is not available.'

# Validate desired configuration and any existing container before model startup.
# Only a successful exact-name query can establish that a fresh create is needed.
$raw = Invoke-PromptStudioDocker -Arguments @('compose', '-f', $compose, '-p', 'mtech-qwen-agent', 'config', '--format', 'json') -FailureMessage 'Agent Compose configuration could not be read.'
Assert-PromptStudioCompose (ConvertFrom-PromptStudioDockerJson $raw)
$image = Get-PromptStudioImage
$existingId = Get-PromptStudioContainerId
if ($existingId) {
    $existing = Get-PromptStudioRuntime -ContainerId $existingId
    Assert-PromptStudioRuntime -Runtime $existing -Image $image -AllowStopped
} else {
    Assert-PromptStudioStateVolume
}

# This shared model-key, alias and active-profile contract also verifies native
# inventory after a new load. It does not run inference.
$python = (Get-Command python.exe -ErrorAction Stop).Source
& $python (Join-Path $folder '..\scripts\local_ai.py') start --console
if ($LASTEXITCODE -ne 0) { throw 'The managed local Qwen launcher failed; Agent Canvas was not started.' }
$null = Invoke-PromptStudioDocker -Arguments @('compose', '-f', $compose, '-p', 'mtech-qwen-agent', 'up', '-d', '--no-build', '--pull', 'never') -FailureMessage 'Qwen Agent container could not start.'

$ownedId = Get-PromptStudioContainerId
if (!$ownedId) { throw 'Compose did not leave an identifiable dedicated Canvas container.' }
# Establish ownership before permitting cleanup; never stop a replacement by name.
$running = Get-PromptStudioRuntime -ContainerId $ownedId
try {
    Assert-PromptStudioRuntime -Runtime $running -Image $image
} catch {
    try {
        $null = Invoke-PromptStudioDocker -Arguments @('stop', $ownedId) -FailureMessage 'Could not stop the captured Canvas container.'
        $stopped = Get-PromptStudioRuntime -ContainerId $ownedId
        if ($stopped.State.Running -isnot [bool] -or $stopped.State.Running -or
            $stopped.State.Restarting -isnot [bool] -or $stopped.State.Restarting -or
            $stopped.State.Paused -isnot [bool] -or $stopped.State.Paused -or
            $stopped.State.Dead -isnot [bool] -or $stopped.State.Dead -or
            $stopped.State.Status -isnot [string] -or
            $stopped.State.Status -cnotin @('exited', 'created')) { throw 'Stop was not confirmed.' }
    } catch { throw 'Canvas runtime checks failed and stopping the captured owned container could not be confirmed. Inspect the dedicated service.' }
    throw 'Canvas runtime checks failed. The captured owned container was confirmed stopped; inspect the dedicated service before retrying.'
}

Wait-PromptStudioReady
Write-Output 'Prompt Studio configuration and backend initialization checks passed.'
Write-Output 'Agent Canvas: http://127.0.0.1:18330/canvas'
Write-Output 'Workspace: the single reviewed MTerm-CLI checkout; regular bridge egress remains available.'
Write-Output 'Inference, selected conversation settings, browser workflow and hardened isolation were not tested.'
if ($OpenBrowser) { Start-Process 'http://127.0.0.1:18330/canvas' }
