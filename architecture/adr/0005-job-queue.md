# ADR 0005: PostgreSQL-backed queue first

- Status: Accepted for the single-user foundation
- Date: 2026-07-18

## Decision

Use a PostgreSQL jobs table owned by FastAPI/Alembic. A control-plane worker claims rows with a short transaction and `FOR UPDATE SKIP LOCKED`, records an idempotency key and lease expiry, then starts a disposable Machine. Job state changes and runner identifiers are committed transactionally.

## Consequences and replacement trigger

This avoids a second durable service and is appropriate for one user and low job volume. It is not a promise of exactly-once execution. Handlers must be idempotent and expired leases recoverable. Replace it with a managed queue only when measured contention, throughput, delivery delay, or database load violates written service targets; do not add Redis preemptively.

