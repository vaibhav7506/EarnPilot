# Phase 13 production operations

## Release order

1. Provision separate Neon, R2, Fly control, Fly runner, and Cloudflare Worker resources
   for staging. Repeat with distinct production names and credentials.
2. Run Alembic from the control-plane release image against Neon and record revision
   `20260724_0010`.
3. Complete the Neon backup/restore drill and real R2 upload/download/delete drill.
4. Build the runner image, scan it, push it, and record its immutable sha256 digest.
5. Apply the runner HTTPS-only Fly network policy and test direct-IP egress denial.
6. Deploy Fly API and scheduler; require `/health`, `/ready`, and `/version`.
7. Configure Cloudflare production secrets and deploy the web Worker.
8. Run Cloudflare-to-Fly and Fly-to-Neon checks.
9. Enable `PRODUCTION_RUNNER_ENABLED`, run one harmless signed-artifact Machine, verify
   output hash and destruction, then deliberately abandon one Machine and verify reaping.
10. Disconnect the administrator laptop and run discovery, scoring, execution, review,
    approval notification, authenticated approval, and audited GitHub submission from a
    separate client. Merge remains manual.

No later step may be marked complete based on configuration or a local mock.

## Secret inventory and rotation

| Secret | Holder | Least-privilege scope | Rotation |
|---|---|---|---|
| `DATABASE_URL` | Fly control/scheduler | one Neon database; TLS + channel binding | rotate Neon role, set Fly secret, restart, revoke old role |
| R2 S3 keys | Fly control/scheduler | object read/write for one environment bucket | create second key, update Fly, validate, revoke first |
| `FLY_API_TOKEN` | Fly control/scheduler | Machines access to runner app only | create app token, update control app, revoke previous |
| `RUNNER_CAPABILITY_SECRET` | Fly control/scheduler | internal signing only | stop launches, expire capabilities, rotate, resume |
| API auth secrets | Cloudflare web + Fly API | internal admin assertions | set previous/current overlap, update web, remove previous |
| GitHub user token | Fly control/scheduler | expiring GitHub App user token with approved scopes | replace before expiry; revoke immediately after compromise |
| OAuth/session secrets | Cloudflare web | sign-in/session only | rotate with expected session invalidation |

Runner guests receive none of these. A guest sees only an expiring capability; bootstrap
returns one signed GET and one signed PUT URL scoped to exact object keys.

## Budget controls

The database records configured runner estimates and blocks launches above daily/monthly
caps. Configure Cloudflare usage notifications and Neon spend limits in their consoles.
Fly currently has no native billing-alert feature, so use an independent account-spend
monitor and keep the application hard cap conservative. Stop the scheduler and disable
`PRODUCTION_RUNNER_ENABLED` when alerts fire.

## Failure and rollback

- Web: roll back to a recorded Cloudflare Worker version.
- API/scheduler: deploy a known-good Fly image digest; never implicitly downgrade data.
- Runner: revert only to a scanned, previously validated digest and invalidate approvals
  tied to another digest/policy hash.
- Database: create/verify a Neon restore branch first. Promote/restore only with a
  documented incident decision.
- R2: version/hash metadata in PostgreSQL is authoritative. A hash mismatch fails closed.
- Machine leak: disable launches, run the reaper, list runner-app Machines independently,
  force-destroy leftovers, and reconcile `runner_machines`.

## Laptop-offline evidence checklist

Record only non-secret evidence: deployed version IDs/digests, health timestamps, Neon
revision and TLS result, R2 test object hash and deletion result, Machine ID/state/destroy
timestamp, network/resource test results, job/audit IDs, notification delivery ID,
approval artifact hash, GitHub PR URL, and cost totals. The test fails if the laptop runs
any scheduler, worker, tunnel, database, artifact proxy, or runner process.
