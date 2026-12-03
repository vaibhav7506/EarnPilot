# Neon production backup and restore drill

Neon remains the only production PostgreSQL provider and Alembic remains the only
schema owner. The production URL must be supplied as a Fly secret with
`sslmode=require&channel_binding=require`; it must never be written to this repository,
command history, logs, or a runner Machine.

Before the first production deploy:

1. Confirm Neon restore-window/backup settings in the project console.
2. Create a disposable restore branch from a recorded restore point.
3. Put its direct URL only in `RESTORE_DATABASE_URL` in the current PowerShell process.
4. Run `backup-restore-drill.ps1`.
5. Delete the disposable branch in Neon after recording the non-secret evidence.

The drill refuses to restore unless the target database name begins with
`phase13_restore_`. It creates a temporary custom-format dump outside the repository,
restores it into that disposable database, compares the Alembic revision and canonical
table count, and removes the local dump in `finally`.

```powershell
$env:DATABASE_URL = Read-Host "Production direct DATABASE_URL" -MaskInput
$env:RESTORE_DATABASE_URL = Read-Host "Disposable restore DATABASE_URL" -MaskInput
try {
  powershell -ExecutionPolicy Bypass -File infra/neon/backup-restore-drill.ps1
} finally {
  Remove-Item Env:DATABASE_URL,Env:RESTORE_DATABASE_URL -ErrorAction SilentlyContinue
}
```

This is a real destructive restore into the explicitly disposable target. Do not point
`RESTORE_DATABASE_URL` at staging or production.
