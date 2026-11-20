#requires -Version 7.0
# Shared checks for this supervised deployment. This is not a sandbox attestation.
$script:PromptStudioImage = 'ghcr.io/openhands/agent-canvas:1.40.0@sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1'
$script:PromptStudioDigest = 'ghcr.io/openhands/agent-canvas@sha256:ee59708177e8daa2702c88bf85107e738768a0ea72d37e0232ff71661ded07d1'
$script:PromptStudioName = 'mtech-qwen-agent-canvas'
$script:PromptStudioEnvironment = @{
    AGENT_CANVAS_ALLOW_LAN_SESSION_KEY = 'true'; GIT_CONFIG_COUNT = '1'; GIT_CONFIG_KEY_0 = 'safe.directory'
    GIT_CONFIG_VALUE_0 = '/projects/MTerm-CLI'; LLM_MODEL = 'openai/mtech-local'
    LLM_BASE_URL = 'http://host.docker.internal:1234/v1'; LLM_API_KEY = 'local-llm'
    NO_PROXY = 'localhost,127.0.0.1,host.docker.internal'
}

function Assert-PromptStudioCondition([bool]$Condition, [string]$Message) {
    if (!$Condition) { throw $Message }
}

function Test-PromptStudioEmpty($Value) {
    return ($null -eq $Value -or ($Value -is [string] -and $Value.Length -eq 0) -or
        (($Value -is [array] -or $Value -is [System.Collections.IDictionary]) -and $Value.Count -eq 0))
}

function Test-PromptStudioInteger($Value, [long]$Expected) {
    return (($Value -is [int] -or $Value -is [long]) -and $Value -eq $Expected)
}

function Test-PromptStudioSequence($Actual, [string[]]$Expected) {
    $items = @()
    if ($null -ne $Actual) { $items = @($Actual) }
    if ($items.Count -ne $Expected.Count) { return $false }
    for ($i = 0; $i -lt $Expected.Count; $i++) {
        if ($items[$i] -isnot [string] -or $items[$i] -cne $Expected[$i]) { return $false }
    }
    return $true
}

function Assert-PromptStudioKeys($Map, [string[]]$Allowed) {
    Assert-PromptStudioCondition ($Map -is [System.Collections.IDictionary]) 'Compose contains malformed configuration.'
    foreach ($key in $Map.Keys) {
        Assert-PromptStudioCondition ($key -cin $Allowed) 'Compose contains an unsupported configuration field; startup refused.'
    }
}

function ConvertTo-PromptStudioEnvironment($Entries) {
    Assert-PromptStudioCondition ($Entries -is [array]) 'Container environment could not be verified.'
    $result = [System.Collections.Generic.Dictionary[string,string]]::new([System.StringComparer]::Ordinal)
    foreach ($entry in $Entries) {
        Assert-PromptStudioCondition ($entry -is [string] -and $entry.IndexOf('=') -gt 0) 'Container environment could not be verified.'
        $separator = $entry.IndexOf('=')
        $key = $entry.Substring(0, $separator)
        Assert-PromptStudioCondition (!$result.ContainsKey($key)) 'Container environment contains duplicate names.'
        $result.Add($key, $entry.Substring($separator + 1))
    }
    return ,$result
}

function Assert-PromptStudioEnvironment($Runtime, $Image) {
    $expected = ConvertTo-PromptStudioEnvironment $Image.Config.Env
    foreach ($key in $script:PromptStudioEnvironment.Keys) { $expected[$key] = $script:PromptStudioEnvironment[$key] }
    $actual = ConvertTo-PromptStudioEnvironment $Runtime.Config.Env
    Assert-PromptStudioCondition ($actual.Count -eq $expected.Count) 'Canvas environment differs from the pinned image and tracked local overrides.'
    foreach ($key in $expected.Keys) {
        Assert-PromptStudioCondition ($actual.ContainsKey($key) -and $actual[$key] -ceq $expected[$key]) 'Canvas environment differs from the pinned image and tracked local overrides.'
    }
}

function Test-PromptStudioHostPath($Path) {
    if ($Path -isnot [string]) { return $false }
    # Full Windows path plus the documented current/legacy Docker Desktop forms.
    # No suffix matching, path traversal resolution, UNC paths or other drives.
    return $Path.Replace('\', '/').ToLowerInvariant() -cin @(
        'c:/tools/dev/mtech-qwen-agent/projects/mterm-cli',
        '/run/desktop/mnt/host/c/tools/dev/mtech-qwen-agent/projects/mterm-cli',
        '/host_mnt/c/tools/dev/mtech-qwen-agent/projects/mterm-cli'
    )
}

function Invoke-PromptStudioDocker {
    param([string[]]$Arguments, [string]$FailureMessage)
    try {
        $output = @(& docker @Arguments 2>$null)
        $nativeCode = $LASTEXITCODE
    } catch { throw $FailureMessage }
    if ($nativeCode -ne 0) { throw $FailureMessage }
    return $output
}

function ConvertFrom-PromptStudioDockerJson($Lines) {
    $text = $Lines -join "`n"
    if (!$text -or $text.Length -gt 1048576) { throw 'Docker metadata was missing or too large; verification refused.' }
    try { $value = ConvertFrom-Json -InputObject $text -AsHashtable -NoEnumerate -Depth 64 -ErrorAction Stop }
    catch { throw 'Docker metadata was malformed; verification refused.' }
    return ,$value
}

function Get-PromptStudioContainerId {
    $ids = @(Invoke-PromptStudioDocker -Arguments @('container', 'ls', '--all', '--no-trunc', '--filter',
        'name=^/mtech-qwen-agent-canvas$', '--format', '{{.ID}}') -FailureMessage 'Cannot enumerate the dedicated Canvas container.')
    if ($ids.Count -eq 0) { return $null }
    Assert-PromptStudioCondition ($ids.Count -eq 1 -and $ids[0] -cmatch '^[a-f0-9]{64}$') 'Dedicated Canvas container identity is ambiguous.'
    return $ids[0]
}

function Get-PromptStudioRuntime([string]$ContainerId) {
    Assert-PromptStudioCondition ($ContainerId -cmatch '^[a-f0-9]{64}$') 'Invalid captured Canvas container identity.'
    $raw = Invoke-PromptStudioDocker -Arguments @('inspect', $ContainerId) -FailureMessage 'Cannot inspect the captured Canvas container.'
    $items = ConvertFrom-PromptStudioDockerJson $raw
    Assert-PromptStudioCondition ($items -is [array] -and $items.Count -eq 1) 'Canvas inspect did not return one container.'
    $runtime = $items[0]
    Assert-PromptStudioCondition ($runtime -is [System.Collections.IDictionary] -and $runtime.Id -ceq $ContainerId -and
        $runtime.Name -ceq '/mtech-qwen-agent-canvas' -and $runtime.Config.Labels.'com.docker.compose.project' -ceq 'mtech-qwen-agent' -and
        $runtime.Config.Labels.'com.docker.compose.service' -ceq 'canvas') 'Captured container is not the owned Prompt Studio service.'
    return $runtime
}

function Get-PromptStudioImage {
    $raw = Invoke-PromptStudioDocker -Arguments @('image', 'inspect', $script:PromptStudioImage) -FailureMessage 'The pinned local Canvas image could not be inspected; no image was pulled.'
    $items = ConvertFrom-PromptStudioDockerJson $raw
    Assert-PromptStudioCondition ($items -is [array] -and $items.Count -eq 1) 'Pinned image inspection did not return one image.'
    $image = $items[0]
    Assert-PromptStudioCondition ($image -is [System.Collections.IDictionary] -and $image.Config -is [System.Collections.IDictionary] -and
        $image.Id -is [string] -and $image.Id -cmatch '^sha256:[a-f0-9]{64}$' -and $image.RepoDigests -is [array] -and
        $script:PromptStudioDigest -cin $image.RepoDigests -and $image.Config.User -is [string] -and
        $image.Config.User -ceq 'openhands' -and (Test-PromptStudioSequence $image.Config.Entrypoint @('tini', '--', '/opt/agent-canvas/entrypoint.sh')) -and
        (Test-PromptStudioEmpty $image.Config.Cmd) -and $image.Config.Volumes -is [System.Collections.IDictionary] -and $image.Config.Volumes.Count -eq 2 -and
        $image.Config.Volumes.Contains('/projects') -and $image.Config.Volumes.Contains('/home/openhands/.openhands')) 'Pinned image metadata does not match the supervised service.'
    return $image
}

function Assert-PromptStudioPorts($Ports) {
    Assert-PromptStudioCondition ($Ports -is [System.Collections.IDictionary] -and $Ports.Count -eq 1 -and $Ports.Contains('8000/tcp')) 'Canvas must publish only its reviewed port.'
    $bindings = $Ports['8000/tcp']
    Assert-PromptStudioCondition ($bindings -is [array] -and $bindings.Count -eq 1 -and $bindings[0] -is [System.Collections.IDictionary] -and
        $bindings[0].HostIp -is [string] -and $bindings[0].HostPort -is [string] -and
        $bindings[0].HostIp -ceq '127.0.0.1' -and $bindings[0].HostPort -ceq '18330') 'Canvas port must bind exactly to 127.0.0.1:18330.'
}

function Assert-PromptStudioVolume([string]$Name, [string]$Source) {
    Assert-PromptStudioCondition ($Name -ceq 'mtech-qwen-agent-state' -or $Name -cmatch '^[a-f0-9]{64}$') 'Unexpected Canvas volume identity.'
    $raw = Invoke-PromptStudioDocker -Arguments @('volume', 'inspect', $Name) -FailureMessage 'Cannot inspect a reviewed Canvas volume.'
    $volumes = ConvertFrom-PromptStudioDockerJson $raw
    Assert-PromptStudioCondition ($volumes -is [array] -and $volumes.Count -eq 1 -and
        $volumes[0] -is [System.Collections.IDictionary]) 'Canvas volume inspection did not return one volume.'
    $volume = $volumes[0]
    foreach ($text in @($volume.Name, $volume.Driver, $volume.Scope, $volume.Mountpoint)) {
        Assert-PromptStudioCondition ($text -is [string]) 'Canvas volume metadata has an invalid field type.'
    }
    Assert-PromptStudioCondition ($volume.Name -ceq $Name -and $volume.Driver -ceq 'local' -and $volume.Scope -ceq 'local' -and
        (Test-PromptStudioEmpty $volume.Options) -and $volume.Mountpoint -ceq $Source -and
        $Source -ceq ('/var/lib/docker/volumes/' + $Name + '/_data')) 'Canvas volume metadata contains an unexpected source or driver option.'
}

function Assert-PromptStudioStateVolume {
    $names = @(Invoke-PromptStudioDocker -Arguments @('volume', 'ls', '--filter', 'name=^mtech-qwen-agent-state$', '--format', '{{.Name}}') -FailureMessage 'Cannot determine whether the named Canvas state volume already exists.')
    if ($names.Count -eq 0) { return }
    Assert-PromptStudioCondition ($names.Count -eq 1 -and $names[0] -is [string] -and $names[0] -ceq 'mtech-qwen-agent-state') 'Named Canvas state volume identity is ambiguous.'
    Assert-PromptStudioVolume -Name 'mtech-qwen-agent-state' -Source '/var/lib/docker/volumes/mtech-qwen-agent-state/_data'
}

function Assert-PromptStudioRuntime {
    param($Runtime, $Image, [switch]$AllowStopped)
    $hostConfig = $Runtime.HostConfig
    $config = $Runtime.Config
    foreach ($text in @($Runtime.Image, $config.Image, $config.User, $config.WorkingDir, $hostConfig.IpcMode,
        $hostConfig.NetworkMode, $hostConfig.RestartPolicy.Name, $hostConfig.LogConfig.Type,
        $hostConfig.LogConfig.Config.'max-size', $hostConfig.LogConfig.Config.'max-file')) {
        Assert-PromptStudioCondition ($text -is [string]) 'Canvas runtime metadata has an invalid field type.'
    }
    Assert-PromptStudioCondition ($Runtime.State.Running -is [bool] -and ($AllowStopped -or $Runtime.State.Running) -and
        $Runtime.State.Paused -is [bool] -and !$Runtime.State.Paused -and $Runtime.State.Restarting -is [bool] -and
        !$Runtime.State.Restarting -and $Runtime.State.Dead -is [bool] -and !$Runtime.State.Dead) 'Canvas must be in a stable running state for verification.'
    Assert-PromptStudioCondition ($Runtime.Image -ceq $Image.Id -and $config.Image -ceq $script:PromptStudioImage -and
        $config.User -ceq 'openhands' -and $config.WorkingDir -ceq '/' -and
        (Test-PromptStudioSequence $config.Entrypoint @('tini', '--', '/opt/agent-canvas/entrypoint.sh')) -and
        (Test-PromptStudioEmpty $config.Cmd)) 'Canvas image, user or startup command differs from the pinned service.'
    Assert-PromptStudioEnvironment -Runtime $Runtime -Image $Image
    Assert-PromptStudioCondition ($hostConfig.Privileged -is [bool] -and !$hostConfig.Privileged -and
        (Test-PromptStudioSequence $hostConfig.CapDrop @('ALL')) -and (Test-PromptStudioEmpty $hostConfig.CapAdd) -and
        (Test-PromptStudioSequence $hostConfig.SecurityOpt @('no-new-privileges:true'))) 'Canvas capabilities or privilege restrictions differ from the reviewed policy.'
    foreach ($field in @('Devices', 'DeviceRequests', 'DeviceCgroupRules', 'VolumesFrom', 'Tmpfs', 'PidMode', 'UsernsMode', 'UTSMode', 'ExtraHosts', 'Links')) {
        Assert-PromptStudioCondition (Test-PromptStudioEmpty $hostConfig[$field]) 'Canvas has an unexpected device, namespace, host mapping or additional mount override.'
    }
    Assert-PromptStudioCondition ($hostConfig.IpcMode -ceq 'private' -and $hostConfig.ReadonlyRootfs -is [bool] -and !$hostConfig.ReadonlyRootfs -and
        $hostConfig.NetworkMode -ceq 'bridge' -and $Runtime.NetworkSettings.Networks -is [System.Collections.IDictionary] -and $Runtime.NetworkSettings.Networks.Count -eq 1 -and
        $Runtime.NetworkSettings.Networks.Contains('bridge')) 'Canvas network, namespace or root-filesystem mode differs from the supervised service.'
    Assert-PromptStudioCondition ((Test-PromptStudioInteger $hostConfig.Memory 4294967296) -and (Test-PromptStudioInteger $hostConfig.MemorySwap 8589934592) -and
        (Test-PromptStudioInteger $hostConfig.NanoCpus 2000000000) -and (Test-PromptStudioInteger $hostConfig.PidsLimit 256) -and
        $hostConfig.RestartPolicy.Name -ceq 'no' -and (Test-PromptStudioInteger $hostConfig.RestartPolicy.MaximumRetryCount 0)) 'Canvas resource limits or restart policy differ from the reviewed values.'
    Assert-PromptStudioCondition ($hostConfig.LogConfig.Type -ceq 'json-file' -and $hostConfig.LogConfig.Config -is [System.Collections.IDictionary] -and $hostConfig.LogConfig.Config.Count -eq 2 -and
        $hostConfig.LogConfig.Config.'max-size' -ceq '10m' -and $hostConfig.LogConfig.Config.'max-file' -ceq '3') 'Canvas logging limits differ from the reviewed values.'
    Assert-PromptStudioPorts $hostConfig.PortBindings
    if ($Runtime.State.Running) { Assert-PromptStudioPorts $Runtime.NetworkSettings.Ports }
    elseif (!(Test-PromptStudioEmpty $Runtime.NetworkSettings.Ports)) { Assert-PromptStudioPorts $Runtime.NetworkSettings.Ports }
    $mounts = $Runtime.Mounts
    Assert-PromptStudioCondition ($mounts -is [array] -and $mounts.Count -eq 3) 'Canvas must have exactly the reviewed project, state and image scratch mounts.'
    foreach ($mount in $mounts) {
        Assert-PromptStudioCondition ($mount -is [System.Collections.IDictionary] -and $mount.Type -is [string] -and
            $mount.Source -is [string] -and $mount.Destination -is [string]) 'Canvas mount metadata has an invalid field type.'
    }
    $binds = @($mounts | Where-Object { $_.Type -ceq 'bind' })
    $state = @($mounts | Where-Object { $_.Type -ceq 'volume' -and $_.Destination -ceq '/home/openhands/.openhands' })
    $scratch = @($mounts | Where-Object { $_.Type -ceq 'volume' -and $_.Destination -ceq '/projects' })
    Assert-PromptStudioCondition ($binds.Count -eq 1 -and $binds[0].Destination -ceq '/projects/MTerm-CLI' -and
        (Test-PromptStudioHostPath $binds[0].Source) -and $binds[0].RW -is [bool] -and $binds[0].RW -and
        $binds[0].Propagation -ceq 'rprivate') 'Canvas project bind is not the exact reviewed writable host checkout.'
    Assert-PromptStudioCondition ($state.Count -eq 1 -and $state[0].Name -ceq 'mtech-qwen-agent-state' -and
        $scratch.Count -eq 1 -and $scratch[0].Name -cmatch '^[a-f0-9]{64}$') 'Canvas state or image scratch volume identity differs from the reviewed service.'
    foreach ($mount in @($state[0], $scratch[0])) {
        Assert-PromptStudioCondition ($mount.Name -is [string] -and $mount.Driver -is [string] -and $mount.Driver -ceq 'local' -and $mount.RW -is [bool] -and $mount.RW -and
            (Test-PromptStudioEmpty $mount.Propagation)) 'Canvas volume mode or driver differs from the reviewed service.'
        Assert-PromptStudioVolume -Name $mount.Name -Source $mount.Source
    }
}

function Assert-PromptStudioCompose($Configuration) {
    Assert-PromptStudioKeys $Configuration @('name', 'services', 'volumes')
    Assert-PromptStudioCondition ($Configuration.name -ceq 'mtech-qwen-agent' -and $Configuration.services -is [System.Collections.IDictionary] -and $Configuration.services.Count -eq 1 -and
        $Configuration.services.Contains('canvas')) 'Compose must contain only the dedicated Canvas service.'
    $service = $Configuration.services.canvas
    Assert-PromptStudioKeys $service @('cap_drop', 'container_name', 'cpus', 'command', 'entrypoint', 'environment', 'image', 'logging',
        'mem_limit', 'network_mode', 'pids_limit', 'ports', 'restart', 'security_opt', 'volumes')
    foreach ($text in @($Configuration.name, $service.image, $service.container_name, $service.network_mode, $service.restart, $service.mem_limit)) {
        Assert-PromptStudioCondition ($text -is [string]) 'Compose contains an invalid field type.'
    }
    Assert-PromptStudioCondition ($service.image -ceq $script:PromptStudioImage -and $service.container_name -ceq $script:PromptStudioName -and
        $service.network_mode -ceq 'bridge' -and $service.restart -ceq 'no' -and
        $null -eq $service.command -and $null -eq $service.entrypoint) 'Compose image, startup identity or lifecycle differs from the reviewed service.'
    Assert-PromptStudioCondition ((Test-PromptStudioSequence $service.cap_drop @('ALL')) -and
        (Test-PromptStudioSequence $service.security_opt @('no-new-privileges:true')) -and
        $service.mem_limit -ceq '4294967296' -and ($service.cpus -is [int] -or $service.cpus -is [long] -or $service.cpus -is [double]) -and
        $service.cpus -eq 2 -and (Test-PromptStudioInteger $service.pids_limit 256)) 'Compose security or resource limits differ from the reviewed service.'
    Assert-PromptStudioKeys $service.logging @('driver', 'options')
    Assert-PromptStudioKeys $service.logging.options @('max-size', 'max-file')
    foreach ($text in @($service.logging.driver, $service.logging.options.'max-size', $service.logging.options.'max-file')) {
        Assert-PromptStudioCondition ($text -is [string]) 'Compose logging contains an invalid field type.'
    }
    Assert-PromptStudioCondition ($service.logging.driver -ceq 'json-file' -and
        $service.logging.options.Count -eq 2 -and $service.logging.options.'max-size' -ceq '10m' -and
        $service.logging.options.'max-file' -ceq '3') 'Compose filesystem or logging policy differs from the reviewed service.'
    $ports = $service.ports
    Assert-PromptStudioCondition ($ports -is [array] -and $ports.Count -eq 1 -and $ports[0].host_ip -ceq '127.0.0.1' -and
        $ports[0].published -ceq '18330' -and $ports[0].target -eq 8000 -and $ports[0].protocol -ceq 'tcp' -and
        $ports[0].mode -ceq 'ingress') 'Compose must publish only 127.0.0.1:18330 to port 8000.'
    Assert-PromptStudioKeys $ports[0] @('mode', 'host_ip', 'target', 'published', 'protocol')
    foreach ($text in @($ports[0].mode, $ports[0].host_ip, $ports[0].published, $ports[0].protocol)) {
        Assert-PromptStudioCondition ($text -is [string]) 'Compose ports contain an invalid field type.'
    }
    Assert-PromptStudioCondition (Test-PromptStudioInteger $ports[0].target 8000) 'Compose target port differs from the reviewed service.'
    $binds = @($service.volumes | Where-Object { $_.type -ceq 'bind' })
    $state = @($service.volumes | Where-Object { $_.type -ceq 'volume' })
    Assert-PromptStudioCondition ($service.volumes -is [array] -and $service.volumes.Count -eq 2 -and $binds.Count -eq 1 -and
        (Test-PromptStudioHostPath $binds[0].source) -and $binds[0].target -ceq '/projects/MTerm-CLI' -and $binds[0].read_only -ne $true -and
        $state.Count -eq 1 -and $state[0].source -ceq 'agent_state' -and $state[0].target -ceq '/home/openhands/.openhands' -and
        $state[0].read_only -ne $true) 'Compose mounts differ from the exact reviewed project and state volume.'
    Assert-PromptStudioKeys $binds[0] @('type', 'source', 'target', 'read_only')
    Assert-PromptStudioKeys $state[0] @('type', 'source', 'target', 'read_only', 'volume')
    foreach ($mount in @($binds[0], $state[0])) {
        Assert-PromptStudioCondition ($mount.type -is [string] -and $mount.source -is [string] -and $mount.target -is [string] -and
            ($null -eq $mount.read_only -or ($mount.read_only -is [bool] -and !$mount.read_only))) 'Compose mounts contain an invalid field type.'
    }
    Assert-PromptStudioCondition (Test-PromptStudioEmpty $state[0].volume) 'Compose state volume options differ from the reviewed service.'
    Assert-PromptStudioKeys $Configuration.volumes @('agent_state')
    Assert-PromptStudioKeys $Configuration.volumes.agent_state @('name')
    Assert-PromptStudioCondition ($Configuration.volumes.agent_state.name -is [string] -and $Configuration.volumes.agent_state.name -ceq 'mtech-qwen-agent-state') 'Compose state volume name differs from the reviewed service.'
    Assert-PromptStudioKeys $service.environment @($script:PromptStudioEnvironment.Keys)
    Assert-PromptStudioCondition ($service.environment -is [System.Collections.IDictionary] -and $service.environment.Count -eq $script:PromptStudioEnvironment.Count) 'Compose environment differs from the tracked local service.'
    foreach ($key in $script:PromptStudioEnvironment.Keys) {
        Assert-PromptStudioCondition ($service.environment[$key] -is [string] -and $service.environment[$key] -ceq $script:PromptStudioEnvironment[$key]) 'Compose environment differs from the tracked local service.'
    }
}

function Invoke-PromptStudioHttpTransport([string]$Uri, [int]$TimeoutMilliseconds) {
    $handler = [System.Net.Http.HttpClientHandler]::new()
    $handler.AllowAutoRedirect = $false
    $handler.UseProxy = $false
    $handler.UseCookies = $false
    $handler.MaxResponseHeadersLength = 16
    $client = [System.Net.Http.HttpClient]::new($handler)
    $client.Timeout = [TimeSpan]::FromMilliseconds($TimeoutMilliseconds)
    $client.MaxResponseContentBufferSize = 65536
    $response = $null
    try {
        # ResponseContentRead keeps both headers and buffered body inside Timeout.
        $response = $client.GetAsync($Uri, [System.Net.Http.HttpCompletionOption]::ResponseContentRead).GetAwaiter().GetResult()
        return [pscustomobject]@{ StatusCode = [int]$response.StatusCode
            ContentType = [string]$response.Content.Headers.ContentType.MediaType
            Content = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult() }
    } catch { return [pscustomobject]@{ StatusCode = 0; ContentType = ''; Content = '' } }
    finally {
        if ($null -ne $response) { $response.Dispose() }
        $client.Dispose()
        $handler.Dispose()
    }
}

function Get-PromptStudioHttp {
    param([ValidateSet('Ready', 'Canvas', 'Models')][string]$Endpoint,
          [ValidateRange(1, 8000)][int]$TimeoutMilliseconds = 8000)
    $uri = switch ($Endpoint) {
        'Ready' { 'http://127.0.0.1:18330/ready' }
        'Canvas' { 'http://127.0.0.1:18330/canvas' }
        'Models' { 'http://127.0.0.1:1234/v1/models' }
    }
    return Invoke-PromptStudioHttpTransport -Uri $uri -TimeoutMilliseconds $TimeoutMilliseconds
}

function Get-PromptStudioJsonStatus($Response) {
    if ($Response.ContentType -cne 'application/json') { throw 'Canvas readiness did not return the expected JSON response.' }
    $document = $null
    try {
        $document = [System.Text.Json.JsonDocument]::Parse([string]$Response.Content)
        if ($document.RootElement.ValueKind -ne [System.Text.Json.JsonValueKind]::Object) { throw 'shape' }
        $statuses = @($document.RootElement.EnumerateObject() | Where-Object { $_.Name -ceq 'status' })
        if ($statuses.Count -ne 1 -or $statuses[0].Value.ValueKind -ne [System.Text.Json.JsonValueKind]::String) { throw 'shape' }
        return $statuses[0].Value.GetString()
    } catch { throw 'Canvas readiness returned malformed or ambiguous JSON.' }
    finally { if ($null -ne $document) { $document.Dispose() } }
}

function Get-PromptStudioReadiness($Response) {
    if ($Response.StatusCode -eq 0) { return 'unavailable' }
    if ($Response.StatusCode -notin @(200, 503)) { throw 'Canvas readiness returned an unsuccessful HTTP status; redirects are not followed.' }
    $status = Get-PromptStudioJsonStatus $Response
    if ($Response.StatusCode -eq 200 -and $status -ceq 'ready') { return 'ready' }
    if ($Response.StatusCode -eq 503 -and $status -ceq 'initializing') { return 'initializing' }
    throw 'Canvas did not report the expected initialization state.'
}

function Get-PromptStudioMonotonicMilliseconds {
    return [double][System.Diagnostics.Stopwatch]::GetTimestamp() * 1000 / [System.Diagnostics.Stopwatch]::Frequency
}

function Wait-PromptStudioReady {
    $deadline = (Get-PromptStudioMonotonicMilliseconds) + 120000
    while ($true) {
        $remaining = [int][Math]::Floor($deadline - (Get-PromptStudioMonotonicMilliseconds))
        if ($remaining -le 0) { break }
        $response = Get-PromptStudioHttp -Endpoint Ready -TimeoutMilliseconds ([Math]::Min(3000, $remaining))
        $state = Get-PromptStudioReadiness $response
        if ((Get-PromptStudioMonotonicMilliseconds) -ge $deadline) { break }
        if ($state -ceq 'ready') { return }
        $remaining = [int][Math]::Floor($deadline - (Get-PromptStudioMonotonicMilliseconds))
        if ($remaining -gt 0) { Start-Sleep -Milliseconds ([Math]::Min(1000, $remaining)) }
    }
    throw 'Canvas initialization was not confirmed within the 120-second readiness budget. Inspect the dedicated service.'
}

function Assert-PromptStudioReady {
    $state = Get-PromptStudioReadiness (Get-PromptStudioHttp -Endpoint Ready -TimeoutMilliseconds 3000)
    Assert-PromptStudioCondition ($state -ceq 'ready') 'Canvas initialization is unavailable or incomplete.'
}

function Assert-PromptStudioEndpoint([ValidateSet('Models', 'Canvas')][string]$Endpoint) {
    $response = Get-PromptStudioHttp -Endpoint $Endpoint -TimeoutMilliseconds 8000
    Assert-PromptStudioCondition ($response.StatusCode -eq 200) 'A required local endpoint did not return HTTP 200; redirects are not followed.'
    if ($Endpoint -ceq 'Canvas') {
        Assert-PromptStudioCondition ($response.ContentType -cin @('text/html', 'application/xhtml+xml') -and
            ![string]::IsNullOrWhiteSpace($response.Content)) 'Canvas did not return the expected HTML route response.'
    } else {
        Assert-PromptStudioCondition ($response.ContentType -ceq 'application/json') 'LM Studio inventory did not return JSON.'
        try { $inventory = ConvertFrom-Json -InputObject $response.Content -AsHashtable -Depth 32 -ErrorAction Stop }
        catch { throw 'LM Studio inventory returned malformed JSON.' }
        Assert-PromptStudioCondition ($inventory -is [System.Collections.IDictionary] -and $inventory.data -is [array]) 'LM Studio inventory response had an unexpected shape.'
    }
}

Export-ModuleMember -Function Invoke-PromptStudioDocker, ConvertFrom-PromptStudioDockerJson, Get-PromptStudioContainerId,
    Get-PromptStudioRuntime, Get-PromptStudioImage, Assert-PromptStudioRuntime, Assert-PromptStudioCompose, Assert-PromptStudioStateVolume,
    Assert-PromptStudioCondition, Assert-PromptStudioEndpoint, Assert-PromptStudioReady, Wait-PromptStudioReady
