# Phase 8 dashboard boundary

## Purpose

The Phase 8 web application is a single-administrator review console for canonical opportunity,
eligibility, scoring, source-health and cost data owned by FastAPI. It adds internal triage and
policy editing, but it does not add discovery providers, model execution, code execution,
submission or deployment behaviour.

## Identity and session model

- Sign-in uses the GitHub App user authorization web flow with `state` and PKCE (`S256`).
- GitHub's authenticated-user endpoint supplies the immutable numeric user ID used for the
  administrator allowlist. Login names are display data and are not authorization identifiers.
- The short-lived GitHub user token is used once to read identity and is then discarded. It is
  never placed in the application session, browser storage or FastAPI request.
- The web session is an eight-hour HMAC-signed, HTTP-only, SameSite=Lax cookie. Secure cookies
  are mandatory outside local development.
- Next.js signs a short-lived per-request administrator assertion for FastAPI. FastAPI checks the
  signature, timestamp window and configured immutable GitHub user ID.
- There is no registration route and no public user table.

Required local values belong only in the untracked root `.env` file described by `.env.example`:

- `GITHUB_APP_CLIENT_ID`
- `GITHUB_APP_CLIENT_SECRET`
- `GITHUB_ADMIN_USER_ID`
- `AUTH_SESSION_SECRET`
- `API_AUTH_SECRET`

The two signing secrets must be independent random values. Provider and signing secrets are
validated at runtime and are never included in browser responses or generated API models.

## Data flow

1. A protected Next.js server component verifies the administrator session.
2. Next.js calls only the generated OpenAPI client.
3. The generated client calls authenticated `/api/v1/dashboard/*` endpoints.
4. FastAPI reads and writes PostgreSQL through SQLAlchemy.
5. Responses distinguish current, stale and unknown facts; scores and expected value remain
   estimates and are never presented as earned income.

URL query parameters are the source of truth for feed search, filters, sort direction and sort
field. The initial result is server-rendered. Shortlist, rejection and settings edits are
reversible internal actions with optimistic versions and idempotency keys. Every triage mutation
also appends an audit event.

## Security and operational limits

- Dashboard responses expose provider-credential presence only, never credential values.
- Source evidence links are read-only public links.
- No GitHub write scope, external action, code execution or artifact production is enabled.
- R2 and Fly validation remain deferred Phase 2 blockers. Local filesystem artifact storage is
  still development-only and must fail closed elsewhere.
- A real GitHub App registration, callback and administrator login must be verified in the target
  environment before any deployment claim. Local tests do not claim production readiness.

## Accessibility and responsive behaviour

The shared application shell retains a skip link, landmarks, visible focus treatment and native
table semantics. Filter controls have persistent labels. At mobile and tablet widths, tables
scroll inside their labelled region rather than forcing document-level horizontal overflow.
Loading, empty, partial and route-error states use plain operational language.

