# Cloudflare production topology

The web app deploys through OpenNext as a Worker. FastAPI remains the only database and
R2 owner; the web Worker receives no Neon or R2 credential. Configure public runtime
values in the production Wrangler environment and enter authentication secrets
interactively with `wrangler secret put --env production`.

Build and validate without deployment:

```powershell
pnpm --filter @earnpilot/web build
pnpm --filter @earnpilot/web build:cloudflare
pnpm --filter @earnpilot/web exec wrangler deploy --dry-run --env production
```

Deploy only after the Fly `/ready` endpoint and Cloudflare-to-Fly authentication path
pass:

```powershell
pnpm --filter @earnpilot/web exec wrangler deploy --env production
pnpm --filter @earnpilot/web exec wrangler versions list --env production
```

Rollback uses a previously recorded Worker version:

```powershell
pnpm --filter @earnpilot/web exec wrangler rollback <version-id> --env production
```

## R2

Create separate non-public staging and production buckets. The control plane uses an
object read/write token scoped to exactly one bucket; no R2 secret enters the web Worker
or runner guest. Runner URLs are method-, key-, and expiry-scoped and capped at 15
minutes.

Apply and inspect the lifecycle configuration:

```powershell
pnpm --filter @earnpilot/web exec wrangler r2 bucket lifecycle set `
  $env:R2_BUCKET --file infra/cloudflare/r2-lifecycle.json
pnpm --filter @earnpilot/web exec wrangler r2 bucket lifecycle list $env:R2_BUCKET
```

The 30-day temporary-run cleanup does not apply to accountant evidence or immutable
review artifacts. Retention for those prefixes is an administrator/accountant decision
and is intentionally not automated here.
