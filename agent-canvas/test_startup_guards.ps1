#requires -Version 7.0
<#
Offline behavioral regression suite for the reviewed Start/Verify scripts.
  pwsh -NoProfile -File .\agent-canvas\test_startup_guards.ps1
For RED, pass -StartupScript and -VerifyScript from the saved baseline folder.

The wrapper always starts a fresh child. That child checks an explicit reviewed
source bundle, clears PATH, installs global no-fallback mocks, and replaces only
HTTP transport and monotonic time in the cached reviewed module. No Docker,
Python, browser, sleep, network request, model load, or service startup is real.
Source approval canonicalizes UTF-8 CRLF to LF only. Unknown source bytes refuse
execution. This is a test fixture for reviewed code, not an arbitrary-code sandbox.
#>
[CmdletBinding()]
param(
    [string]$StartupScript = (Join-Path $PSScriptRoot 'Start-Qwen-Agent.ps1'),
    [string]$VerifyScript,
    [switch]$FixtureChild
)
$ErrorActionPreference = 'Stop'
$WarningPreference = 'SilentlyContinue'
if ($MyInvocation.InvocationName -eq '.') { throw 'Run this fixture as a script; do not dot-source it.' }
$startupPath = (Resolve-Path -LiteralPath $StartupScript).Path
if (!$VerifyScript) { $VerifyScript = Join-Path (Split-Path $startupPath -Parent) 'Verify-Qwen-Agent.ps1' }
$verifyPath = (Resolve-Path -LiteralPath $VerifyScript).Path
if (!$FixtureChild) {
    $engineName = if ($IsWindows) { 'pwsh.exe' } else { 'pwsh' }
    & (Join-Path $PSHOME $engineName) -NoLogo -NoProfile -NonInteractive -File $PSCommandPath -StartupScript $startupPath -VerifyScript $verifyPath -FixtureChild
    exit $LASTEXITCODE
}

function Get-FixtureSourceFingerprint([string]$Path) {
    if ([System.IO.FileInfo]::new($Path).Length -gt 1048576) { throw 'Source exceeds the reviewed fixture size bound.' }
    $bytes = [System.IO.File]::ReadAllBytes($Path)
    $utf8 = [System.Text.UTF8Encoding]::new($false, $true)
    $canonical = $utf8.GetBytes($utf8.GetString($bytes).Replace("`r`n", "`n"))
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        return [pscustomobject]@{
            raw = ([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-', '').ToLowerInvariant()
            canonical = ([BitConverter]::ToString($sha.ComputeHash($canonical))).Replace('-', '').ToLowerInvariant()
        }
    } finally { $sha.Dispose() }
}
# Explicit independent-review approvals, never learned from the current files.
# Add a candidate bundle only after reviewing all three source files together.
$approvedBundles = @(
    @{ Name = 'published-936909f';
       Start = '0a2adf9d4ea7c7b99ec25e25c358fd5a989a5ae801588db5973a8007451648ed';
       Verify = '40e32abeda2b2116aa28a29d8bb31a74592ded7dcd56bfe2d5024d46c8b572eb';
       Module = $null },
    @{ Name = 'reviewed-sat-b01b';
       Start = '422ff73c05da706bf0f032a4d05e9f23836b2c386bc0cc1712b35bea558ce0d3';
       Verify = '956119d12a5cbb6c52f3ff69a26d315a87c1410ee885876548cb7d9af531e5f5';
       Module = 'a695a288b63afb643ed68fb3bafc74dd78a2c8c532f4d613578e1621c4dad2a0' }
)
$source = @{ Start = Get-FixtureSourceFingerprint $startupPath; Verify = Get-FixtureSourceFingerprint $verifyPath }
$bundle = @($approvedBundles | Where-Object { $_.Start -ceq $source.Start.canonical -and $_.Verify -ceq $source.Verify.canonical })
if ($bundle.Count -ne 1) { throw 'Unreviewed Start/Verify source bundle; fixture refused execution.' }
$modulePath = Join-Path (Split-Path $startupPath -Parent) 'PromptStudio.Common.psm1'
if ($bundle[0].Module) {
    if ((Split-Path $startupPath -Parent) -cne (Split-Path $verifyPath -Parent)) { throw 'Reviewed scripts must share their reviewed module folder.' }
    $source.Module = Get-FixtureSourceFingerprint $modulePath
    if ($source.Module.canonical -cne $bundle[0].Module) { throw 'Unreviewed shared module; fixture refused execution.' }
}
$global:SatelligenceFixtureScripts = @{ Start = $startupPath; Verify = $verifyPath }
$global:SatelligenceFixtureData = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot 'tests/prompt_studio_fixture.json'))
$global:SatelligenceLegacyWorkspaceCommand = 'pwd; git -C /projects/MTerm-CLI rev-parse --show-toplevel; git -C /projects/MTerm-CLI status --short --branch; curl -sS -o /dev/null -w "LMHTTP:%{http_code}\n" http://host.docker.internal:1234/v1/models'
. (Join-Path $PSScriptRoot 'tests/PromptStudio-Fixture.ps1')
if ($bundle[0].Module) {
    # Start/Verify deliberately import without -Force and reuse this module.
    # The reviewed transport body can never make a real request in this suite.
    $module = Import-Module $modulePath -PassThru -DisableNameChecking -ErrorAction Stop
    & $module {
        function script:Invoke-PromptStudioHttpTransport([string]$Uri, [int]$TimeoutMilliseconds) {
            return Invoke-SatelligenceFixtureHttpTransport -Uri $Uri -TimeoutMilliseconds $TimeoutMilliseconds
        }
        function script:Get-PromptStudioMonotonicMilliseconds { return [double]$global:SatelligenceFixture.Clock }
    }
}

$previousPath = [Environment]::GetEnvironmentVariable('PATH', 'Process')
$previousProjectPath = [Environment]::GetEnvironmentVariable('MTECH_QWEN_PROJECTS_PATH', 'Process')
try {
    $env:PATH = ''
    $cases = @(
        # Retained SAT-B01 authoritative managed-launcher regressions.
        Invoke-SatelligenceGuardCase 'managed_failure_blocks_compose' Start -Arrange { param($s) $s.PythonExit = 23 } -ExpectFailure -ManagedFailure
        Invoke-SatelligenceGuardCase 'managed_success_precedes_compose' Start
        Invoke-SatelligenceGuardCase 'verify_complete_success' Verify
        Invoke-SatelligenceGuardCase 'fresh_create_validates_before_model' Start -Arrange { param($s) $s.ContainerExists = $false } -FreshCreate
        Invoke-SatelligenceGuardCase 'fresh_create_without_old_volume' Start -Arrange { param($s) $s.ContainerExists = $false; $s.StateVolumeExists = $false } -FreshCreate
        Invoke-SatelligenceGuardCase 'initializing_then_ready' Start -Arrange {
            param($s)
            $s.ReadyQueue.Enqueue(@{ StatusCode = 503; ContentType = 'application/json'; Content = '{"status":"initializing"}' })
        } -MinimumReadyProbes 2
        Invoke-SatelligenceGuardCase 'image_missing_cmd_is_compatible' Verify -Arrange { param($s) [void]$s.Data.image.Config.Remove('Cmd') }
        Invoke-SatelligenceGuardCase 'docker_desktop_host_path_form' Verify -Arrange { param($s) $s.Data.runtime.Mounts[1].Source = '/run/desktop/mnt/host/c/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI' }
        Invoke-SatelligenceGuardCase 'legacy_docker_host_path_form' Verify -Arrange { param($s) $s.Data.runtime.Mounts[1].Source = '/host_mnt/c/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI' }
    )
    $runtimeFailures = [ordered]@{
        wrong_drive_same_suffix = { param($s) $s.Data.runtime.Mounts[1].Source = 'D:/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI' }
        wrong_root_same_suffix = { param($s) $s.Data.runtime.Mounts[1].Source = 'C:/Other/MTech-Qwen-Agent/projects/MTerm-CLI' }
        extra_readonly_bind = { param($s) $s.Data.runtime.Mounts += @{ Type = 'bind'; Source = 'C:/Other'; Destination = '/other'; RW = $false; Propagation = 'rprivate' } }
        extra_volume = { param($s) $s.Data.runtime.Mounts += @{ Type = 'volume'; Name = 'other'; Source = '/var/lib/docker/volumes/other/_data'; Destination = '/other'; RW = $true } }
        missing_scratch = { param($s) $s.Data.runtime.Mounts = @($s.Data.runtime.Mounts | Where-Object { $_.Destination -ne '/projects' }) }
        wrong_state_volume = { param($s) $s.Data.runtime.Mounts[2].Name = 'another-state-volume' }
        foreign_volume_driver = { param($s) $s.Data.volumes[0].Driver = 'nfs' }
        volume_driver_options = { param($s) $s.Data.volumes[1].Options = @{ type = 'none'; device = 'PRIVATE_FIXTURE_PATH'; o = 'bind' } }
        readonly_project = { param($s) $s.Data.runtime.Mounts[1].RW = $false }
        string_project_mode = { param($s) $s.Data.runtime.Mounts[1].RW = 'true' }
        shared_project_propagation = { param($s) $s.Data.runtime.Mounts[1].Propagation = 'rshared' }
        extra_port = { param($s) $s.Data.runtime.HostConfig.PortBindings['9000/tcp'] = @(@{ HostIp = '127.0.0.1'; HostPort = '19000' }) }
        missing_port = { param($s) $s.Data.runtime.HostConfig.PortBindings = @{} }
        public_port = { param($s) $s.Data.runtime.HostConfig.PortBindings['8000/tcp'][0].HostIp = '0.0.0.0' }
        wrong_host_port = { param($s) $s.Data.runtime.HostConfig.PortBindings['8000/tcp'][0].HostPort = '18331' }
        wrong_image_id = { param($s) $s.Data.runtime.Image = 'sha256:' + ('e' * 64) }
        unpinned_image_reference = { param($s) $s.Data.runtime.Config.Image = 'ghcr.io/openhands/agent-canvas:1.40.0' }
        root_user = { param($s) $s.Data.runtime.Config.User = '0' }
        unexpected_command = { param($s) $s.Data.runtime.Config.Cmd = @('sh') }
        unexpected_entrypoint = { param($s) $s.Data.runtime.Config.Entrypoint = @('/bin/sh') }
        wrong_working_directory = { param($s) $s.Data.runtime.Config.WorkingDir = '/other' }
        privileged = { param($s) $s.Data.runtime.HostConfig.Privileged = $true }
        missing_privileged_field = { param($s) [void]$s.Data.runtime.HostConfig.Remove('Privileged') }
        missing_cap_drop = { param($s) $s.Data.runtime.HostConfig.CapDrop = @() }
        added_capability = { param($s) $s.Data.runtime.HostConfig.CapAdd = @('SYS_ADMIN') }
        extra_security_option = { param($s) $s.Data.runtime.HostConfig.SecurityOpt += 'seccomp=unconfined' }
        attached_device = { param($s) $s.Data.runtime.HostConfig.Devices = @(@{ PathOnHost = '/dev/example'; PathInContainer = '/dev/example'; CgroupPermissions = 'rwm' }) }
        unbounded_memory = { param($s) $s.Data.runtime.HostConfig.Memory = 0 }
        boolean_memory = { param($s) $s.Data.runtime.HostConfig.Memory = $true }
        wrong_swap = { param($s) $s.Data.runtime.HostConfig.MemorySwap = -1 }
        wrong_cpu_limit = { param($s) $s.Data.runtime.HostConfig.NanoCpus = 3000000000 }
        wrong_pid_limit = { param($s) $s.Data.runtime.HostConfig.PidsLimit = 512 }
        automatic_restart = { param($s) $s.Data.runtime.HostConfig.RestartPolicy.Name = 'always' }
        wrong_network_mode = { param($s) $s.Data.runtime.HostConfig.NetworkMode = 'host' }
        extra_network = { param($s) $s.Data.runtime.NetworkSettings.Networks.other = @{} }
        malformed_network_map = { param($s) $s.Data.runtime.NetworkSettings.Networks = 'bridge' }
        wrong_compose_owner = { param($s) $s.Data.runtime.Config.Labels['com.docker.compose.project'] = 'other-project' }
        wrong_runtime_endpoint = { param($s) $s.Data.runtime.Config.Env = @($s.Data.runtime.Config.Env | Where-Object { $_ -notlike 'LLM_BASE_URL=*' }) + 'LLM_BASE_URL=http://example.invalid/v1' }
        extra_runtime_env = { param($s) $s.Data.runtime.Config.Env += 'PRIVATE_FIXTURE_TOKEN=must-not-be-printed' }
        duplicate_runtime_env = { param($s) $s.Data.runtime.Config.Env += $s.Data.runtime.Config.Env[0] }
    }
    foreach ($kind in @('Start', 'Verify')) {
        foreach ($name in $runtimeFailures.Keys) {
            $cases += Invoke-SatelligenceGuardCase "runtime_${kind}_$name" $kind -Arrange $runtimeFailures[$name] -ExpectFailure -NoWork
        }
    }
    $nativeFailures = [ordered]@{
        enumeration_failure = { param($s) $s.ListExit = 9 }
        image_inspect_failure = { param($s) $s.ImageExit = 9 }
        container_inspect_failure = { param($s) $s.InspectExit = 9 }
        malformed_inspect = { param($s) $s.InspectMalformed = $true }
        volume_inspect_failure = { param($s) $s.VolumeExit = 9 }
    }
    foreach ($kind in @('Start', 'Verify')) {
        foreach ($name in $nativeFailures.Keys) {
            $cases += Invoke-SatelligenceGuardCase "native_${kind}_$name" $kind -Arrange $nativeFailures[$name] -ExpectFailure -NoWork
        }
    }
    $composeFailures = [ordered]@{
        config_failure = { param($s) $s.ComposeExit = 9 }
        same_suffix_wrong_root = { param($s) $s.Data.compose.services.canvas.volumes[1].source = 'C:/Other/MTech-Qwen-Agent/projects/MTerm-CLI' }
        lifecycle_hook = { param($s) $s.Data.compose.services.canvas.post_start = @(@{ command = 'PRIVATE_FIXTURE_HOOK' }) }
        extra_service = { param($s) $s.Data.compose.services.unreviewed = @{ image = 'other' } }
        wrong_endpoint = { param($s) $s.Data.compose.services.canvas.environment.LLM_BASE_URL = 'http://example.invalid/v1' }
    }
    foreach ($name in $composeFailures.Keys) {
        $caseComposeMutation = $composeFailures[$name]
        $cases += Invoke-SatelligenceGuardCase "fresh_compose_$name" Start -Arrange {
            param($s)
            $s.ContainerExists = $false
            & $caseComposeMutation $s
        } -ExpectFailure -NoWork
    }
    $readyFailures = [ordered]@{
        redirect = { param($s) $s.Ready.StatusCode = 302 }
        server_error = { param($s) $s.Ready.StatusCode = 500; $s.Ready.Content = 'PRIVATE_FIXTURE_HTTP_DETAIL' }
        malformed_json = { param($s) $s.Ready.Content = 'PRIVATE_FIXTURE_BAD_JSON' }
        duplicate_status = { param($s) $s.Ready.Content = '{"status":"initializing","status":"ready"}' }
        wrong_content_type = { param($s) $s.Ready.ContentType = 'text/html' }
        wrong_status = { param($s) $s.Ready.Content = '{"status":"ok"}' }
        success_initializing = { param($s) $s.Ready.Content = '{"status":"initializing"}' }
    }
    foreach ($kind in @('Start', 'Verify')) {
        foreach ($name in $readyFailures.Keys) {
            $cases += Invoke-SatelligenceGuardCase "ready_${kind}_$name" $kind -Arrange $readyFailures[$name] -ExpectFailure
        }
    }
    $cases += @(
        Invoke-SatelligenceGuardCase 'fresh_state_volume_query_failure' Start -Arrange { param($s) $s.ContainerExists = $false; $s.VolumeListExit = 9 } -ExpectFailure -NoWork
        Invoke-SatelligenceGuardCase 'fresh_state_volume_options_refused' Start -Arrange { param($s) $s.ContainerExists = $false; $s.Data.volumes[1].Options = @{ type = 'none'; device = 'PRIVATE_FIXTURE_PATH'; o = 'bind' } } -ExpectFailure -NoWork
        Invoke-SatelligenceGuardCase 'start_initializing_deadline' Start -Arrange { param($s) $s.Ready.StatusCode = 503; $s.Ready.Content = '{"status":"initializing"}' } -ExpectFailure -Deadline
        Invoke-SatelligenceGuardCase 'start_unavailable_deadline' Start -Arrange { param($s) $s.Ready.StatusCode = 0 } -ExpectFailure -Deadline
        Invoke-SatelligenceGuardCase 'verify_initializing' Verify -Arrange { param($s) $s.Ready.StatusCode = 503; $s.Ready.Content = '{"status":"initializing"}' } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_unavailable' Verify -Arrange { param($s) $s.Ready.StatusCode = 0 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_absent_container' Verify -Arrange { param($s) $s.ContainerExists = $false } -ExpectFailure -NoWork
        Invoke-SatelligenceGuardCase 'verify_stopped_container' Verify -Arrange { param($s) $s.Data.runtime.State.Running = $false; $s.Data.runtime.State.Status = 'exited'; $s.Data.runtime.NetworkSettings.Ports = @{} } -ExpectFailure -NoWork
        Invoke-SatelligenceGuardCase 'verify_early_git_root_failure' Verify -Arrange { param($s) $s.GitRootExit = 128 } -ExpectFailure -NoLaterCurl
        Invoke-SatelligenceGuardCase 'verify_wrong_git_root' Verify -Arrange { param($s) $s.GitRoot = '/other' } -ExpectFailure -NoLaterCurl
        Invoke-SatelligenceGuardCase 'verify_git_status_failure' Verify -Arrange { param($s) $s.GitStatusExit = 128 } -ExpectFailure -NoLaterCurl
        Invoke-SatelligenceGuardCase 'verify_curl_native_failure' Verify -Arrange { param($s) $s.CurlExit = 7 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_curl_http_failure' Verify -Arrange { param($s) $s.CurlStatus = 500 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_curl_redirect' Verify -Arrange { param($s) $s.CurlStatus = 302 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_canvas_http_failure' Verify -Arrange { param($s) $s.Canvas.StatusCode = 500 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_canvas_redirect' Verify -Arrange { param($s) $s.Canvas.StatusCode = 302 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_canvas_non_html' Verify -Arrange { param($s) $s.Canvas.ContentType = 'application/json'; $s.Canvas.Content = '{}' } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_models_http_failure' Verify -Arrange { param($s) $s.Models.StatusCode = 500 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'verify_models_redirect' Verify -Arrange { param($s) $s.Models.StatusCode = 302 } -ExpectFailure
        Invoke-SatelligenceGuardCase 'start_post_guard_confirmed_stop' Start -Arrange { param($s) $s.PostUp = { param($v) $v.Data.runtime.HostConfig.Privileged = $true } } -ExpectFailure -RequireCleanup -ConfirmedStop
        Invoke-SatelligenceGuardCase 'start_cleanup_exit_failure' Start -Arrange { param($s) $s.StopExit = 9; $s.PostUp = { param($v) $v.Data.runtime.HostConfig.Privileged = $true } } -ExpectFailure -RequireCleanup -StopMustNotClaimSuccess
        Invoke-SatelligenceGuardCase 'start_cleanup_readback_failure' Start -Arrange { param($s) $s.KeepRunningAfterStop = $true; $s.PostUp = { param($v) $v.Data.runtime.HostConfig.Privileged = $true } } -ExpectFailure -RequireCleanup -StopMustNotClaimSuccess
        Invoke-SatelligenceGuardCase 'start_cleanup_unstable_readback' Start -Arrange { param($s) $s.UnstableStopReadback = $true; $s.PostUp = { param($v) $v.Data.runtime.HostConfig.Privileged = $true } } -ExpectFailure -RequireCleanup -StopMustNotClaimSuccess
        Invoke-SatelligenceGuardCase 'start_unowned_replacement_is_not_stopped' Start -Arrange { param($s) $s.PostUp = { param($v) $v.Data.runtime.Config.Labels['com.docker.compose.project'] = 'other-project' } } -ExpectFailure -NoStop
    )
} finally {
    [Environment]::SetEnvironmentVariable('PATH', $previousPath, 'Process')
    [Environment]::SetEnvironmentVariable('MTECH_QWEN_PROJECTS_PATH', $previousProjectPath, 'Process')
}
$passed = @($cases | Where-Object { $_.passed }).Count
[pscustomobject]@{
    fixture = 'satelligence-supervised-guards'; source_bundle = $bundle[0].Name
    source_hashes = $source; offline = $true; passed = $passed; total = $cases.Count; cases = $cases
} | ConvertTo-Json -Depth 10
if ($passed -ne $cases.Count) { exit 1 }
exit 0
