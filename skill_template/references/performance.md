# Performance

## Budgets

| Metric | Desktop | Mobile |
|---|---|---|
| Triangles (hero) | ≤ 150k | ≤ 60k |
| Draw calls | ≤ 80 | ≤ 40 |
| Textures | ≤ 2048px | ≤ 1024px |
| HDRI | 2k | 1k |
| DPR clamp | 1.75 | 1.5 |
| LCP | < 2.5s | < 2.5s |
| JS (gz) | < 260KB | < 260KB |
| Frame time | ≤ 8ms | ≤ 16ms |

If the hero asset breaks the triangle budget, decimate it — do not raise the budget.

## Loading order

1. HTML + CSS + **poster frame**. The poster is the LCP element.
2. Headline, copy, CTA, nav — interactive before any JS.
3. `import()` the scene module on idle or when the canvas nears the viewport.
4. Load HDRI and GLB in parallel; decode textures off the main thread.
5. Swap poster → canvas on the first rendered frame. No white flash.

```js
const io = new IntersectionObserver(([e]) => {
  if (e.isIntersecting) { io.disconnect(); requestIdleCallback(initScene); }
}, { rootMargin: '200px' });
```

## Compression

- **Draco** (`DRACOLoader` + `draco_decoder.wasm`) for geometry, 70-90% smaller.
  For meshopt use `MeshoptDecoder` — faster decode, similar ratio.
- **KTX2 / Basis** (`KTX2Loader` + basis transcoder) for textures. Ship `.ktx2` for
  albedo/normal/roughness; keep the source PNGs out of `public/`.
- **Brotli/gzip** on JS and JSON at the CDN.
- Do not ship `.blend`, `.fbx`, `.obj` sources to the browser.

## Runtime

- `renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75))` — and re-check on resize.
- Pause on `document.hidden`; pause when the canvas is off-screen.
- One rAF loop. `renderer.setAnimationLoop` in three, `useFrame` in R3F.
- Avoid per-frame allocations: reuse `Vector3`, `Matrix4`, `Quaternion`.
- `dispose()` geometries, materials and textures on unmount — R3F does it, vanilla
  does not.
- Shadows: one light, tight bounds, 1024-2048 map. Or bake them.
- `powerPreference: 'high-performance'` only if the scene needs it; it drains laptops.

## Mobile

- Dedicated path: fewer waypoints, no idle motion, DPR 1.5, 1k HDRI, no post-processing
  unless it is the whole look.
- `navigator.connection?.saveData` → skip the scene, keep the poster.
- Test on a real mid-range Android, not just a desktop DevTools throttle.
- Post-processing (`EffectComposer` + bloom/DOF) costs 3-6ms on mid mobile. Budget for it
  or drop it.

## Failure modes

| Case | Behaviour |
|---|---|
| No WebGL | Poster + full DOM, no error text |
| Context lost | Keep the last frame as an image, offer "Reload 3D" |
| Slow network | Never download the scene; poster stays |
| Asset 404 | Poster, and log the missing file in console once |
| Reduced motion | Still frame per section, no rAF loop |

## Measure

`performance.mark()` around scene init and first frame. Report:
time-to-first-frame, time-to-interactive, steady-state frame time. If you did not
measure, do not claim a number.
