$ErrorActionPreference = "Stop"

if (-not $env:DATABASE_URL -or -not $env:RESTORE_DATABASE_URL) {
  throw "DATABASE_URL and RESTORE_DATABASE_URL must exist only in this process"
}

$postgresBin = if ($env:POSTGRES_BIN) {
  $env:POSTGRES_BIN
} else {
  "C:\Program Files\PostgreSQL\18\bin"
}
$psql = Join-Path $postgresBin "psql.exe"
$pgDump = Join-Path $postgresBin "pg_dump.exe"
$pgRestore = Join-Path $postgresBin "pg_restore.exe"
foreach ($tool in @($psql, $pgDump, $pgRestore)) {
  if (-not (Test-Path $tool)) {
    throw "Required PostgreSQL tool is missing: $tool"
  }
}

$targetName = & $psql $env:RESTORE_DATABASE_URL -X -A -t -v ON_ERROR_STOP=1 `
  -c "select current_database()"
if ($LASTEXITCODE -ne 0) { throw "Could not inspect disposable restore database" }
$targetName = $targetName.Trim()
if (-not $targetName.StartsWith("phase13_restore_")) {
  throw "Restore target database must begin with phase13_restore_"
}
$existingTables = & $psql $env:RESTORE_DATABASE_URL -X -A -t -v ON_ERROR_STOP=1 `
  -c "select count(*) from information_schema.tables where table_schema='public'"
if ($LASTEXITCODE -ne 0 -or [int]$existingTables.Trim() -ne 0) {
  throw "Disposable restore target must be empty"
}

$temporaryRoot = Join-Path ([System.IO.Path]::GetTempPath()) `
  ("earnpilot-phase13-restore-" + [guid]::NewGuid().ToString("N"))
$dump = Join-Path $temporaryRoot "backup.dump"
New-Item -ItemType Directory -Path $temporaryRoot | Out-Null
try {
  & $pgDump $env:DATABASE_URL --format=custom --no-owner --no-privileges --file=$dump
  if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
  & $pgRestore --list $dump | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "Backup archive verification failed" }
  & $pgRestore --dbname=$env:RESTORE_DATABASE_URL --exit-on-error `
    --no-owner --no-privileges $dump
  if ($LASTEXITCODE -ne 0) { throw "Restore failed" }

  $sourceEvidence = & $psql $env:DATABASE_URL -X -A -t -F "|" -v ON_ERROR_STOP=1 `
    -c "select version_num,(select count(*) from information_schema.tables where table_schema='public') from alembic_version"
  $restoreEvidence = & $psql $env:RESTORE_DATABASE_URL -X -A -t -F "|" -v ON_ERROR_STOP=1 `
    -c "select version_num,(select count(*) from information_schema.tables where table_schema='public') from alembic_version"
  if ($LASTEXITCODE -ne 0 -or $sourceEvidence.Trim() -ne $restoreEvidence.Trim()) {
    throw "Restored schema evidence does not match source"
  }
  $fingerprint = [Convert]::ToHexString(
    [Security.Cryptography.SHA256]::HashData(
      [Text.Encoding]::UTF8.GetBytes($sourceEvidence.Trim())
    )
  ).ToLowerInvariant().Substring(0, 16)
  Write-Output "PASS Neon backup/restore drill target=$targetName schema_fingerprint=$fingerprint"
} finally {
  if (Test-Path $temporaryRoot) {
    Remove-Item -LiteralPath $temporaryRoot -Recurse -Force
  }
}
