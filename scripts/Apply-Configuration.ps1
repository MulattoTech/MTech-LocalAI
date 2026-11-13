#requires -Version 7.0
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$homeDir = Join-Path $HOME '.lmstudio'
$app = Join-Path $env:LOCALAPPDATA 'Programs\LM Studio\LM Studio.exe'
if (Get-Process -Name 'LM Studio' -ErrorAction SilentlyContinue | Where-Object {$_.Path -eq $app}) {
    throw 'Close LM Studio before applying settings. This script will not stop an active app.'
}
$settings = Join-Path $homeDir 'settings.json'
if (!(Test-Path $settings)) { throw 'Launch LM Studio once, then close it, before applying configuration.' }
$backup = Join-Path $root ('.state\settings-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.json')
New-Item -ItemType Directory -Path (Split-Path $backup) -Force | Out-Null
Copy-Item -LiteralPath $settings -Destination $backup
$cfg = Get-Content -LiteralPath $settings -Raw | ConvertFrom-Json
$cfg.developer.jitModelTTL.enabled = $true
$cfg.developer.jitModelTTL.ttlSeconds = 1800
$cfg.developer.showResourceConsumptionWidget = $true
$cfg.developer.allowDevelopmentPlugins = $false
$cfg.developer.autoUpdateExtensionPacks = $false
$cfg.autoLoadBundledLLM = $false
$cfg.enableLocalService = $false
$cfg.ui.showModelFileNameInMyModels = $true
$cfg.defaultContextLength.value = 8192
$cfg | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $settings -Encoding utf8
$deployment = Get-Content (Join-Path $root 'config\deployment.json') -Raw | ConvertFrom-Json
$destination = Join-Path $homeDir ('.internal\user-concrete-model-default-config\' + $deployment.model_path.Replace('/', '\') + '.json')
New-Item -ItemType Directory -Path (Split-Path $destination) -Force | Out-Null
Copy-Item (Join-Path $root 'config\model-defaults.json') $destination -Force
$presets = Join-Path $homeDir 'config-presets'
New-Item -ItemType Directory -Path $presets -Force | Out-Null
Copy-Item (Join-Path $root 'config\mtech-quick.preset.json'),(Join-Path $root 'config\mtech-reason.preset.json') $presets -Force
# Server settings are versioned separately from private application state.
$serverPath = Join-Path $homeDir '.internal\http-server-config.json'
$server = @{}
if (Test-Path -LiteralPath $serverPath) {
    $server = Get-Content -LiteralPath $serverPath -Raw | ConvertFrom-Json -AsHashtable
    $serverBackup = Join-Path $root ('.state\server-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.json')
    Copy-Item -LiteralPath $serverPath -Destination $serverBackup
}
$server.autoStartOnLaunch = $false
$server.networkInterface = '127.0.0.1'
$server.port = [int]$deployment.port
$server.cors = $false
$server.logSensitiveData = $false
$server.logIncomingTokens = $false
$server.verbose = $false
$server | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $serverPath -Encoding utf8
Write-Output 'Configuration applied. No startup task, firewall rule, credentials, or cloud integration was added.'
