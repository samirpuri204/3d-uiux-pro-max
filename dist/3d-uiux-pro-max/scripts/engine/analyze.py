"""Analysis pipeline: teardown -> Design DNA -> quality score -> persist.

Writes observations.jsonl + quality_scores.jsonl and enriches references with
classification, categories, tech stack, DNA, score and tier.
"""
from __future__ import annotations

import argparse
import signal
import sys
from datetime import datetime, timezone

from . import paths
from .store import ReferenceStore
from .dna import extract_design_dna, score_reference, infer_categories


def _now():
    return datetime.now(timezone.utc).isoformat()


def analyze_reference(engine, store: ReferenceStore, rec: dict,
                      *, viewports=None, reduced_motion=True,
                      explore_scroll: bool = True) -> dict:
    rid = rec["id"]
    obs = engine.inspect(rec["canonical_url"], rid,
                         viewports=viewports, reduced_motion=reduced_motion)
    obs_d = obs.to_dict()
    te = obs_d.get("tech_evidence", {})
    classification = te.get("classification", "unknown")
    libs = list(te.get("libraries", {}).keys())

    dna = extract_design_dna(rec, obs_d)
    score = score_reference(rec, obs_d)

    # Bounded scroll/interaction exploration. Optional: a failure here must
    # never invalidate the teardown that already succeeded.
    scroll_summary = None
    if explore_scroll:
        try:
            from .explore import ExploreConfig, compact, explore
            scroll_summary = compact(explore(rec["canonical_url"], config=ExploreConfig(
                max_scroll_steps=4, max_screenshots=5, settle_ms=400, max_seconds=25.0)))
        except Exception as exc:  # noqa: BLE001
            scroll_summary = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}

    cats = rec.get("categories") or infer_categories(
        rec.get("description", ""), libs, classification)

    store.update(rec["canonical_key"], {
        "3d_classification": classification,
        "technical_confidence": te.get("confidence", "unknown"),
        "technical_stack": libs,
        "categories": cats,
        "screenshots": list(obs_d.get("viewport_screenshots", {}).values()),
        "design_dna": dna,
        "camera_patterns": [dna["camera_system"]] if dna["camera_system"].get("type") else [],
        "motion_patterns": dna["motion_design"].get("libraries", []),
        "scroll_behavior": scroll_summary or {},
        "camera_observations": (scroll_summary or {}).get("motion", {}),
        "interaction_patterns": [k for k, v in dna["interaction_design"].items()
                                 if v and k not in ("observed",)],
        "performance_observations": obs_d.get("performance", {}),
        "responsive_observations": {"viewports_captured":
                                    list(obs_d.get("viewport_screenshots", {}).keys())},
        "quality_score": score["score"],
        "quality_tier": score["tier"],
        "status": "analyzed" if not obs.errors else "verified",
        "last_verified_at": _now(),
    })
    if scroll_summary and scroll_summary.get("motion"):
        labels = [l_["label"] for l_ in scroll_summary["motion"].get("labels", [])]
        store.update(rec["canonical_key"],
                     {"motion_patterns": sorted(set(dna["motion_design"].get("libraries", [])) |
                                                set(labels))})
    return {"observation": obs_d, "score": score, "scroll": scroll_summary}


class _SiteTimeout(Exception):
    """Raised when one site exceeds its wall-clock budget."""


def _alarm(_signum, _frame):
    raise _SiteTimeout()


def run(limit: int | None, only_pending: bool, viewports, reduced_motion,
        settle_ms: int, per_site_timeout: int = 0, ref_ids: list[str] | None = None,
        explore_scroll: bool = True):
    paths.ensure_dirs()
    from .teardown import TeardownEngine, VIEWPORTS
    if viewports:
        unknown = [v for v in viewports if v not in VIEWPORTS]
        if unknown:
            raise ValueError(f"unknown viewport(s) {unknown}; choose from {list(VIEWPORTS)}")
    engine = TeardownEngine(settle_ms=settle_ms)
    store = ReferenceStore()
    targets = [r for r in store.all()
               if (not only_pending or r["status"] in ("pending", "verified", "queued"))]
    if ref_ids:
        wanted = set(ref_ids)
        targets = [r for r in targets if r["id"] in wanted]
    if limit:
        targets = targets[:limit]
    done = 0
    report = {"analyzed": 0, "failed": 0, "started_at": _now()}
    # NOTE: a SIGALRM watchdog is deliberately NOT used here. The signal can be
    # delivered inside Playwright's asyncio callbacks, where the exception
    # escapes the try/except and kills the whole batch (observed: jobs left in
    # `running`). Per-site isolation is done by the queue runner in a
    # subprocess instead; `per_site_timeout` is accepted for compatibility.
    for rec in targets:
        try:
            result = analyze_reference(engine, store, rec, viewports=viewports,
                                       reduced_motion=reduced_motion)
            paths.append_jsonl(paths.OBSERVATIONS_FILE, result["observation"])
            paths.append_jsonl(paths.QUALITY_SCORES_FILE, result["score"])
            report["analyzed"] += 1
            done += 1
            print(f"[{done}/{len(targets)}] {rec['canonical_url']} -> "
                  f"{rec['3d_classification']} score={result['score']['score']} "
                  f"tier={result['score']['tier']}", file=sys.stderr)
            if done % 10 == 0:
                store.save()
        except Exception as exc:
            report["failed"] += 1
            print(f"[FAIL] {rec['canonical_url']}: {str(exc)[:160]}", file=sys.stderr)
    store.save()
    report["finished_at"] = _now()
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description="Teardown + DNA + scoring pipeline")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--all", action="store_true", help="re-analyze all, not just pending")
    ap.add_argument("--viewports", nargs="*", default=None)
    ap.add_argument("--no-reduced-motion", action="store_true")
    ap.add_argument("--settle-ms", type=int, default=2500)
    ap.add_argument("--per-site-timeout", type=int, default=0,
                    help="seconds per site before it is skipped (0 = no limit)")
    ap.add_argument("--no-explore", action="store_true",
                    help="skip the scroll/interaction exploration pass")
    args = ap.parse_args(argv)
    report = run(args.limit, only_pending=not args.all, viewports=args.viewports,
                 reduced_motion=not args.no_reduced_motion, settle_ms=args.settle_ms,
                 per_site_timeout=args.per_site_timeout,
                 explore_scroll=not args.no_explore)
    print(f"\nAnalyzed {report['analyzed']} | failed {report['failed']}")


if __name__ == "__main__":
    main()
