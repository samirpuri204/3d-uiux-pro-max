# ASSETS.md — Aurelia GT

Asset inventory and provenance. Every file the scene loads is listed here with its source and licence so the client can replace or re-license it.

## Status

- Gate: **blocked-needs-assets**
- Supplied: —
- Missing: model, image, hdri, font, copy

## Inventory

| Kind | File | Source | Licence | Status |
| --- | --- | --- | --- | --- |
| model | — | — | — | MISSING |
| image | — | — | — | MISSING |
| hdri | — | — | — | MISSING |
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
