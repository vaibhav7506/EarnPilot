# GitHub single-source discovery

## Selected source

Phase 1 contains 30 records from one source: public GitHub issues carrying the `bounty` label.
Phase 6 therefore implements exactly one provider adapter, `github-bounty-search`, using only
GitHub's official REST API.

The adapter uses `GET /search/issues` with `is:issue label:bounty` and follows the official
`Link` response header. Previously observed issues missing from search results are reconciled
through the official `GET /repos/{owner}/{repo}/issues/{number}` endpoint. It never sends POST,
PUT, PATCH, or DELETE requests and requires no credential for public data.

References:

- https://docs.github.com/en/rest/search/search#search-issues-and-pull-requests
- https://docs.github.com/en/rest/issues/issues#get-an-issue
- https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api
- https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api

## Safety and failure boundaries

All fetched pages and reconciliation responses are validated and normalized before an
opportunity transaction begins. Malformed payloads, conflicting identities, pagination links
leaving `api.github.com`, and provider failures fail the poll without partially updating
opportunities. Poll failure and source health are recorded separately.

Retries use exponential backoff with jitter. `Retry-After` takes precedence, followed by the
`X-RateLimit-Remaining` and `X-RateLimit-Reset` window. Delays longer than the bounded inline
retry window are returned to the Postgres job lease as a delayed retry instead of blocking a
worker.

## Identity and snapshots

Each issue has three identities:

1. GitHub numeric provider ID;
2. normalized canonical GitHub issue URL;
3. case-normalized `organization/repository#issue_number`.

All three are unique per source adapter. If they resolve to different opportunities, the poll
fails closed. Repeated payloads reuse the opportunity and snapshot rows. Changed public payloads
append a new SHA-256-addressed `opportunity_source_snapshots` row; raw public items are not
rewritten.

New open issues move from `DISCOVERED` to `NORMALIZED` with audit events. Closed issues or issues
whose bounty label disappears move to `STALE` when the canonical state machine permits it. No
eligibility or scoring work occurs in Phase 6.

## Scheduling

`schedule_github_poll` creates an idempotent 15-minute Postgres job in the `source-polling`
queue. A successful handler completes the lease and schedules the next bucket. Provider errors
use the Phase 5 retry/dead-letter policy, while a long rate-limit window sets the next available
time from the official response signal.

With the documented local environment variables configured, the bounded worker commands are:

```powershell
uv run --package earnpilot-worker earnpilot-worker --schedule-github
uv run --package earnpilot-worker earnpilot-worker --once --worker-id local-worker
```

The first command idempotently seeds the current schedule bucket. The second claims and executes
at most one leased source job, then exits. Repeating `--once` is safe; successful polling creates
the next scheduled bucket.

The read-only endpoints are:

- `GET /api/v1/opportunities`
- `GET /api/v1/opportunities/{id}`
- `GET /api/v1/sources/github/status`
