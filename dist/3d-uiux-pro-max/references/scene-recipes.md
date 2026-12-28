# Scene recipes

Five architectures cover most 3D product and portfolio sites. Pick by product type,
not by taste. Each recipe states the asset it needs — if that asset is missing, the
recipe is not available yet.

## 1. Product turntable (product page, e-commerce)

- **Asset:** product GLB, studio HDRI.
- **Scene:** one object on a shadow-catching ground; environment only, maybe one
  key light to shape a highlight.
- **Camera:** 35mm, fixed distance, 5-15° orbit driven by pointer or scroll.
- **Interaction:** drag to rotate (inside the canvas only), scroll to advance to
  detail shots, colour/variant swaps as material changes on the same mesh.
- **Budget:** 60-150k triangles, 1-2k textures, one 1k HDRI.
- **Avoid:** floating in a void with no ground shadow — it reads as a sticker.

## 2. Scroll dolly through a space (launch page, storytelling)

- **Asset:** one hero object, or a small set of objects placed along the path.
- **Scene:** camera travels a fixed spline; objects sit at waypoints.
- **Camera:** `CatmullRomCurve3` + `camera.position.copy(curve.getPointAt(t))`,
  `t` from scroll progress with damping (`lerp` toward target, 0.06-0.1 per frame).
- **Interaction:** scroll only. Pointer adds ≤ 0.15 units of parallax.
- **Budget:** keep the whole path in one scene; do not swap scenes mid-scroll (hitch).
- **Avoid:** free orbit, sudden cuts, more than 5 waypoints on mobile.

## 3. Spatial portfolio (studio / creative developer)

- **Asset:** project stills or short loops, one signature object.
- **Scene:** a room, a corridor, or a stage. Projects hang on planes with real
  screenshots (not coloured rectangles).
- **Camera:** mouse-parallax perspective, or scroll between "rooms".
- **Interaction:** hover lifts a plane slightly and reveals the title; click opens
  the case study as DOM.
- **Budget:** textures dominate — use 1k WebP/KTX2 per project, lazy-load by room.
- **Avoid:** a grid of floating spheres as "projects".

## 4. Configurator

- **Asset:** product GLB with separate named nodes per configurable part; material
  library.
- **Scene:** product on a neutral HDRI; parts toggled by node visibility or material
  swap, never by reloading the model.
- **Camera:** free orbit inside the canvas with damping and limits; zoom clamped.
- **Interaction:** DOM controls (radio groups, swatches) — accessible by default;
  state in the URL so a configuration is shareable.
- **Budget:** preload all variant textures as KTX2; swap on idle.
- **Avoid:** rebuilding the mesh per variant; that is a 300ms hitch every click.

## 5. Type-led 3D (editorial, art, event)

- **Asset:** one strong image or object, and a real typeface.
- **Scene:** mostly DOM; 3D text or one object that intersects the type.
- **Camera:** static or near-static; depth of field does the work.
- **Interaction:** scroll moves type and object at different rates (2-3 layers max).
- **Budget:** trivial — this is the cheapest way to look expensive.
- **Avoid:** adding a particle field because the scene "feels empty". Empty is fine.

---

## Choosing

| Product | Recipe |
|---|---|
| Physical product, one hero shot | 1 or 2 |
| Launch / campaign with a story | 2 |
| Studio / agency portfolio | 3 or 5 |
| Customisable product | 4 |
| Event, art piece, editorial | 5 |
| No asset yet | none — run the asset gate first |

## Scene graph that scales

```
Scene
├── Environment          HDRI + background handling
├── <Subject>            the real asset, pivot centred, normalised scale
│   └── NamedNodes       for callouts / configurator parts
├── Ground               shadow catcher (shadowMaterial) — or none
└── Rig                  camera + scroll/pointer drivers
```

Keep the scene free of DOM knowledge. Pass in progress values (`scroll`, `pointer`,
`reducedMotion`) and let the rig translate them.
