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
  @{Name='Stop Qwen Engineering Agent';Script='Stop-Qwen-Agent.ps1';Params='';Desc='Stop only the isolated OpenHands container.'}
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
$site = Join-Path $desktop 'Qwen Engineering Agent.url'
Set-Content -LiteralPath $site -Encoding ascii -Value @('[InternetShortcut]','URL=http://127.0.0.1:18330/canvas')
Write-Output $site
