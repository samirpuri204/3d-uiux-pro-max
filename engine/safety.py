"""Request-level egress policy shared by the HTTP fetcher and the browser.

`url_manager.assert_safe_to_fetch` validates the URL a user submitted. That is
not enough:

  * an HTTP redirect can point anywhere (including 169.254.169.254);
  * a page can load subresources, iframes, WebSockets and fonts from private
    networks after the first navigation was approved.

This module is the second layer: a cheap, synchronous check applied to every
hop and every browser request. It never performs DNS (too slow per subresource,
and a pre-navigation lookup does not prevent rebinding); it blocks by scheme,
hostname, and literal IP including IPv4-mapped IPv6. Navigation results are
re-validated with the full DNS check after the fact (see `validate_final_url`).
"""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

from .url_manager import _ip_is_blocked, assert_safe_to_fetch, UnsafeURLError

ALLOWED_SCHEMES = {"http", "https"}
# Subresource schemes the browser may use without network egress.
INLINE_SCHEMES = {"data", "blob", "about", "javascript"}

_BLOCKED_HOST_SUFFIXES = (
    ".localhost", ".local", ".internal", ".home.arpa", ".in-addr.arpa",
)
_BLOCKED_HOSTS = {
    "localhost", "metadata.google.internal", "metadata.goog",
    "instance-data", "host.docker.internal",
}
BLOCKED_PORTS = {22, 23, 25, 110, 143, 445, 1433, 1521, 3306, 6379, 11211, 27017}


def is_allowed_url(url: str) -> bool:
    """Fast egress check for a single request. No DNS, no network."""
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return False
    scheme = (parts.scheme or "").lower()
    if scheme in INLINE_SCHEMES:
        return True
    if scheme not in ALLOWED_SCHEMES:
        return False
    if "@" in (parts.netloc or ""):
        return False
    try:
        host = (parts.hostname or "").lower().rstrip(".")
        port = parts.port
    except ValueError:
        return False
    if not host:
        return False
    if host in _BLOCKED_HOSTS or host.endswith(_BLOCKED_HOST_SUFFIXES):
        return False
    if port and port in BLOCKED_PORTS:
        return False
    # Literal IP (v4, v6, or IPv4-mapped IPv6 such as ::ffff:127.0.0.1).
    literal = strip_ipv6_mapped(host.strip("[]"))
    if literal is not None:
        return not _ip_is_blocked(literal)
    # Numeric-but-not-IP forms (127.1, 2130706433) are treated as unsafe.
    if host.replace(".", "").isdigit():
        return False
    return True


def strip_ipv6_mapped(host: str) -> str | None:
    """Return the address string if `host` is an IP literal, else None.

    IPv4-mapped IPv6 addresses (``::ffff:127.0.0.1``) are unwrapped to their
    IPv4 form so the private-range check applies to them too.
    """
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return None
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        return str(addr.ipv4_mapped)
    return str(addr)


def validate_redirect_target(previous_url: str, new_url: str) -> str:
    """Validate a redirect hop. Returns the safe URL or raises UnsafeURLError."""
    if not new_url:
        raise UnsafeURLError("empty redirect target")
    if not is_allowed_url(new_url):
        raise UnsafeURLError(f"blocked redirect: {previous_url} -> {new_url}")
    return assert_safe_to_fetch(new_url, resolve=True).normalized


def validate_final_url(url: str) -> str:
    """Full DNS-checked validation of the URL the browser ended up on."""
    norm = assert_safe_to_fetch(url, resolve=True)
    if not is_allowed_url(norm.normalized):
        raise UnsafeURLError(f"final URL failed egress policy: {norm.normalized}")
    return norm.normalized
