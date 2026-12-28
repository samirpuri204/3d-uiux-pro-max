# SCENE_PLAN.md — Aurelia GT

One row per scroll section. `Needs` is the asset without which the section cannot be built — do not substitute a primitive.

| # | Section | Camera | Lighting | Motion | Fallback |
| --- | --- | --- | --- | --- | --- |
| 1 | hero | Scroll-Driven Dolly | Low-Key Rim Lighting | Scroll-Scrubbed Timeline | static poster frame + full DOM copy |
| 2 | performance | Scroll-Driven Dolly | Low-Key Rim Lighting | Scroll-Scrubbed Timeline | static poster frame + full DOM copy |
| 3 | design | Scroll-Driven Dolly | Low-Key Rim Lighting | Scroll-Scrubbed Timeline | static poster frame + full DOM copy |
| 4 | trim | Scroll-Driven Dolly | Low-Key Rim Lighting | Scroll-Scrubbed Timeline | static poster frame + full DOM copy |
| 5 | reserve | Scroll-Driven Dolly | Low-Key Rim Lighting | Scroll-Scrubbed Timeline | DOM only |

## Camera rig

- Base: **Scroll-Driven Dolly** — Camera position mapped to scroll progress (dolly in/out between waypoints).
- FOV 35°, near 0.1, far 200. Damped follow, never instant.
- Scroll maps to camera position along a fixed path; pointer adds ≤ 0.15 units of parallax.
- No free orbit on a marketing page: the user scrolls, the camera performs.

## Scene graph (suggested)

```
Scene
├── Environment (HDRI, background blur or matched colour)
├── HeroGroup            # the real asset, pivot at its visual centre
│   ├── <hero>.glb
│   └── DetailCallouts   # optional, anchored to named nodes
├── Ground / shadow catcher
└── Lights               # only if the HDRI needs shaping
```

## Per-section detail

### 1. hero — The car, one angle

- **3D role:** Vehicle model, studio HDRI
- **Asset:** model
- **Camera:** Scroll-Driven Dolly
- **Lighting:** Low-Key Rim Lighting
- **Motion:** Scroll-Scrubbed Timeline
- **Fallback:** static poster frame + full DOM copy

### 2. performance — Numbers

- **3D role:** Camera on detail surfaces
- **Asset:** model
- **Camera:** Scroll-Driven Dolly
- **Lighting:** Low-Key Rim Lighting
- **Motion:** Scroll-Scrubbed Timeline
- **Fallback:** static poster frame + full DOM copy

### 3. design — Exterior/interior

- **3D role:** Scroll-driven dolly around body
- **Asset:** model
- **Camera:** Scroll-Driven Dolly
- **Lighting:** Low-Key Rim Lighting
- **Motion:** Scroll-Scrubbed Timeline
- **Fallback:** static poster frame + full DOM copy

### 4. trim — Configure

- **3D role:** Material swap on real model
- **Asset:** model
- **Camera:** Scroll-Driven Dolly
- **Lighting:** Low-Key Rim Lighting
- **Motion:** Scroll-Scrubbed Timeline
- **Fallback:** static poster frame + full DOM copy

### 5. reserve — Reserve / CTA

- **3D role:** Type-led, quiet
- **Asset:** none — DOM only
- **Camera:** Scroll-Driven Dolly
- **Lighting:** Low-Key Rim Lighting
- **Motion:** Scroll-Scrubbed Timeline
- **Fallback:** DOM only

