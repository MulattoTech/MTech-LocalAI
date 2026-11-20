param(
    [string]$Kind,
    [string]$CanonicalName,
    [string]$TimeoutSeconds = '10'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function ConvertFrom-DockerProfileHead {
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

function Resolve-DockerProfilePath {
    param([string]$Kind, [string]$CanonicalName)

    # The Python collector removes one optional .json suffix before this call.
    # Do not strip again: a valid canonical name may itself end in .json.
    if (@('state_root', 'profiles', 'profile') -cnotcontains $Kind) {
        throw 'INVALID_OPTIONS'
    }
    if ($Kind -ceq 'profile') {
        if ($CanonicalName -cnotmatch '\A[A-Za-z0-9][A-Za-z0-9._-]{0,63}\z') {
            throw 'INVALID_OPTIONS'
        }
        return '/home/openhands/.openhands/profiles/' + $CanonicalName + '.json'
    }
    if (-not [string]::IsNullOrEmpty($CanonicalName)) { throw 'INVALID_OPTIONS' }
    if ($Kind -ceq 'state_root') { return '/home/openhands/.openhands' }
    return '/home/openhands/.openhands/profiles'
}

function Invoke-DockerProfileMetadata {
    param([string]$Kind, [string]$CanonicalName, [double]$DeadlineSeconds)

    if ([double]::IsNaN($DeadlineSeconds) -or [double]::IsInfinity($DeadlineSeconds) -or
        $DeadlineSeconds -le 0 -or $DeadlineSeconds -gt 10) {
        throw 'INVALID_OPTIONS'
    }
    $ExactPath = Resolve-DockerProfilePath -Kind $Kind -CanonicalName $CanonicalName
    $CapturedContainerId = 'ec79b8baf06a9a93fee3a4323b4097b5a64bbcfb96755b10814e9f6908eeed23'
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
        return ConvertFrom-DockerProfileHead -HeaderBytes $headers.ToArray()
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

# Dot-sourcing exposes pure path/header functions for offline fixtures, without a pipe.
if ($MyInvocation.InvocationName -ne '.') {
    try {
        if ($args.Count -ne 0) { throw 'INVALID_OPTIONS' }
        $timeoutValue = 0.0
        if (-not [double]::TryParse($TimeoutSeconds, [System.Globalization.NumberStyles]::Float,
            [System.Globalization.CultureInfo]::InvariantCulture, [ref]$timeoutValue)) { throw 'INVALID_OPTIONS' }
        $result = Invoke-DockerProfileMetadata -Kind $Kind -CanonicalName $CanonicalName -DeadlineSeconds $timeoutValue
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
