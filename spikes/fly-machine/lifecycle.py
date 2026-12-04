from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request


TOKEN = os.environ.get("FLY_API_TOKEN")
APP = os.environ.get("FLY_APP_NAME")
REGION = os.environ.get("FLY_REGION", "bom")
API = os.environ.get("FLY_API_HOSTNAME", "https://api.machines.dev")
if not TOKEN or not APP:
    raise SystemExit("FLY_API_TOKEN and FLY_APP_NAME are required")


def request(method: str, path: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        f"{API}{path}",
        data=body,
        method=method,
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        raw = response.read()
        return json.loads(raw) if raw else {}


def wait_for(machine_id: str, state: str) -> None:
    request("GET", f"/v1/apps/{APP}/machines/{machine_id}/wait?state={state}&timeout=30")


machine_id: str | None = None
try:
    machine = request(
        "POST",
        f"/v1/apps/{APP}/machines",
        {
            "name": "phase2-restricted-lifecycle-spike",
            "region": REGION,
            "skip_launch": True,
            "config": {
                "image": "registry-1.docker.io/library/alpine:3.22",
                "guest": {"cpu_kind": "shared", "cpus": 1, "memory_mb": 256},
                "init": {"exec": ["/bin/sleep", "300"]},
                "restart": {"policy": "no"},
                "metadata": {"purpose": "earnpilot-phase2-disposable-no-secrets"},
            },
        },
    )
    machine_id = machine["id"]
    print(f"created:{machine_id}")
    request("POST", f"/v1/apps/{APP}/machines/{machine_id}/start")
    wait_for(machine_id, "started")
    print("started")
    request("POST", f"/v1/apps/{APP}/machines/{machine_id}/stop", {"timeout": "5"})
    wait_for(machine_id, "stopped")
    print("stopped")
finally:
    if machine_id:
        request("DELETE", f"/v1/apps/{APP}/machines/{machine_id}?force=true")
        print("destroyed")
