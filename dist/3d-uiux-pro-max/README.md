# 3D UI/UX Pro Max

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
