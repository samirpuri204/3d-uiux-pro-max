"""Pattern clustering over analysed references.

Clusters are built from *observations* that were actually extracted into a
record's Design DNA (scene type, camera type, lighting model, material
appearance, visual style, category, stack). A cluster only exists when at least
`min_support` references share the observation, and every cluster carries the
list of references that support it.

No pattern is emitted without evidence, and no value is invented: the cluster
label is the observed value, normalised to a slug. If the DNA field is null for
a reference, that reference simply contributes nothing for that domain.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from . import paths

# dna section -> (field, domain)
_DNA_FIELDS = [
    ("scene_architecture", "scene_type", "scene"),
    ("camera_system", "type", "camera"),
    ("lighting", "lighting_model", "lighting"),
    ("materials", "observed_appearance", "material"),
    ("visual_identity", "visual_style", "visual_style"),
]

_NULLISH = {"", "none", "null", "unknown", "n/a", "not observable",
            "unknown (not observable from public surface)"}


def _slug(v: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(v).lower()).strip("-")[:60]


def _clean(v) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    if s.lower() in _NULLISH or s.lower().startswith("unknown"):
        return None
    return s


def observations(rec: dict) -> list[tuple[str, str]]:
    """Return [(domain, value)] observed on one reference."""
    out: list[tuple[str, str]] = []
    dna = rec.get("design_dna") or {}
    for section, field, domain in _DNA_FIELDS:
        node = dna.get(section) or {}
        val = _clean(node.get(field)) if isinstance(node, dict) else None
        if val:
            out.append((domain, _slug(val)))
    for cat in (rec.get("categories") or []):
        if _clean(cat):
            out.append(("category", _slug(cat)))
    for lib in (rec.get("technical_stack") or []):
        if _clean(lib):
            out.append(("stack", _slug(lib)))
    return list(dict.fromkeys(out))


def cluster(records: list[dict], min_support: int = 3) -> list[dict]:
    """Group observations into evidence-backed pattern clusters."""
    buckets: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for rec in records:
        if rec.get("status") not in ("analyzed", "scored", "curated"):
            continue
        for key in observations(rec):
            buckets[key].append(rec)

    clusters = []
    for (domain, value), recs in buckets.items():
        if len(recs) < min_support:
            continue
        scores = [r.get("quality_score") or 0 for r in recs]
        confs = {"confirmed": 1.0, "probable": 0.7, "unknown": 0.4}
        conf = sum(confs.get(r.get("technical_confidence"), 0.4) for r in recs) / len(recs)
        clusters.append({
            "id": f"{domain}:{value}",
            "name": value.replace("-", " "),
            "domain": domain,
            "observation": value,
            "support": len(recs),
            "evidence": [
                {"ref_id": r["id"], "host": r.get("host"), "url": r["canonical_url"],
                 "quality_score": r.get("quality_score")}
                for r in sorted(recs, key=lambda r: -(r.get("quality_score") or 0))[:12]
            ],
            "mean_quality": round(sum(scores) / len(scores), 1) if scores else 0,
            "confidence": round(min(1.0, conf * min(1.0, len(recs) / 10.0)), 3),
            "provenance": "derived from extracted DNA fields; no interpretation",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        })
    clusters.sort(key=lambda c: (-c["support"], c["domain"], c["observation"]))
    return clusters


def write_clusters(records: list[dict], out_path: str | Path | None = None,
                   min_support: int = 3) -> dict:
    clusters = cluster(records, min_support=min_support)
    out = Path(out_path) if out_path else paths.DATA_DIR / "clusters" / "patterns.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(),
               "min_support": min_support, "clusters": clusters}
    out.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return {"path": str(out), "clusters": len(clusters),
            "supported_by": sum(c["support"] for c in clusters)}
