# ADR 0007: Rootless local containers; disposable production Machines

- Status: Accepted; local boundary validated, production boundary deferred
- Date: 2026-07-19

## Decision

Local execution must use a rootless container engine with no host Docker socket inside guests, a read-only base filesystem where feasible, dropped capabilities, resource limits, no privileged mode, and an explicit workspace mount. Production execution uses disposable Fly Machines and never the local daemon.

## Recorded local validation

The existing Docker daemon reported only `seccomp` in `SecurityOptions`; it did not report `rootless`, so it was not accepted for local execution.

Podman 5.8.2 was installed per-user and a dedicated WSL-backed machine named `phase2-rootless` was created. After updating WSL from 2.3.26/kernel 5.15 to 2.7.10/kernel 6.18, machine inspection reported `Rootful: false`, runtime inspection reported `rootless: true`, seccomp enabled, and cgroup v2. A trusted Alpine container passed with UID 65532, no network, no host mounts, read-only root, all capabilities dropped, `no-new-privileges`, and CPU/memory/PID limits; `--rm` left no container behind.

The reproducible check is `spikes/rootless-runtime/smoke.ps1`. No untrusted repository was executed. Disposable Fly Machines remain the production boundary and their real lifecycle proof is still deferred.
