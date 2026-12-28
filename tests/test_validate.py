"""Deterministic site validation + loop."""
import functools
import http.server
import threading
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.validate import ValidateConfig, validate  # noqa: E402


def _chromium() -> bool:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:
        return False


@pytest.fixture()
def server():
    root = Path(__file__).resolve().parent / "fixtures"
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.mark.skipif(not _chromium(), reason="playwright chromium not installed")
def test_bad_page_fails_accessibility_checks(server, monkeypatch):
    monkeypatch.setenv("3DPM_ALLOW_LOCAL", "1")
    rep = validate(f"{server}/audit_bad.html", cfg=ValidateConfig(settle_ms=200))
    ids = {c["id"]: c["status"] for c in rep["checks"]}
    assert ids["img-alt"] == "fail"
    assert ids["single-h1"] == "warn"
    assert ids["lang"] == "warn"
    assert rep["verdict"] in ("fail", "needs-work")
    assert rep["improvements"]


@pytest.mark.skipif(not _chromium(), reason="playwright chromium not installed")
def test_good_page_passes(server, monkeypatch):
    monkeypatch.setenv("3DPM_ALLOW_LOCAL", "1")
    rep = validate(f"{server}/audit_good.html", cfg=ValidateConfig(settle_ms=200))
    ids = {c["id"]: c["status"] for c in rep["checks"]}
    assert ids["img-alt"] == "pass"
    assert ids["single-h1"] == "pass"
    assert ids["canvas-hidden"] == "pass"
    assert ids["reduced-motion-css"] == "pass"
    assert ids["no-horizontal-overflow"] == "pass"
    assert rep["verdict"] == "pass"


def test_dir_validation_uses_slop(tmp_path):
    (tmp_path / "scene.js").write_text("new THREE.TorusKnotGeometry(1,1,1,1)")
    rep = validate(project_dir=tmp_path)
    ids = {c["id"]: c for c in rep["checks"]}
    assert ids["slop"]["status"] == "fail"
    assert "slop" in " ".join(rep["improvements"]).lower()


def test_requires_a_target():
    with pytest.raises(ValueError):
        validate()
