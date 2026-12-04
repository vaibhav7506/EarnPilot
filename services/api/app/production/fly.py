from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


class FlyApiError(RuntimeError):
    """Redacted Fly Machines API error."""


Transport = Callable[[Request, float], tuple[int, bytes]]


def _transport(request: Request, timeout: float) -> tuple[int, bytes]:
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status, response.read()
    except HTTPError as exc:
        raise FlyApiError(f"Fly Machines API returned HTTP {exc.code}") from exc


@dataclass(frozen=True)
class MachineLimits:
    cpus: int = 1
    memory_mb: int = 512
    rootfs_gb: int = 2
    wall_seconds: int = 600


class FlyMachinesClient:
    def __init__(
        self,
        token: str,
        *,
        transport: Transport = _transport,
        timeout_seconds: float = 30,
    ) -> None:
        self._token = token
        self._transport = transport
        self._timeout = timeout_seconds

    def _call(
        self, method: str, path: str, payload: Mapping[str, Any] | None = None
    ) -> dict[str, Any]:
        request = Request(
            f"https://api.machines.dev/v1{path}",
            data=(
                json.dumps(payload, separators=(",", ":")).encode() if payload is not None else None
            ),
            method=method,
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
        )
        status, body = self._transport(request, self._timeout)
        if status < 200 or status >= 300:
            raise FlyApiError(f"Fly Machines API returned HTTP {status}")
        return json.loads(body) if body else {}

    def create_runner(
        self,
        *,
        app: str,
        region: str,
        image_digest: str,
        machine_name: str,
        capability: str,
        api_base_url: str,
        stage: str,
        limits: MachineLimits,
    ) -> dict[str, Any]:
        if "@sha256:" not in image_digest:
            raise ValueError("Runner image must be pinned by sha256 digest")
        config: dict[str, Any] = {
            "name": machine_name,
            "region": region,
            "config": {
                "image": image_digest,
                "auto_destroy": True,
                "restart": {"policy": "no"},
                "env": {
                    "RUNNER_JOB_CAPABILITY": capability,
                    "RUNNER_API_BASE_URL": api_base_url,
                    "RUNNER_STAGE": stage,
                },
                "guest": {
                    "cpu_kind": "shared",
                    "cpus": limits.cpus,
                    "memory_mb": limits.memory_mb,
                },
                "rootfs": {"size_gb": limits.rootfs_gb},
                "metadata": {
                    "managed-by": "earnpilot",
                    "stage": stage,
                    "wall-seconds": str(limits.wall_seconds),
                },
            },
        }
        return self._call("POST", f"/apps/{quote(app, safe='')}/machines", config)

    def get(self, app: str, machine_id: str) -> dict[str, Any]:
        return self._call(
            "GET", f"/apps/{quote(app, safe='')}/machines/{quote(machine_id, safe='')}"
        )

    def stop(self, app: str, machine_id: str) -> None:
        self._call(
            "POST",
            f"/apps/{quote(app, safe='')}/machines/{quote(machine_id, safe='')}/stop",
        )

    def destroy(self, app: str, machine_id: str) -> None:
        self._call(
            "DELETE",
            f"/apps/{quote(app, safe='')}/machines/{quote(machine_id, safe='')}?force=true",
        )
