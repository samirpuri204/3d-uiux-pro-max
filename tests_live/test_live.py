"""Opt-in checks against a few real public sites. Run: 3DPM_LIVE=1 pytest tests_live"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.discovery.fetcher import fetch_text, head_ok  # noqa: E402
from engine.url_manager import assert_safe_to_fetch  # noqa: E402


# NOTE: example.com is unreachable from the build network (resolves, but the
# request fails), so the live suite uses hosts that were verified reachable.
LIVE_URL = "https://threejs.org/"


def test_fetch_live_homepage():
    assert len(fetch_text(LIVE_URL, resolve=True, timeout=25)) > 1000


def test_head_ok():
    ok, code = head_ok(LIVE_URL, timeout=20, resolve=True)
    assert ok and 200 <= code < 400


def test_private_target_refused():
    with pytest.raises(Exception):
        assert_safe_to_fetch("http://127.0.0.1:9/")


@pytest.mark.live
def test_validate_live_site():
    from engine.validate import ValidateConfig, validate
    rep = validate(LIVE_URL, cfg=ValidateConfig(settle_ms=800))
    ids = {c["id"]: c["status"] for c in rep["checks"]}
    assert ids["title"] == "pass"
    assert ids["viewport-meta"] == "pass"
    assert 0 <= rep["score"] <= 100
    assert rep["checks"]
