# Phase 10 approval and GitHub boundary

## Credential model

GitHub writes use an expiring GitHub App user access token attributable to the allowlisted
administrator. The app permissions are limited to **Contents: write** and **Pull requests: write**
for repositories where the GitHub App is installed. The user token is further limited by the
administrator's own repository access.

For development only, the worker reads `GITHUB_USER_ACCESS_TOKEN` from the untracked root `.env`.
The value is never stored in PostgreSQL, logged, returned by an API, included in a notification or
passed to the execution guest. `credential_references` may record only the provider, non-secret
reference, scopes and expiry. Outside development the environment-backed token adapter fails
closed until a managed secret-store and token-refresh implementation is available.

The Phase 8 sign-in callback still uses its user token only to verify the immutable administrator
ID and intentionally discards it. Authentication does not silently grant submission authority.

## Approval binding

- A request stores action type, target, artifact ID and SHA-256, diff summary, requested
  permissions, risk, estimated cost and expiration.
- The artifact record and stored bytes are re-hashed before approval and again before execution.
- Any mismatch changes the approval to `INVALIDATED`; an expired request becomes `EXPIRED`.
- The final decision is available only on the authenticated dashboard. Notification links are
  ordinary GET links to that review page and contain no execution token.
- A successful approval enqueues one job using a database uniqueness key. The external action uses
  a second idempotency key bound to approval ID and artifact hash.
- Every decision is append-only at both ORM and PostgreSQL trigger layers. Opportunity transitions
  continue to create the canonical append-only audit events.
- GitHub operations can create an approved branch directly or in the administrator's fork, commit
  the exact text patch and open a draft pull request. There is no merge operation.
- Binary patches, deletions, unsafe paths, stale patch context and unsupported platforms fail to a
  manual submission package; they are not broadened into more privileged automation.

## Notification channel

The implemented channel is Cloudflare Email Service's REST API. Email contains only a target label,
risk label, expiration and authenticated review URL. It never contains credentials or a full diff.
Configure `NOTIFICATION_PROVIDER=cloudflare_email` only after onboarding the sender domain and
placing the account ID, Email Sending token, sender and administrator recipient in the untracked
local `.env`. Disabled configuration records a disabled delivery without contacting Cloudflare.

## Live validation boundary

Tests use fake GitHub and notification transports. A real pull request is intentionally blocked
until the administrator creates a concrete approval request, reviews the exact hash in the
dashboard and confirms it. Phase 10 does not interpret its implementation prompt as that approval.
