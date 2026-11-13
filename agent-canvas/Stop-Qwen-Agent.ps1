#requires -Version 7.0
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$folder = Split-Path $MyInvocation.MyCommand.Path -Parent
$env:MTECH_QWEN_PROJECTS_PATH = 'C:/Tools/Dev/MTech-Qwen-Agent/projects'
docker compose -f (Join-Path $folder 'compose.yaml') -p mtech-qwen-agent stop
if ($LASTEXITCODE -ne 0) { throw 'Failed to stop the dedicated Agent Canvas container.' }
Write-Output 'Qwen Agent Canvas stopped. LM Studio and all other Docker containers were left untouched.'
