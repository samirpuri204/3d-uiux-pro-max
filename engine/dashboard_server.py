"""Local dashboard server with working queue controls.

The static dashboard has no backend, so its buttons could not do anything.
This serves the same page plus three JSON endpoints:

    GET  /api/status              canonical stats + queue state
    POST /api/queue/retry {id}    requeue a job
    POST /api/queue/skip  {id}    skip a job

Binds to 127.0.0.1 only and rejects non-local Host headers, because it mutates
queue state and has no authentication.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import paths
from .queue import WorkQueue
from .store import ReferenceStore
from .stats import compute


def _payload(queue_path: str | None = None) -> dict:
    q = WorkQueue(queue_path)
    return {
        "stats": compute(ReferenceStore().all()),
        "queue": q.stats(),
        "jobs": [
            {"job_id": j["job_id"], "ref_id": j["ref_id"], "state": j["state"],
             "attempts": j.get("attempts", 0), "last_error": j.get("last_error")}
            for j in sorted(q.jobs.values(), key=lambda x: (-x.get("priority", 0), x["job_id"]))[:100]
        ],
    }


def make_handler(queue_path: str | None, html_path: Path):
    class Handler(BaseHTTPRequestHandler):
        server_version = "3dpm-dashboard"

        def log_message(self, *args):  # keep stdout clean
            return

        def _local(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in ("127.0.0.1", "localhost")

        def _json(self, payload: dict, code: int = 200) -> None:
            body = json.dumps(payload).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            if not self._local():
                return self._json({"error": "local only"}, 403)
            if self.path.startswith("/api/status"):
                return self._json(_payload(queue_path))
            if self.path in ("/", "/index.html"):
                body = html_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self._json({"error": "not found"}, 404)

        def do_POST(self):  # noqa: N802
            if not self._local():
                return self._json({"error": "local only"}, 403)
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._json({"error": "bad json"}, 400)
            job_id = body.get("job_id")
            q = WorkQueue(queue_path)
            if job_id not in q.jobs:
                return self._json({"error": "unknown job"}, 404)
            if self.path == "/api/queue/retry":
                q.retry(job_id)
            elif self.path == "/api/queue/skip":
                q.skip(job_id)
            else:
                return self._json({"error": "not found"}, 404)
            return self._json({"ok": True, "job": q.jobs[job_id], "queue": q.stats()})

    return Handler


def make_server(host: str = "127.0.0.1", port: int = 8765,
                queue_path: str | None = None) -> ThreadingHTTPServer:
    from .dashboard import build
    html_path = Path(build())
    return ThreadingHTTPServer((host, port), make_handler(queue_path, html_path))


def serve(port: int = 8765, queue_path: str | None = None) -> None:
    srv = make_server(port=port, queue_path=queue_path)
    print(f"dashboard: http://127.0.0.1:{srv.server_address[1]}/  (local only, Ctrl-C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.shutdown()
