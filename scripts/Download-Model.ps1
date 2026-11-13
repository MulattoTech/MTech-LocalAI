[CmdletBinding()]
param([string]$ModelsDirectory = (Join-Path $HOME '.lmstudio\models'))
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$m = Get-Content (Join-Path $root 'config\model-manifest.json') -Raw | ConvertFrom-Json
foreach ($f in $m.files) {
    $dir = Join-Path $ModelsDirectory $m.repository
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $target = Join-Path $dir $f.rfilename
    if (Test-Path -LiteralPath $target) {
        if ((Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -eq $f.lfs.sha256) {
            Write-Output "Already verified: $target"
            continue
        }
        throw "Existing file has a different hash; refusing overwrite: $target"
    }
    $partial = "$target.part"
    $url = "https://huggingface.co/$($m.repository)/resolve/$($m.revision)/$($f.rfilename)?download=true"
    Write-Output "Downloading pinned model $($m.repository) at $($m.revision)"
    & curl.exe --fail --location --retry 3 --retry-delay 2 --connect-timeout 20 --max-time 1800 --speed-time 60 --speed-limit 1024 --continue-at - --silent --show-error --output $partial $url
    if ($LASTEXITCODE -ne 0) { throw "Download failed, curl exit $LASTEXITCODE. Partial file retained for resume." }
    if ((Get-Item -LiteralPath $partial).Length -ne $f.size) { throw 'Model size mismatch.' }
    Write-Output 'Verifying model SHA-256...'
    $hash = (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($hash -ne $f.lfs.sha256) { throw 'Model SHA-256 mismatch. File was not installed.' }
    Move-Item -LiteralPath $partial -Destination $target
    Write-Output "VERIFIED_MODEL=$target"
    Write-Output "SHA256=$hash"
}
