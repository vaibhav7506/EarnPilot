# Monorepo ownership

| Path | Responsibility |
|---|---|
| `apps/web` | Next.js UI runtime and system endpoints |
| `services/api` | HTTP control plane, database metadata, Alembic migrations |
| `services/worker` | Worker process boundary; configuration check only in Phase 3 |
| `packages/openapi-client` | Deterministically generated API client |
| `packages/config` | TypeScript environment validation |
| `infra/docker` | Rootless local development |
| `infra/cloudflare` | Build boundary; deployment deferred |
| `infra/fly` | Provider boundary; deployment deferred |

Only `services/api` owns SQLAlchemy metadata and Alembic. Neither Next.js nor the
worker may create schema, run SQL migrations, or introduce Prisma.
