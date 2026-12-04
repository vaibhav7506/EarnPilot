from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


events: list[str] = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def reply(self, payload: dict | None = None) -> None:
        body = json.dumps(payload or {}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")
        if self.path.endswith("/machines"):
            assert body["skip_launch"] is True
            assert body["config"]["init"]["exec"] == ["/bin/sleep", "300"]
            assert "env" not in body["config"]
            events.append("created")
            self.reply({"id": "mock-machine"})
        elif self.path.endswith("/start"):
            events.append("started")
            self.reply()
        elif self.path.endswith("/stop"):
            events.append("stopped")
            self.reply()
        else:
            self.send_error(404)

    def do_GET(self) -> None:
        assert "/wait?state=" in self.path
        events.append("waited")
        self.reply()

    def do_DELETE(self) -> None:
        assert self.path.endswith("/mock-machine?force=true")
        events.append("destroyed")
        self.reply({"ok": True})


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    env = os.environ.copy()
    env.update(
        {
            "FLY_API_TOKEN": "mock-token-not-a-secret",
            "FLY_APP_NAME": "mock-app",
            "FLY_API_HOSTNAME": f"http://127.0.0.1:{server.server_port}",
        }
    )
    result = subprocess.run(
        [sys.executable, str(Path(__file__).with_name("lifecycle.py"))],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
finally:
    server.shutdown()

assert events == ["created", "started", "waited", "stopped", "waited", "destroyed"]
assert result.stdout.splitlines() == ["created:mock-machine", "started", "stopped", "destroyed"]
print("PASS: restricted lifecycle sequence and no-secret guest payload verified against mock API")
