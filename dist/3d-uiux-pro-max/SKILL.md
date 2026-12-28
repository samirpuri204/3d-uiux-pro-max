---
name: 3d-uiux-pro-max
description: Build production-grade 3D websites and 3D interfaces with a real asset pipeline, evidence-based design system, and anti-slop enforcement. Use when the user asks for a 3D website, WebGL/Three.js/React Three Fiber scene, 3D product page or configurator, scroll-driven 3D storytelling, 3D portfolio, or "make my site 3D". Also use when reviewing or fixing an existing 3D site that looks generic.
---

# 3D UI/UX Pro Max

A working method for 3D web design. It exists because "make me a 3D website" usually
produces a rotating torus knot, a purple gradient and lorem ipsum.

**The one rule: a 3D site is built from the client's own material.** Product models,
photos, renders, HDRIs, textures, video, type, copy. If that material is missing, you
ask for it. You never fill the gap with default geometry.

---

## 0. Before anything: the asset gate

Run the intake **before** you open a code editor, choose a camera, or write a layout.

1. Inventory what the user already gave you (attachments, links, repo files).
2. Run the gate:

```bash
python scripts/3dpm.py gate --assets chair.glb logo.svg hero-shot.jpg
```

No arguments = nothing supplied. The command prints exactly what is missing and the
question to ask for each slot. Copy those questions to the user in plain language.

3. If the hero model or the copy is missing, **stop and ask**. One short message:

> To build this properly I need three things: (1) the product model as `.glb`/`.gltf`
> (or 3+ photos from different angles and I'll build it), (2) your logo as SVG/PNG,
> (3) the headline and CTA you want. If you don't have a model, I can start from a
> CC0 stand-in and label it — say the word.

Only continue when the user answers, or explicitly says "use placeholders for now".
If they do, label every placeholder in `ASSETS.md` and in the UI.

### What you must never do instead

| Never | Why | Do this |
|---|---|---|
| `TorusKnotGeometry` / `IcosahedronGeometry` / `SphereGeometry` as the hero | The single most recognisable AI-generated 3D tell | Load the client's GLB, or ask |
| Full-screen moving circle / triangle / blob | Decoration with no informational role | Narrative motion, or a composed still |
| Random particle cloud | No content, kills mobile GPUs | Particles only when they mean something |
| `MeshNormalMaterial`, wireframe default mesh | Reads as "prototype" | PBR material + HDRI environment |
| Neon purple→pink gradient | Default AI palette | Brand palette, or sample the hero asset |
| "Futuristic, immersive, cutting-edge" copy | Hides missing content | Ask for the real headline |
| `OrbitControls` with `autoRotate` on a marketing page | Demo habit, removes user control | Scroll or pointer drives the camera |

Full list with rewrites: `references/anti-slop.md`.
Machine check: `python scripts/3dpm.py slop <project-dir>` — must be `clean`.

---

## 1. Workflow

### Step 1 — Intake (2 minutes)

```bash
python scripts/3dpm.py gate --assets <files the user gave you>
```

Record answers in `ASSETS.md` as you go. Anything you cannot get, mark `MISSING` and
keep it visible — do not quietly replace it.

### Step 2 — Plan (one command)

```bash
python scripts/3dpm.py plan "dark cinematic launch page for a titanium bicycle, scroll storytelling, mobile" \
  --name "Kestrel Ti" --assets bike.glb logo.svg studio.hdr --out design-system/kestrel-ti
```

This writes `MASTER.md`, `SCENE_PLAN.md`, `ASSETS.md`, `MOTION.md`, `PERFORMANCE.md`,
`ANTI_SLOP.md`, `tokens.css`, `tokens.json`. Read `MASTER.md` and `SCENE_PLAN.md`
before writing code. The plan already encodes: product rule, direction, camera rig,
lighting, materials, per-section 3D role, budgets, conflicts and reference evidence.

`--out` refuses to overwrite an existing `MASTER.md` unless you pass `--force`. If it
exists, read it first — someone (or you, earlier) already made decisions.

### Step 3 — Assets

Use the user's files. For anything still missing and cleared for a CC0 stand-in:

```bash
python scripts/3dpm.py resource search "studio hdri soft light"
python scripts/3dpm.py resource pull polyhaven-hdri --query studio --resolution 1k --out assets/hdri
python scripts/3dpm.py resource pull ambientcg-materials --query brushed --resolution 1K --out assets/textures
python scripts/3dpm.py resource pull khronos-gltf-samples --query helmet --out assets/models
```

Every pull is logged in `data/resources/asset_manifest.jsonl` with source URL and
licence. Copy what you used into `ASSETS.md`. Never hotlink a provider CDN in
production — download it and self-host.

### Step 4 — Build

Follow `SCENE_PLAN.md` section by section. Structure that works:

```
src/
  scene/            # three.js or R3F, no DOM knowledge
    Scene.tsx
    HeroAsset.tsx   # loads the real GLB, sets pivot + scale
    CameraRig.tsx   # scroll → camera path
    Environment.tsx # HDRI, tone mapping, exposure
  dom/              # headline, copy, CTA — readable without WebGL
  lib/loaders.ts    # GLTFLoader + DRACOLoader + KTX2Loader
```

Non-negotiables while building:

- **DOM first.** The headline, copy, CTA and nav render and work with the canvas
  removed. The canvas is a layer, not the page.
- **Poster frame.** Render one composed still (image or first frame) as the LCP
  element. Swap to live canvas after it paints.
- **One subject.** One hero object with one spatial argument. Extra objects must be
  part of the product system.
- **Clamp DPR** (`Math.min(devicePixelRatio, 1.75)` desktop, `1.5` mobile).
- **Pause when hidden** (`visibilitychange`) and when off-screen (IntersectionObserver).
- **`prefers-reduced-motion`** → no scrubbed camera, no idle rotation; show the still.
- **No WebGL** → keep the poster and all copy; show a quiet fallback, not a spinner.

Stack choice: `references/stack-notes.md`. R3F when the project is already React;
vanilla three.js for a single scene on a static site; `<model-viewer>` when the job is
"show this one product and nothing else".

### Step 5 — Check before you show it

```bash
python scripts/3dpm.py slop ./my-project --assets-dir ./public/assets
```

Exit 1 means `slop-risk` (any `high` finding, or score below 60). Fix every `high` finding, then re-run. Then walk the
checklist in `ANTI_SLOP.md` — it is the human half of the same review.

### Step 6 — Hand over

Deliver: the running project, `design-system/<slug>/` (the decision record), and
`ASSETS.md` with every asset's origin and licence. Tell the user what is a placeholder
and what to send to replace it.

---

## 2. Commands

All commands are `python scripts/3dpm.py <cmd>`. Add `--help` to any of them.

| Command | What it does |
|---|---|
| `gate --assets f1 f2` | Asset gate: what's supplied, what's missing, what to ask |
| `intake [--name X]` | Ready-to-send message asking the user to upload assets |
| `plan "<brief>" --name X --assets f1 --out dir` | Full plan + design-system document set |
| `search "<query>" [--domain camera] [--top 5]` | BM25 over 21 pattern domains + 1,180+ references |
| `refs "<query>" [--type website] [--tier S] [--top 10]` | Search website references by evidence |
| `resource search "<query>"` | Search the licence-tagged asset catalog |
| `resource pull <id> --query q --resolution 1k --out dir` | Download from Poly Haven / ambientCG / Khronos |
| `slop <dir>` | Scan generated code for placeholder tells; score 0-100 |
| `docs "<brief>" --out dir` | Design-system docs only |
| `export` | CSV/JSON/top-100/summary into `exports/` |
| `dashboard` | Self-contained HTML dashboard |
| `stats` | Store, catalog and pattern counts |
| `ingest` | Re-crawl the gallery adapters (network) |
| `analyze --limit N` | Teardown + DNA + score with a real browser (network) |
| `serve` | Run the MCP server on stdio |

---

## 3. Reference knowledge (pull when you need it)

| File | Use when |
|---|---|
| `references/anti-slop.md` | Before writing any scene code, and when reviewing |
| `references/asset-intake.md` | The user has assets but you need to know what to ask |
| `references/scene-recipes.md` | Choosing the scene architecture for the product type |
| `references/camera-and-motion.md` | Camera rig, scroll choreography, easing, reduced motion |
| `references/lighting-and-materials.md` | HDRI setup, PBR values, tone mapping, shadows |
| `references/performance.md` | Budgets, Draco/KTX2, loading order, mobile |
| `references/accessibility.md` | Keyboard, screen readers, fallbacks, motion sensitivity |
| `references/stack-notes.md` | R3F vs vanilla vs model-viewer; scroll libs |

Query the knowledge base when you need a specific technique:

```bash
python scripts/3dpm.py search "scroll driven camera dolly product" --domain camera
python scripts/3dpm.py search "matte ceramic material roughness" --domain material
python scripts/3dpm.py search "mobile reduced motion fallback" --domain responsive-3d
```

If the search returns nothing relevant, it abstains rather than inventing. Say so.

---

## 4. Output contract

When you deliver, these exist and are current:

```
design-system/<slug>/MASTER.md        decisions, palette, type, budget, references
design-system/<slug>/SCENE_PLAN.md    section-by-section camera/lighting/asset
design-system/<slug>/ASSETS.md        every asset, its source and licence
design-system/<slug>/MOTION.md        choreography + reduced-motion contract
design-system/<slug>/PERFORMANCE.md   budgets + loading order
design-system/<slug>/ANTI_SLOP.md     bans + review checklist
design-system/<slug>/tokens.css|json  tokens
```

And the project itself: DOM-complete, poster-first, mobile path, reduced-motion
path, no-WebGL fallback, `slop` score ≥ 60 (target ≥ 85).

---

## 5. What this skill will not do

- It will not invent a product model. No procedural stand-ins presented as the product.
- It will not write copy you can't defend. No lorem ipsum, no fake metrics.
- It will not promise 60fps on a phone with a 4K HDRI and 2M triangles.
- It will not claim a visual check it did not perform. Screenshots and scores come
  from `analyze`; if it wasn't run, say the reference is unscored.
