"""Reference store: load/save references.jsonl with dedupe on canonical key."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

from . import paths
from .schema import new_reference, validate_reference
from .url_manager import normalize_url, UnsafeURLError, is_aggregator


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ReferenceStore:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else paths.REFERENCES_FILE
        self._by_key: dict[str, dict] = {}
        self._order: list[str] = []
        self.load()

    def load(self) -> None:
        self._by_key.clear()
        self._order.clear()
        for rec in paths.read_jsonl(self.path):
            key = rec.get("canonical_key")
            if key and key not in self._by_key:
                self._by_key[key] = rec
                self._order.append(key)

    def __len__(self) -> int:
        return len(self._order)

    def all(self) -> list[dict]:
        return [self._by_key[k] for k in self._order]

    def get(self, canonical_key: str) -> Optional[dict]:
        return self._by_key.get(canonical_key)

    def has(self, url: str) -> bool:
        try:
            return normalize_url(url).canonical in self._by_key
        except UnsafeURLError:
            return False

    def add(self, title: Optional[str], url: str, source_gallery: str,
            *, allow_aggregator: bool = False, **overrides) -> tuple[str, bool]:
        """Add a reference. Returns (status, added).

        status in {"added","duplicate","rejected-aggregator","rejected-unsafe"}.
        """
        try:
            norm = normalize_url(url)
        except UnsafeURLError:
            return ("rejected-unsafe", False)
        if not allow_aggregator and is_aggregator(url):
            return ("rejected-aggregator", False)
        key = norm.canonical
        if key in self._by_key:
            # Merge source attribution so we keep provenance from all galleries.
            existing = self._by_key[key]
            srcs = {s.get("gallery") for s in existing.get("source_attribution", [])}
            if source_gallery not in srcs:
                existing.setdefault("source_attribution", []).append(
                    {"gallery": source_gallery, "listing_url": overrides.get("listing_url")})
            if overrides.get("description") and not existing.get("description"):
                existing["description"] = overrides["description"]
            return ("duplicate", False)
        rec = new_reference(title, url, source_gallery, **{
            k: v for k, v in overrides.items() if k != "listing_url"})
        if overrides.get("listing_url"):
            rec["source_attribution"][0]["listing_url"] = overrides["listing_url"]
        self._by_key[key] = rec
        self._order.append(key)
        return ("added", True)

    def update(self, canonical_key: str, patch: dict) -> bool:
        rec = self._by_key.get(canonical_key)
        if not rec:
            return False
        rec.update(patch)
        return True

    def save(self) -> int:
        bad = []
        for rec in self.all():
            errs = validate_reference(rec)
            if errs:
                bad.append((rec.get("id"), errs))
        if bad:
            raise ValueError(f"{len(bad)} invalid records, first: {bad[0]}")
        return paths.write_jsonl(self.path, self.all())

    def stats(self) -> dict:
        recs = self.all()
        by_status: dict[str, int] = {}
        by_source: dict[str, int] = {}
        by_class: dict[str, int] = {}
        for r in recs:
            by_status[r["status"]] = by_status.get(r["status"], 0) + 1
            by_source[r["source_gallery"]] = by_source.get(r["source_gallery"], 0) + 1
            by_class[r["3d_classification"]] = by_class.get(r["3d_classification"], 0) + 1
        return {
            "total": len(recs),
            "by_status": by_status,
            "by_source": by_source,
            "by_classification": by_class,
        }
