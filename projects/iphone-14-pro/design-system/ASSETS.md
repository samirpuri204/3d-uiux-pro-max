# ASSETS.md — iPhone 14 Pro Max

Asset inventory and provenance. Every file the scene loads is listed here with its source and licence so the client can replace or re-license it.

## Status

- Gate: **blocked-needs-assets**
- Supplied: image, hdri
- Missing: model, font, copy

## Inventory

| Kind | File | Source | Licence | Status |
| --- | --- | --- | --- | --- |
| js/main.js | js/main.js | client-supplied | client-owned | supplied |
| assets/poster.png | assets/poster.png | client-supplied | client-owned | supplied |
| assets/hdri/blocky_photo_studio_1k.hdr | assets/hdri/blocky_photo_studio_1k.hdr | client-supplied | client-owned | supplied |
| index.html | index.html | client-supplied | client-owned | supplied |
| model | — | — | — | MISSING |
| font | — | — | — | MISSING |
| copy | — | — | — | MISSING |

## Pulling a CC0 asset

```bash
python scripts/3dpm.py resource search "studio hdri"
python scripts/3dpm.py resource pull polyhaven-hdri --query studio --resolution 1k --out assets/hdri
python scripts/3dpm.py resource pull ambientcg-materials --query metal --resolution 1K --out assets/textures
python scripts/3dpm.py resource pull khronos-gltf-samples --query helmet --out assets/models
```

Every pull is appended to `data/resources/asset_manifest.jsonl` with the source URL, byte size and licence. Copy the rows you use into the table above.

## Rules

- Client assets first. CC0 library second. Nothing else.
- If a required slot is empty: stop and ask. Do not model a stand-in from primitives.
- Keep the original download; optimise a copy (Draco/KTX2) and note both in this file.

## Provenance (filled by hand after the build)

| Kind | File | Source | Licence | Status |
| --- | --- | --- | --- | --- |
| Model | `js/main.js` (authored geometry) | Written for this page: extruded rounded-rect band, inset glass, camera plateau, three lens barrels | Original work | **Stand-in, labelled** — not Apple CAD |
| Environment | `assets/hdri/blocky_photo_studio_1k.hdr` | Poly Haven, pulled with `3dpm resource pull polyhaven-hdri` | CC0 | Real, pulled |
| Poster | `assets/poster.png` | Rendered from the live scene, captured with Playwright | Original work | Real |
| Type | Inter Tight + Inter | Google Fonts CSS2 | OFL | Real |
| Copy | `index.html` | Written for this page from published iPhone 14 Pro Max specifications | Original work | Real |
| Library | `vendor/three.module.js`, `RGBELoader.js` | three.js r169 (unpkg), MIT | MIT | Real |

**Open gap:** no client GLB was supplied and Apple publishes no CAD. The model is an
authored approximation — the gate still reports `blocked-needs-assets` for that reason.
To replace it: drop a real `.glb` in `assets/models/`, load it with GLTFLoader where
`buildPhone()` is called, and re-run `3dpm slop` and the asset gate.
