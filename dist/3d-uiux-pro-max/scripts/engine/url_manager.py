"""URL management: normalization, canonicalization, dedupe and SSRF safety.

Implements Part 13 (stable IDs) and Part 14 (safe browser ingestion):
  * only http/https targets
  * block localhost, private, link-local, loopback, metadata and reserved ranges
  * block DNS rebinding by resolving the host and re-checking every address
"""
from __future__ import annotations

import hashlib
import ipaddress
import re
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

# Tracking params that never change the destination experience.
_TRACKING_PREFIXES = ("utm_", "mc_", "pk_", "hsa_", "fbclid", "gclid", "mkt_tok")
_TRACKING_EXACT = {
    "ref", "ref_src", "source", "fbclid", "gclid", "gclsrc", "dclid",
    "igshid", "spm", "cmpid", "yclid", "_hsenc", "_hsmi", "vero_id",
}

_CLOUD_METADATA_HOSTS = {
    "metadata.google.internal",
    "metadata.goog",
}
# Common cloud metadata IPs (AWS/GCP/Azure/Alibaba/DO/OpenStack link-local).
_METADATA_IPS = {"169.254.169.254", "100.100.100.200", "fd00:ec2::254"}


class UnsafeURLError(ValueError):
    """Raised when a URL targets a blocked / private / malformed destination."""


@dataclass
class NormalizedURL:
    raw: str
    normalized: str          # for display / storage
    canonical: str           # for dedupe key (scheme+host+path, no query/frag)
    host: str
    scheme: str

    @property
    def dedupe_key(self) -> str:
        return self.canonical


def _strip_tracking(query: str) -> str:
    if not query:
        return ""
    kept = []
    for k, v in parse_qsl(query, keep_blank_values=True):
        kl = k.lower()
        if kl in _TRACKING_EXACT:
            continue
        if any(kl.startswith(p) for p in _TRACKING_PREFIXES):
            continue
        kept.append((k, v))
    return urlencode(kept)


def normalize_url(raw: str) -> NormalizedURL:
    """Normalize a URL for storage and build a canonical dedupe key.

    Raises UnsafeURLError for anything that is not a plain http(s) web URL.
    """
    if not raw or not isinstance(raw, str):
        raise UnsafeURLError("empty url")
    raw = raw.strip()
    # Add scheme if the user pasted a bare host.
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://", raw):
        raw = "https://" + raw

    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise UnsafeURLError(f"unsupported scheme: {scheme!r}")

    if "@" in parts.netloc:
        # userinfo in a web reference is almost always an SSRF/phishing trick.
        raise UnsafeURLError("userinfo not allowed in reference URL")
    try:
        host = (parts.hostname or "").lower().rstrip(".")
        port_num = parts.port
    except ValueError:
        raise UnsafeURLError(f"malformed netloc: {parts.netloc!r}")
    if not host:
        raise UnsafeURLError("missing host")
    if not re.match(r"^[a-z0-9.\-\[\]:]+$", host):
        raise UnsafeURLError(f"malformed host: {host!r}")

    # Path: drop trailing slash (except root), collapse duplicate slashes.
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")

    port = f":{parts.port}" if port_num and port_num not in (80, 443) else ""
    netloc = host + port

    clean_query = _strip_tracking(parts.query)
    normalized = urlunsplit((scheme, netloc, path or "/", clean_query, ""))
    # Canonical key ignores scheme differences (http vs https) + www + query.
    canon_host = host[4:] if host.startswith("www.") else host
    canonical = f"{canon_host}{port}{path or '/'}".rstrip("/") or canon_host
    return NormalizedURL(raw=raw, normalized=normalized, canonical=canonical,
                         host=host, scheme=scheme)


def _ip_is_blocked(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True
    if str(addr) in _METADATA_IPS:
        return True
    return (
        addr.is_private or addr.is_loopback or addr.is_link_local
        or addr.is_multicast or addr.is_reserved or addr.is_unspecified
    )


def assert_safe_to_fetch(url: str, *, resolve: bool = True) -> NormalizedURL:
    """Validate a URL is safe to hand to a browser/fetcher.

    * scheme must be http/https
    * host must not be a blocked literal IP / metadata host
    * when resolve=True, every resolved address is re-checked (DNS rebinding)
    """
    norm = normalize_url(url)
    host = norm.host

    if host in _CLOUD_METADATA_HOSTS or host == "localhost" or host.endswith(".localhost"):
        raise UnsafeURLError(f"blocked host: {host}")
    if host.endswith(".internal") or host.endswith(".local"):
        raise UnsafeURLError(f"blocked internal host: {host}")

    # Literal IP in the host?
    literal = None
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        pass
    if literal is not None and _ip_is_blocked(str(literal)):
        raise UnsafeURLError(f"blocked IP literal: {host}")

    if resolve and literal is None:
        try:
            infos = socket.getaddrinfo(host, None)
        except socket.gaierror as exc:
            raise UnsafeURLError(f"dns resolution failed: {host} ({exc})")
        for info in infos:
            ip = info[4][0]
            if _ip_is_blocked(ip):
                raise UnsafeURLError(f"host resolves to blocked address: {host} -> {ip}")
    return norm


def is_safe_to_fetch(url: str, *, resolve: bool = True) -> bool:
    try:
        assert_safe_to_fetch(url, resolve=resolve)
        return True
    except UnsafeURLError:
        return False


def stable_id(canonical_or_url: str) -> str:
    """Deterministic 16-char id from a canonical URL (or any string)."""
    try:
        key = normalize_url(canonical_or_url).canonical
    except UnsafeURLError:
        key = canonical_or_url.strip().lower()
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def slugify(text: str, fallback: str = "site") -> str:
    text = (text or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or fallback


# Hosts that are directories/aggregators, not real destination websites.
AGGREGATOR_HOSTS = {
    "mesh3d.gallery", "threejsai.com", "threejsresources.com", "save.design",
    "motion3d.dev", "webmotion3d.com", "awwwards.com", "cssdesignawards.com",
    "cssnectar.com", "webdesign-inspiration.com", "godly.design", "framer.com",
    "webflow.com", "arche.directory", "inspolab.ai", "tympanus.net",
    "github.com", "twitter.com", "x.com", "instagram.com", "linkedin.com",
    "facebook.com", "youtube.com", "youtu.be", "bsky.app", "t.co",
    "paypal.me", "patreon.com", "medium.com", "dribbble.com", "behance.net",
    "codepen.io", "google.com", "accounts.google.com", "googletagmanager.com",
    "fonts.googleapis.com", "vimeo.com", "producthunt.com", "reddit.com",
    "pinterest.com", "discord.gg", "discord.com", "notion.so", "substack.com",
}


def is_aggregator(url: str) -> bool:
    try:
        host = normalize_url(url).host
    except UnsafeURLError:
        return True
    host = host[4:] if host.startswith("www.") else host
    return host in AGGREGATOR_HOSTS
