"""Ingestion pipeline: run discovery adapters -> dedupe -> references.jsonl.

Records import history (Part 6 sources/import_history.jsonl) and keeps a
source registry. Honest counting: aggregator/self links and unsafe URLs are
rejected and reported, never counted as references.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone

from . import paths
from .store import ReferenceStore, now_iso
from .discovery import (mesh3d, threejsai, generic_outbound, curated_studios,
                        mesh3d_experiments, threejs_community)


def _run_adapter(name: str, limit, resolve: bool):
    if name == "mesh3d":
        yield from mesh3d.discover(limit=limit, resolve=resolve)
    elif name == "mesh3d_experiments":
        yield from mesh3d_experiments.discover(limit=limit, resolve=resolve)
    elif name == "threejs_community":
        yield from threejs_community.discover(limit=limit, resolve=resolve)
    elif name == "threejsai":
        yield from threejsai.discover(limit=limit, resolve=resolve)
    elif name == "curated_studios":
        yield from curated_studios.discover(limit=limit)
    elif name in generic_outbound.LISTINGS:
        yield from generic_outbound.discover(name, limit=limit, resolve=resolve)
    else:
        raise ValueError(f"unknown adapter: {name}")


ALL_ADAPTERS = ["mesh3d", "mesh3d_experiments", "threejs_community", "threejsai",
                "threejsresources", "godly", "savedesign", "motion3d",
                "webmotion3d", "curated_studios"]


def ingest(adapters: list[str], limit_per: int | None, resolve: bool) -> dict:
    paths.ensure_dirs()
    store = ReferenceStore()
    report = {"started_at": now_iso(), "adapters": {}, "added": 0,
              "duplicate": 0, "rejected_aggregator": 0, "rejected_unsafe": 0,
              "discovered": 0}
    for name in adapters:
        counts = {"discovered": 0, "added": 0, "duplicate": 0,
                  "rejected_aggregator": 0, "rejected_unsafe": 0}
        try:
            for res in _run_adapter(name, limit_per, resolve):
                counts["discovered"] += 1
                report["discovered"] += 1
                d = res.to_ingest()
                status, added = store.add(
                    d["title"], d["url"], d["source_gallery"],
                    description=d.get("description"),
                    project_creator=d.get("creator"),
                    categories=d.get("categories") or [],
                    listing_url=d.get("listing_url"),
                    reference_type=d.get("reference_type") or "website",
                )
                if status == "added":
                    counts["added"] += 1; report["added"] += 1
                elif status == "duplicate":
                    counts["duplicate"] += 1; report["duplicate"] += 1
                elif status == "rejected-aggregator":
                    counts["rejected_aggregator"] += 1
                    report["rejected_aggregator"] += 1
                elif status == "rejected-unsafe":
                    counts["rejected_unsafe"] += 1
                    report["rejected_unsafe"] += 1
        except Exception as exc:  # adapter network failure shouldn't abort all
            counts["error"] = str(exc)
        report["adapters"][name] = counts
        print(f"[{name}] {counts}", file=sys.stderr)
    store.save()
    report["finished_at"] = now_iso()
    report["total_references"] = len(store)
    paths.append_jsonl(paths.IMPORT_HISTORY_FILE, report)
    _update_source_registry(report)
    return report


def _update_source_registry(report: dict) -> None:
    reg = paths.read_json(paths.SOURCE_REGISTRY_FILE, default={"sources": {}})
    for name, counts in report["adapters"].items():
        entry = reg["sources"].setdefault(name, {})
        entry["last_run"] = report["finished_at"]
        entry["last_added"] = counts.get("added", 0)
        entry["cumulative_discovered"] = (
            entry.get("cumulative_discovered", 0) + counts.get("discovered", 0))
    reg["updated_at"] = report["finished_at"]
    paths.write_json(paths.SOURCE_REGISTRY_FILE, reg)


def main(argv=None):
    ap = argparse.ArgumentParser(description="3D website ingestion pipeline")
    ap.add_argument("--adapters", nargs="*", default=ALL_ADAPTERS,
                    help="adapter names to run")
    ap.add_argument("--limit-per", type=int, default=None,
                    help="max discovered items per adapter")
    ap.add_argument("--no-resolve", action="store_true",
                    help="skip DNS resolution SSRF re-check (offline tests only)")
    args = ap.parse_args(argv)
    report = ingest(args.adapters, args.limit_per, resolve=not args.no_resolve)
    print(f"\nTOTAL references now: {report['total_references']}")
    print(f"Added {report['added']} | dup {report['duplicate']} | "
          f"rej-agg {report['rejected_aggregator']} | "
          f"rej-unsafe {report['rejected_unsafe']}")


if __name__ == "__main__":
    main()
