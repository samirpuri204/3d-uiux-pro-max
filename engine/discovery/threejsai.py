"""threejsai.com/3d-websites adapter: extract outbound destination links.

The list page links directly to live destination sites (not detail pages).
We extract external hrefs and let the ingest pipeline drop aggregators.
"""
from __future__ import annotations

import re

from .base import DiscoveryResult, extract_hrefs
from .fetcher import fetch_text

SOURCE = "threejsai"
LIST_URLS = ["https://threejsai.com/3d-websites/"]


def discover(limit: int | None = None, *, resolve: bool = True):
    count = 0
    seen = set()
    for lu in LIST_URLS:
        try:
            html_text = fetch_text(lu, resolve=resolve)
        except Exception:
            continue
        for href in extract_hrefs(html_text):
            if not href.startswith("http"):
                continue
            href = href.split("#")[0]
            if href in seen:
                continue
            seen.add(href)
            # crude title from host
            m = re.sub(r"^https?://(www\.)?", "", href).split("/")[0]
            yield DiscoveryResult(title=None, url=href, source_gallery=SOURCE,
                                  listing_url=lu)
            count += 1
            if limit and count >= limit:
                return
