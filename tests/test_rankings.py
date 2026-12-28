import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.rankings import compute  # noqa: E402


def rec(i, score, cats=(), style=(), cls="real-time-webgl", status="analyzed", rtype="website"):
    return {"id": f"r{i}", "host": f"h{i}.test", "canonical_url": f"https://h{i}.test/",
            "status": status, "quality_score": score, "quality_tier": "B" if score > 65 else "C",
            "categories": list(cats), "visual_styles": list(style), "3d_classification": cls,
            "reference_type": rtype}


def test_unscored_and_rejected_are_excluded():
    recs = [rec(1, 80), rec(2, 0), rec(3, 90, status="rejected"), rec(4, 0, status="pending")]
    r = compute(recs)
    assert r["scored_pool"] == 1
    assert [e["id"] for e in r["overall"]] == ["r1"]


def test_overall_is_ordered_by_score():
    recs = [rec(1, 70), rec(2, 90), rec(3, 80)]
    r = compute(recs)
    assert [e["score"] for e in r["overall"]] == [90, 80, 70]


def test_boards_group_by_category_style_and_classification():
    recs = [rec(1, 80, cats=["interactive-webgl"], style=["dark"]),
            rec(2, 70, cats=["interactive-webgl"]),
            rec(3, 60, cats=["other-3d"])]
    r = compute(recs)
    assert len(r["by_category"]["interactive-webgl"]) == 2
    assert r["by_category"]["interactive-webgl"][0]["id"] == "r1"
    assert r["by_style"]["dark"][0]["id"] == "r1"
    assert r["by_classification"]["real-time-webgl"][0]["id"] == "r1"
    assert r["by_type"]["website"][0]["id"] == "r1"
