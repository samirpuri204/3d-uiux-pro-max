"""Build the distributable agent skill (folder + zip).

Output:
    dist/3d-uiux-pro-max/
        SKILL.md  LICENSE  NOTICE  VERSION  README.md
        references/*.md  examples/*.md
        scripts/3dpm.py
        scripts/engine/...        (copy of the engine package)
        scripts/data/...          (patterns, resources, references)
    dist/3d-uiux-pro-max-1.0.0.zip

The package is self-contained: `python scripts/3dpm.py plan "..."` works from the
unzipped folder with no install step and no third-party dependency (Playwright is
only needed for `analyze`).
"""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from . import paths

VERSION = "1.0.0"

_ENTRY = '''#!/usr/bin/env python3
"""3D UI/UX Pro Max — CLI entry point.

Usage:
    python scripts/3dpm.py gate --assets product.glb logo.svg
    python scripts/3dpm.py plan "<brief>" --name "Project" --assets product.glb
    python scripts/3dpm.py resource search "studio hdri"
    python scripts/3dpm.py slop ./my-project
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
'''

_README = '''# 3D UI/UX Pro Max

A working method for 3D web design, packaged as an agent skill and a CLI.

## Install

1. Copy this folder into your agent's skills directory, e.g.
   `~/.claude/skills/3d-uiux-pro-max/` (or `~/.codex/skills/`, or your runtime's skills path).
2. Nothing else. Pure Python 3.10+, standard library only.
   Optional: `pip install playwright && playwright install chromium` for `3dpm analyze`.

## Use

```bash
python scripts/3dpm.py gate --assets product.glb logo.svg
python scripts/3dpm.py plan "dark cinematic launch page for a titanium bike" --name "Kestrel Ti" --assets bike.glb
python scripts/3dpm.py resource search "studio hdri"
python scripts/3dpm.py slop ./my-site
```

## MCP server

```json
{"mcpServers": {"3d-uiux-pro-max": {"command": "python", "args": ["scripts/3dpm.py", "serve"]}}}
```

Tools: `3d_asset_gate`, `3d_plan`, `3d_search`, `3d_references`,
`3d_assets_search`, `3d_assets_pull`, `3d_slop_scan`, `3d_read_guide`.

## The rule

A 3D site is built from the client's material. Missing assets are asked for, never
replaced with a rotating torus knot. `SKILL.md` is the full method.
'''

_NOTICE = '''3D UI/UX Pro Max
Copyright (c) 2026

This package vendors UI/UX Pro Max (MIT) under skill_base/ui-ux-pro-max in the
source repository for its BM25 engine and non-3D design data. The MIT licence and
copyright notice of that project are preserved in LICENSE.

Reference data in scripts/data/websites/references.jsonl is metadata (URL, title,
description, classification) about publicly available websites, collected from
public galleries with attribution. No third-party code or imagery is redistributed.
'''

_DATA_DIRS = [
    ("patterns", "*.jsonl"),
    ("resources", "resources.json"),
    ("reasoning", "*.jsonl"),
    ("websites", "references.jsonl"),
    ("sources", "*.json"),
]


def _copy_tree(src: Path, dst: Path, pattern: str = "*") -> int:
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in sorted(src.glob(pattern)):
        if f.is_file():
            shutil.copy2(f, dst / f.name)
            n += 1
    return n


def build(dist_dir: str | Path | None = None) -> dict:
    root = Path(dist_dir) if dist_dir else paths.ROOT_DIR / "dist"
    pkg = root / "3d-uiux-pro-max"
    if pkg.exists():
        shutil.rmtree(pkg)
    (pkg / "scripts").mkdir(parents=True)

    # docs
    tpl = paths.ROOT_DIR / "skill_template"
    shutil.copy2(tpl / "SKILL.md", pkg / "SKILL.md")
    for sub in ("references", "examples"):
        _copy_tree(tpl / sub, pkg / sub)

    # entry + engine
    (pkg / "scripts" / "3dpm.py").write_text(_ENTRY, encoding="utf-8")
    eng_dst = pkg / "scripts" / "engine"
    eng_dst.mkdir()
    for f in sorted((paths.ENGINE_DIR).glob("*.py")):
        shutil.copy2(f, eng_dst / f.name)
    (eng_dst / "discovery").mkdir()
    for f in sorted((paths.ENGINE_DIR / "discovery").glob("*.py")):
        shutil.copy2(f, eng_dst / "discovery" / f.name)

    # data
    for sub, pattern in _DATA_DIRS:
        src = paths.DATA_DIR / sub
        if src.exists():
            _copy_tree(src, pkg / "scripts" / "data" / sub, pattern)

    # meta
    (pkg / "VERSION").write_text(VERSION + "\n", encoding="utf-8")
    (pkg / "README.md").write_text(_README, encoding="utf-8")
    (pkg / "NOTICE").write_text(_NOTICE, encoding="utf-8")
    for name in ("LICENSE",):
        src = paths.ROOT_DIR / name
        if src.exists():
            shutil.copy2(src, pkg / name)

    # zip
    zip_path = root / f"3d-uiux-pro-max-{VERSION}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(pkg.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(root))
    size = sum(f.stat().st_size for f in pkg.rglob("*") if f.is_file())
    return {"dir": str(pkg), "zip": str(zip_path), "version": VERSION,
            "files": sum(1 for f in pkg.rglob("*") if f.is_file()),
            "bytes": size, "zip_bytes": zip_path.stat().st_size}
