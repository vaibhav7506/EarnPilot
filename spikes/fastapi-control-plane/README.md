# FastAPI / Fly / Neon spike

Local setup:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8080
```

Neon TLS test (set the secret only in the current PowerShell process):

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://USER:PASSWORD@HOST/DB?sslmode=require&channel_binding=require'
.venv\Scripts\python scripts/verify_neon.py
```

Reversible Alembic validation on the disposable Neon branch:

1. In the Neon Console, create/select the branch named `phase2-validation`.
2. In its **Connect** dialog, disable connection pooling and copy the direct URL.
3. In the same PowerShell window that will run the test, use a secure prompt so the
   connection string is never written to the command history, a file, or chat:

```powershell
$secureUrl = Read-Host 'Paste the phase2-validation direct DATABASE_URL' -AsSecureString
$pointer = [IntPtr]::Zero
try {
  try {
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureUrl)
    $env:DATABASE_URL = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
  } finally {
    if ($pointer -ne [IntPtr]::Zero) {
      [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
    $secureUrl.Dispose()
  }
  $env:PHASE2_NEON_BRANCH = 'phase2-validation'
  .venv\Scripts\python scripts/verify_neon_migration.py
  if ($LASTEXITCODE -ne 0) { throw "Neon validation failed with exit code $LASTEXITCODE" }
} finally {
  Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
  Remove-Item Env:PHASE2_NEON_BRANCH -ErrorAction SilentlyContinue
}
```

Use a URL ending in `sslmode=require&channel_binding=require`. The script rejects
pooled/non-Neon endpoints, verifies active TLS, upgrades a uniquely named marker
table, downgrades it, and removes its separate Alembic version table. It prints no
credentials or endpoint hostname. PostgreSQL cannot expose the Neon branch display
name through this connection, so the branch selection is explicitly operator-confirmed.

OpenAPI export:

```powershell
.venv\Scripts\python scripts/export_openapi.py
```

Fly deploy (replace the globally unique app name in `fly.toml`; never commit the database URL):

```powershell
fly auth whoami
fly apps create <unique-app-name>
fly secrets set DATABASE_URL
fly deploy
curl.exe --fail-with-body https://<unique-app-name>.fly.dev/health
curl.exe --fail-with-body https://<unique-app-name>.fly.dev/health/db
```
