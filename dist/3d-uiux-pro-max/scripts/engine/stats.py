"""One authoritative statistics function for the reference store.

Every consumer (CLI `stats`, exports, dashboard, reports, tests) must call
``compute()``. Previous reports disagreed because three different places
counted three different things: status counts, tier counts and "has a score"
counts. Here each number has exactly one definition, and the invariants are
asserted in ``tests/test_stats.py``.

Definitions
-----------
active      status not in {"rejected", "permanently-unavailable"}
pending     status in {"discovered", "pending", "queued", "inspecting"}
inspected   status in {"analyzed", "scored", "curated", "needs-review"}
            (a browser teardown exists for this record)
scored      quality_score > 0  (independent of status; a rejected record may
            still carry the score it had before rejection, but it is excluded
            from every active aggregate)
high_quality tier in {"S", "A"}
"""
from __future__ import annotations

from collections import Counter
from typing import Iterable

PENDING_STATUSES = {"discovered", "pending", "queued", "inspecting"}
INSPECTED_STATUSES = {"analyzed", "scored", "curated", "needs-review"}
EXCLUDED_FROM_ACTIVE = {"rejected", "permanently-unavailable"}

REFERENCE_TYPES = ("website", "community-demo", "experiment",
                   "product-showcase", "component-example", "tutorial")


def is_active(rec: dict) -> bool:
    return rec.get("status") not in EXCLUDED_FROM_ACTIVE


def compute(records: Iterable[dict]) -> dict:
    """Compute the canonical statistics block from raw records."""
    recs = list(records)
    active = [r for r in recs if is_active(r)]

    by_status = Counter(r.get("status") or "unknown" for r in recs)
    by_type_active = Counter(r.get("reference_type", "website") for r in active)
    by_type_all = Counter(r.get("reference_type", "website") for r in recs)
    by_class = Counter(r.get("3d_classification") or "unknown" for r in active)

    scored = [r for r in active if (r.get("quality_score") or 0) > 0]
    inspected = [r for r in active if r.get("status") in INSPECTED_STATUSES]
    pending = [r for r in active if r.get("status") in PENDING_STATUSES]

    tiers = Counter(r.get("quality_tier") or "untiered" for r in scored)
    keys = [r.get("canonical_key") for r in recs]

    stats = {
        "generated_from": "engine.stats.compute",
        "total": len(recs),
        "active": len(active),
        "by_status": dict(by_status),
        "by_type": dict(by_type_active),
        "by_type_all": dict(by_type_all),
        "by_classification": dict(by_class),
        "unique_canonical_urls": len(set(keys)),
        "duplicate_records": len(recs) - len(set(keys)),
        "unique_hosts": len({r.get("host") for r in active}),
        "websites": by_type_active.get("website", 0),
        "community_demos": by_type_active.get("community-demo", 0),
        "experiments": by_type_active.get("experiment", 0),
        "product_showcases": by_type_active.get("product-showcase", 0),
        "component_examples": by_type_active.get("component-example", 0),
        "tutorials": by_type_active.get("tutorial", 0),
        "pending": len(pending),
        "inspected": len(inspected),
        "scored": len(scored),
        "unscored": len(active) - len(scored),
        "high_quality": sum(1 for r in scored if r.get("quality_tier") in {"S", "A"}),
        "failed": sum(v for k, v in by_status.items() if k in {"failed", "temporarily-unavailable"}),
        "rejected": by_status.get("rejected", 0),
        "needs_review": by_status.get("needs-review", 0),
        "with_description": sum(1 for r in active if r.get("description")),
        "avg_score": round(sum(r["quality_score"] for r in scored) / len(scored), 1) if scored else 0,
        "by_tier": dict(tiers),
    }
    # Invariant: every active record is either pending or inspected or in a
    # terminal state that is not counted here.
    stats["_invariant_ok"] = (
        stats["total"] == len(recs)
        and stats["websites"] + stats["community_demos"] + stats["experiments"]
        + stats["product_showcases"] + stats["component_examples"]
        + stats["tutorials"] == stats["active"]
    )
    return stats


def assert_consistent(stats: dict) -> None:
    """Raise AssertionError when the statistics block breaks an invariant."""
    if not stats.get("_invariant_ok", False):
        raise AssertionError(f"inconsistent stats: {stats}")
