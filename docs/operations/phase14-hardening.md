# Phase 14 reliability and incident runbook

## Provider outage

1. Confirm provider health and error rate by provider/model without inspecting prompts.
2. Let bounded retries and the circuit breaker open; do not raise retry caps during an outage.
3. Permit the configured fallback only while its independent budget and health are valid.
4. Pause scoring jobs when both providers are unhealthy. Discovery and read-only review remain
   available in degraded mode.
5. Replay dead-letter jobs only with a new operator idempotency key after the cause is resolved.

## Queue and lease recovery

Monitor `scheduler.queue_depth` grouped by queue and status. Alert on growing `PENDING`/`RETRY`,
any sustained `DEAD_LETTER`, or old `RUNNING` leases. Recovery uses the existing row-locked
stale-lease reclaimer. Never edit lease columns manually while a worker may be active.

## Security event response

Invalid webhook signatures, cross-origin mutation failures, artifact-hash mismatches, approval
invalidation, capability failures, unsafe archives, blocked plans, and budget blocks are security
signals. Correlate only by trace/request/job/delivery/artifact identifiers. Rotate the affected
integration credential if compromise is plausible, preserve append-only evidence, and do not put
suspected secret values in tickets or logs.

## Disaster recovery drill

Use the disposable Neon branch procedure in `infra/neon/backup-restore-drill.ps1`.

1. Record the backup/branch identifier and start time without a connection string.
2. Restore into a disposable branch, require TLS and channel binding, and run migrations.
3. Verify audit, approval, artifact metadata, jobs, finance, and research row counts/hashes.
4. Run a read-only API smoke test and one harmless job lease/recovery test.
5. Destroy the disposable branch and record duration/RPO/RTO evidence.

This drill is not complete until executed against real production-equivalent Neon data. Local
migration tests do not substitute for it.

## Dependency and image response

JavaScript and Python advisory audits fail CI at high severity. A runner image must be built from
the pinned Dockerfile, scanned by a trustworthy digest-pinned scanner, and then referenced by its
immutable image digest. Given the March 2026 Trivy ecosystem compromise, do not add a mutable Trivy
action tag; independently verify any scanner binary/action provenance and pin it immutably.

