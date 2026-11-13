[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$python = (Get-Command python.exe -ErrorAction Stop).Source
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
if (!(Test-Path $pythonw)) { throw 'pythonw.exe is required to launch without a terminal window.' }
$desktop = [Environment]::GetFolderPath('Desktop')
$icon = Join-Path $env:LOCALAPPDATA 'Programs\LM Studio\LM Studio.exe'
$shell = New-Object -ComObject WScript.Shell
foreach ($item in @(
    @{Name='M-TechLabs Local AI'; Action='start'; Description='Start the verified local Qwen model in LM Studio. Localhost only; no automatic idle unload; use Release GPU when done.'},
    @{Name='Local AI - Release GPU'; Action='stop'; Description='Unload the managed local model before gaming; leave cloud coding tools untouched.'}
)) {
    $path = Join-Path $desktop ($item.Name + '.lnk')
    $shortcut = $shell.CreateShortcut($path)
    $shortcut.TargetPath = $pythonw
    $shortcut.Arguments = '"' + (Join-Path $root 'scripts\local_ai.py') + '" ' + $item.Action
    $shortcut.WorkingDirectory = $root
    $shortcut.IconLocation = $icon + ',0'
    $shortcut.Description = $item.Description
    $shortcut.Save()
    Write-Output $path
}
