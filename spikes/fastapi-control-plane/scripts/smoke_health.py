from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request


process = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8080"],
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
)
try:
    for _ in range(30):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=2) as response:
                payload = json.load(response)
            assert response.status == 200
            assert payload == {"status": "ok", "service": "fastapi-control-plane-spike"}
            print(f"PASS: /health returned {payload}")
            break
        except Exception:
            time.sleep(0.5)
    else:
        raise SystemExit("FastAPI did not become healthy")
finally:
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
