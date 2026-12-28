"""MCP server over stdio (newline-delimited JSON-RPC 2.0, no dependencies).

Exposes the 3D UI/UX Pro Max engine as tools an MCP client (Claude Desktop,
Cursor, any agent runtime) can call:

    3d_asset_gate      what the brief is missing before design can start
    3d_plan            full plan + design-system documents on disk
    3d_search          BM25 over the 3D pattern knowledge base
    3d_references      search the website reference store
    3d_assets_search   search the licence-tagged asset catalog
    3d_assets_pull     download a CC0 asset into the project
    3d_slop_scan       scan generated code for placeholder 3D tells
    3d_read_guide      read SKILL.md / a reference doc

Run:  python -m engine.cli serve      (or `python scripts/3dpm.py serve`)
Wire: {"mcpServers": {"3d-uiux-pro-max": {"command": "python",
       "args": ["scripts/3dpm.py", "serve"]}}}
"""
from __future__ import annotations

import json
import sys
import traceback
from pathlib import Path

from . import paths

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "3d-uiux-pro-max", "version": "1.0.0"}

_GUIDE_DIRS = [paths.ROOT_DIR / "skill_template", paths.ROOT_DIR]


def _find_doc(name: str) -> Path | None:
    name = (name or "SKILL.md").replace("..", "").lstrip("/")
    candidates = [d / name for d in _GUIDE_DIRS]
    candidates += [d / "references" / name for d in _GUIDE_DIRS]
    for c in candidates:
        if c.exists() and c.is_file():
            return c
    return None


# ------------------------------- tools -------------------------------------

def _tool_schemas() -> list[dict]:
    return [
        {
            "name": "3d_asset_gate",
            "description": ("Check whether a 3D brief has the assets it needs. Call this "
                            "FIRST. Returns the missing slots and the questions to ask the "
                            "user. Never build a 3D scene while the gate is blocked."),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "assets": {"type": "array", "items": {"type": "string"},
                               "description": "file names or kinds the user supplied"},
                    "context": {"type": "string",
                                "description": "procedural-abstract | interactive-typography | "
                                               "automotive | architecture | product | portfolio",
                                "enum": ["procedural-abstract", "interactive-typography",
                                         "automotive", "architecture", "product", "portfolio",
                                         "generic"]},
                    "brief": {"type": "string"}},
                "required": ["assets"],
            },
        },
        {
            "name": "3d_plan",
            "description": ("Build a full 3D design plan (direction, scene, camera, lighting, "
                            "materials, motion, budget, references, anti-patterns) and write the "
                            "design-system documents. Returns status + paths."),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "brief": {"type": "string"},
                    "name": {"type": "string"},
                    "assets": {"type": "array", "items": {"type": "string"}},
                    "out": {"type": "string", "description": "output dir"},
                    "force": {"type": "boolean", "default": False},
                },
                "required": ["brief"],
            },
        },
        {
            "name": "3d_search",
            "description": ("Search the 3D knowledge base (patterns: style, scene, camera, "
                            "lighting, material, shader, motion, scroll, interaction, "
                            "typography, composition, environment, architecture, responsive-3d, "
                            "performance, accessibility, anti-pattern, implementation, product)."),
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string"},
                               "domain": {"type": "string"},
                               "top": {"type": "integer", "default": 5}},
                "required": ["query"],
            },
        },
        {
            "name": "3d_references",
            "description": ("Search the website reference store (real 3D sites, experiments and "
                            "community demos) by keyword, quality tier and type."),
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string"},
                               "top": {"type": "integer", "default": 8},
                               "tier": {"type": "string", "enum": ["S", "A", "B", "C"]},
                               "type": {"type": "string",
                                        "enum": ["website", "experiment", "community-demo", "studio"]},
                               "realtime": {"type": "boolean"}},
                "required": ["query"],
            },
        },
        {
            "name": "3d_assets_search",
            "description": ("Search the asset catalog: CC0/free HDRIs, models, textures, fonts, "
                            "video with licence and pull command."),
            "inputSchema": {
                "type": "object",
                "properties": {"query": {"type": "string"},
                               "category": {"type": "string",
                                            "enum": ["hdri", "model", "texture", "font", "image",
                                                     "video", "tool"]},
                               "top": {"type": "integer", "default": 5}},
                "required": ["query"],
            },
        },
        {
            "name": "3d_assets_pull",
            "description": ("Download an asset from the catalog into the project (Poly Haven, "
                            "ambientCG, Khronos samples). Records source + licence in the "
                            "manifest. Use dry_run to preview URLs."),
            "inputSchema": {
                "type": "object",
                "properties": {"resource_id": {"type": "string"},
                               "query": {"type": "string"},
                               "resolution": {"type": "string", "default": "1k"},
                               "out": {"type": "string", "default": "assets"},
                               "limit": {"type": "integer", "default": 1},
                               "dry_run": {"type": "boolean", "default": False}},
                "required": ["resource_id"],
            },
        },
        {
            "name": "3d_slop_scan",
            "description": ("Scan generated front-end code for AI-slop 3D tells (primitive hero, "
                            "moving shape backdrop, random particles, default material, purple "
                            "gradient, lorem ipsum). Returns score 0-100 and fixes."),
            "inputSchema": {
                "type": "object",
                "properties": {"path": {"type": "string"},
                               "assets_dir": {"type": "string"}},
                "required": ["path"],
            },
        },
        {
            "name": "3d_read_guide",
            "description": ("Read the skill guide or a reference document "
                            "(SKILL.md, anti-slop.md, asset-intake.md, scene-recipes.md, "
                            "camera-and-motion.md, lighting-and-materials.md, performance.md, "
                            "accessibility.md, stack-notes.md)."),
            "inputSchema": {
                "type": "object",
                "properties": {"name": {"type": "string", "default": "SKILL.md"}},
                "required": ["name"],
            },
        },
    ]


def _call_tool(name: str, args: dict) -> dict:
    if name == "3d_asset_gate":
        from .reasoning import asset_gate
        return asset_gate([{"path": a, "kind": a} for a in (args.get("assets") or [])],
                          context=args.get("context"), brief=args.get("brief"))

    if name == "3d_plan":
        from .reasoning import ReasoningEngine
        from .design_system import generate, slugify
        assets = [{"path": a, "kind": a} for a in (args.get("assets") or [])]
        plan = ReasoningEngine().plan(args["brief"], args.get("name"), assets=assets)
        slug = slugify(args.get("name") or args["brief"])
        out = args.get("out") or str(paths.output_root() / "design-system" / slug)
        written = generate(plan, out, slug=slug, assets=assets,
                           force=bool(args.get("force", False)))
        return {
            "status": plan["status"],
            "dir": written["_dir"],
            "files": [k for k in written if not k.startswith("_")],
            "asset_gate": plan["asset_gate"],
            "product_rule": plan.get("product_rule"),
            "patterns": {d: [i.get("id") for i in v] for d, v in plan["patterns"].items()},
            "conflicts": plan["conflicts"],
            "references": [{"host": r["host"], "url": r["url"], "score": r["quality_score"]}
                           for r in plan["reference_evidence"]],
            "anti_patterns": [a.get("id") for a in plan["anti_patterns"]],
        }

    if name == "3d_search":
        from .knowledge import KnowledgeBase
        kb = KnowledgeBase()
        dom = args.get("domain")
        rows = (kb.search_patterns(args["query"], dom, top_k=int(args.get("top", 5)))
                if dom else kb.search_all(args["query"], top_k=int(args.get("top", 5))))
        return {"results": rows, "abstained": kb.abstain(rows)}

    if name == "3d_references":
        from .reasoning import Search3D
        return {"results": Search3D().search_websites(
            args["query"], top_k=int(args.get("top", 8)), min_tier=args.get("tier"),
            require_realtime=bool(args.get("realtime", False)))}

    if name == "3d_assets_search":
        from . import assets as A
        return {"results": A.search_resources(args["query"], category=args.get("category"),
                                              top_k=int(args.get("top", 5)))}

    if name == "3d_assets_pull":
        from . import assets as A
        try:
            return {"pulled": A.pull(args["resource_id"], query=args.get("query", ""),
                                     resolution=args.get("resolution", "1k"),
                                     out_dir=args.get("out", "assets"),
                                     limit=int(args.get("limit", 1)),
                                     dry_run=bool(args.get("dry_run", False)))}
        except A.ManualPullRequired as e:
            return {"manual": True, "message": str(e),
                    "page": e.resource.get("page")}

    if name == "3d_slop_scan":
        from .slop import scan_path, asset_presence
        res = scan_path(args["path"])
        if args.get("assets_dir"):
            res["assets"] = asset_presence(args["assets_dir"])
        return res

    if name == "3d_read_guide":
        p = _find_doc(args.get("name", "SKILL.md"))
        if not p:
            return {"error": f"guide not found: {args.get('name')}"}
        return {"name": p.name, "path": str(p), "text": p.read_text(encoding="utf-8")}

    raise ValueError(f"unknown tool: {name}")


# ------------------------------- protocol ----------------------------------

def handle_message(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        }}
    if method in ("notifications/initialized", "initialized"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": _tool_schemas()}}
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            out = _call_tool(name, args)
            text = json.dumps(out, ensure_ascii=False, default=str)
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": text}],
                "isError": False,
            }}
        except Exception as exc:
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text",
                             "text": f"{type(exc).__name__}: {exc}"}],
                "isError": True,
            }}
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid,
            "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve(stdin=None, stdout=None) -> None:
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            resp = handle_message(msg)
        except Exception:
            resp = {"jsonrpc": "2.0", "id": msg.get("id"),
                    "error": {"code": -32603, "message": traceback.format_exc()[-500:]}}
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            stdout.flush()
