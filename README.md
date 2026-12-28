# 3D UI/UX Pro Max

A design-intelligence engine and agent skill for building 3D websites that do not
look AI-generated.

It combines four things:

1. **A reference store** of 1,179 real 3D websites, experiments and community
   demos, each with provenance, classification and (for analysed entries) a
   Design-DNA score.
2. **A 3D knowledge base** — 21 pattern domains (style, scene, camera, lighting,
   material, motion, scroll, interaction, typography, performance, accessibility,
   anti-pattern, …) searched with the BM25 engine vendored from UI/UX Pro Max.
3. **An asset pipeline** — a licence-tagged catalog of CC0/free HDRIs, models,
   textures and fonts, with real download commands, plus an **asset gate** that
   blocks scene work until the brief has real material.
4. **Anti-slop enforcement** — written rules in the skill, pattern records in the
   knowledge base, and a code scanner (`3dpm slop`) that scores generated
   front-end code for placeholder 3D tells.

The rule that drives all of it: *a 3D site is built from the client's own material.
Missing assets are asked for, never replaced with a rotating torus knot.*

---

## Quick start

```bash
cd 3d-uiux-pro-max
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m engine.cli stats

# 1. asset gate
.venv/bin/python -m engine.cli gate --assets chair.glb logo.svg

# 2. plan + design-system documents
.venv/bin/python -m engine.cli plan "dark cinematic launch page for a titanium bike, scroll storytelling" \
    --name "Kestrel Ti" --assets bike.glb studio.hdr --out design-system/kestrel-ti

# 3. pull a CC0 asset if something is missing
.venv/bin/python -m engine.cli resource search "studio hdri"
.venv/bin/python -m engine.cli resource pull polyhaven-hdri --query studio --resolution 1k --out assets/hdri

# 4. check the code you generated
.venv/bin/python -m engine.cli slop ./my-project

# 5. exports + dashboard
.venv/bin/python -m engine.cli export
.venv/bin/python -m engine.cli dashboard
```

`python -m engine.cli` and `python scripts/3dpm.py` are the same CLI once the skill
is packaged (`3dpm skill`).

---

## What is in the box

| Path | What it is |
|---|---|
| `engine/` | The engine: URL manager, schema, store, discovery adapters, Playwright teardown, DNA scoring, BM25 knowledge base, reasoning, asset catalog, slop scanner, design-system generator, exports, dashboard, MCP server, CLI |
| `data/websites/references.jsonl` | The reference store: 1,183 rows, 1,179 active (4 rejected) |
| `data/patterns/*.jsonl` | 60+ source-attributed 3D pattern records across 19 files |
| `data/resources/resources.json` | 18-resource asset catalog with licences + verified URLs |
| `data/screenshots/` | Real teardown screenshots for analysed references |
| `skill_base/ui-ux-pro-max/` | Vendored upstream UI/UX Pro Max (MIT), untouched |
| `skill_template/` | `SKILL.md`, 8 reference guides, 1 worked example |
| `dist/` | Built skill package + zip (`3dpm skill`) |
| `exports/` | CSV / JSON / top-100 / summary |
| `dashboard/index.html` | Self-contained dashboard |
| `design-system/` | Generated per-project document sets |
| `tests/` | 176 tests (+4 opt-in live) |
| `docs/IMPLEMENTATION_REPORT.md` | What was built, verified numbers, limitations |
| `docs/AUDIT_REPORT.md` | Audit: bugs found/fixed, security checks, remaining gaps |

## Architecture

```
galleries ──► discovery adapters ──► ReferenceStore (dedupe on canonical key)
                                          │
                       Playwright teardown│ 4 viewports, WebGL contexts, libs
                                          ▼
                                 Design DNA + score (0-100, S/A/B/C)
                                          │
             ┌────────────────────────────┼────────────────────────────┐
             ▼                            ▼                            ▼
       BM25 knowledge base          asset catalog                 slop scanner
       (patterns + refs)            (licences + pull)             (code tells)
             │                            │                            │
             └──────────────► ReasoningEngine.plan() ◄─────────────────┘
                                    │  asset gate (blocks without assets)
                                    ▼
                       design-system/<slug>/*.md + tokens
```

## Commands

```
gate       asset gate (context-aware): required / recommended / optional / n-a
queue      resumable analysis queue: enqueue | run | status | retry | skip
explore    bounded scroll/interaction exploration of one page (Playwright)
validate   deterministic checks on a built site (a11y, console, mobile, slop)
loop       build -> validate, repeated until pass / no improvement / limit
cluster    derive evidence-backed pattern clusters from analysed DNA
intake     ready-to-send message asking the user to upload assets
plan       plan + MASTER.md, SCENE_PLAN.md, ASSETS.md, MOTION.md, PERFORMANCE.md, ANTI_SLOP.md, tokens
docs       documents only (alias of plan)
search     BM25 over pattern domains and references
refs       search website references (type, tier, real-time filters)
resource   search | list | pull | verify | policy | stats
slop       scan generated code for placeholder 3D tells
export     CSV / JSON / top-100 / summary
dashboard  self-contained HTML dashboard (or --serve for live queue controls)
stats      counts
ingest     re-crawl discovery adapters (network)
analyze    teardown + DNA + score with Chromium (network)
skill      build the distributable skill folder + zip
serve      MCP server on stdio
```

## MCP server

```json
{
  "mcpServers": {
    "3d-uiux-pro-max": {
      "command": "python",
      "args": ["/absolute/path/to/3d-uiux-pro-max/scripts/3dpm.py", "serve"]
    }
  }
}
```

Tools: `3d_asset_gate`, `3d_plan`, `3d_search`, `3d_references`,
`3d_assets_search`, `3d_assets_pull`, `3d_slop_scan`, `3d_read_guide`.
Protocol: newline-delimited JSON-RPC 2.0 over stdio, no dependencies.

## Tests

```bash
.venv/bin/python -m pytest          # 144 tests, ~18s, no network
.venv/bin/python -m engine.cli queue enqueue --limit 20
.venv/bin/python -m engine.cli queue run --jobs 3 --per-site-timeout 45
.venv/bin/python -m engine.cli refs "cinematic product" --type website --explain
```

## Honest limits

- Only **38** references have been torn down with Chromium and scored (avg 69.6);
  the other 1,141 are `pending` with `quality_score: 0`. `3dpm analyze --limit N
  --per-site-timeout 45` scores more (~6 s/site, desktop viewport). Do not present
  an unscored reference as "top-tier".
- `references.jsonl` mixes three kinds of record: `website` (641 active), `community-demo`
  (341), `experiment` (197), plus 4 rejected junk hosts kept for the record. They are
  separate `reference_type`s for a reason.
- The asset catalog verifies reachability and licence labels, not the licence text
  of every individual file. Check the provider page before commercial use.
- The slop scanner is regex-based. It catches the known tells; it cannot judge
  whether a scene is good.

MIT. Upstream UI/UX Pro Max (MIT) is vendored under `skill_base/`.
