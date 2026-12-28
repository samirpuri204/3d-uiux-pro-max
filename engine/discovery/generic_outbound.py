"""Generic outbound-link adapter for galleries that link straight to sites.

Used for threejsresources, godly, save.design, motion3d, webmotion3d. The
ingest pipeline drops aggregator/self hosts, so we can be liberal here.
"""
from __future__ import annotations

from .base import DiscoveryResult, extract_hrefs
from .fetcher import fetch_text

# source_gallery -> list of listing pages
LISTINGS = {
    "threejsresources": [
        "https://threejsresources.com/showcase",
        "https://threejsresources.com/showcase/categories/creative-portfolios",
    ],
    "godly": ["https://godly.design/sites/"],
    "savedesign": ["https://save.design/elements/webgl-3d"],
    "motion3d": ["https://motion3d.dev/featured/"],
    "webmotion3d": ["https://webmotion3d.com/websites"],
}


def discover(source_gallery: str, limit: int | None = None, *, resolve: bool = True):
    count = 0
    seen = set()
    for lu in LISTINGS.get(source_gallery, []):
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
            yield DiscoveryResult(title=None, url=href,
                                  source_gallery=source_gallery, listing_url=lu)
            count += 1
            if limit and count >= limit:
                return
