import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import assets as A  # noqa: E402


def test_catalog_loads_and_is_complete():
    cat = A.load_catalog()
    rows = cat["resources"]
    assert len(rows) >= 15
    for r in rows:
        assert r["id"] and r["name"] and r["category"] and r["license"]
        assert r["page"].startswith("http")
        assert r["category"] in cat["categories"]


def test_policy_has_asset_first_bans():
    pol = A.policy()
    assert pol["asset_first"] is True
    ids = {b["id"] for b in pol["hard_bans"]}
    assert {"procedural-primitive-hero", "moving-shape-backdrop",
            "random-particle-cloud", "placeholder-lorem"} <= ids
    for b in pol["hard_bans"]:
        assert b["rule"] and b["why"] and b["instead"]
    assert len(A.intake_questions()) >= 5


def test_resources_were_verified():
    rows = A.list_resources()
    assert sum(1 for r in rows if r.get("verified")) >= 15
    for r in rows:
        if r.get("verified"):
            assert r["http_status"]


def test_search_resources_ranks_hdri_first():
    rows = A.search_resources("studio hdri environment lighting")
    assert rows
    assert rows[0]["category"] == "hdri"


def test_search_resources_category_filter():
    rows = A.search_resources("model", category="model")
    assert rows and all(r["category"] == "model" for r in rows)


def test_pull_downloads_and_records_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "_http_get", lambda url, **kw: b"FAKEGLB")
    monkeypatch.setattr(A, "_record_manifest", lambda e: A.__dict__.setdefault("_test_manifest", []).append(e))
    out = A.pull("modelviewer-shared-assets", out_dir=tmp_path, dry_run=False)
    assert out and out[0]["bytes"] == 7
    assert (tmp_path / "Astronaut.glb").read_bytes() == b"FAKEGLB"


def test_pull_dry_run_does_not_write(tmp_path):
    res = A.pull("modelviewer-shared-assets", out_dir=tmp_path, dry_run=True)
    assert res[0]["url"].endswith("Astronaut.glb")
    assert not list(tmp_path.iterdir())


def test_pull_manual_provider_raises(tmp_path):
    with pytest.raises(A.ManualPullRequired) as e:
        A.pull("sketchfab", out_dir=tmp_path)
    assert "sketchfab.com" in str(e.value)


def test_pull_unknown_resource(tmp_path):
    with pytest.raises(KeyError):
        A.pull("nope", out_dir=tmp_path)


def test_stats_reports_counts():
    s = A.stats()
    assert s["resources"] >= 15 and s["verified"] >= 15
    assert s["bans"] >= 4
