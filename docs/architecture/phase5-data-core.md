# Phase 5 data and control-plane core

## Ownership boundary

FastAPI, SQLAlchemy 2, and Alembic are the only database owners. The Next.js application
consumes the generated OpenAPI TypeScript client and has no database dependency or connection
configuration.

## Canonical records

The `20260719_0002` migration creates all Phase 5 entities: opportunities, source snapshots,
source adapters, eligibility decisions, scorecards and evidence, skill and execution runs,
Postgres jobs, artifacts, attempts, approvals, external actions, outcomes, cost and pricing
records, human time, audit events, credential references, system settings, and compliance
records.

Credential records contain provider references and scopes only. Secret material belongs in the
external secret store represented by that reference and is never serialized by an API response.

Artifacts are content-addressed with a SHA-256 value. ORM listeners and PostgreSQL triggers
reject updates or deletion of artifact records. A replacement artifact must be a new row.

## Opportunity state machine

All state changes pass through `transition_opportunity`. The service locks the opportunity row,
checks the caller's expected version, validates the requested edge, increments the version, and
appends the audit event within one transaction. A scoped idempotency key returns the original
result when replayed and conflicts if reused with different intent.

Terminal states are `PAID`, `CLOSED_UNPAID`, and `ABANDONED`. `STALE` may be re-normalized or
abandoned. Failed execution may be retried or abandoned. Rejected approval may return to
planning or be abandoned. No transition performs an external action.

Audit events are protected from update and delete both by ORM listeners and a PostgreSQL
trigger. Their per-opportunity sequence and scoped idempotency key are unique.

## API conventions

- Domain routes are versioned below `/api/v1`.
- Collections use opaque cursor pagination with bounded page sizes.
- Errors use `error.code`, `error.message`, `error.details`, `request_id`, and `trace_id`.
- Every response carries `X-Request-Id` and `X-Trace-Id`.
- State edits require `expected_version` and `Idempotency-Key`.
- Actor identity is recorded with the audit event; no credential or secret values are returned.
- Contracts are exported from FastAPI and deterministically regenerated in
  `packages/openapi-client`.

## PostgreSQL job foundation

Jobs use a database transaction, a queue-scoped advisory lock, and `FOR UPDATE SKIP LOCKED` to
claim work. A claim has a worker owner, expiry, and heartbeat. Expired leases can be reclaimed.
Failures move to delayed retry until `max_attempts`, after which the job becomes `DEAD_LETTER`.
This is queue infrastructure only; Phase 5 does not enqueue discovery or execution work.

