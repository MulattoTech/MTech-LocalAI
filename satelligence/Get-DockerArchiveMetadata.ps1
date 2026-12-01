param(
    [string]$ContainerId,
    [string]$Path,
    [string]$TimeoutSeconds = '10'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function ConvertFrom-DockerArchiveHead {
    param([byte[]]$HeaderBytes)

    if ($null -eq $HeaderBytes -or $HeaderBytes.Length -gt 16384 -or $HeaderBytes.Length -lt 4) {
        throw 'HEAD_RESPONSE_MALFORMED'
    }
    foreach ($value in $HeaderBytes) {
        if ($value -gt 126 -or ($value -lt 32 -and $value -notin @(9, 10, 13))) {
            throw 'HEAD_RESPONSE_MALFORMED'
        }
    }
    $header = [System.Text.Encoding]::ASCII.GetString($HeaderBytes)
    if (-not $header.EndsWith("`r`n`r`n", [System.StringComparison]::Ordinal)) {
        throw 'HEAD_RESPONSE_MALFORMED'
    }
    $lines = $header.Substring(0, $header.Length - 4).Split(@("`r`n"), [System.StringSplitOptions]::None)
    if ($lines.Count -lt 1 -or $lines[0] -cnotmatch '^HTTP/1\.[01] ([2-5][0-9]{2})(?: [\x20-\x7e]*)?$') {
        throw 'HEAD_RESPONSE_MALFORMED'
    }
    $status = [int]$Matches[1]
    $fields = [System.Collections.Generic.Dictionary[string, string]]::new([System.StringComparer]::OrdinalIgnoreCase)
    for ($index = 1; $index -lt $lines.Count; $index++) {
        if ($lines[$index] -cnotmatch '^([!#$%&''*+.^_`|~0-9A-Za-z-]+):[\t ]*([\t\x20-\x7e]*)$') {
            throw 'HEAD_RESPONSE_MALFORMED'
        }
        $name = $Matches[1]
        $value = $Matches[2].Trim(" `t".ToCharArray())
        if ($fields.ContainsKey($name)) { throw 'HEAD_RESPONSE_MALFORMED' }
        $fields.Add($name, $value)
    }
    $stat = $null
    if ($fields.ContainsKey('X-Docker-Container-Path-Stat')) {
        $stat = $fields['X-Docker-Container-Path-Stat']
        if (-not $stat -or $stat.Length % 4 -ne 0 -or $stat -cnotmatch '^[A-Za-z0-9+/]+={0,2}$') {
            throw 'HEAD_STAT_INVALID'
        }
        try { $decoded = [System.Convert]::FromBase64String($stat) }
        catch { throw 'HEAD_STAT_INVALID' }
        if ([System.Convert]::ToBase64String($decoded) -cne $stat) { throw 'HEAD_STAT_INVALID' }
    }
    if ($status -eq 200 -and $null -eq $stat) { throw 'HEAD_STAT_MISSING' }
    return [pscustomobject]@{ status = $status; stat_base64 = $stat }
}

function Invoke-DockerArchiveMetadata {
    param([string]$CapturedContainerId, [string]$ExactPath, [double]$DeadlineSeconds)

    # This is a fixed exact-path allowlist, not a prefix or arbitrary filesystem API.
    $allowedPaths = @(
        '/opt/agent-canvas/entrypoint.sh',
        '/opt/agent-canvas/defaults.env',
        '/usr/local/bin/openhands-agent-server',
        '/usr/local/bin/uvicorn',
        '/usr/local/lib/python3.13/site-packages/openhands_agent_server-1.62.0.dist-info/METADATA',
        '/usr/local/lib/python3.13/site-packages/openhands_sdk-1.62.0.dist-info/METADATA',
        '/usr/local/lib/python3.13/site-packages/openhands_automation-1.32.1.dist-info/METADATA',
        '/usr/local/lib/python3.13/site-packages/openhands/automation/models.py',
        '/usr/local/lib/python3.13/site-packages/openhands/automation/db.py',
        '/usr/local/lib/python3.13/site-packages/openhands/automation/app.py',
        '/usr/local/lib/python3.13/site-packages/openhands/agent_server/persistence/models.py',
        '/usr/local/lib/python3.13/site-packages/openhands/sdk/settings/model.py',
        '/home/openhands/.openhands/settings.json',
        '/home/openhands/.openhands/automation/automations.db',
        '/home/openhands/.openhands/automation/automations.db-wal',
        '/home/openhands/.openhands/automation/automations.db-shm',
        '/home/openhands/.openhands/automation/automations.db-journal'
    )
    if ($CapturedContainerId -cnotmatch '^[0-9a-f]{64}$' -or $allowedPaths -cnotcontains $ExactPath -or
        [double]::IsNaN($DeadlineSeconds) -or [double]::IsInfinity($DeadlineSeconds) -or
        $DeadlineSeconds -le 0 -or $DeadlineSeconds -gt 10) {
        throw 'INVALID_OPTIONS'
    }
    if ($PSVersionTable.PSVersion.Major -lt 7 -or -not [System.Runtime.InteropServices.RuntimeInformation]::IsOSPlatform([System.Runtime.InteropServices.OSPlatform]::Windows)) {
        throw 'UNSUPPORTED_PLATFORM'
    }

    $cancellation = [System.Threading.CancellationTokenSource]::new()
    $pipe = $null
    try {
        # One shared deadline covers connect, request transmission, and all header reads.
        $cancellation.CancelAfter([TimeSpan]::FromSeconds($DeadlineSeconds))
        $pipe = [System.IO.Pipes.NamedPipeClientStream]::new(
            '.', 'dockerDesktopLinuxEngine', [System.IO.Pipes.PipeDirection]::InOut,
            [System.IO.Pipes.PipeOptions]::Asynchronous
        )
        [void]$pipe.ConnectAsync($cancellation.Token).GetAwaiter().GetResult()
        $encodedPath = [System.Uri]::EscapeDataString($ExactPath)
        $request = "HEAD /v1.56/containers/$CapturedContainerId/archive?path=$encodedPath HTTP/1.1`r`nHost: docker`r`nConnection: close`r`n`r`n"
        $requestBytes = [System.Text.Encoding]::ASCII.GetBytes($request)
        [void]$pipe.WriteAsync($requestBytes, 0, $requestBytes.Length, $cancellation.Token).GetAwaiter().GetResult()
        [void]$pipe.FlushAsync($cancellation.Token).GetAwaiter().GetResult()

        $headers = [System.Collections.Generic.List[byte]]::new()
        $oneByte = [byte[]]::new(1)
        while ($true) {
            if ($headers.Count -ge 16384) { throw 'HEAD_RESPONSE_TOO_LARGE' }
            # A one-byte read stops exactly at CRLF CRLF; no response body is read.
            $count = $pipe.ReadAsync($oneByte, 0, 1, $cancellation.Token).GetAwaiter().GetResult()
            if ($count -ne 1) { throw 'HEAD_RESPONSE_MALFORMED' }
            $headers.Add($oneByte[0])
            $length = $headers.Count
            if ($length -ge 4 -and $headers[$length - 4] -eq 13 -and $headers[$length - 3] -eq 10 -and
                $headers[$length - 2] -eq 13 -and $headers[$length - 1] -eq 10) { break }
        }
        return ConvertFrom-DockerArchiveHead -HeaderBytes $headers.ToArray()
    }
    catch {
        if ($cancellation.IsCancellationRequested) { throw 'HEAD_TIMEOUT' }
        $known = @('HEAD_RESPONSE_TOO_LARGE', 'HEAD_RESPONSE_MALFORMED', 'HEAD_STAT_INVALID', 'HEAD_STAT_MISSING')
        if ($known -ccontains $_.Exception.Message) { throw $_.Exception.Message }
        throw 'HEAD_TRANSPORT_ERROR'
    }
    finally {
        if ($null -ne $pipe) { $pipe.Dispose() }
        $cancellation.Dispose()
    }
}

# Dot-sourcing exposes the pure header parser for offline fixtures without opening a pipe.
if ($MyInvocation.InvocationName -ne '.') {
    try {
        $timeoutValue = 0.0
        if (-not [double]::TryParse($TimeoutSeconds, [System.Globalization.NumberStyles]::Float,
            [System.Globalization.CultureInfo]::InvariantCulture, [ref]$timeoutValue)) { throw 'INVALID_OPTIONS' }
        $result = Invoke-DockerArchiveMetadata -CapturedContainerId $ContainerId -ExactPath $Path -DeadlineSeconds $timeoutValue
        $result | ConvertTo-Json -Compress
        exit 0
    }
    catch {
        $known = @('INVALID_OPTIONS', 'UNSUPPORTED_PLATFORM', 'HEAD_TIMEOUT', 'HEAD_RESPONSE_TOO_LARGE',
            'HEAD_RESPONSE_MALFORMED', 'HEAD_STAT_INVALID', 'HEAD_STAT_MISSING', 'HEAD_TRANSPORT_ERROR')
        $code = if ($known -ccontains $_.Exception.Message) { $_.Exception.Message } else { 'HEAD_TRANSPORT_ERROR' }
        [pscustomobject]@{ error = $code } | ConvertTo-Json -Compress
        if ($code -in @('INVALID_OPTIONS', 'UNSUPPORTED_PLATFORM')) { exit 2 }
        exit 1
    }
}
