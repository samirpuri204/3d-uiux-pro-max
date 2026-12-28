import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.cluster import cluster, observations, write_clusters  # noqa: E402


def rec(i, scene="real-time-webgl", camera=None, cats=(), score=50, status="analyzed"):
    return {"id": f"r{i}", "host": f"h{i}.test", "canonical_url": f"https://h{i}.test/",
            "status": status, "categories": list(cats), "quality_score": score,
            "technical_confidence": "probable",
            "design_dna": {"scene_architecture": {"scene_type": scene},
                           "camera_system": {"type": camera},
                           "lighting": {"lighting_model": None},
                           "materials": {"observed_appearance": None},
                           "visual_identity": {"visual_style": None}}}


def test_observations_skip_null_and_unknown():
    obs = observations(rec(1, camera="unknown (not observable)"))
    assert ("scene", "real-time-webgl") in obs
    assert not any(dom == "camera" for dom, _ in obs)


def test_cluster_requires_min_support():
    recs = [rec(i) for i in range(3)] + [rec(9, scene="video-3d")]
    cs = cluster(recs, min_support=3)
    assert len(cs) == 1 and cs[0]["support"] == 3
    assert cs[0]["observation"] == "real-time-webgl"


def test_cluster_keeps_evidence_and_provenance():
    recs = [rec(i, camera="orbit", score=40 + i) for i in range(4)]
    cs = cluster(recs, min_support=2)
    cam = next(c for c in cs if c["domain"] == "camera")
    assert cam["support"] == 4
    assert len(cam["evidence"]) == 4
    assert cam["evidence"][0]["quality_score"] == 43      # ordered by quality
    assert "no interpretation" in cam["provenance"]
    assert cam["mean_quality"] == 41.5


def test_pending_records_are_not_clustered():
    recs = [rec(i, status="pending") for i in range(4)]
    assert cluster(recs, min_support=2) == []


def test_write_clusters(tmp_path):
    out = tmp_path / "patterns.json"
    res = write_clusters([rec(i) for i in range(3)], out, min_support=3)
    assert res["clusters"] == 1 and out.exists()
