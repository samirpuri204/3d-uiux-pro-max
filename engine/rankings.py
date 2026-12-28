"""Rankings computed from scored references only.

There is no "best of the internet" list here: a record must have been inspected
and given a score to appear. Every board is recomputed from the store, so it
cannot drift from the data. Lists are capped and deterministic (score desc,
then id).
"""
from __future__ import annotations

from datetime import datetime, timezone

BOARDS = {"overall", "by_category", "by_style", "by_classification", "by_type"}
DEFAULT_TOP = 20


def _score(rec: dict) -> float:
    return float(rec.get("quality_score") or 0)


def scored(records: list[dict]) -> list[dict]:
    return [r for r in records
            if _score(r) > 0 and r.get("status") not in ("rejected", "permanently-unavailable")]


def _entry(r: dict) -> dict:
    return {"id": r["id"], "host": r.get("host"), "url": r["canonical_url"],
            "score": _score(r), "tier": r.get("quality_tier"),
            "classification": r.get("3d_classification"),
            "categories": r.get("categories") or [],
            "reference_type": r.get("reference_type", "website")}


def _top(records: list[dict], key: str, top: int) -> list[dict]:
    ranked = sorted(records, key=lambda r: (-_score(r), r["id"]))[:top]
    return [_entry(r) for r in ranked]


def _group(records: list[dict], field: str, top: int, multi: bool) -> dict:
    buckets: dict[str, list[dict]] = {}
    for r in records:
        if multi:
            for v in (r.get(field) or []):
                buckets.setdefault(str(v), []).append(r)
        else:
            v = r.get(field)
            if v:
                buckets.setdefault(str(v), []).append(r)
    return {k: _top(v, field, top)
            for k, v in sorted(buckets.items(), key=lambda kv: (-len(kv[1]), kv[0]))}


def compute(records: list[dict], top: int = DEFAULT_TOP) -> dict:
    pool = scored(records)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scored_pool": len(pool),
        "NOTE": "only inspected and scored references appear; unscored records are excluded",
        "overall": _top(pool, "overall", top),
        "by_category": _group(pool, "categories", top, multi=True),
        "by_style": _group(pool, "visual_styles", top, multi=True),
        "by_classification": _group(pool, "3d_classification", top, multi=False),
        "by_type": _group(pool, "reference_type", top, multi=False),
    }
