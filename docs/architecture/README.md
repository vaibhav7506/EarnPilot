# Architecture

Current validated slices also include:

- `phase11-outcomes-finance-compliance.md` — factual outcomes, finance, and CA-review boundaries;
- `phase12-research-skill.md` — shared lifecycle and the isolated read-only research skill.

Phase 3 implements only the repository foundation for the locked architecture:

- Next.js 15 App Router web runtime;
- FastAPI control plane and Python worker;
- SQLAlchemy 2/Alembic as the sole database schema owner;
- generated OpenAPI TypeScript client as the only web-to-API path;
- rootless local containers;
- isolated Cloudflare, Fly, and artifact-provider boundaries.

The Phase 2 ADRs remain in `architecture/adr`. R2 and Fly are accepted target choices
with real deployment validation explicitly deferred; they are not marked as passing.

Later validated slices are documented independently:

- `phase5-data-core.md` — canonical data, state and queue foundations;
- `github-discovery.md` — the single official read-only source;
- `phase7-scoring.md` — deterministic eligibility and auditable scoring;
- `phase8-dashboard.md` — the authenticated real-data operator console;
- `phase9-execution.md` — rootless local execution and immutable review artifacts.
