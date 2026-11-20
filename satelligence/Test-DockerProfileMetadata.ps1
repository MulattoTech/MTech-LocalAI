#Requires -Version 7.0
<#
Offline regression fixture: fixed path resolution, header parsing and invalid-option rejection only.
The helper's CRLF-to-LF canonical hash is pinned before dot-sourcing so a changed
validation path cannot reach a named pipe. All other UTF-8 bytes remain exact.
Review helper changes before updating the pin.
No Docker command, external process, directory listing, or valid transport invocation is used here.
#>
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$helper = Join-Path $PSScriptRoot 'Get-DockerProfileMetadata.ps1'
$expected = 'd206241a3145c9162a150b92b9cc88623d0b60908315b79975924c4a3774798c'

function Get-LfCanonicalHash([byte[]]$Bytes) {
    $utf8 = [System.Text.UTF8Encoding]::new($false, $true)
    $canonical = $utf8.GetBytes($utf8.GetString($Bytes).Replace("`r`n", "`n"))
    $hasher = [System.Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($hasher.ComputeHash($canonical)).Replace('-', '').ToLowerInvariant() }
    finally { $hasher.Dispose() }
}

if ((Get-Item -LiteralPath $helper).Length -gt 65536) { throw 'HELPER_SIZE_LIMIT' }
$helperBytes = [System.IO.File]::ReadAllBytes($helper)
$rawHash = (Get-FileHash -LiteralPath $helper -Algorithm SHA256).Hash.ToLowerInvariant()
$actual = Get-LfCanonicalHash $helperBytes
if ($actual -cne $expected) { throw 'HELPER_HASH_MISMATCH' }
$utf8 = [System.Text.UTF8Encoding]::new($false, $true)
$lfText = $utf8.GetString($helperBytes).Replace("`r`n", "`n")
foreach ($variant in @($lfText, $lfText.Replace("`n", "`r`n"))) {
    if ((Get-LfCanonicalHash $utf8.GetBytes($variant)) -cne $expected) { throw 'HELPER_LINE_ENDING_CHECK_FAILED' }
}
$tokens = $null
$parseErrors = $null
$null = [System.Management.Automation.Language.Parser]::ParseFile($helper, [ref]$tokens, [ref]$parseErrors)
if ($parseErrors.Count -ne 0) { throw 'HELPER_PARSE_FAILED' }
. $helper
$watch = [System.Diagnostics.Stopwatch]::StartNew()
$results = [System.Collections.Generic.List[object]]::new()
$crlf = [string][char]13 + [char]10
$stat = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes('{"name":"example.json","size":12,"mode":493,"mtime":"2026-11-20T00:00:00Z","linkTarget":""}'))
$ok = 'HTTP/1.1 200 OK' + $crlf + 'X-Docker-Container-Path-Stat: ' + $stat + $crlf + $crlf
function Check-Head([string]$Name, [byte[]]$Bytes, [int]$Status, [string]$ErrorCode) {
  $pass = $false; $observed = 'NO_ERROR'
  try {
    $value = ConvertFrom-DockerProfileHead -HeaderBytes $Bytes
    $pass = (-not $ErrorCode -and $value.status -eq $Status -and @($value.PSObject.Properties).Count -eq 2)
    if ($Status -eq 200) { $pass = $pass -and $value.stat_base64 -ceq $stat }
    if ($Status -ne 200) { $pass = $pass -and $null -eq $value.stat_base64 }
  } catch { $observed = $_.Exception.Message; $pass = ($ErrorCode -and $observed -ceq $ErrorCode) }
  $results.Add([pscustomobject]@{name=$Name;pass=[bool]$pass;observed=if ($pass) {'EXPECTED'} else {'UNEXPECTED'}})
}
function Check-Text([string]$Name, [string]$Text, [int]$Status, [string]$ErrorCode) {
  Check-Head $Name ([Text.Encoding]::UTF8.GetBytes($Text)) $Status $ErrorCode
}
Check-Text 'valid200' $ok 200 ''
Check-Text 'absent404' ('HTTP/1.1 404 Not Found'+$crlf+'Content-Length: 0'+$crlf+$crlf) 404 ''
Check-Text 'forbidden403' ('HTTP/1.1 403 Forbidden'+$crlf+$crlf) 403 ''
Check-Text 'missing_stat200' ('HTTP/1.1 200 OK'+$crlf+$crlf) 0 'HEAD_STAT_MISSING'
Check-Text 'interim100' ('HTTP/1.1 100 Continue'+$crlf+$crlf) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'wrong_protocol' ($ok.Replace('HTTP/1.1','HTTP/2')) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'bare_lf' ($ok.Replace($crlf,[string][char]10)) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'incomplete_header' ($ok.Substring(0,$ok.Length-1)) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'empty' '' 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'non_ascii' ($ok.Replace('200 OK','200 '+[char]233)) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'control_character' ($ok.Replace('200 OK','200 '+[char]0)) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'duplicate_stat' ($ok.Substring(0,$ok.Length-2)+'x-docker-container-path-stat: '+$stat+$crlf+$crlf) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'folded_header' ($ok.Substring(0,$ok.Length-2)+' folded: value'+$crlf+$crlf) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'bad_field_name' ($ok.Substring(0,$ok.Length-2)+'Bad Name: value'+$crlf+$crlf) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'duplicate_content_length' ($ok.Substring(0,$ok.Length-2)+'Content-Length: 0'+$crlf+'content-length: 0'+$crlf+$crlf) 0 'HEAD_RESPONSE_MALFORMED'
Check-Text 'invalid_base64' ($ok.Replace($stat,'!bad')) 0 'HEAD_STAT_INVALID'
Check-Text 'noncanonical_pad_bits' ($ok.Replace($stat,'Zh==')) 0 'HEAD_STAT_INVALID'
Check-Text 'embedded_base64_space' ($ok.Replace($stat,'Z g=')) 0 'HEAD_STAT_INVALID'
Check-Text 'empty_stat' ($ok.Replace($stat,'')) 0 'HEAD_STAT_INVALID'
Check-Text 'body_appended' ($ok+'BODY') 0 'HEAD_RESPONSE_MALFORMED'
$prefix = $ok.Substring(0,$ok.Length-2) + 'X-Pad: '
$atCap = $prefix + ('x' * (16384-$prefix.Length-4)) + $crlf + $crlf
Check-Text 'header_at_16kib' $atCap 200 ''
Check-Text 'header_above_16kib' ($atCap+'x') 0 'HEAD_RESPONSE_MALFORMED'
function Check-ProfilePath([string]$Name, [string]$Kind, [string]$CanonicalName, [string]$ExpectedPath, [string]$ErrorCode) {
  $pass = $false
  try {
    $path = Resolve-DockerProfilePath -Kind $Kind -CanonicalName $CanonicalName
    $pass = (-not $ErrorCode -and $path -ceq $ExpectedPath)
  } catch { $pass = ($ErrorCode -and $_.Exception.Message -ceq $ErrorCode) }
  $results.Add([pscustomobject]@{name=$Name;pass=[bool]$pass;observed=if($pass){'EXPECTED'}else{'UNEXPECTED'}})
}
$base = '/home/openhands/.openhands'
Check-ProfilePath 'state_root_exact' 'state_root' '' $base ''
Check-ProfilePath 'profiles_directory_exact' 'profiles' '' ($base+'/profiles') ''
Check-ProfilePath 'profile_single_character' 'profile' 'a' ($base+'/profiles/a.json') ''
Check-ProfilePath 'profile_maximum_length' 'profile' ('a'*64) ($base+'/profiles/'+('a'*64)+'.json') ''
Check-ProfilePath 'profile_allowed_punctuation' 'profile' 'Z_9-.x' ($base+'/profiles/Z_9-.x.json') ''
Check-ProfilePath 'profile_suffix_not_stripped_twice' 'profile' 'a.json' ($base+'/profiles/a.json.json') ''
Check-ProfilePath 'profile_uppercase_suffix_preserved' 'profile' 'a.JSON' ($base+'/profiles/a.JSON.json') ''
Check-ProfilePath 'profile_internal_dots_are_not_paths' 'profile' 'a..b' ($base+'/profiles/a..b.json') ''
$invalidPaths = @(
 @{name='reject_empty_kind';kind='';value=''},
 @{name='reject_unknown_kind';kind='other';value=''},
 @{name='reject_case_variant_kind';kind='PROFILE';value='a'},
 @{name='reject_name_on_state_root';kind='state_root';value='a'},
 @{name='reject_name_on_profiles';kind='profiles';value='a'},
 @{name='reject_empty_name';kind='profile';value=''},
 @{name='reject_name_over_64';kind='profile';value=('a'*65)},
 @{name='reject_leading_dot';kind='profile';value='.a'},
 @{name='reject_leading_dash';kind='profile';value='-a'},
 @{name='reject_forward_separator';kind='profile';value='a/b'},
 @{name='reject_back_separator';kind='profile';value='a\b'},
 @{name='reject_colon';kind='profile';value='a:b'},
 @{name='reject_encoded_separator';kind='profile';value='a%2fb'},
 @{name='reject_glob';kind='profile';value='a*'},
 @{name='reject_space';kind='profile';value='a b'},
 @{name='reject_unicode';kind='profile';value=('a'+[char]233)},
 @{name='reject_final_newline';kind='profile';value="a`n"},
 @{name='reject_final_carriage_return';kind='profile';value="a`r"},
 @{name='reject_nul';kind='profile';value=('a'+[char]0)}
)
foreach ($case in $invalidPaths) {
  Check-ProfilePath $case.name $case.kind $case.value '' 'INVALID_OPTIONS'
}
$invalidOptions = @(
 @{name='reject_transport_kind';kind='bad';value='';timeout=1.0},
 @{name='reject_transport_profile';kind='profile';value='../a';timeout=1.0},
 @{name='reject_zero_timeout';kind='profile';value='a';timeout=0.0},
 @{name='reject_negative_timeout';kind='profile';value='a';timeout=-1.0},
 @{name='reject_long_timeout';kind='profile';value='a';timeout=10.001},
 @{name='reject_nan';kind='profile';value='a';timeout=[double]::NaN},
 @{name='reject_infinity';kind='profile';value='a';timeout=[double]::PositiveInfinity},
 @{name='reject_negative_infinity';kind='profile';value='a';timeout=[double]::NegativeInfinity}
)
foreach ($case in $invalidOptions) {
  $pass=$false
  try { $null=Invoke-DockerProfileMetadata -Kind $case.kind -CanonicalName $case.value -DeadlineSeconds $case.timeout }
  catch { $pass=$_.Exception.Message -ceq 'INVALID_OPTIONS' }
  $results.Add([pscustomobject]@{name=$case.name;pass=$pass;observed=if($pass){'EXPECTED'}else{'UNEXPECTED'}})
}
$watch.Stop()
$failed = @($results | Where-Object { -not $_.pass })
$receipt = [pscustomobject]@{
    schema_version = 1
    scope = 'offline_profile_paths_headers_and_invalid_options'
    observed_at = [DateTime]::UtcNow.ToString('o')
    helper_canonical_lf_sha256 = $actual
    helper_raw_sha256 = $rawHash
    line_ending_variants_verified = @('LF', 'CRLF')
    fixture_sha256 = (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
    powershell = $PSVersionTable.PSVersion.ToString()
    parse_errors = 0
    total = $results.Count
    passed = $results.Count - $failed.Count
    failed = $failed.Count
    elapsed_ms = $watch.Elapsed.TotalMilliseconds
    failures = @($failed | ForEach-Object { $_.name })
}
$receipt | ConvertTo-Json -Compress
if ($failed.Count) { exit 1 }
exit 0
