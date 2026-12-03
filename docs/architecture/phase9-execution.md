# Phase 9 secure execution architecture

## Scope

Phase 9 produces internal review artifacts only. It does not create approvals, external actions,
pull requests, comments, claims or submissions. Development execution uses the already-validated
rootless Podman Machine through the Docker-compatible CLI boundary. Production Fly execution and
R2 artifact storage remain disabled.

## Workflow

1. Resolve a public GitHub repository ref through the official API and download its archive from
   GitHub's allowlisted codeload host.
2. Verify the compressed SHA-256 and securely extract a bounded immutable snapshot.
3. Collect a size-bounded text context framed as untrusted evidence and record prompt-injection
   warnings.
4. Create an implementation plan, patch attempts and argv-form validation commands outside the
   guest.
5. Run the internal plan policy review. It rejects external-write instructions, approval bypass,
   credential requests, unsafe paths, workflow changes, shell/container escape executables and
   over-limit plans, patches or commands.
6. If a supported lockfile exists, run exactly one package-manager operation in a separate
   networked container with fixed registry hosts and lifecycle scripts disabled.
7. Run a sandbox preflight, patch dry-run, patch application and validations in fresh
   `network=none` containers.
8. Hash the resulting files and construct a deterministic ZIP artifact.
9. Destroy the temporary workspace after artifact extraction. No container remains.

## Control-plane records

Migration `20260719_0006` owns three isolated tables:

- `execution_plans` stores immutable snapshot/context/content hashes, plan, patch, argv commands,
  internal-review findings and optimistic version;
- `execution_run_security` stores the one-to-one plan, snapshot, runner-image, policy and sandbox
  evidence for an existing canonical execution run;
- `dependency_acquisitions` stores lockfile, host, lifecycle-script, installed-manifest and output
  evidence.

The separate security projection prevents Phase 9 fields from leaking into the historical Phase 5
schema migration. FastAPI remains the only database owner.

Authenticated endpoints create and internally review plans, read execution records, list artifact
metadata and download a bundle only after checking its recorded byte count and SHA-256. Next.js
continues to use only the generated OpenAPI client.

## Container policy

The orchestrator refuses to start unless the engine reports rootless mode, seccomp and cgroup v2.
It resolves the trusted image tag to a local SHA-256 image ID and uses `--pull=never` for every
run. Each container has:

- UID/GID 65532 and Podman rootless `keep-id` mapping for the temporary Windows mount;
- read-only root, bounded `/tmp`, one writable disposable workspace and no other host mount;
- all capabilities dropped, no-new-privileges, private IPC and no privileged mode;
- no socket, credential, database, provider, model or storage-token mount/environment;
- CPU, 512 MB memory, 96 PID, 256 MB workspace, output and wall-clock bounds;
- `network=none` for all code execution.

The dependency stage is the only stage with a network. The orchestrator constructs its command;
repository instructions and lifecycle scripts cannot add another command. Lockfile URLs outside
the ecosystem allowlist reject the stage.

## Artifact format

`earnpilot.phase9.artifact.v1` contains:

- `manifest.json` with immutable hashes and sandbox evidence;
- `plan.md`, `changes.diff` and `changed-files.json`;
- `commands.json` and per-command stdout/stderr;
- `failures.json`, dependency acquisition/change evidence and security warnings;
- `pr-draft.md`, `review-checklist.md` and `cost-summary.json`.

ZIP timestamps, ordering and permissions are normalized so identical inputs produce identical
bundle bytes apart from deliberately unique run metadata.

## Local commands

```powershell
$podman = Join-Path $env:LOCALAPPDATA "Programs\Podman\podman.exe"
& $podman build --pull=missing --tag earnpilot-execution-runner:phase9 `
  --file infra\docker\execution\Dockerfile .

$env:PHASE9_CONTAINER_ENGINE = $podman
$env:PHASE9_RUNNER_IMAGE = "earnpilot-execution-runner:phase9"
uv run pytest services/worker/tests/test_execution_container_integration.py -q

$env:APP_ENV = "development"
uv run --package earnpilot-worker earnpilot-execute <request.json> `
  --engine $podman --image earnpilot-execution-runner:phase9 `
  --artifacts .artifacts\phase9
```

The request file must be non-secret and refer to a pre-hashed snapshot, plan, patch attempts, PR
draft and review checklist. The local filesystem output is forbidden outside development.
