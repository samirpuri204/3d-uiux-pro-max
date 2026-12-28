"""Polite HTTP fetcher used by discovery adapters (not the browser engine).

Respectful defaults: desktop UA, per-host rate limit, timeouts, size cap.
Only used against directory/gallery sites to extract outbound links.
"""
from __future__ import annotations

import time
import urllib.error
import urllib.request
from collections import defaultdict

from ..url_manager import assert_safe_to_fetch, UnsafeURLError
from ..safety import is_allowed_url, validate_redirect_target

_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validates every redirect hop (urllib's default follows blindly)."""

    max_redirections = 5
    max_repeats = 2

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_redirect_target(req.full_url, newurl)   # raises UnsafeURLError
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(_SafeRedirectHandler())

_last_hit: dict[str, float] = defaultdict(float)
MIN_INTERVAL = 1.0           # seconds between hits to the same host
MAX_BYTES = 6 * 1024 * 1024  # 6 MB cap per page


def fetch_text(url: str, *, timeout: int = 25, resolve: bool = False,
               min_interval: float = MIN_INTERVAL) -> str:
    """Fetch a page as text. resolve=False by default so offline/CI tests of
    the adapters' parsing logic do not require DNS. Network calls should pass
    resolve=True to enforce SSRF protection against the resolved address."""
    norm = assert_safe_to_fetch(url, resolve=resolve)
    host = norm.host
    wait = min_interval - (time.time() - _last_hit[host])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(norm.normalized, headers={
        "User-Agent": _UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    })
    if not is_allowed_url(norm.normalized):
        raise UnsafeURLError(f"blocked by egress policy: {norm.normalized}")
    try:
        with _opener().open(req, timeout=timeout) as resp:
            data = resp.read(MAX_BYTES)
    finally:
        _last_hit[host] = time.time()
    enc = "utf-8"
    try:
        ct = resp.headers.get_content_charset()
        if ct:
            enc = ct
    except Exception:
        pass
    return data.decode(enc, errors="replace")


def head_ok(url: str, *, timeout: int = 15, resolve: bool = True) -> tuple[bool, int]:
    """Lightweight reachability check. Returns (ok, status_code)."""
    try:
        norm = assert_safe_to_fetch(url, resolve=resolve)
    except UnsafeURLError:
        return (False, 0)
    host = norm.host
    wait = MIN_INTERVAL - (time.time() - _last_hit[host])
    if wait > 0:
        time.sleep(wait)
    # Many sites reject HEAD; use GET with a tiny range.
    req = urllib.request.Request(norm.normalized, method="GET", headers={
        "User-Agent": _UA, "Range": "bytes=0-2048",
        "Accept": "text/html,*/*;q=0.8",
    })
    if not is_allowed_url(norm.normalized):
        return (False, 0)
    try:
        with _opener().open(req, timeout=timeout) as resp:
            resp.read(2048)
            return (200 <= resp.status < 400, resp.status)
    except urllib.error.HTTPError as e:
        # 403/429 = reachable but blocking our UA; treat as "exists".
        return (e.code in (403, 429, 405, 406), e.code)
    except Exception:
        return (False, 0)
    finally:
        _last_hit[host] = time.time()
