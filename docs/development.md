# Development workflow

## Install and verify

```powershell
pnpm install --frozen-lockfile
uv sync --frozen --all-packages --all-groups
pnpm check
```

Install fast local hooks once:

```powershell
uv run pre-commit install
uv run pre-commit run --all-files
```

## Run without containers

Set the documented development environment variables in the current shell, then:

```powershell
uv run --package earnpilot-api uvicorn app.main:app --app-dir services/api --host 127.0.0.1 --port 8080
pnpm --filter @earnpilot/web dev
```

## Health surfaces

```powershell
curl.exe --fail-with-body http://localhost:8080/health
curl.exe --fail-with-body http://localhost:8080/ready
curl.exe --fail-with-body http://localhost:8080/version
curl.exe --fail-with-body http://localhost:3000/health
curl.exe --fail-with-body http://localhost:3000/ready
curl.exe --fail-with-body http://localhost:3000/version
```

Responses and logs carry `x-trace-id`/`trace_id`. Readiness fails with HTTP 503 when
the database or API dependency is unavailable.
