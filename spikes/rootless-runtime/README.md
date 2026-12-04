# Rootless local execution spike

This spike validates the local execution boundary only. It runs a trusted official
Alpine image and does not clone, mount, build, or execute any repository.

Host setup used for the recorded result:

- Podman client 5.8.2 installed per-user from the official Windows MSI.
- WSL updated to 2.7.10 with kernel 6.18.33.2.
- Dedicated WSL-backed machine `phase2-rootless`, using Podman's default rootless
  connection, 2 CPUs, 2 GiB memory, and a 10 GiB disk.

Reproduce from PowerShell:

```powershell
wsl.exe --version
& "$env:LOCALAPPDATA\Programs\Podman\podman.exe" machine inspect phase2-rootless
powershell -ExecutionPolicy Bypass -File spikes\rootless-runtime\smoke.ps1
```

The smoke test requires all of the following before it prints `PASS`:

- machine `Rootful` is false;
- runtime `rootless` and seccomp are true, with cgroup v2;
- container UID is 65532;
- no network or host mount;
- read-only root filesystem with a small writable `/tmp` tmpfs;
- every capability dropped and `no-new-privileges` set;
- CPU, memory, and PID limits applied;
- the disposable container removed after exit.

No untrusted repository may be executed until a later phase explicitly designs and
approves the sandbox policy.
