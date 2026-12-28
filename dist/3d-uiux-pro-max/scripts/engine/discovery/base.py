"""Shared helpers for discovery adapters."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field


@dataclass
class DiscoveryResult:
    title: str | None
    url: str
    source_gallery: str
    creator: str | None = None
    description: str | None = None
    listing_url: str | None = None
    categories: list = field(default_factory=list)
    reference_type: str = "website"

    def to_ingest(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "source_gallery": self.source_gallery,
            "creator": self.creator,
            "description": self.description,
            "listing_url": self.listing_url,
            "categories": self.categories,
            "reference_type": self.reference_type,
        }


def unescape(text: str | None) -> str | None:
    if text is None:
        return None
    return html.unescape(text).strip() or None


def extract_hrefs(html_text: str) -> list[str]:
    return re.findall(r'href="([^"]+)"', html_text)


def extract_sitemap_locs(xml_text: str) -> list[str]:
    return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml_text)


def find_jsonld_blocks(html_text: str) -> list[str]:
    return re.findall(
        r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>',
        html_text, re.S)
