# Execution boundary

Phase 9 permits development execution only through a fresh container on the validated rootless
Podman Machine or an equivalently verified rootless Docker context. Direct host execution of a
repository, patch, project command or dependency lifecycle script is forbidden.

## Snapshot and context boundary

- Public GitHub snapshots are resolved to a 40-character commit through the official API.
- The compressed archive and every artifact are SHA-256 addressed.
- Extraction rejects absolute paths, traversal, links, devices, FIFOs, oversized archives, file
  bombs and snapshots that cannot fit while retaining a host-disk reserve.
- Credential-shaped files, VCS metadata and generated dependency/build directories are excluded.
- Repository text is explicitly framed as untrusted evidence. Prompt-injection and
  approval-bypass language becomes a security warning, never an instruction.

## Dependency boundary

Dependency acquisition is a distinct, disposable container stage. Only supported lockfiles and
fixed public registry hosts are accepted. Lockfiles that reference another host are rejected.
Package lifecycle scripts are inventoried and disabled. The bundle records the lockfile hash,
allowed/contacted hosts, installed package manifest, command output and warnings.

## Execution boundary

Each patch dry-run, patch application and validation command executes as non-root UID/GID 65532
with:

- a verified rootless engine, cgroup v2 and seccomp;
- `--read-only`, `--cap-drop=ALL`, no-new-privileges and no privileged mode;
- no container socket, host credential directory, device or host service mount;
- exactly one writable disposable workspace and a size-bounded `/tmp`;
- `--network=none` for preflight, patching and every validation command;
- CPU, memory, PID, output, workspace-disk and wall-clock limits;
- `--pull=never` and a recorded immutable local runner image ID.

The orchestrator actively verifies non-root UID, absent sensitive environment keys, blocked
networking, blocked root-filesystem writes and container removal before accepting a run.

## Artifact and production boundary

The immutable bundle contains plan, diff, changed files, commands, outputs, failures, dependency
evidence, security warnings, PR draft, checklist and cost summary. Local filesystem storage is
development-only. Outside development the storage factory fails closed; it cannot fall back from
R2 to local disk.

Disposable Fly Machine execution and real R2 artifact storage remain deferred Phase 2 blockers.
No production runner may be enabled until both original exit gates pass. Phase 9 creates no
approval request, GitHub write, submission or other external action.
