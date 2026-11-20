# Offline test support. Dot-sourced only by test_startup_guards.ps1 in its fresh
# child process, after source approval. No mock falls back to a live operation.
function global:Stop-SatelligenceFixtureUnexpected([string]$Message) {
    [void]$global:SatelligenceFixture.Violations.Add($Message)
    throw "Fixture blocked unexpected operation: $Message"
}
function global:Add-SatelligenceFixtureEvent([string]$Event) {
    if ($global:SatelligenceFixture.Events.Count -ge 3000) {
        Stop-SatelligenceFixtureUnexpected 'event budget exceeded'
    }
    [void]$global:SatelligenceFixture.Events.Add($Event)
}
function global:Get-Command {
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Name)
    switch ($Name) {
        'docker' { return [pscustomobject]@{ Name = 'docker'; Source = 'docker'; CommandType = 'Application' } }
        'python.exe' { return [pscustomobject]@{ Name = 'python.exe'; Source = 'Invoke-SatelligenceFixturePython'; CommandType = 'Application' } }
        default { Stop-SatelligenceFixtureUnexpected 'command discovery' }
    }
}
function global:Test-Path {
    [CmdletBinding()]
    param([Parameter(Position = 0)][Alias('LiteralPath')][string]$Path, [string]$PathType)
    if ($Path.Replace('\', '/') -ne 'C:/Tools/Dev/MTech-Qwen-Agent/projects/MTerm-CLI/.git') {
        Stop-SatelligenceFixtureUnexpected 'repository path check'
    }
    return $true
}
function global:Invoke-SatelligenceFixturePython {
    if ($global:SatelligenceFixture.ScriptKind -ne 'Start' -or $args.Count -ne 3 -or
        $args[0] -ne $global:SatelligenceFixture.LauncherPath -or $args[1] -ne 'start' -or $args[2] -ne '--console') {
        Stop-SatelligenceFixtureUnexpected 'managed Python arguments or mutation from Verify'
    }
    Add-SatelligenceFixtureEvent 'python-start'
    $global:LASTEXITCODE = $global:SatelligenceFixture.PythonExit
}
function global:docker {
    $s = $global:SatelligenceFixture
    $argv = @($args)
    $joined = $argv -join '|'
    $prefix = "compose|-f|$($s.ComposePath)|-p|mtech-qwen-agent|"
    $global:LASTEXITCODE = 0
    switch ($joined) {
        'info|--format|{{.ServerVersion}}' {
            Add-SatelligenceFixtureEvent 'docker-info'
            $global:LASTEXITCODE = $s.InfoExit
            return 'fixture-only'
        }
        'container|ls|--all|--no-trunc|--filter|name=^/mtech-qwen-agent-canvas$|--format|{{.ID}}' {
            Add-SatelligenceFixtureEvent 'container-list'
            $global:LASTEXITCODE = $s.ListExit
            if ($s.ContainerExists) { return $s.ContainerId }
            return
        }
        ("image|inspect|$($s.ImageReference)") {
            Add-SatelligenceFixtureEvent 'image-inspect'
            $global:LASTEXITCODE = $s.ImageExit
            return ConvertTo-Json -InputObject @($s.Data.image) -Depth 30 -Compress
        }
        'volume|ls|--filter|name=^mtech-qwen-agent-state$|--format|{{.Name}}' {
            Add-SatelligenceFixtureEvent 'state-volume-list'
            $global:LASTEXITCODE = $s.VolumeListExit
            if ($s.StateVolumeExists) { return 'mtech-qwen-agent-state' }
            return
        }
        ($prefix + 'config|--quiet') {
            Add-SatelligenceFixtureEvent 'compose-config-quiet'
            $global:LASTEXITCODE = $s.ComposeExit
            return
        }
        ($prefix + 'config|--format|json') {
            Add-SatelligenceFixtureEvent 'compose-config-json'
            $global:LASTEXITCODE = $s.ComposeExit
            return ConvertTo-Json -InputObject $s.Data.compose -Depth 30 -Compress
        }
        ($prefix + 'ps') { Add-SatelligenceFixtureEvent 'compose-ps'; return 'fixture-only' }
        { $_ -ceq ($prefix + 'up|-d|--no-build') -or $_ -ceq ($prefix + 'up|-d|--no-build|--pull|never') } {
            if ($s.ScriptKind -ne 'Start') { Stop-SatelligenceFixtureUnexpected 'Compose mutation from Verify' }
            Add-SatelligenceFixtureEvent 'compose-up'
            $global:LASTEXITCODE = $s.UpExit
            $s.ContainerExists = $true
            $s.Data.runtime.State.Running = !$s.StaysStopped
            $s.Data.runtime.State.Status = if ($s.StaysStopped) { 'exited' } else { 'running' }
            $s.Data.runtime.NetworkSettings.Ports = $s.Data.runtime.HostConfig.PortBindings
            if ($null -ne $s.PostUp) { & $s.PostUp $s }
            return
        }
        ($prefix + 'stop|canvas') {
            if ($s.ScriptKind -ne 'Start') { Stop-SatelligenceFixtureUnexpected 'Compose stop from Verify' }
            Add-SatelligenceFixtureEvent 'legacy-compose-stop'
            $global:LASTEXITCODE = $s.StopExit
            if (!$s.StopExit -and !$s.KeepRunningAfterStop) { $s.Data.runtime.State.Running = $false }
            return
        }
    }
    if ($argv.Count -eq 2 -and $argv[0] -eq 'inspect' -and $argv[1] -in @('mtech-qwen-agent-canvas', $s.ContainerId)) {
        Add-SatelligenceFixtureEvent 'container-inspect'
        $global:LASTEXITCODE = $s.InspectExit
        if ($s.InspectMalformed) { return 'PRIVATE_FIXTURE_BAD_INSPECT' }
        return ConvertTo-Json -InputObject @($s.Data.runtime) -Depth 30 -Compress
    }
    if ($argv.Count -eq 3 -and $argv[0] -eq 'volume' -and $argv[1] -eq 'inspect' -and
        $argv[2] -cmatch '^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}$') {
        Add-SatelligenceFixtureEvent 'volume-inspect'
        $global:LASTEXITCODE = $s.VolumeExit
        $volumes = @($s.Data.volumes | Where-Object { $_.Name -ceq $argv[2] })
        return ConvertTo-Json -InputObject $volumes -Depth 30 -Compress
    }
    if ($argv.Count -eq 2 -and $argv[0] -eq 'stop' -and $argv[1] -ceq $s.ContainerId) {
        if ($s.ScriptKind -ne 'Start') { Stop-SatelligenceFixtureUnexpected 'container stop from Verify' }
        Add-SatelligenceFixtureEvent 'container-stop'
        $global:LASTEXITCODE = $s.StopExit
        if (!$s.StopExit -and !$s.KeepRunningAfterStop) {
            $s.Data.runtime.State.Running = $false
            $s.Data.runtime.State.Status = 'exited'
            $s.Data.runtime.NetworkSettings.Ports = @{}
            if ($s.UnstableStopReadback) { $s.Data.runtime.State.Restarting = $true }
        }
        return $s.ContainerId
    }
    if ($argv.Count -ge 4 -and $argv[0] -eq 'exec' -and $argv[1] -in @('mtech-qwen-agent-canvas', $s.ContainerId)) {
        if ($s.ScriptKind -ne 'Verify') { Stop-SatelligenceFixtureUnexpected 'unexpected startup exec' }
        $tail = $argv[2..($argv.Count - 1)] -join '|'
        if ($argv[2] -eq 'sh' -and $argv[3] -eq '-c' -and $argv.Count -eq 5 -and
            $argv[4] -ceq $global:SatelligenceLegacyWorkspaceCommand) {
            # Model the original semicolon chain faithfully: early git failure
            # is masked by the final successful curl, and HTTP errors do not fail.
            Add-SatelligenceFixtureEvent 'legacy-exec-chain'
            Add-SatelligenceFixtureEvent 'git-root'
            Add-SatelligenceFixtureEvent 'git-status'
            Add-SatelligenceFixtureEvent 'curl-models'
            $global:LASTEXITCODE = $s.CurlExit
            return "LMHTTP:$($s.CurlStatus)"
        }
        $gitPrefix = 'git|--no-optional-locks|-c|core.fsmonitor=false|-C|/projects/MTerm-CLI|'
        if ($tail -ceq ($gitPrefix + 'rev-parse|--show-toplevel')) {
            Add-SatelligenceFixtureEvent 'git-root'
            $global:LASTEXITCODE = $s.GitRootExit
            return $s.GitRoot
        }
        if ($tail -ceq ($gitPrefix + 'status|--short|--branch')) {
            Add-SatelligenceFixtureEvent 'git-status'
            $global:LASTEXITCODE = $s.GitStatusExit
            return '## fixture-branch'
        }
        $curl = 'curl|--disable|--noproxy|*|--proto|=http|--connect-timeout|3|--max-time|8|--max-redirs|0|--max-filesize|65536|--fail|--silent|--show-error|--output|/dev/null|--write-out|%{http_code}|http://host.docker.internal:1234/v1/models'
        if ($tail -ceq $curl) {
            Add-SatelligenceFixtureEvent 'curl-models'
            $global:LASTEXITCODE = if ($s.CurlExit) { $s.CurlExit } elseif ($s.CurlStatus -ge 400) { 22 } else { 0 }
            return [string]$s.CurlStatus
        }
    }
    Stop-SatelligenceFixtureUnexpected 'Docker arguments'
}
function global:Invoke-SatelligenceFixtureHttpTransport([string]$Uri, [int]$TimeoutMilliseconds) {
    $s = $global:SatelligenceFixture
    if ($TimeoutMilliseconds -lt 1 -or $TimeoutMilliseconds -gt 8000) {
        Stop-SatelligenceFixtureUnexpected 'HTTP timeout bound'
    }
    $response = switch ($Uri) {
        'http://127.0.0.1:18330/ready' {
            Add-SatelligenceFixtureEvent 'http-ready'
            if ($s.ReadyQueue.Count) { $s.ReadyQueue.Dequeue() } else { $s.Ready }
        }
        'http://127.0.0.1:18330/canvas' { Add-SatelligenceFixtureEvent 'http-canvas'; $s.Canvas }
        'http://127.0.0.1:1234/v1/models' { Add-SatelligenceFixtureEvent 'http-models'; $s.Models }
        default { Stop-SatelligenceFixtureUnexpected 'HTTP destination' }
    }
    $s.Clock += if ($response.StatusCode -eq 0) { $TimeoutMilliseconds } else { 1 }
    return [pscustomobject]$response
}
function global:Invoke-WebRequest {
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Uri, [int]$TimeoutSec, [switch]$NoProxy,
          [switch]$UseBasicParsing, [int]$MaximumRedirection = 5)
    $s = $global:SatelligenceFixture
    if (!$NoProxy) { Stop-SatelligenceFixtureUnexpected 'proxy-enabled legacy HTTP' }
    if ($Uri -eq 'http://127.0.0.1:18330/alive') {
        Add-SatelligenceFixtureEvent 'http-alive'
        $response = $s.Alive
    } elseif ($Uri -eq 'http://127.0.0.1:18330/canvas') {
        Add-SatelligenceFixtureEvent 'http-canvas'
        $response = $s.Canvas
    } else { Stop-SatelligenceFixtureUnexpected 'legacy HTTP destination' }
    if ($response.StatusCode -eq 0 -or $response.StatusCode -ge 400) { throw 'Fixture legacy HTTP request failed.' }
    if ($response.StatusCode -ge 300 -and $response.StatusCode -lt 400 -and $MaximumRedirection -gt 0) {
        Add-SatelligenceFixtureEvent 'legacy-redirect-followed'
        return [pscustomobject]@{ StatusCode = 200; Content = '<html>fixture redirect target</html>' }
    }
    return [pscustomobject]$response
}
function global:Invoke-RestMethod {
    [CmdletBinding()]
    param([Parameter(Position = 0)][string]$Uri, [int]$TimeoutSec, [switch]$NoProxy)
    if (!$NoProxy) { Stop-SatelligenceFixtureUnexpected 'proxy-enabled legacy inventory' }
    if ($Uri -eq 'http://127.0.0.1:1234/api/v1/models') {
        Add-SatelligenceFixtureEvent 'native-inventory'
        return [pscustomobject]@{ models = @([pscustomobject]@{
            type = 'llm'; key = 'qwen3.8-27b'; loaded_instances = @([pscustomobject]@{
                id = 'mtech-local'; config = [pscustomobject]@{ context_length = 24576; parallel = 1 }
            })
        }) }
    }
    if ($Uri -ne 'http://127.0.0.1:1234/v1/models') { Stop-SatelligenceFixtureUnexpected 'legacy inventory destination' }
    Add-SatelligenceFixtureEvent 'http-models'
    $response = $global:SatelligenceFixture.Models
    if ($response.StatusCode -eq 0 -or $response.StatusCode -ge 400) { throw 'Fixture legacy inventory failed.' }
    if ($response.StatusCode -ge 300) { Add-SatelligenceFixtureEvent 'legacy-redirect-followed' }
    return ConvertFrom-Json -InputObject $response.Content
}
function global:Start-Sleep {
    [CmdletBinding()]
    param([int]$Milliseconds, [double]$Seconds)
    $duration = if ($PSBoundParameters.ContainsKey('Milliseconds')) { $Milliseconds } else { [int]($Seconds * 1000) }
    if ($duration -le 0 -or $duration -gt 1000) { Stop-SatelligenceFixtureUnexpected 'sleep bound' }
    Add-SatelligenceFixtureEvent 'sleep'
    $global:SatelligenceFixture.Clock += $duration
}
function global:Start-Process {
    param([Parameter(Position = 0)][string]$FilePath)
    if ($global:SatelligenceFixture.ScriptKind -ne 'Start' -or $FilePath -cne 'http://127.0.0.1:18330/canvas') {
        Stop-SatelligenceFixtureUnexpected 'browser or process destination'
    }
    Add-SatelligenceFixtureEvent 'browser-open'
}

function New-SatelligenceFixtureState([string]$ScriptKind) {
    $data = ConvertFrom-Json -InputObject $global:SatelligenceFixtureData -AsHashtable -Depth 40
    if ($ScriptKind -eq 'Start') {
        $data.runtime.State.Running = $false
        $data.runtime.State.Status = 'exited'
        $data.runtime.NetworkSettings.Ports = @{}
    }
    return @{
        Data = $data; ScriptKind = $ScriptKind; ContainerExists = $true; StateVolumeExists = $true; VolumeListExit = 0
        ContainerId = $data.runtime.Id; ImageReference = $data.runtime.Config.Image
        ComposePath = Join-Path (Split-Path $global:SatelligenceFixtureScripts[$ScriptKind] -Parent) 'compose.yaml'
        LauncherPath = Join-Path (Split-Path $global:SatelligenceFixtureScripts.Start -Parent) '..\scripts\local_ai.py'
        InfoExit = 0; ListExit = 0; ImageExit = 0; InspectExit = 0; VolumeExit = 0
        ComposeExit = 0; UpExit = 0; StopExit = 0; PythonExit = 0
        GitRootExit = 0; GitStatusExit = 0; GitRoot = '/projects/MTerm-CLI'; CurlExit = 0; CurlStatus = 200
        InspectMalformed = $false; StaysStopped = $false; KeepRunningAfterStop = $false; UnstableStopReadback = $false; PostUp = $null
        Clock = 0.0
        Ready = @{ StatusCode = 200; ContentType = 'application/json'; Content = '{"status":"ready"}' }
        ReadyQueue = [System.Collections.Generic.Queue[object]]::new()
        Alive = @{ StatusCode = 200; ContentType = 'application/json'; Content = '{"status":"ok"}' }
        Canvas = @{ StatusCode = 200; ContentType = 'text/html'; Content = '<html><body>fixture Canvas</body></html>' }
        Models = @{ StatusCode = 200; ContentType = 'application/json'; Content = '{"data":[{"id":"mtech-local"}]}' }
        Events = [System.Collections.Generic.List[string]]::new()
        Violations = [System.Collections.Generic.List[string]]::new()
    }
}

function Invoke-SatelligenceGuardCase {
    param([string]$Name, [ValidateSet('Start', 'Verify')][string]$ScriptKind,
          [scriptblock]$Arrange = {}, [switch]$ExpectFailure, [switch]$NoWork,
          [switch]$NoLaterCurl, [switch]$Deadline, [switch]$StopMustNotClaimSuccess,
          [switch]$ManagedFailure, [switch]$FreshCreate, [int]$MinimumReadyProbes = 0,
          [switch]$RequireCleanup, [switch]$ConfirmedStop, [switch]$NoStop)
    $global:SatelligenceFixture = New-SatelligenceFixtureState $ScriptKind
    $s = $global:SatelligenceFixture
    & $Arrange $s
    $global:LASTEXITCODE = 0
    $caught = $null
    $output = [System.Collections.Generic.List[string]]::new()
    try {
        $invoke = @{ }
        if ($ScriptKind -eq 'Start' -and !$ManagedFailure) { $invoke.OpenBrowser = $true }
        $targetScript = $global:SatelligenceFixtureScripts[$ScriptKind]
        & $targetScript @invoke | ForEach-Object { [void]$output.Add([string]$_) }
    } catch { $caught = $_.Exception.Message }
    $text = $output -join "`n"
    $events = $s.Events.ToArray()
    $failures = [System.Collections.Generic.List[string]]::new()
    if ($s.Violations.Count) { [void]$failures.Add('Unexpected operation was blocked by the fixture.') }
    if ($ExpectFailure) {
        if (!$caught) { [void]$failures.Add('The production script accepted a failing condition.') }
        if ($text -cmatch '(?m)PASS') { [void]$failures.Add('Failure emitted a PASS claim.') }
        if ('browser-open' -in $events) { [void]$failures.Add('Browser opened without successful readiness.') }
    } else {
        if ($caught) { [void]$failures.Add('A valid controlled fixture was rejected.') }
        if ($ScriptKind -eq 'Verify' -and $text -notmatch 'SUPERVISED_PROMPT_STUDIO_VERIFICATION_PASS') {
            [void]$failures.Add('Successful Verify omitted its scoped acceptance marker.')
        }
    }
    if ($NoWork -and @($events | Where-Object { $_ -match '^(python-start|compose-up|http-|git-|curl-|legacy-exec|browser-open)' }).Count) {
        [void]$failures.Add('Model, HTTP, browser or in-container work occurred before the failing preflight guard.')
    }
    if ($ScriptKind -eq 'Verify') {
        if (@($events | Where-Object { $_ -match '^(python-start|compose-up|container-stop|legacy-compose-stop|browser-open)$' }).Count) {
            [void]$failures.Add('Verify attempted a mutation.')
        }
        if (!$ExpectFailure -and 'http-ready' -notin $events) { [void]$failures.Add('Verify never checked application readiness.') }
    } elseif (!$ExpectFailure -or $ManagedFailure) {
        if (@($events | Where-Object { $_ -eq 'python-start' }).Count -ne 1) { [void]$failures.Add('Managed Python must run exactly once.') }
        if ($ManagedFailure) {
            if ('compose-up' -in $events) { [void]$failures.Add('Compose started after managed Python failure.') }
            if ($caught -notmatch '^The managed local Qwen launcher failed[.;]') { [void]$failures.Add('Managed failure was not propagated.') }
        } else {
            if (@($events | Where-Object { $_ -eq 'compose-up' }).Count -ne 1 -or
                $s.Events.IndexOf('compose-up') -le $s.Events.IndexOf('python-start')) {
                [void]$failures.Add('Successful startup must delegate once before Compose up.')
            }
            if (@($events | Where-Object { $_ -eq 'browser-open' }).Count -ne 1 -or
                $s.Events.IndexOf('http-ready') -lt 0 -or $s.Events.IndexOf('browser-open') -le $s.Events.IndexOf('http-ready')) {
                [void]$failures.Add('Browser must open only after a successful ready probe.')
            }
        }
    }
    if ($FreshCreate -and ($s.Events.IndexOf('compose-config-json') -lt 0 -or
        $s.Events.IndexOf('compose-config-json') -ge $s.Events.IndexOf('python-start'))) {
        [void]$failures.Add('Fresh creation must validate desired Compose before model startup.')
    }
    if ($NoLaterCurl -and 'curl-models' -in $events) { [void]$failures.Add('A later curl ran after an earlier git failure.') }
    if (@($events | Where-Object { $_ -eq 'http-ready' }).Count -lt $MinimumReadyProbes) { [void]$failures.Add('Startup accepted initialization before a later ready response.') }
    if ($Deadline -and ($s.Clock -lt 120000 -or $s.Clock -gt 120001)) { [void]$failures.Add('Startup did not honor its total readiness deadline.') }
    if ($RequireCleanup -and @($events | Where-Object { $_ -eq 'container-stop' }).Count -ne 1) { [void]$failures.Add('Runtime cleanup must target the captured owned container once.') }
    if ($NoStop -and @($events | Where-Object { $_ -match '^(container-stop|legacy-compose-stop)$' }).Count) { [void]$failures.Add('Cleanup targeted a container without confirmed ownership.') }
    if ($ConfirmedStop -and ($caught -notmatch 'confirmed stopped' -or $s.Data.runtime.State.Running)) { [void]$failures.Add('Successful cleanup requires a stopped readback before claiming it.') }
    if ($StopMustNotClaimSuccess -and (($text + $caught) -match '(?i)container stopped|stopped successfully|stop confirmed|confirmed stopped')) {
        [void]$failures.Add('Cleanup failure was reported as a confirmed stop.')
    }
    if (($text + $caught) -match 'PRIVATE_FIXTURE') { [void]$failures.Add('Private fixture details escaped the fixed error boundary.') }
    $shownEvents = if ($events.Count -le 35) { $events } else { @($events[0..24]) + @('...') + @($events[($events.Count - 5)..($events.Count - 1)]) }
    return [pscustomobject]@{
        name = $Name; script = $ScriptKind; passed = ($failures.Count -eq 0)
        events = @($shownEvents); event_count = $events.Count; elapsed_fake_ms = $s.Clock
        failures = $failures.ToArray(); fixture_violations = $s.Violations.ToArray()
        caught = if ($caught) { $caught.Substring(0, [Math]::Min(240, $caught.Length)) } else { $null }
    }
}
