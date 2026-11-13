#requires -Version 7.0
[CmdletBinding()]
param([switch]$OpenBrowser)
$ErrorActionPreference = 'Stop'
$folder = Split-Path $MyInvocation.MyCommand.Path -Parent
$projectDir = 'C:\Tools\Dev\MTech-Qwen-Agent\projects'
$repo = Join-Path $projectDir 'MTerm-CLI'
$compose = Join-Path $folder 'compose.yaml'
$env:MTECH_QWEN_PROJECTS_PATH = $projectDir.Replace('\', '/')
if (!(Test-Path (Join-Path $repo '.git'))) { throw "Sandbox repository missing: $repo" }
if (!(Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker CLI is missing.' }
$null = docker info --format '{{.ServerVersion}}'
if ($LASTEXITCODE -ne 0) { throw 'Docker Desktop is not running.' }
$models = $null
try { $models = Invoke-RestMethod -Uri 'http://127.0.0.1:1234/api/v1/models' -TimeoutSec 6 -NoProxy }
catch { Write-Output 'LM Studio local API is stopped; starting the managed local model.' }
$selected = @($models.models | Where-Object { $_.key -eq 'qwen3.8-27b' -and @($_.loaded_instances).Count -gt 0 })
if ($selected.Count -ne 1) {
    $python = (Get-Command python.exe -ErrorAction Stop).Source
    & $python (Join-Path $folder '..\scripts\local_ai.py') start --console
    if ($LASTEXITCODE -ne 0) { throw 'The managed local Qwen launcher failed.' }
    $models = Invoke-RestMethod -Uri 'http://127.0.0.1:1234/api/v1/models' -TimeoutSec 8 -NoProxy
    $selected = @($models.models | Where-Object { $_.key -eq 'qwen3.8-27b' -and @($_.loaded_instances).Count -gt 0 })
    if ($selected.Count -ne 1) { throw 'Qwen was not loaded successfully.' }
}
docker compose -f $compose -p mtech-qwen-agent config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Agent Compose configuration invalid.' }
docker compose -f $compose -p mtech-qwen-agent up -d --no-build
if ($LASTEXITCODE -ne 0) { throw 'Qwen Agent container could not start.' }
Write-Output 'Agent Canvas: http://127.0.0.1:18330/canvas'
Write-Output 'Model: local Qwen / LM Studio (no OpenAI billing key)'
Write-Output 'Workspace: isolated copy of MTerm-CLI'
# Avoid opening the browser before the isolated agent backend is ready.
$ready = $false
for ($i = 0; $i -lt 45; $i++) {
    try {
        $response = Invoke-WebRequest 'http://127.0.0.1:18330/alive' -NoProxy -TimeoutSec 3 -UseBasicParsing
        if ($response.StatusCode -eq 200) { $ready = $true; break }
    } catch { }
    Start-Sleep -Seconds 1
}
if (!$ready) { throw 'Agent Canvas did not become healthy. Inspect the dedicated container logs.' }
Write-Output 'Agent Canvas health: PASS'
if ($OpenBrowser) { Start-Process 'http://127.0.0.1:18330/canvas' }
