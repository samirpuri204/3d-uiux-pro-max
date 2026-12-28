"""P1: context-aware asset gate."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.gate import classify_context, evaluate_assets, REQUIRED, NA, RECOMMENDED
from engine.reasoning import asset_gate  # noqa: E402


def test_procedural_does_not_require_model_or_hdri():
    g = evaluate_assets(["shader.glsl", "Inter.woff2", "brief.md"], "procedural-abstract")
    levels = {s["slot"]: s["level"] for s in g["slots"]}
    assert levels["model"] == NA and levels["hdri"] != REQUIRED
    assert g["ready"] is True


def test_procedural_without_technique_is_blocked():
    g = evaluate_assets(["Inter.woff2", "brief.md"], "procedural-abstract")
    assert g["ready"] is False
    assert {m["slot"] for m in g["missing"]} == {"technique"}


def test_typography_context():
    g = evaluate_assets(["Inter.woff2", "brief.md", "extrusion-code.js"], "interactive-typography")
    levels = {s["slot"]: s["level"] for s in g["slots"]}
    assert levels["model"] == NA
    assert g["ready"] is True


def test_automotive_still_requires_model_and_hdri():
    g = evaluate_assets(["car.glb", "Inter.woff2", "brief.md"], "automotive")
    assert g["ready"] is False
    assert {m["slot"] for m in g["missing"]} == {"hdri"}


def test_placeholder_primitives_are_rejected_not_counted():
    g = evaluate_assets(["torus.glb", "Inter.woff2", "brief.md", "studio.hdr"], "automotive")
    assert g["ready"] is False
    assert {m["slot"] for m in g["missing"]} == {"model"}
    assert any("torus" in r["asset"] for r in g["rejected"])
    assert not any(s["slot"] == "model" and s["satisfied"] for s in g["slots"])


def test_recommended_missing_is_a_warning_only():
    g = evaluate_assets(["Inter.woff2", "brief.md"], "portfolio")
    assert g["ready"] is False  # image is required in portfolio
    g2 = evaluate_assets(["Inter.woff2", "brief.md", "shot.webp"], "portfolio")
    assert g2["ready"] is True
    assert any(m["slot"] == "model" for m in g2["missing_recommended"])


def test_context_classification_from_brief():
    assert classify_context("procedural audio reactive shader study") == "procedural-abstract"
    assert classify_context("automotive launch page") == "automotive"
    assert classify_context("3d product page for a phone") == "product"
    assert classify_context("something else entirely") == "generic"


def test_gate_wrapper_uses_brief():
    g = asset_gate([], brief="generative shader art piece")
    assert g["context"] == "procedural-abstract"
    assert {m["slot"] for m in g["missing"]} == {"font", "copy", "technique"}
