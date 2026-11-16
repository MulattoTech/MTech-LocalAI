#requires -Version 7.0
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$folder = Split-Path $MyInvocation.MyCommand.Path -Parent
$env:MTECH_QWEN_PROJECTS_PATH = 'C:/Tools/Dev/MTech-Qwen-Agent/projects'
Write-Output '=== Scoped container ==='
docker compose -f (Join-Path $folder 'compose.yaml') -p mtech-qwen-agent ps
Write-Output '=== Host LM Studio (local only) ==='
$models = Invoke-RestMethod 'http://127.0.0.1:1234/v1/models' -TimeoutSec 8 -NoProxy
$models.data | Select-Object id | ConvertTo-Json
Write-Output '=== Isolated workspace in container ==='
docker exec mtech-qwen-agent-canvas sh -c 'pwd; git -C /projects/MTerm-CLI rev-parse --show-toplevel; git -C /projects/MTerm-CLI status --short --branch; curl -sS -o /dev/null -w "LMHTTP:%{http_code}\n" http://host.docker.internal:1234/v1/models'
if ($LASTEXITCODE -ne 0) { throw 'Container workspace/LM Studio communication check failed.' }
Write-Output '=== UI ==='
try { $resp=Invoke-WebRequest -Uri 'http://127.0.0.1:18330/canvas' -TimeoutSec 8 -UseBasicParsing -NoProxy; Write-Output ("Canvas HTTP: " + $resp.StatusCode) }
catch { Write-Output ('Canvas not ready: '+$_.Exception.Message); throw }
Write-Output '=== Isolation readback ==='
$info = docker inspect mtech-qwen-agent-canvas | ConvertFrom-Json
$one = $info[0]
[pscustomobject]@{
  port_bindings = $one.NetworkSettings.Ports.'8000/tcp'
  mounts = @($one.Mounts | ForEach-Object { $_.Destination })
  privileged = $one.HostConfig.Privileged
  docker_socket_mounted = [bool](@($one.Mounts | Where-Object { $_.Destination -eq '/var/run/docker.sock' }).Count)
} | ConvertTo-Json -Depth 5
if ($one.HostConfig.Privileged -or @($one.Mounts | Where-Object { $_.Destination -eq '/var/run/docker.sock' }).Count) {
    throw 'Unsafe container privileges or docker socket mount detected.'
}
if (@($one.NetworkSettings.Ports.'8000/tcp' | Where-Object { $_.HostIp -ne '127.0.0.1' }).Count) {
    throw 'Canvas is not restricted to 127.0.0.1.'
}
# A nested reviewed bind and an image-declared scratch VOLUME are fine.
# A leftover parent host bind of /projects exposes unrelated worktrees.
$projectBinds = @($one.Mounts | Where-Object { $_.Type -eq 'bind' })
$expectedSuffix = '/mtech-qwen-agent/projects/mterm-cli'
if ($projectBinds.Count -ne 1 -or
    $projectBinds[0].Destination -ne '/projects/MTerm-CLI' -or
    !$projectBinds[0].Source.Replace('\', '/').ToLowerInvariant().EndsWith($expectedSuffix)) {
    throw 'Prompt Studio has a writable host mount beyond the single reviewed MTerm checkout.'
}
if (@($one.Mounts | Where-Object { $_.Type -eq 'volume' -and $_.Destination -eq '/home/openhands/.openhands' }).Count -ne 1) {
    throw 'Named conversation/settings volume is missing or duplicated.'
}
Write-Output 'SUPERVISED_PROMPT_STUDIO_SINGLE_CHECKOUT_PASS'
Write-Output 'AGENT_ISOLATION_CHECKS_PASS'
