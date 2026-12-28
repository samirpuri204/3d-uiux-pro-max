import http.client
import json
import threading
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.dashboard_server import make_server  # noqa: E402
from engine.queue import WorkQueue  # noqa: E402


@pytest.fixture()
def srv(tmp_path):
    qp = tmp_path / "jobs.json"
    q = WorkQueue(qp)
    q.enqueue(["ref-a"])
    server = make_server(port=0, queue_path=str(qp))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


def _get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.request("GET", path)
    r = c.getresponse(); body = r.read()
    return r.status, body


def test_index_serves_html(srv):
    status, body = _get(srv, "/")
    assert status == 200 and b"3D UI/UX Pro Max" in body


def test_status_endpoint(srv):
    status, body = _get(srv, "/api/status")
    d = json.loads(body)
    assert status == 200
    assert d["stats"]["total"] > 1000
    assert d["queue"]["total"] == 1
    assert d["jobs"][0]["state"] == "queued"


def test_retry_and_skip_endpoints(srv):
    _, body = _get(srv, "/api/status")
    job_id = json.loads(body)["jobs"][0]["job_id"]
    c = http.client.HTTPConnection("127.0.0.1", srv, timeout=10)
    c.request("POST", "/api/queue/skip", json.dumps({"job_id": job_id}),
              {"Content-Type": "application/json"})
    r = c.getresponse(); d = json.loads(r.read())
    assert r.status == 200 and d["job"]["state"] == "skipped"
    c.request("POST", "/api/queue/retry", json.dumps({"job_id": job_id}),
              {"Content-Type": "application/json"})
    r = c.getresponse(); d = json.loads(r.read())
    assert r.status == 200 and d["job"]["state"] == "queued"


def test_unknown_job_is_404(srv):
    c = http.client.HTTPConnection("127.0.0.1", srv, timeout=10)
    c.request("POST", "/api/queue/retry", json.dumps({"job_id": "nope"}),
              {"Content-Type": "application/json"})
    assert c.getresponse().status == 404


def test_non_local_host_header_is_rejected(srv):
    c = http.client.HTTPConnection("127.0.0.1", srv, timeout=10)
    c.request("GET", "/api/status", headers={"Host": "evil.example"})
    assert c.getresponse().status == 403
