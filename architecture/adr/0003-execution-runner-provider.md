# ADR 0003: Disposable Fly Machines are the production runner

- Status: Accepted, remote lifecycle proof pending
- Date: 2026-07-18

## Decision

Production jobs use one disposable Fly Machine per job. A restricted, app-scoped deploy token is held only by the control plane. Guests receive short-lived job inputs and scoped artifact access only when a later phase designs that protocol; the Phase 2 lifecycle guest receives no secrets at all.

The lifecycle must create stopped, start, wait, stop, and destroy in a `finally` cleanup path. No volumes are attached. Fly documents app-scoped deploy tokens as the safest API token for this use case in its [Machines API guide](https://fly.io/docs/machines/guides-examples/managing-machines-with-the-api/).

## Failure replacement

If app-scoped Machine lifecycle or cleanup cannot be proven, replace Fly runners with Cloudflare Containers only after a separate isolation, timeout, networking, and cost spike. Do not silently weaken token scope or reuse the control-plane Machine as a runner.

