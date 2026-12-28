# PERFORMANCE.md — iPhone 14 Pro Max

| Metric | Budget | How |
| --- | --- | --- |
| Triangles | 150,000 desktop / 60,000 mobile | Draco or meshopt; decimate anything over budget |
| Draw calls | ≤ 80 | Merge static meshes, instance repeats |
| Textures | ≤ 2048px, KTX2 | Basis Universal; no 4k on mobile |
| HDRI | 2k desktop / 1k mobile | Preload the 1k, swap after idle |
| DPR | 1.75 desktop / 1.5 mobile | Clamp in the renderer, not in CSS |
| LCP | < 2500ms | Poster image is the LCP element, canvas hydrates after |
| JS | < 260KB gz | Import only the three.js modules used |

## Loading order

1. HTML + CSS + poster frame (LCP).
2. Hero copy, CTA, nav — usable before any JS.
3. Dynamic import of the scene module on idle or intersection.
4. Load HDRI + hero GLB in parallel; decode off the main thread where possible.
5. Swap poster → canvas on first rendered frame (no flash).

## Failure modes

- No WebGL / context lost → keep poster, show a `Reload 3D` button.
- Slow network (`saveData`, 2G) → never download the scene.
- Tab hidden → pause the render loop (`visibilitychange`).
