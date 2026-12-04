# Phase 2 disposable feasibility spikes

These directories contain no product features and can be deleted independently. They validate only runtime, connectivity, code generation, object storage, and runner lifecycle assumptions.

| Directory | Assumption |
|---|---|
| `cloudflare-web/` | Next.js 15 SSR, Cloudflare binding access, health route, generated client call |
| `fastapi-control-plane/` | FastAPI health service on Fly and SQLAlchemy/Psycopg TLS connection to Neon |
| `r2-artifact/` | Harmless text-object put/get/delete round trip |
| `fly-machine/` | App-scoped API token can create/start/stop/destroy a no-secret Machine |

Never commit `.env`, `.dev.vars`, API tokens, database URLs, or downloaded artifacts.

