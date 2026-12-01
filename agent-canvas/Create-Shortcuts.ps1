#requires -Version 7.0
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$folder = Split-Path $MyInvocation.MyCommand.Path -Parent
$desktop = [Environment]::GetFolderPath('Desktop')
$pwsh = (Get-Command pwsh.exe -ErrorAction Stop).Source
$shell = New-Object -ComObject WScript.Shell
foreach($entry in @(
  @{Name='Start Qwen Engineering Agent';Script='Start-Qwen-Agent.ps1';Params=' -OpenBrowser';Desc='Start isolated OpenHands with local Qwen, then open its interface.'},
  @{Name='Stop Qwen Engineering Agent';Script='Stop-Qwen-Agent.ps1';Params='';Desc='Stop only the isolated OpenHands container.'},
  @{Name='Satelligence - Prompt Studio';Script='Start-Qwen-Agent.ps1';Params=' -OpenBrowser';Desc='Start the supervised local Qwen coding interface for one scoped task.'},
  @{Name='Satelligence - Stop Prompt Studio';Script='Stop-Qwen-Agent.ps1';Params='';Desc='Stop only the supervised local coding interface; LM Studio and Satelligence Gate 2 state remain separate.'}
)) {
  $path=Join-Path $desktop ($entry.Name+'.lnk')
  $s=$shell.CreateShortcut($path)
  $s.TargetPath=$pwsh
  $s.Arguments='-NoProfile -File "' + (Join-Path $folder $entry.Script) + '"' + $entry.Params
  $s.WorkingDirectory=$folder
  $s.Description=$entry.Desc
  $s.Save()
  Write-Output $path
}
$satelligenceLink = Join-Path $desktop 'Satelligence Prompt Studio.url'
Set-Content -LiteralPath $satelligenceLink -Encoding ascii -Value @('[InternetShortcut]','URL=http://127.0.0.1:18330/canvas')
Write-Output $satelligenceLink

$starter = Join-Path $folder 'prompts\SATELLIGENCE_LOCAL_ITERATION.md'
if (!(Test-Path -LiteralPath $starter)) { throw 'Satelligence prompt template is missing.' }
$starterDesktop = Join-Path $desktop 'Satelligence - Starter Prompt.txt'
Copy-Item -LiteralPath $starter -Destination $starterDesktop -Force
Write-Output $starterDesktop

$site = Join-Path $desktop 'Qwen Engineering Agent.url'
Set-Content -LiteralPath $site -Encoding ascii -Value @('[InternetShortcut]','URL=http://127.0.0.1:18330/canvas')
Write-Output $site
