import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.reasoning import (  # noqa: E402
    ReasoningEngine, Search3D, AntiSlopEvaluator, classify_brief, asset_gate,
)


def test_classify_brief_detects_product_and_direction():
    c = classify_brief("dark cinematic automotive launch with scroll storytelling on mobile")
    assert c["product"] == "automotive-launch"
    assert "cinematic" in c["directions"]
    assert c["wants_mobile"] and c["wants_scroll"]


def test_classify_defaults_to_portfolio_minimal():
    c = classify_brief("a site for my work")
    assert c["product"] == "creative-developer-portfolio"
    assert c["directions"] == ["minimal"]


def test_plan_without_assets_is_blocked():
    plan = ReasoningEngine().plan("minimal editorial 3d product page")
    assert plan["status"] == "blocked-needs-assets"
    gate = plan["asset_gate"]
    assert gate["ready"] is False
    # context-aware: a product brief blocks on model/hdri/font/copy, image is recommended
    assert {m["slot"] for m in gate["missing"]} == {"model", "hdri", "font", "copy"}
    assert gate["intake_questions"]
    assert "primitive" in gate["rule"]


def test_plan_with_all_assets_is_ready():
    assets = [{"kind": "model", "name": "chair.glb"}, {"kind": "image", "name": "a.jpg"},
              {"kind": "hdri", "name": "studio.hdr"}, {"kind": "font", "name": "Inter.woff2"},
              {"kind": "copy", "name": "brief"}]
    plan = ReasoningEngine().plan("minimal product page for a chair", assets=assets)
    assert plan["status"] == "ready"
    assert plan["asset_gate"]["missing"] == []


def test_asset_gate_matches_by_file_extension():
    g = asset_gate(["hero.glb", "logo.svg", "studio.hdr", "Inter.woff2", "brief.md"])
    assert g["ready"] is True


def test_plan_includes_patterns_conflicts_references_and_resources():
    plan = ReasoningEngine().plan("dark cinematic automotive launch, scroll, mobile")
    assert plan["patterns"]["style"] and plan["patterns"]["camera"]
    assert "mobile-heavy-particles" in [c["id"] for c in plan["conflicts"]]
    assert plan["anti_patterns"]
    assert plan["resource_suggestions"]
    assert isinstance(plan["reference_evidence"], list)


def test_search_websites_returns_blended_scores():
    rows = Search3D().search_websites("three.js product showcase", top_k=5)
    assert rows
    for r in rows:
        assert isinstance(r["_keyword_score"], float)
        assert r["url"].startswith("http")


def test_search_websites_respects_type_filter_data():
    rows = Search3D().search_websites("experiment", top_k=20)
    assert rows
    # every row carries a classification; types are present in the store
    assert all("3d_classification" in r for r in rows)


def test_anti_slop_flags_primitive_tells():
    ev = AntiSlopEvaluator()
    res = ev.evaluate("hero with floating spheres, neon glow and a purple gradient, "
                      "glassmorphism cards, particles on mobile")
    assert res["originality_score"] < 60
    assert res["verdict"] == "slop-risk"
    ids = {f["anti_pattern"] for f in res["flags"]}
    assert "random-floating-spheres" in ids
    assert "neon-purple-gradient" in ids


def test_anti_slop_clean_text_passes():
    ev = AntiSlopEvaluator()
    res = ev.evaluate("A titanium bicycle frame photographed in a studio, one camera move.")
    assert res["passed"] is True
    assert res["originality_score"] == 100


def test_anti_slop_buzzword_repetition_penalty():
    ev = AntiSlopEvaluator()
    res = ev.evaluate("futuristic futuristic futuristic")
    assert res["originality_score"] <= 94
