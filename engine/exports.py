"""Exports: CSV / JSON / top-100 / summary of the reference store and catalog."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from . import paths
from .store import ReferenceStore

CSV_COLUMNS = [
    "id", "title", "url", "host", "reference_type", "source", "classification",
    "technical_confidence", "stack", "categories", "visual_styles",
    "quality_score", "quality_tier", "status", "last_verified_at", "description",
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _flat(rec: dict) -> dict:
    return {
        "id": rec.get("id"),
        "title": rec.get("title") or "",
        "url": rec.get("canonical_url"),
        "host": rec.get("host"),
        "reference_type": rec.get("reference_type", "website"),
        "source": rec.get("source_gallery"),
        "classification": rec.get("3d_classification"),
        "technical_confidence": rec.get("technical_confidence"),
        "stack": "; ".join(rec.get("technical_stack") or []),
        "categories": "; ".join(rec.get("categories") or []),
        "visual_styles": "; ".join(rec.get("visual_styles") or []),
        "quality_score": rec.get("quality_score", 0),
        "quality_tier": rec.get("quality_tier") or "",
        "status": rec.get("status"),
        "last_verified_at": rec.get("last_verified_at") or "",
        "description": (rec.get("description") or "").replace("\n", " ")[:600],
    }


def _write_csv(path: Path, rows: list[dict], columns: list[str]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return len(rows)


def summary(store: ReferenceStore) -> dict:
    recs = [r for r in store.all() if r.get("status") != "rejected"]
    by_type: dict[str, int] = {}
    by_source: dict[str, int] = {}
    by_class: dict[str, int] = {}
    by_tier: dict[str, int] = {}
    by_status: dict[str, int] = {}
    for r in recs:
        by_type[r.get("reference_type", "website")] = by_type.get(r.get("reference_type", "website"), 0) + 1
        by_source[r.get("source_gallery")] = by_source.get(r.get("source_gallery"), 0) + 1
        by_class[r.get("3d_classification")] = by_class.get(r.get("3d_classification"), 0) + 1
        t = r.get("quality_tier") or "unscored"
        by_tier[t] = by_tier.get(t, 0) + 1
        by_status[r.get("status")] = by_status.get(r.get("status"), 0) + 1
    scored = [r for r in recs if r.get("quality_score")]
    return {
        "generated_at": _now(),
        "total": len(recs),
        "by_type": by_type,
        "by_source": by_source,
        "by_classification": by_class,
        "by_tier": by_tier,
        "by_status": by_status,
        "analyzed": len(scored),
        "avg_score": round(sum(r["quality_score"] for r in scored) / len(scored), 1) if scored else 0,
        "with_description": sum(1 for r in recs if r.get("description")),
        "unique_hosts": len({r.get("host") for r in recs}),
    }


def export_all(out_dir: str | Path | None = None) -> dict:
    out = Path(out_dir) if out_dir else paths.output_root() / "exports"
    out.mkdir(parents=True, exist_ok=True)
    store = ReferenceStore()
    recs = store.all()
    flat = [_flat(r) for r in recs]

    paths_written: dict[str, str] = {}

    p = out / "references.csv"
    _write_csv(p, flat, CSV_COLUMNS)
    paths_written["references.csv"] = str(p)

    p = out / "references.json"
    p.write_text(json.dumps(flat, indent=2, ensure_ascii=False), encoding="utf-8")
    paths_written["references.json"] = str(p)

    ranked = sorted(flat, key=lambda r: (r["quality_score"] or 0), reverse=True)[:100]
    p = out / "top-100.csv"
    _write_csv(p, ranked, CSV_COLUMNS)
    paths_written["top-100.csv"] = str(p)

    p = out / "top-100.json"
    p.write_text(json.dumps(ranked, indent=2, ensure_ascii=False), encoding="utf-8")
    paths_written["top-100.json"] = str(p)

    # patterns + resources
    pattern_rows = []
    for f in sorted(paths.PATTERNS_DIR.glob("*.jsonl")):
        for row in paths.read_jsonl(f):
            row = dict(row)
            row["_file"] = f.name
            pattern_rows.append(row)
    p = out / "patterns.json"
    p.write_text(json.dumps(pattern_rows, indent=2, ensure_ascii=False), encoding="utf-8")
    paths_written["patterns.json"] = str(p)

    from .assets import load_catalog
    cat = load_catalog()
    p = out / "resources.json"
    p.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")
    paths_written["resources.json"] = str(p)

    s = summary(store)
    s["patterns"] = len(pattern_rows)
    s["resources"] = len(cat.get("resources", []))
    p = out / "summary.json"
    p.write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
    paths_written["summary.json"] = str(p)
    return {"dir": str(out), "files": paths_written, "summary": s}
