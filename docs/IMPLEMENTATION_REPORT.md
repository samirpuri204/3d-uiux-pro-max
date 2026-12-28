# Implementation report — 3D UI/UX Pro Max

Date: 2026-12-28
Branch: `feature/3d-pro-max`
Scope: fix the BM25 caching bug, finish the crawl to 1,000+ references, and build the
remaining production pieces (design-system generator, skill package, MCP server,
dashboard, exports, tests).

---

## 1. The bug: BM25 index caching

**Reported:** `engine/knowledge.py` crashed on a reused domain index; suspected stale
cache.

**Actual root cause — two defects, not one:**

1. The vendored `BM25.fit(documents)` mutates `self` and **returns `None`**. The cache
   stored `BM25().fit(docs)`, i.e. it cached `None`, so the first `bm.score(query)` call
   raised `AttributeError: 'NoneType' object has no attribute 'score'`.
2. The vendored `BM25.score(query)` returns **`[(doc_idx, score), ...]` tuples**, not
   floats. Even after fixing (1), `sorted(zip(rows, scores))` compared tuples and
   `round(sc, 3)` failed.

The same misuse existed in `reasoning.Search3D.search_websites`, which called
`BM25().fit(docs).score(query)` directly.

**Fix** (`engine/knowledge.py`):

- `BM25Index` — a float-score facade. It always calls `fit()` on a fresh instance and
  keeps the instance (never the return value), and normalises `score()` output to one
  float per document in document order, whichever BM25 implementation is active
  (vendored or fallback).
- `get_index(docs)` — module-level LRU cache keyed by **document count + content
  fingerprint** (`sha1` over the docs), so a domain whose records changed can never
  reuse a stale index.
- `KnowledgeBase._get_index(domain, docs)` — per-KB cache keyed the same way
  (`domain:count:fingerprint`), bounded at 128 entries.
- `reasoning.search_websites` now uses `get_index(docs).score(query)`.

The vendored `skill_base/ui-ux-pro-max/scripts/core.py` is **not modified** — upstream
stays drop-in upgradable.

**Regression tests** (`tests/test_knowledge.py`): asserts the vendored API really is
`fit()->None` / `score()->tuples`; that scores are floats; that the same domain can be
searched twice with identical results; that two different queries on the same domain
return different top hits (no stale results); that the cache is content-keyed; that a
mutated domain rebuilds.

---

## 2. Reference store: 645 → 1,183

Two new discovery adapters were added, both keeping provenance and marking what kind of
record they produce:

| Adapter | Source | Discovered | Added | Rejected |
|---|---|---|---|---|
| `threejs_community` | threejs.org community showcase | 380 | 341 | 2 aggregator, 37 duplicate |
| `mesh3d_experiments` | mesh3d.gallery `/experiment/` | 201 | 197 | 3 aggregator, 1 duplicate |

Final store: **1,183 rows / 1,179 active references** (4 junk hosts — one
`*.supabase.co` placeholder and three `*.chatgpt.site` auto-sites — marked
`status: rejected` and excluded from search, exports and dashboard), 1,096 unique
hosts, all schema-valid:

| `reference_type` | Count |
|---|---|
| `website` | 641 active (645 minus 4 rejected) |
| `community-demo` | 341 |
| `experiment` | 197 |

`reference_type` is a new schema field (validated, default `website`) so exports and
search can separate "a commercial site" from "a demo someone shipped" without
pretending they are the same thing.

Analysis (Playwright teardown → Design DNA → score) was run on a sample; see §7 for the
current scored count. The rest are `status: pending`, `quality_score: 0` — unscored, not
"bad".

---

## 3. New modules

| Module | Lines | What it does |
|---|---|---|
| `engine/knowledge.py` | 296 | BM25 facade + content-keyed cache; 21 domains incl. `asset-resource` |
| `engine/reasoning.py` | 398 | Brief classifier, cross-domain retrieval, conflicts, **asset gate**, anti-slop evaluator |
| `engine/assets.py` | 371 | Asset gate policy, resource catalog search, provider pulls (Poly Haven / ambientCG / Khronos), manifest, catalog verification, intake message |
| `engine/slop.py` | 189 | Regex scanner for 12 placeholder tells, severity-weighted score, asset presence |
| `engine/design_system.py` | 608 | `MASTER.md`, `SCENE_PLAN.md`, `ASSETS.md`, `MOTION.md`, `PERFORMANCE.md`, `ANTI_SLOP.md`, `tokens.css/json` |
| `engine/skillgen.py` | 159 | Builds the self-contained skill folder + zip |
| `engine/mcp_server.py` | 295 | MCP over stdio, 8 tools, JSON-RPC 2.0, no dependencies |
| `engine/dashboard.py` | 278 | Self-contained HTML dashboard |
| `engine/exports.py` | 133 | CSV / JSON / top-100 / summary |
| `engine/cli.py` | 334 | 16 subcommands |
| `engine/discovery/threejs_community.py` | 65 | threejs.org showcase adapter |
| `engine/discovery/mesh3d_experiments.py` | 86 | mesh3d experiments adapter |

Engine total: 5,306 lines across 24 files.

---

## 4. Anti-slop: three layers

The user's constraint — *do not let the agent invent a moving circle / triangle and call
it 3D* — is enforced in three places, not one.

**Layer 1 — the gate (before design).** `ReasoningEngine.plan()` runs `asset_gate()`
over five slots (model, image, hdri, font, copy). With nothing supplied the plan returns
`status: blocked-needs-assets`, lists what is missing with the reason and the question to
ask, and the generated `MASTER.md` opens with a BLOCKED section. `3dpm intake` prints a
ready-to-send upload request.

**Layer 2 — the knowledge base (during design).** Eight new anti-pattern records:
`procedural-primitive-hero`, `moving-shape-backdrop`, `random-particle-cloud`,
`default-material-look`, `placeholder-lorem-3d`, `assetless-brief`, `object-carousel`,
`hdri-less-pbr`. They are BM25-searchable and are injected into every plan and into
`MASTER.md` / `ANTI_SLOP.md`. Anti-pattern records: 8 → 16.

**Layer 3 — the scanner (after generation).** `3dpm slop <dir>` checks 12 code tells:
`TorusKnotGeometry`/`IcosahedronGeometry`/etc., `MeshNormalMaterial`, wireframe default,
random particle positions, neon purple/pink, CSS blob backdrops, `autoRotate`, lorem
ipsum, buzzwords, unlit black clear colour, `SphereGeometry` stand-ins. Score 0-100;
**any `high` finding exits 1** regardless of score. The reference example in
`examples/asset-first-hero.md` scores 100/clean (verified).

---

## 5. Asset pipeline

`data/resources/resources.json` — 18 resources, 7 categories, every URL checked:

| Category | Resources |
|---|---|
| hdri | Poly Haven HDRI (1,088), ambientCG HDRI, drei-assets |
| model | Poly Haven models (522), Khronos glTF samples (157), model-viewer shared assets, Poly Pizza, Kenney, Quaternius, Sketchfab |
| texture | ambientCG materials, Poly Haven textures, three.js example textures |
| font / image / video / tool | Google Fonts CSS2 API, Lorem Picsum, Coverr, Spline |

- 23 URLs verified reachable; `verified`, `http_status`, `last_checked` written back.
- Real downloads tested end-to-end: `polyhaven-hdri` → `blocky_photo_studio_1k.hdr`
  (1,589,468 bytes, CC0); `khronos-gltf-samples` → `DamagedHelmet.glb` (3,773,916 bytes).
- Providers without a public API (Sketchfab, Poly Pizza, Kenney, …) raise
  `ManualPullRequired` with the page URL instead of pretending to download.
- Every pull appends source URL, bytes, licence and timestamp to
  `data/resources/asset_manifest.jsonl`.
- Downloads are SSRF-guarded (`assert_safe_to_fetch`) and capped at 80 MB.

---

## 6. Deliverables built

**Design-system generator** — one command writes 8 files per project. Palette is derived
from the direction and explicitly flagged `brand_palette_supplied: false` so it cannot
silently ship. Sections are product-specific (6 product templates).

**Skill package** — `dist/3d-uiux-pro-max/` + `dist/3d-uiux-pro-max-1.0.0.zip`
(380 KB zipped, 66 files): `SKILL.md`, 8 reference guides, 1 worked example, the CLI,
the engine, the patterns, the resource catalog and the reference store. Runs standalone
from the unzipped folder with no install.

**MCP server** — 8 tools: `3d_asset_gate`, `3d_plan`, `3d_search`, `3d_references`,
`3d_assets_search`, `3d_assets_pull`, `3d_slop_scan`, `3d_read_guide`.

**Dashboard** — `dashboard/index.html`, single file, no CDN, works offline. Verified in
headless Chromium: 0 console errors, 8 stat cards, 400 rows rendered.

**Exports** — `references.csv/json`, `top-100.csv/json`, `patterns.json`,
`resources.json`, `summary.json`.

---

## 7. Verification

```
$ .venv/bin/python -m pytest
87 passed in 5.58s
```

Test files: `test_url_manager.py` (16), `test_knowledge.py` (10), `test_reasoning.py` (11),
`test_assets.py` (9), `test_slop.py` (8), `test_generators.py` (9),
`test_mcp_cli.py` (17), `test_discovery_and_store.py` (5).

No network is used by the test suite (pulls are monkeypatched, discovery parsers are fed
fixtures).

End-to-end runs performed by hand:

| Command | Result |
|---|---|
| `plan "dark cinematic automotive launch…" --name "Aurelia GT"` | 8 files written, 5 sections, BLOCKED gate reported |
| `resource verify` | 23 URLs checked, 18/18 resources ok |
| `resource pull polyhaven-hdri …` | 1.59 MB HDR downloaded, manifest entry written |
| `resource pull khronos-gltf-samples …` | 3.77 MB GLB downloaded, manifest entry written |
| `slop` on the example hero code | 100 / clean |
| `slop` on a primitive-hero file | exit 1, `slop-risk` |
| `dashboard` in headless Chromium | 0 errors, renders |
| `analyze --limit 3` | 3 sites: 60.5 / 64.5 / 74.5, 0 failures |
| `ingest --adapters threejs_community` | +341 |
| `ingest --adapters mesh3d_experiments` | +197 |
| `skill` | 66 files, 380 KB zip, standalone run verified |

Analysis coverage: **38 references** scored with the real browser engine (40 teardown
runs; 2 records were later rejected as junk). Average score 69.6; tiers B=8, C=20,
1151 unscored. `quality_tier` is `None` below 65 by design.

---

## 8. Known limitations

1. **Most references are unscored.** 38 of 1,179 active references have a DNA score;
   the other 1,141 are `pending`. Full 4-viewport teardown costs ~20 s/site and one
   batch stalled on a hanging page, so a single-viewport run with a watchdog is the
   reliable way: `analyze --limit 40 --viewports desktop --settle-ms 1200
   --per-site-timeout 45` took 6.8 min for 40 sites (37 ok, 3 failed). `top-100`
   therefore ranks 38 real scores above unscored zeros — a partial list, not a ranking.
2. **`reference_type` mixes three kinds.** 641 websites, 341 community demos, 197
   experiments. Filter with `--type website` when you want commercial sites only.
3. **Licence labels are provider-level.** The catalog records the provider's licence
   (e.g. "CC0", "Mixed per-model"); it does not parse each file's licence. Check the
   provider page before commercial use.
4. **The slop scanner is regex-based.** It catches known tells; it cannot judge taste.
   It is a tripwire, not a critic.
5. **Palette is derived, not brand.** `MASTER.md` says so; `tokens.json` carries
   `brand_palette_supplied: false`.
6. **No auto-fix.** `slop` reports and exits non-zero; it does not rewrite code.

---

## 9. Exact commands

```bash
cd /Users/samir/Downloads/3d-uiux-pro-max
.venv/bin/python -m pytest

.venv/bin/python -m engine.cli stats
.venv/bin/python -m engine.cli gate --assets chair.glb logo.svg
.venv/bin/python -m engine.cli intake --name "Kestrel Ti"
.venv/bin/python -m engine.cli plan "dark cinematic launch page for a titanium bike, scroll storytelling" \
    --name "Kestrel Ti" --assets bike.glb studio.hdr --out design-system/kestrel-ti
.venv/bin/python -m engine.cli resource search "studio hdri"
.venv/bin/python -m engine.cli resource pull polyhaven-hdri --query studio --resolution 1k --out assets/hdri
.venv/bin/python -m engine.cli slop ./my-project
.venv/bin/python -m engine.cli export
.venv/bin/python -m engine.cli dashboard
.venv/bin/python -m engine.cli skill
.venv/bin/python -m engine.cli serve          # MCP on stdio

# network-dependent, optional
.venv/bin/python -m engine.cli ingest
.venv/bin/python -m engine.cli analyze --limit 50
.venv/bin/python -m engine.cli resource verify
```
