# ADR 0004: R2 is production artifact storage

- Status: Accepted, production round-trip proof intentionally deferred
- Date: 2026-07-19

## Decision

Production artifacts belong in a private Cloudflare R2 bucket. The control plane stores keys and metadata, not artifact bodies, in PostgreSQL. Uploads, downloads, and deletes use bindings where code runs on Workers or the S3-compatible API from FastAPI/runners.

The artifact-storage interface may use a local-filesystem adapter only when the runtime environment is explicitly `development`. Staging and production must require an R2 adapter and valid R2 configuration; startup must fail closed when that configuration is absent. There is no production fallback to local storage and no alternative production provider is selected.

The attempted development-bucket creation reached Cloudflare and failed with API code `10042` because R2 is not enabled; no bucket or object was created. The user intentionally deferred R2 enrollment to avoid adding billing information. The real upload/download/hash/delete round trip remains an explicit deployment blocker and an unchanged Phase 2 exit-gate requirement. It is not validated.
