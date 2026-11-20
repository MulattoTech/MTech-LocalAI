#requires -Version 7.0
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$folder = Split-Path $MyInvocation.MyCommand.Path -Parent
Import-Module (Join-Path $folder 'PromptStudio.Common.psm1') -ErrorAction Stop
if (!(Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker CLI is missing.' }

# Inspection must succeed before HTTP or any command inside the container.
# Every subsequent exec targets this captured ID, never a replaceable name.
$containerId = Get-PromptStudioContainerId
if (!$containerId) { throw 'The dedicated Canvas container is absent. Verification does not start services.' }
$image = Get-PromptStudioImage
$runtime = Get-PromptStudioRuntime -ContainerId $containerId
Assert-PromptStudioRuntime -Runtime $runtime -Image $image

Assert-PromptStudioEndpoint -Endpoint Models
$root = @(Invoke-PromptStudioDocker -Arguments @('exec', $containerId, 'git', '--no-optional-locks', '-c', 'core.fsmonitor=false',
    '-C', '/projects/MTerm-CLI', 'rev-parse', '--show-toplevel') -FailureMessage 'Cannot verify the repository root inside Canvas.')
Assert-PromptStudioCondition ($root.Count -eq 1 -and $root[0] -ceq '/projects/MTerm-CLI') 'Canvas Git resolved a different repository root.'
# Disable optional Git index refresh writes; no shell chain can mask this exit.
$null = Invoke-PromptStudioDocker -Arguments @('exec', $containerId, 'git', '--no-optional-locks', '-c', 'core.fsmonitor=false',
    '-C', '/projects/MTerm-CLI', 'status', '--short', '--branch') -FailureMessage 'Canvas repository status inspection failed.'
$httpCode = @(Invoke-PromptStudioDocker -Arguments @('exec', $containerId, 'curl', '--disable', '--noproxy', '*', '--proto', '=http',
    '--connect-timeout', '3', '--max-time', '8', '--max-redirs', '0', '--max-filesize', '65536', '--fail', '--silent', '--show-error',
    '--output', '/dev/null', '--write-out', '%{http_code}', 'http://host.docker.internal:1234/v1/models') -FailureMessage 'Canvas could not reach the local LM inventory endpoint successfully.')
Assert-PromptStudioCondition ($httpCode.Count -eq 1 -and $httpCode[0] -ceq '200') 'Canvas LM inventory request did not return HTTP 200; redirects are not followed.'
Assert-PromptStudioEndpoint -Endpoint Canvas
Assert-PromptStudioReady

Write-Output 'SUPERVISED_PROMPT_STUDIO_VERIFICATION_PASS'
Write-Output 'Observed: reviewed runtime configuration, exact repository root, readable Git status, LM inventory HTTP 200, Canvas HTML route and backend initialization.'
Write-Output 'Not tested: loaded model identity, selected conversation settings, inference, browser interaction, tool execution or hardened isolation.'
