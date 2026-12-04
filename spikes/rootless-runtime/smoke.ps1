param(
  [string]$MachineName = "phase2-rootless",
  [string]$Image = "docker.io/library/alpine:3.22"
)

$ErrorActionPreference = "Stop"
$podman = Join-Path $env:LOCALAPPDATA "Programs\Podman\podman.exe"
if (-not (Test-Path -LiteralPath $podman)) {
  $command = Get-Command podman.exe -ErrorAction SilentlyContinue
  if (-not $command) { throw "Podman is not installed" }
  $podman = $command.Source
}

$machineResult = & $podman machine inspect $MachineName
if ($LASTEXITCODE -ne 0) { throw "Cannot inspect Podman machine $MachineName" }
$machines = $machineResult | ConvertFrom-Json
if ($machines.Count -ne 1) { throw "Expected exactly one Podman machine result" }
$machineInfo = $machines[0]
if ($machineInfo.Rootful -ne $false) { throw "Podman machine is not configured rootless" }
if ($machineInfo.State -ne "running") {
  & $podman machine start $MachineName
  if ($LASTEXITCODE -ne 0) { throw "Cannot start Podman machine $MachineName" }
}

$infoResult = & $podman info --format json
if ($LASTEXITCODE -ne 0) { throw "Cannot query Podman runtime" }
$info = $infoResult | ConvertFrom-Json
if ($info.host.security.rootless -ne $true) { throw "Runtime does not report rootless=true" }
if ($info.host.security.seccompEnabled -ne $true) { throw "Runtime does not report seccomp enabled" }
if ($info.host.cgroupVersion -ne "v2") { throw "Runtime does not report cgroup v2" }

& $podman run `
  --rm `
  --pull=always `
  --label phase2.rootless-smoke=true `
  --network=none `
  --read-only `
  --cap-drop=all `
  --security-opt=no-new-privileges `
  --pids-limit=32 `
  --memory=64m `
  --cpus=0.5 `
  --tmpfs /tmp:rw,noexec,nosuid,size=16m `
  --user 65532:65532 `
  $Image `
  sh -c 'set -eu; id -u > /tmp/uid; grep -qx 65532 /tmp/uid; touch /tmp/phase2-probe; if touch /etc/phase2-must-fail 2>/dev/null; then exit 20; fi; test ! -e /etc/phase2-must-fail; echo PASS_container_uid_65532_tmpfs_writable_rootfs_readonly_network_none'
if ($LASTEXITCODE -ne 0) { throw "Constrained rootless container smoke test failed" }

$leftovers = @(& $podman ps --all --quiet --filter label=phase2.rootless-smoke=true)
if ($LASTEXITCODE -ne 0) { throw "Cannot check for leftover smoke containers" }
if ($leftovers.Count -ne 0) { throw "Smoke container was not removed" }

Write-Output "PASS machine: name=$MachineName rootful=false state=running"
Write-Output "PASS runtime: rootless=true seccomp=true cgroups=v2"
Write-Output "PASS cleanup: no smoke container remains"
