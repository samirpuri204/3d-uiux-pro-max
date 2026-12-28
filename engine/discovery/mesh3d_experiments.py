"""mesh3d.gallery /experiment/ adapter (WebGL experiments & studies).

Detail pages carry JSON-LD (name + description) and an outbound anchor marked
``data-umami-event-target="visit_experiment"`` that points at the live piece.
These are experiments, not commercial websites, so they are stored with
``reference_type="experiment"``.
"""
from __future__ import annotations

import json
import re

from .base import DiscoveryResult, unescape, extract_sitemap_locs, find_jsonld_blocks
from .fetcher import fetch_text

SOURCE = "mesh3d_experiments"
SITEMAP = "https://mesh3d.gallery/sitemap.xml"

_ANCHOR_RE = re.compile(r'<a\b[^>]*visit_experiment[^>]*>', re.S)
_HREF_RE = re.compile(r'href="([^"]+)"')


def list_detail_urls(limit: int | None = None, *, resolve: bool = True) -> list[str]:
    xml = fetch_text(SITEMAP, resolve=resolve, timeout=30)
    locs = [u for u in extract_sitemap_locs(xml) if "/experiment/" in u]
    seen, out = set(), []
    for u in locs:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:limit] if limit else out


def parse_detail(html_text: str, listing_url: str) -> DiscoveryResult | None:
    name = description = None
    for block in find_jsonld_blocks(html_text):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        items = data if isinstance(data, list) else [data]
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "WebPage":
                name = unescape(it.get("name")) or name
                description = unescape(it.get("description")) or description
    m = _ANCHOR_RE.search(html_text)
    if not m:
        return None
    hm = _HREF_RE.search(m.group(0))
    if not hm:
        return None
    url = unescape(hm.group(1))
    if not url or not url.startswith("http"):
        return None
    url = url.split("?utm_source")[0]
    return DiscoveryResult(title=name, url=url, source_gallery=SOURCE,
                           description=description, listing_url=listing_url,
                           reference_type="experiment")


def discover(limit: int | None = None, *, resolve: bool = True):
    for listing_url in list_detail_urls(limit=limit, resolve=resolve):
        try:
            html_text = fetch_text(listing_url, resolve=resolve, timeout=25)
        except Exception:
            continue
        res = parse_detail(html_text, listing_url)
        if res:
            yield res
