# Asset intake

The asset inventory is the first design decision. Camera, scale, material, lighting
and even the layout all follow from the silhouette and proportions of the real object.

## The five slots

| Slot | Accepted | Why it matters |
|---|---|---|
| Hero model | `.glb` / `.gltf` (best), `.obj`, `.fbx`, `.blend`, `.usdz` | It is the composition |
| Imagery | product photos (any angle), renders, logo SVG/PNG | Textures, posters, 2D layer |
| Environment | `.hdr` / `.exr`, or "pick one for me" | Metal and gloss need IBL |
| Type | brand font files or a family name | DOM and 3D text share a family |
| Copy | headline, subhead, CTA, proof | Layout follows the words |

## How to ask

Ask once, in one message, numbered. Do not interrogate. Example:

> To build this properly I need:
> 1. The product model — `.glb` or `.gltf` is ideal. If you only have photos, send 3-4
>    angles and I'll build a simplified version.
> 2. Your logo (SVG or transparent PNG).
> 3. The headline and the button text.
> 4. Any brand colours or fonts.
> If you don't have some of these, tell me and I'll use a clearly-labelled CC0
> stand-in so you can see the layout.

Then run `3dpm gate --assets <what you got>` and show the user what is still open.

## What good looks like when it arrives

- **GLB** under ~15 MB, one object (or a few named nodes), textures ≤ 2k, Y-up,
  metres or consistent units, pivot at the visual centre.
- **Photos**: ≥ 2000px on the long edge, even lighting, neutral background, sharp.
- **HDRI**: 1k for mobile, 2k desktop. `.hdr` is fine; `.exr` only if you need >1 stops.
- **Logo**: SVG preferred; PNG ≥ 512px with transparency.
- **Fonts**: `.woff2` for web; `.ttf`/`.otf` for `TextGeometry` (convert to JSON with
  `facetype.js` or load with `FontLoader`).

## Fixing what arrives

| Problem | Fix |
|---|---|
| Model is 400 MB | Draco or meshopt, decimate to budget, KTX2 textures |
| Model faces −Z, scaled 100× | Normalise: compute bounding box, centre, scale to a known height |
| No UVs / broken UVs | Re-unwrap in Blender; or use triplanar in a custom shader |
| Textures are 8k | Downscale to 2k (desktop) / 1k (mobile); convert to KTX2 |
| Photos only | Photogrammetry (RealityCapture / Polycam) or model by hand; a good 2.5D
  plane with the photo as texture is often better than a bad 3D model |
| CAD (`.step`, `.iges`) | Tessellate in Blender/Fusion; CAD meshes are usually too dense
  and have no UVs |

## When there is no asset at all

Say it plainly and offer options — do not quietly substitute geometry:

1. "Send the model and I'll build the real scene." (best)
2. "I build a simplified model from your photos; you approve the silhouette first."
3. "I start from a CC0 stand-in, clearly labelled, so you can see the layout now."

Option 3 is a contract: the stand-in is named as such in `ASSETS.md`, in the UI copy
if it is visible, and in the handover message. It never ships as the product.

## Recording

`ASSETS.md` is the ledger: kind, file, source, licence, status. Pulled assets are
already appended to `data/resources/asset_manifest.jsonl` — copy the rows you used.
