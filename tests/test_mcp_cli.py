import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import mcp_server, cli, exports, dashboard, skillgen  # noqa: E402
from engine.store import ReferenceStore  # noqa: E402


# ------------------------------- MCP ---------------------------------------

def test_mcp_initialize():
    r = mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert r["result"]["protocolVersion"]
    assert "tools" in r["result"]["capabilities"]
    assert r["result"]["serverInfo"]["name"] == "3d-uiux-pro-max"


def test_mcp_tools_list():
    r = mcp_server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = {t["name"] for t in r["result"]["tools"]}
    assert {"3d_asset_gate", "3d_plan", "3d_search", "3d_references",
            "3d_assets_search", "3d_assets_pull", "3d_slop_scan",
            "3d_read_guide"} <= names
    for t in r["result"]["tools"]:
        assert t["description"] and t["inputSchema"]["type"] == "object"


def test_mcp_call_asset_gate():
    r = mcp_server.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                                   "params": {"name": "3d_asset_gate",
                                              "arguments": {"assets": []}}})
    payload = json.loads(r["result"]["content"][0]["text"])
    assert payload["ready"] is False
    assert {m["slot"] for m in payload["missing"]} == {"font", "copy"}
    assert any(s_["slot"] == "model" and s_["level"] == "recommended"
               for s_ in payload["slots"])


def test_mcp_call_search():
    r = mcp_server.handle_message({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                                   "params": {"name": "3d_search",
                                              "arguments": {"query": "scroll camera",
                                                            "domain": "camera"}}})
    payload = json.loads(r["result"]["content"][0]["text"])
    assert payload["results"]


def test_mcp_call_unknown_tool_is_error():
    r = mcp_server.handle_message({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                                   "params": {"name": "nope", "arguments": {}}})
    assert r["result"]["isError"] is True


def test_mcp_unknown_method():
    r = mcp_server.handle_message({"jsonrpc": "2.0", "id": 6, "method": "bogus"})
    assert r["error"]["code"] == -32601


def test_mcp_stdio_roundtrip():
    stdin = io.StringIO(json.dumps({"jsonrpc": "2.0", "id": 7, "method": "ping"}) + "\n")
    stdout = io.StringIO()
    mcp_server.serve(stdin, stdout)
    assert json.loads(stdout.getvalue())["id"] == 7


def test_mcp_read_guide():
    r = mcp_server.handle_message({"jsonrpc": "2.0", "id": 8, "method": "tools/call",
                                   "params": {"name": "3d_read_guide",
                                              "arguments": {"name": "anti-slop.md"}}})
    payload = json.loads(r["result"]["content"][0]["text"])
    assert "Primitive hero" in payload["text"]


# ------------------------------ exports ------------------------------------

def test_export_all(tmp_path):
    r = exports.export_all(tmp_path)
    for f in ("references.csv", "references.json", "top-100.csv", "top-100.json",
              "patterns.json", "resources.json", "summary.json"):
        assert (tmp_path / f).exists(), f
    rows = json.loads((tmp_path / "top-100.json").read_text())
    assert len(rows) <= 100
    header = (tmp_path / "references.csv").read_text().splitlines()[0]
    assert header.startswith("id,title,url,host,reference_type")
    s = json.loads((tmp_path / "summary.json").read_text())
    recs = ReferenceStore().all()
    assert s["total"] == len(recs)
    assert s["active"] == sum(1 for r in recs if r.get("status") not in {"rejected", "permanently-unavailable"})
    assert s["active"] >= 1000


def test_dashboard_build(tmp_path):
    p = dashboard.build(tmp_path / "index.html")
    html = Path(p).read_text()
    assert "3D UI/UX Pro Max" in html
    assert "procedural-primitive-hero" in html
    assert len(html) > 50_000


# ------------------------------ skillgen -----------------------------------

def test_skill_package_and_zip(tmp_path):
    r = skillgen.build(tmp_path)
    pkg = Path(r["dir"])
    assert (pkg / "SKILL.md").exists()
    assert (pkg / "scripts" / "3dpm.py").exists()
    assert (pkg / "scripts" / "engine" / "cli.py").exists()
    assert (pkg / "scripts" / "data" / "patterns" / "anti_patterns.jsonl").exists()
    assert (pkg / "scripts" / "data" / "websites" / "references.jsonl").exists()
    assert not list(pkg.rglob("__pycache__"))
    with zipfile.ZipFile(r["zip"]) as zf:
        names = zf.namelist()
        assert "3d-uiux-pro-max/SKILL.md" in names
        assert "3d-uiux-pro-max/scripts/3dpm.py" in names
        assert any(n.endswith("references/anti-slop.md") for n in names)


def test_skill_md_contains_asset_rule():
    text = (Path(__file__).resolve().parents[1] / "skill_template" / "SKILL.md").read_text()
    assert "asset gate" in text.lower()
    assert "TorusKnotGeometry" in text
    assert "3dpm.py plan" in text


# -------------------------------- CLI --------------------------------------

def test_cli_gate_blocked_exit_code():
    assert cli.main(["gate", "--assets"]) == 2


def test_cli_search_ok():
    assert cli.main(["search", "scroll camera", "--domain", "camera", "--json"]) == 0


def test_cli_stats_json():
    assert cli.main(["stats"]) == 0


def test_cli_plan_writes(tmp_path, capsys):
    rc = cli.main(["plan", "minimal 3d product page", "--name", "Test", "--out",
                   str(tmp_path / "ds")])
    assert rc == 0
    assert (tmp_path / "ds" / "MASTER.md").exists()


def test_cli_intake_message(capsys):
    assert cli.main(["intake", "--name", "X"]) == 0
    out = capsys.readouterr().out
    assert "Can you upload" in out and "3D model" in out


def test_cli_slop_exit_codes(tmp_path):
    (tmp_path / "a.js").write_text("new THREE.TorusKnotGeometry(1,1,1,1)")
    assert cli.main(["slop", str(tmp_path)]) == 1
    (tmp_path / "a.js").write_text("const x = 1;")
    assert cli.main(["slop", str(tmp_path)]) == 0
