# Phase 9 local execution image

Build the trusted toolchain image before running any repository snapshot:

```powershell
$podman = Join-Path $env:LOCALAPPDATA "Programs\Podman\podman.exe"
& $podman build --pull=missing --tag earnpilot-execution-runner:phase9 `
  --file infra\docker\execution\Dockerfile .
```

The orchestrator resolves and records the built image's immutable SHA-256 ID. Runtime containers
always use `--pull=never`; no image is fetched after repository execution begins.

Every execution-stage container is rootless and uses UID/GID 65532, a read-only root filesystem,
an isolated writable workspace, a bounded `/tmp`, dropped capabilities, no-new-privileges,
seccomp, cgroup CPU/memory/PID limits and `--network=none`. Podman uses `keep-id` only to let the
non-root UID write the disposable Windows bind mount. No container socket or credential path is
mounted.

Dependency acquisition, when a supported lockfile exists, uses a separate container and fixed
registry host allowlist. Lifecycle scripts are always disabled. Validation happens later in new
network-disabled containers.
