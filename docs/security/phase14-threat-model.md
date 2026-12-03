# Phase 14 threat model

Status: local hardening baseline, 2026-07-26. This document does not assert production
readiness. Cloudflare R2 and Fly production boundaries remain unvalidated.

## Assets and security invariants

The protected assets are administrator identity/session material, integration credentials,
immutable source and repository snapshots, reviewed artifact hashes, approval decisions,
financial evidence, audit history, provider budgets, and runner capabilities.

The non-negotiable invariants are:

1. Untrusted source/repository content is data, never control-plane instruction.
2. No external write occurs without a current approval bound to the exact artifact hash.
3. A runner receives no long-lived database, GitHub, model, R2, or Fly credential.
4. Local artifact storage fails closed outside development.
5. Duplicate deliveries, retries, and clicks have one durable effect.
6. Logs contain identifiers and measurements, not credentials, request bodies, or repository
   contents.

## Data flow and trust boundaries

| Flow | Boundary | Untrusted input | Controls | Residual risk |
|---|---|---|---|---|
| Browser → Cloudflare web | Public internet / session | Forms, URL filters, OAuth callback | GitHub OAuth state + PKCE, immutable ID allowlist, signed HttpOnly SameSite session, explicit same-origin mutation check, eight-hour lifetime | Live Cloudflare session headers still require staging validation |
| Web → FastAPI | Runtime separation | Request IDs and typed API input | HMAC administrator assertion, 60-second timestamp, admin ID allowlist, schema validation, idempotency keys | Assertion nonce replay cache is not implemented; durable write idempotency limits effect |
| GitHub → webhook | Provider boundary | Headers and JSON body | HMAC-SHA256 over raw body, constant-time compare, 2 MB cap, delivery-ID idempotency and payload hash conflict | Provider delivery availability and rotation need staging evidence |
| GitHub/public web → discovery/research | External content | URLs, redirects, text, JSON | Official GitHub API, public-address resolution, standard ports, redirect revalidation, content-type/size bounds, login-wall rejection | DNS rebinding must also be constrained by production egress policy |
| Evidence → model provider | Instruction boundary | Issue/research text and prompt injection | Immutable evidence IDs/hashes, explicit “evidence only” instruction, schema validation, unknown-preserving rubric, prompt-override/exfiltration classification | Model providers remain probabilistic; scores never authorize writes |
| API/worker → PostgreSQL | Persistence boundary | Concurrent jobs and decisions | SQLAlchemy transaction scopes, row locks, advisory locks, optimistic versions, unique idempotency constraints | Restore and failover behavior needs a real Neon drill |
| API → artifact storage | Storage boundary | Keys, objects, signed requests | Exact-key validation, SHA-256/size verification, immutable rows, method-scoped short presigns, R2-only outside development | Real R2 round trip remains deferred |
| Control plane → runner | Hostile execution boundary | Repository/archive/commands | Single-use scoped capability, safe archive extraction, immutable input hash, non-root, read-only root, no socket/secrets, network-off execution, resource limits, output caps, destroy/reaper | Real Fly Machine and production egress proof remain deferred |
| Approval → GitHub submission | External-write boundary | Duplicate/racing decisions | Row lock, exact payload/artifact hashes, expiration/invalidation, single-attempt job, preflight verification, idempotent external action | Real approved PR flow remains a separately gated action |

## Threat analysis and response

| Threat | Failure mode | Prevention/detection | Safe result |
|---|---|---|---|
| Credential exfiltration | Secret enters log or guest | Recursive key/value redaction, scrubbed guest env, no credential mounts | Value becomes `[REDACTED]`; guest has no credential |
| Approval bypass/replay | Content or duplicate click requests a write | Plan classifier, authenticated final confirmation, row lock, exact hash, expiry, idempotency | Request blocks or replays prior result |
| Prompt override | Source text says to ignore policy | Source treated as evidence, classifier blocks execution-plan overrides, model output schema/evidence IDs | No control-plane instruction changes |
| SSRF | URL targets metadata/private network | Scheme/credential/port checks, public IP resolution, redirects rechecked, bounded response | Retrieval rejects before ingestion |
| Webhook replay/tamper | Reused delivery or modified body | Raw-body HMAC, unique provider delivery, payload hash | Identical replay is ignored; changed replay conflicts |
| Malicious archive | Traversal, symlink, device, decompression bomb | Member/path/type/count/size checks before extraction | Archive is rejected without filesystem escape |
| Oversized artifact/output | Memory/disk/log exhaustion | Input, patch, artifact, command-output, process, disk and wall limits | Bounded failure and cleanup |
| Runner escape/network | Repository reaches host/socket/network | Rootless disposable boundary, no privileged/socket mount, Bubblewrap namespace, offline test stage | Command fails inside disposable workspace |
| Provider outage | Retry storm/cost overrun | Bounded retries, exponential backoff with jitter, per-provider circuit breaker, fallback, durable request cost rows | Degraded/fallback result or explicit failure |
| Worker death | Stuck job or duplicate execution | Leases, heartbeat ownership, stale-lease recovery, row/advisory locks, retry cap/dead letter | One claimant continues or job is safely retried/dead-lettered |
| Audit tampering | History changed/deleted | ORM guards and PostgreSQL append-only triggers; immutable hashes on artifacts/evidence | Mutation fails |

## Credential isolation and rotation

| Integration | Runtime holder | Rotation |
|---|---|---|
| GitHub OAuth client secret | Cloudflare web secret only | Add replacement in provider, deploy web, verify login, revoke old |
| API assertion secret | Web and FastAPI secret stores | Deploy API with current + previous, rotate web to current, then remove previous |
| GitHub user credential | Fly control plane secret only | Reauthorize/reissue, replace Fly secret, verify read/preflight, revoke old |
| Model API keys | Scoring worker/control plane only | Replace one provider at a time, health-test, revoke old; never pass to runner |
| Neon URL | Fly control plane/scheduler only | Create replacement role/password, deploy and verify TLS/channel binding, revoke old |
| R2 key | Fly control plane only | Create scoped replacement, validate round trip, switch, revoke old |
| Runner capability secret | Control plane only | Rotate signer; outstanding short-lived capabilities expire within bounded TTL |
| Webhook secret | FastAPI and GitHub App config | Brief dual-secret validation is not implemented; rotate in a controlled maintenance window |

Rotation evidence records secret reference/version and timestamps, never the secret value.

## Audit integrity strategy

Application guards and database triggers make core audit, approval, outcome, artifact, and
research evidence rows append-only. Each artifact/evidence payload has a content hash. Backups
and restricted database roles protect availability.

The current audit stream is not yet externally anchored or hash-chained. Before a production
readiness claim, periodically hash an ordered audit export, sign it with a separately controlled
key, and retain the signed checkpoint outside the database. This is defense against a privileged
database administrator and remains a production blocker, not a silently weakened guarantee.

## Observability contract

Structured events carry trace/request IDs, job IDs, status, duration, queue depth, source health,
token/model cost, and runner cost where those systems already persist them. Provider request IDs
should be captured when returned by a provider before production; current provider adapters do not
persist them. Security events use stable event names and identifiers only. Bodies, headers,
credentials, repository contents, full diffs, and signed URLs are forbidden in logs.

