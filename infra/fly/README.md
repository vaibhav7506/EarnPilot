# Fly production topology

Phase 13 keeps the API/scheduler app and disposable runner app separate. The control
plane has an HTTPS service. Runner Machines have no `services` entry, no volume, and
receive only a single-use capability. The execution process runs inside a Bubblewrap
network namespace; dependency acquisition belongs in a separately deployed fetch-stage
app and is not enabled by the execution image.

## Resource separation

Use distinct names and credentials for staging and production:

- `earnpilot-staging-control` / `earnpilot-production-control`
- `earnpilot-staging-runner` / `earnpilot-production-runner`
- an app-scoped Machines token for each runner app;
- a deploy token for the control app, never an organization-wide token at runtime.

Copy `control-plane.fly.toml.example` to an untracked environment-specific file and
replace the non-secret placeholders. Set secrets interactively; never put values in a
command line, committed file, Machine guest environment, or report:

```powershell
flyctl secrets set --app <control-app>
```

The required names are documented in `../../.env.example`. Deploy from the repository
root:

```powershell
flyctl deploy --config infra/fly/control-plane.fly.toml --dockerfile infra/docker/api.Dockerfile
flyctl deploy --config infra/fly/control-plane.fly.toml --dockerfile infra/docker/worker.Dockerfile --process-group scheduler
```

Build and push the runner, record the returned sha256 digest, and configure only the
immutable `image@sha256:...` reference as `FLY_RUNNER_IMAGE_DIGEST`.

## Network policy

Apply `runner-network-policy.json` to the runner app with an app-scoped token. The
presence of an egress rule makes other egress deny-by-default. Port 443 remains
available only for control-plane bootstrap and signed R2 transfer. Untrusted commands
run in a separate network namespace and cannot use that outer bootstrap channel.

```powershell
$headers = @{
  Authorization = "Bearer $env:FLY_API_TOKEN"
  "Content-Type" = "application/json"
}
$body = Get-Content infra/fly/runner-network-policy.json -Raw
Invoke-RestMethod -Method Post `
  -Uri "https://api.machines.dev/v1/apps/$env:FLY_RUNNER_APP/network_policies" `
  -Headers $headers -Body $body
```

Verify the policy before enabling `PRODUCTION_RUNNER_ENABLED`:

```powershell
Invoke-RestMethod `
  -Uri "https://api.machines.dev/v1/apps/$env:FLY_RUNNER_APP/network_policies/" `
  -Headers @{ Authorization = "Bearer $env:FLY_API_TOKEN" }
```

## Health and rollback

After deployment, require `/health`, `/ready`, and `/version` to pass. Roll back the
control plane with `fly releases` followed by `fly deploy --image <known-good-digest>`.
Never roll back the database implicitly. If the migration is incompatible, follow its
explicit Alembic downgrade only after a Neon restore point has been verified.

Runner rollback means updating `FLY_RUNNER_IMAGE_DIGEST` to a previously verified
digest. Existing approvals and capabilities must be invalidated when their policy or
image digest changes.

## Reaper and cost

The scheduler calls the persistent reaper every loop. Expired Machines are force
destroyed and success/failure is recorded in `runner_machines`; `REAP_FAILED` remains
retryable. Daily/monthly application hard caps stop new launches. Fly does not currently
provide native billing alerts, so an external account-spend monitor is still required
before production readiness can be claimed.
