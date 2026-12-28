"""mesh3d.gallery adapter.

Strategy:
  1. Read the sitemap for /website/<slug> detail pages.
  2. For each detail page, parse JSON-LD (name + description) and the
     `data-umami-event-target="visit_website"` anchor for the real URL.
"""
from __future__ import annotations

import json
import re

from .base import DiscoveryResult, unescape, extract_sitemap_locs, find_jsonld_blocks
from .fetcher import fetch_text

SOURCE = "mesh3d"
SITEMAP = "https://mesh3d.gallery/sitemap.xml"

_VISIT_RE = re.compile(
    r'data-umami-event-target="visit_website"[^>]*?href="([^"]+)"', re.S)
# anchor order can vary; also match href-before-attr form
_VISIT_RE2 = re.compile(
    r'href="([^"]+)"[^>]*?data-umami-event-target="visit_website"', re.S)


def list_detail_urls(limit: int | None = None, *, resolve: bool = True) -> list[str]:
    xml = fetch_text(SITEMAP, resolve=resolve)
    locs = [u for u in extract_sitemap_locs(xml) if "/website/" in u]
    # dedupe preserving order
    seen, out = set(), []
    for u in locs:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out[:limit] if limit else out


def parse_detail(html_text: str, listing_url: str) -> DiscoveryResult | None:
    name = None
    description = None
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
    m = _VISIT_RE.search(html_text) or _VISIT_RE2.search(html_text)
    if not m:
        return None
    url = unescape(m.group(1))
    if not url or not url.startswith("http"):
        return None
    return DiscoveryResult(
        title=name, url=url, source_gallery=SOURCE,
        description=description, listing_url=listing_url,
    )


def discover(limit: int | None = None, *, resolve: bool = True):
    for listing_url in list_detail_urls(limit=limit, resolve=resolve):
        try:
            html_text = fetch_text(listing_url, resolve=resolve)
        except Exception:
            continue
        res = parse_detail(html_text, listing_url)
        if res:
            yield res
