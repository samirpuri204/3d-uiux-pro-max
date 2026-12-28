"""threejs.org community showcase adapter.

threejs.org links out to real projects built with three.js (studio sites,
product launches, experiments, small games). We take the outbound anchors,
keep the visible anchor text as the title, and drop hosts that are never a
website reference (package registries, social, CDN/preview hosts, forums).

Everything yielded is marked ``reference_type="community-demo"`` so exports
and search can separate "a real production website" from "a demo someone
shipped". That distinction is honest reporting, not a quality judgement --
the DNA/score pipeline decides quality later.
"""
from __future__ import annotations

import html
import re

from .base import DiscoveryResult
from .fetcher import fetch_text

SOURCE = "threejs_community"
LIST_URLS = ["https://threejs.org/"]

# Hosts that can never be a website reference.
_NON_SITE = (
    "github.io", "itch.io", "vercel.app", "netlify.app", "pages.dev",
    "workers.dev", "chatgpt.site", "glitch.me", "codesandbox.io",
    "codepen.io", "jsfiddle.net", "youtube.com", "youtu.be", "twitter.com",
    "x.com", "discord.gg", "google.com", "github.com", "npmjs.com",
    "threejs.org", "stackoverflow.com", "discourse.threejs.org",
    "chromewebstore.google.com", "w3.org", "khronos.org", "reddit.com",
    "linkedin.com", "instagram.com", "facebook.com", "patreon.com",
)

_ANCHOR_RE = re.compile(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', re.S)
_TAG_RE = re.compile(r"<[^>]+>")


def parse(html_text: str):
    seen: set[str] = set()
    for url, inner in _ANCHOR_RE.findall(html_text):
        url = html.unescape(url).split("#")[0].rstrip("/")
        if any(bad in url for bad in _NON_SITE):
            continue
        if url in seen:
            continue
        seen.add(url)
        title = re.sub(r"\s+", " ", _TAG_RE.sub(" ", html.unescape(inner))).strip()
        yield DiscoveryResult(title=title or None, url=url,
                              source_gallery=SOURCE, listing_url=LIST_URLS[0],
                              reference_type="community-demo")


def discover(limit: int | None = None, *, resolve: bool = True):
    count = 0
    for lu in LIST_URLS:
        try:
            page = fetch_text(lu, resolve=resolve, timeout=30)
        except Exception:
            continue
        for res in parse(page):
            yield res
            count += 1
            if limit and count >= limit:
                return
