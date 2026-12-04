param(
  [Parameter(Mandatory = $true)][string]$Bucket,
  [string]$Key = "phase2/harmless-artifact.txt"
)

$ErrorActionPreference = "Stop"
$source = Join-Path $PSScriptRoot "artifact.txt"
$download = Join-Path $PSScriptRoot "downloaded-artifact.txt"
$wrangler = Join-Path $PSScriptRoot "..\cloudflare-web\node_modules\.bin\wrangler.cmd"
if (-not (Test-Path -LiteralPath $wrangler)) {
  throw "Install the pinned cloudflare-web dependencies first"
}

& $wrangler r2 object put "$Bucket/$Key" --file $source --remote
& $wrangler r2 object get "$Bucket/$Key" --file $download --remote
$expected = (Get-FileHash -Algorithm SHA256 -LiteralPath $source).Hash
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $download).Hash
if ($expected -ne $actual) { throw "R2 round-trip hash mismatch" }
& $wrangler r2 object delete "$Bucket/$Key" --remote
Write-Output "PASS: upload/download hashes match and remote object was deleted ($expected)"
