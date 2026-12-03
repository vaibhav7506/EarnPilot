# ADR 0001: FastAPI is the single database owner

- Status: Accepted for Phase 2
- Date: 2026-07-18

## Decision

Only the FastAPI control plane connects to Neon. SQLAlchemy 2 models and Alembic migrations are the only schema definition and migration path. Next.js receives typed HTTP responses through the generated OpenAPI client and never receives a database credential.

## Consequences

This prevents migration drift and keeps database credentials out of the edge runtime. It adds a network hop for every web data operation and makes FastAPI availability part of the web request path. Prisma, direct Next.js SQL, and schema creation at application startup are explicitly rejected.

