import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.reasoning import ReasoningEngine  # noqa: E402
from engine.design_system import generate, build_tokens, slugify  # noqa: E402


@pytest.fixture(scope="module")
def blocked_plan():
    return ReasoningEngine().plan("minimal editorial 3d product page for a chair")


@pytest.fixture(scope="module")
def ready_plan():
    assets = [{"kind": "model"}, {"kind": "image"}, {"kind": "hdri"},
              {"kind": "font"}, {"kind": "copy"}]
    return ReasoningEngine().plan("dark cinematic automotive launch, scroll, mobile",
                                  "Aurelia GT", assets=assets)


def test_generate_writes_full_document_set(tmp_path, ready_plan):
    out = generate(ready_plan, tmp_path, force=True)
    for name in ("MASTER.md", "SCENE_PLAN.md", "ASSETS.md", "MOTION.md",
                 "PERFORMANCE.md", "ANTI_SLOP.md", "tokens.css", "tokens.json"):
        assert (tmp_path / name).exists(), name
        assert (tmp_path / name).stat().st_size > 200
    assert out["_dir"] == str(tmp_path)


def test_master_states_blocked_status_and_questions(tmp_path, blocked_plan):
    generate(blocked_plan, tmp_path, force=True)
    md = (tmp_path / "MASTER.md").read_text()
    assert "BLOCKED" in md
    assert "Do you have a 3D model of the product?" in md
    assert "primitive" in md.lower()


def test_assets_doc_lists_missing_slots(tmp_path, blocked_plan):
    generate(blocked_plan, tmp_path, force=True)
    md = (tmp_path / "ASSETS.md").read_text()
    assert "MISSING" in md
    assert "resource pull" in md


def test_refuses_to_overwrite_without_force(tmp_path, ready_plan):
    generate(ready_plan, tmp_path, force=True)
    with pytest.raises(FileExistsError):
        generate(ready_plan, tmp_path)


def test_tokens_json_and_css_agree(tmp_path, ready_plan):
    generate(ready_plan, tmp_path, force=True)
    tokens = json.loads((tmp_path / "tokens.json").read_text())
    css = (tmp_path / "tokens.css").read_text()
    assert tokens["color"]["brand"]["bg"] in css
    assert "--scene-fov" in css
    assert "prefers-reduced-motion" in css
    assert tokens["meta"]["brand_palette_supplied"] is False


def test_palette_follows_direction(ready_plan):
    dark = build_tokens(ready_plan)
    light = build_tokens({"intent": {"directions": ["light", "minimal"]}})
    assert dark["color"]["brand"]["bg"] != light["color"]["brand"]["bg"]


def test_scene_plan_lists_every_section(ready_plan, tmp_path):
    generate(ready_plan, tmp_path, force=True)
    md = (tmp_path / "SCENE_PLAN.md").read_text()
    assert "### 1. hero" in md and "### 5." in md
    assert "Camera rig" in md


def test_anti_slop_doc_has_checklist(ready_plan, tmp_path):
    generate(ready_plan, tmp_path, force=True)
    md = (tmp_path / "ANTI_SLOP.md").read_text()
    assert "- [ ]" in md and "3dpm.py slop" in md


def test_slugify():
    assert slugify("Kestrel Ti — 2026 Launch!") == "kestrel-ti-2026-launch"
    assert slugify("") == "project"
