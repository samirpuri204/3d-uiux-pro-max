import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.url_manager import (  # noqa: E402
    normalize_url, assert_safe_to_fetch, is_safe_to_fetch, UnsafeURLError,
    stable_id, is_aggregator,
)


def test_normalize_adds_scheme_and_strips_tracking():
    n = normalize_url("Example.com/Path/?utm_source=x&id=5&keep=1")
    assert n.scheme == "https"
    assert n.host == "example.com"
    assert "utm_source" not in n.normalized
    assert "id=5" in n.normalized  # non-tracking params are preserved
    assert "keep=1" in n.normalized


def test_canonical_ignores_www_scheme_and_trailing_slash():
    a = normalize_url("https://www.lusion.co/work/")
    b = normalize_url("http://lusion.co/work")
    assert a.canonical == b.canonical
    assert stable_id(a.canonical) == stable_id(b.canonical)


def test_root_canonical_stable():
    a = normalize_url("https://activetheory.net")
    b = normalize_url("https://activetheory.net/")
    assert a.canonical == b.canonical


@pytest.mark.parametrize("bad", [
    "ftp://example.com",
    "file:///etc/passwd",
    "javascript:alert(1)",
    "http://169.254.169.254/latest/meta-data/",
    "http://localhost:8080/",
    "https://127.0.0.1/",
    "http://10.0.0.5/",
    "http://192.168.1.1/",
    "https://[::1]/",
    "http://foo.internal/",
    "https://user:pass@example.com/",
])
def test_unsafe_urls_blocked(bad):
    assert not is_safe_to_fetch(bad, resolve=False)
    with pytest.raises(UnsafeURLError):
        assert_safe_to_fetch(bad, resolve=False)


def test_public_url_allowed_without_resolution():
    # resolve=False avoids network dependence in CI.
    n = assert_safe_to_fetch("https://lusion.co/", resolve=False)
    assert n.host == "lusion.co"


def test_aggregators_flagged():
    assert is_aggregator("https://mesh3d.gallery/website/d-lab")
    assert is_aggregator("https://github.com/user/repo")
    assert is_aggregator("https://x.com/someone")
    assert not is_aggregator("https://lusion.co/")
    assert not is_aggregator("https://activetheory.net/")
