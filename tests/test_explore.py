"""Scroll/interaction explorer: pure helpers + a deterministic local fixture."""
import importlib.util
import sys
import threading
import functools
import http.server
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.explore import ExploreConfig, plan_scroll_steps, explore  # noqa: E402


def test_plan_scroll_steps_is_inclusive_and_bounded():
    steps = plan_scroll_steps(4000, 900, 4)
    assert steps[0] == 0 and steps[-1] == 3100
    assert len(steps) == 5
    assert steps == sorted(steps)


def test_plan_scroll_steps_short_page():
    assert plan_scroll_steps(600, 900, 5) == [0]


def test_plan_scroll_steps_at_least_one():
    assert plan_scroll_steps(2000, 900, 0)[0] == 0


def _chromium_available() -> bool:
    if importlib.util.find_spec("playwright") is None:
        return False
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            return Path(p.chromium.executable_path).exists()
    except Exception:
        return False


@pytest.fixture()
def fixture_server():
    root = Path(__file__).resolve().parent / "fixtures"
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/scroll_site.html"
    srv.shutdown()


@pytest.mark.skipif(not _chromium_available(), reason="playwright chromium not installed")
def test_explore_captures_scroll_states(fixture_server, tmp_path, monkeypatch):
    monkeypatch.setenv("3DPM_ALLOW_LOCAL", "1")
    res = explore(fixture_server, out_dir=tmp_path,
                  config=ExploreConfig(max_scroll_steps=3, settle_ms=150, max_seconds=30))
    assert res["errors"] == []
    assert res["doc_height"] > 1000
    assert len(res["states"]) >= 2
    assert all(Path(s["screenshot"]).exists() for s in res["states"])
    assert res["structures"]["sticky"] >= 1
    assert res["structures"]["fixed"] >= 1
    assert res["structures"]["canvas_present"] is True
    assert any(s["changed"] for s in res["states"][1:])
    assert any(i["type"] == "drag" for i in res["interactions"])
    assert any("sticky" in o for o in res["observations"])


@pytest.mark.skipif(not _chromium_available(), reason="playwright chromium not installed")
def test_explore_respects_screenshot_limit(fixture_server, tmp_path, monkeypatch):
    monkeypatch.setenv("3DPM_ALLOW_LOCAL", "1")
    res = explore(fixture_server, out_dir=tmp_path,
                  config=ExploreConfig(max_scroll_steps=8, max_screenshots=2,
                                       settle_ms=100, hover_probe=False, drag_probe=False))
    assert len(res["states"]) == 2
    assert res["stopped_early"] == "max_screenshots"


def test_explore_refuses_blocked_url(tmp_path):
    with pytest.raises(ValueError):
        explore("http://169.254.169.254/", out_dir=tmp_path)
