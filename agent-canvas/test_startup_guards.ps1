#requires -Version 7.0
<#
Offline regression fixture for Start-Qwen-Agent.ps1. Run with:
  pwsh -NoProfile -File .\agent-canvas\test_startup_guards.ps1
Use -StartupScript with an original-source copy to reproduce RED without
editing the candidate. Both cases deliberately expose an already-loaded model.

The wrapper creates a fresh PowerShell child. The child clears PATH and stubs
every Docker, Python, HTTP, sleep and browser call. A narrow source-interface
check rejects new commands before execution. This tests this reviewed script;
it is not a sandbox for arbitrary untrusted PowerShell.
#>
[CmdletBinding()]
param(
    [string]$StartupScript = (Join-Path $PSScriptRoot 'Start-Qwen-Agent.ps1'),
    [switch]$FixtureChild
)
$ErrorActionPreference = 'Stop'
if ($MyInvocation.InvocationName -eq '.') { throw 'Run this fixture as a script; do not dot-source it.' }
$startupPath = (Resolve-Path -LiteralPath $StartupScript).Path
if (!$FixtureChild) {
    $engineName = if ($IsWindows) { 'pwsh.exe' } else { 'pwsh' }
    & (Join-Path $PSHOME $engineName) -NoLogo -NoProfile -NonInteractive -File $PSCommandPath -StartupScript $startupPath -FixtureChild
    exit $LASTEXITCODE
}

# Reject unsupported command paths or dynamic calls instead of falling through
# to a real executable, module-qualified network cmdlet, or .NET process API.
$tokens = $null
$parseErrors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($startupPath, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count) { throw 'Startup source did not parse; fixture refused execution.' }
$allowedCommands = @(
    'Split-Path', 'Join-Path', 'Test-Path', 'Get-Command', 'docker',
    'ConvertFrom-Json', 'Where-Object', 'Out-Null', 'Write-Output',
    'Invoke-RestMethod', 'Invoke-WebRequest', 'Start-Sleep', 'Start-Process'
)
$commands = @($ast.FindAll({ param($node) $node -is [System.Management.Automation.Language.CommandAst] }, $true))
foreach ($command in $commands) {
    $name = $command.GetCommandName()
    if ($command.Redirections.Count -or $command.InvocationOperator -eq 'Dot') {
        throw 'Unsupported redirection or dot-source; fixture refused execution.'
    }
    if (!$name) {
        if ($command.InvocationOperator -ne 'Ampersand' -or $command.CommandElements[0].Extent.Text -cne '$python') {
            throw 'Unsupported dynamic command; fixture refused execution.'
        }
    } elseif ($name -notin $allowedCommands) {
        throw "Unsupported startup command '$name'; fixture refused execution."
    }
}
$pythonAssignments = @($ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.AssignmentStatementAst] -and
    $node.Left -is [System.Management.Automation.Language.VariableExpressionAst] -and
    $node.Left.VariablePath.UserPath -eq 'python'
}, $true))
if ($pythonAssignments.Count -ne 1 -or
    ($pythonAssignments[0].Right.Extent.Text -replace '\s+', '') -cne '(Get-Commandpython.exe-ErrorActionStop).Source') {
    throw 'Python command must come from the intercepted Get-Command; fixture refused execution.'
}
$unsupportedNodes = @($ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -or
    $node -is [System.Management.Automation.Language.TypeExpressionAst] -or
    $node -is [System.Management.Automation.Language.UsingStatementAst] -or
    ($node -is [System.Management.Automation.Language.InvokeMemberExpressionAst] -and
        ($node.Static -or $node.Member.Value -notin @('Replace', 'ToLowerInvariant', 'EndsWith')))
}, $true))
if ($unsupportedNodes.Count) { throw 'Unsupported source operation; fixture refused execution.' }
$startupHash = (Get-FileHash -LiteralPath $startupPath -Algorithm SHA256).Hash.ToLowerInvariant()
$startupFolder = Split-Path $startupPath -Parent
# Mocks called from another script must not depend on that script's $script:
# scope. These uniquely named globals exist only in the fresh fixture child.
$global:SatelligenceStartupFixtureCompose = Join-Path $startupFolder 'compose.yaml'
$global:SatelligenceStartupFixtureLauncher = Join-Path $startupFolder '..\scripts\local_ai.py'
$global:SatelligenceStartupFixtureRuntime = @'
[{"State":{"Running":true},"Mounts":[{"Type":"bind","Source":"C:/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI","Destination":"/projects/MTerm-CLI","RW":true},{"Type":"volume","Name":"mtech-qwen-agent-state","Destination":"/home/openhands/.openhands","RW":true},{"Type":"volume","Name":"fixture-scratch","Destination":"/projects","RW":true}],"HostConfig":{"Privileged":false,"PortBindings":{"8000/tcp":[{"HostIp":"127.0.0.1","HostPort":"18330"}]}}}]
'@

function Stop-FixtureUnexpected([string]$Message) {
    [void]$global:SatelligenceStartupFixtureState.Violations.Add($Message)
    throw "Fixture blocked unexpected operation: $Message"
}
function Get-Command {
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Name)
    switch ($Name) {
        'docker' { return [pscustomobject]@{ Source = 'docker' } }
        'python.exe' { return [pscustomobject]@{ Source = 'Invoke-FixturePython' } }
        default { Stop-FixtureUnexpected 'command discovery' }
    }
}
function Test-Path {
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Path)
    if ($Path.Replace('\', '/') -ne 'C:/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI/.git') {
        Stop-FixtureUnexpected 'repository path check'
    }
    return $true
}
function Invoke-FixturePython {
    if ($args.Count -ne 3 -or $args[0] -ne $global:SatelligenceStartupFixtureLauncher -or $args[1] -ne 'start' -or $args[2] -ne '--console') {
        Stop-FixtureUnexpected 'managed Python arguments'
    }
    $global:SatelligenceStartupFixtureState.PythonCalls++
    [void]$global:SatelligenceStartupFixtureState.Events.Add('python-start')
    $global:LASTEXITCODE = $global:SatelligenceStartupFixtureState.PythonExitCode
}
function docker {
    $arguments = $args -join '|'
    $prefix = "compose|-f|$global:SatelligenceStartupFixtureCompose|-p|mtech-qwen-agent|"
    $global:LASTEXITCODE = 0
    switch ($arguments) {
        'info|--format|{{.ServerVersion}}' {
            [void]$global:SatelligenceStartupFixtureState.Events.Add('docker-info')
            return 'fixture-only'
        }
        ($prefix + 'config|--quiet') {
            [void]$global:SatelligenceStartupFixtureState.Events.Add('compose-config')
            return
        }
        ($prefix + 'up|-d|--no-build') {
            $global:SatelligenceStartupFixtureState.ComposeUpCalls++
            [void]$global:SatelligenceStartupFixtureState.Events.Add('compose-up')
            return
        }
        'inspect|mtech-qwen-agent-canvas' {
            [void]$global:SatelligenceStartupFixtureState.Events.Add('docker-inspect')
            return $global:SatelligenceStartupFixtureRuntime
        }
        default { Stop-FixtureUnexpected 'Docker arguments' }
    }
}
function Invoke-RestMethod {
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Uri, [int]$TimeoutSec, [switch]$NoProxy)
    if ($Uri -ne 'http://127.0.0.1:1234/api/v1/models' -or !$NoProxy) {
        Stop-FixtureUnexpected 'model inventory request'
    }
    [void]$global:SatelligenceStartupFixtureState.Events.Add('native-inventory')
    # The old key-only shortcut accepts this and skips the authoritative Python
    # launcher, which must make BOTH regression cases fail against old source.
    return [pscustomobject]@{ models = @([pscustomobject]@{
        type = 'llm'; key = 'qwen3.8-27b'; loaded_instances = @([pscustomobject]@{
            id = 'mtech-local'; config = [pscustomobject]@{ context_length = 24576; parallel = 1 }
        })
    }) }
}
function Invoke-WebRequest {
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Uri, [int]$TimeoutSec, [switch]$NoProxy, [switch]$UseBasicParsing)
    if ($Uri -ne 'http://127.0.0.1:18330/alive' -or !$NoProxy) {
        Stop-FixtureUnexpected 'Canvas health request'
    }
    [void]$global:SatelligenceStartupFixtureState.Events.Add('canvas-alive')
    return [pscustomobject]@{ StatusCode = 200 }
}
function Start-Sleep { Stop-FixtureUnexpected 'readiness retry' }
function Start-Process { Stop-FixtureUnexpected 'browser or process launch' }

function Invoke-GuardCase([string]$Name, [int]$PythonExitCode, [bool]$ExpectFailure) {
    $global:SatelligenceStartupFixtureState = @{
        PythonExitCode = $PythonExitCode; PythonCalls = 0; ComposeUpCalls = 0
        Events = [System.Collections.Generic.List[string]]::new()
        Violations = [System.Collections.Generic.List[string]]::new()
    }
    $global:LASTEXITCODE = 0
    $caught = $null
    try { & $startupPath | Out-Null } catch { $caught = $_.Exception.Message }
    $failures = [System.Collections.Generic.List[string]]::new()
    if ($global:SatelligenceStartupFixtureState.PythonCalls -ne 1) { [void]$failures.Add('Managed Python must run exactly once.') }
    if ($ExpectFailure) {
        if ($caught -notmatch '^The managed local Qwen launcher failed[.;]') { [void]$failures.Add('Managed failure must terminate with the launcher error.') }
        if ($global:SatelligenceStartupFixtureState.ComposeUpCalls -ne 0) { [void]$failures.Add('Compose up must not run after managed failure.') }
    } else {
        if ($null -ne $caught) { [void]$failures.Add('Successful delegated startup must finish without an exception.') }
        if ($global:SatelligenceStartupFixtureState.ComposeUpCalls -ne 1) { [void]$failures.Add('Successful startup must call compose up exactly once.') }
        $pythonIndex = $global:SatelligenceStartupFixtureState.Events.IndexOf('python-start')
        $composeIndex = $global:SatelligenceStartupFixtureState.Events.IndexOf('compose-up')
        if ($pythonIndex -lt 0 -or $composeIndex -le $pythonIndex) { [void]$failures.Add('Managed Python must precede compose up.') }
    }
    if ($global:SatelligenceStartupFixtureState.Violations.Count) { [void]$failures.Add('An operation escaped the expected fixture interface and was blocked.') }
    return [pscustomobject]@{
        name = $Name; passed = ($failures.Count -eq 0)
        python_calls = $global:SatelligenceStartupFixtureState.PythonCalls
        compose_up_calls = $global:SatelligenceStartupFixtureState.ComposeUpCalls
        events = $global:SatelligenceStartupFixtureState.Events.ToArray()
        failures = $failures.ToArray()
        caught = if ($caught) { $caught.Substring(0, [Math]::Min(300, $caught.Length)) } else { $null }
    }
}

$previousPath = [Environment]::GetEnvironmentVariable('PATH', 'Process')
$previousProjectPath = [Environment]::GetEnvironmentVariable('MTECH_QWEN_PROJECTS_PATH', 'Process')
try {
    $env:PATH = ''
    $cases = @(
        Invoke-GuardCase 'managed_failure_blocks_compose' 23 $true
        Invoke-GuardCase 'managed_success_precedes_compose' 0 $false
    )
} finally {
    [Environment]::SetEnvironmentVariable('PATH', $previousPath, 'Process')
    [Environment]::SetEnvironmentVariable('MTECH_QWEN_PROJECTS_PATH', $previousProjectPath, 'Process')
}
$passed = @($cases | Where-Object { $_.passed }).Count
[pscustomobject]@{
    fixture = 'satelligence-startup-guards'; startup_sha256 = $startupHash
    offline = $true; passed = $passed; total = $cases.Count; cases = $cases
} | ConvertTo-Json -Depth 7
if ($passed -ne $cases.Count) { exit 1 }
exit 0
