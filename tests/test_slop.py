import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.slop import scan_text, scan_path, asset_presence  # noqa: E402


def test_detects_primitive_hero():
    f = scan_text("const g = new THREE.TorusKnotGeometry(1, 0.4, 200, 32)")
    assert any(x.rule == "primitive-hero" and x.severity == "high" for x in f)


def test_detects_random_particles():
    code = "positions[i] = Math.random() * 2 - 1"
    assert any(x.rule == "random-particles" for x in scan_text(code))


def test_detects_lorem_and_purple():
    f = scan_text("<p>Lorem ipsum dolor sit amet</p><div class='from-purple-500 to-pink-500'>")
    rules = {x.rule for x in f}
    assert "lorem-ipsum" in rules and "neon-purple-gradient" in rules


def test_detects_normal_material_and_autorotate():
    f = scan_text("new THREE.MeshNormalMaterial()\ncontrols.autoRotate = true")
    assert {"normal-material", "autorotate-orbit"} <= {x.rule for x in f}


def test_clean_scene_scores_100():
    code = """
    const gltf = await loader.loadAsync('/assets/models/product.glb');
    scene.environment = hdr;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    group.rotation.y += (target - group.rotation.y) * 0.08;
    """
    res = scan_path_text(code)
    assert res["score"] == 100 and res["verdict"] == "clean" and res["passed"]


def scan_path_text(code):
    """Helper: score a single string as if it were one file."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "scene.js"
        p.write_text(code)
        return scan_path(d)


def test_scan_path_ignores_node_modules(tmp_path):
    (tmp_path / "node_modules" / "pkg").mkdir(parents=True)
    (tmp_path / "node_modules" / "pkg" / "index.js").write_text(
        "new THREE.TorusKnotGeometry(1,1,1,1)")
    (tmp_path / "app.js").write_text("const a = 1;")
    res = scan_path(tmp_path)
    assert res["files_scanned"] == 1
    assert res["score"] == 100


def test_scan_path_reports_slop_risk(tmp_path):
    (tmp_path / "hero.js").write_text(
        "new THREE.IcosahedronGeometry(1)\nnew THREE.MeshNormalMaterial()\n"
        "new THREE.TorusKnotGeometry(1,1,1,1)\n'Lorem ipsum'\n")
    res = scan_path(tmp_path)
    assert res["verdict"] == "slop-risk"
    assert res["passed"] is False
    assert res["by_rule"]["primitive-hero"] == 2


def test_asset_presence(tmp_path):
    assert asset_presence(tmp_path)["has_assets"] is False
    (tmp_path / "product.glb").write_bytes(b"x")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "junk.glb").write_bytes(b"x")
    res = asset_presence(tmp_path)
    assert res["count"] == 1 and res["assets"] == ["product.glb"]


def test_procedural_shader_context_downgrades_geometry_finding(tmp_path):
    (tmp_path / "art.js").write_text(
        "const m = new THREE.ShaderMaterial({fragmentShader: glsl});\n"
        "new THREE.IcosahedronGeometry(1);")
    res = scan_path(tmp_path)
    assert all(f["severity"] != "high" for f in res["findings"] if f["rule"] == "primitive-hero")


def test_debug_material_still_high_in_procedural_file(tmp_path):
    (tmp_path / "art.js").write_text(
        "const m = new THREE.ShaderMaterial({fragmentShader: glsl});\n"
        "new THREE.MeshNormalMaterial();")
    res = scan_path(tmp_path)
    assert res["passed"] is False


def test_combination_of_tells_is_escalated(tmp_path):
    (tmp_path / "hero.js").write_text(
        "new THREE.SphereGeometry(1)\nwireframe:true\nfrom-purple-500\n")
    res = scan_path(tmp_path)
    assert any(f["rule"] == "generic-composition" and f["severity"] == "high"
               for f in res["findings"])
