# Anti-slop

AI-generated 3D sites fail in the same ways every time. This is the list, why each
one fails, and what to do instead. `3dpm slop` checks the code half of this list.

## The tells

### 1. Primitive hero
`new THREE.TorusKnotGeometry(1, 0.4, 200, 32)` with a glossy standard material.

Why it fails: it is a placeholder wearing a finished look. It says nothing about the
product, it is in every tutorial since 2012, and it is the fastest way for a client to
see "the AI made this".

Instead: the client's GLB. If there is no GLB: 3+ photos and a scanned/photogrammetry
pass, or a CC0 model that actually resembles the product, labelled as a stand-in.

### 2. Moving shape backdrop
A large circle, triangle, ring or blurred blob animating behind the headline.

Why: it has no informational or brand role. It also dates the site to the year it was
made. Motion that means nothing reads as filler.

Instead: if the page has no scene yet, don't fake one. A composed still of the real
product, type-led, is stronger than a fake 3D background.

### 3. Random particle cloud
`Float32Array` filled with `Math.random()`, `PointsMaterial`, additive blending.

Why: zero content, 200k vertices on a phone, and identical to every WebGL demo.

Instead: particles only when they represent something real (dust in a shaft of light,
a data distribution, filings around a magnet), placed from a texture or a real source,
capped at 2-5k on mobile.

### 4. Untextured default material
`MeshStandardMaterial({color: 0xffffff})` or `MeshNormalMaterial` on grey geometry.

Why: reads as "not finished". PBR without an environment renders black metal and
plastic gloss.

Instead: HDRI environment + a real texture set (ambientCG / Poly Haven) or a baked
texture from the client's product. Set `renderer.toneMapping = ACESFilmicToneMapping`
and an explicit `toneMappingExposure`.

### 5. Default AI palette
`#8b5cf6`, `#a855f7`, `from-purple-500 to-pink-500`, cyan-on-black neon.

Why: it is the house style of generated pages, and it has nothing to do with the brand.

Instead: sample the hero asset (the dominant colour of the product photo), or use the
brand palette. One accent, used once.

### 6. Placeholder copy
"Futuristic. Immersive. Cutting-edge." / lorem ipsum / "Coming soon".

Why: copy is layout. Invented copy forces a generic composition and hides the fact
that the brief is incomplete.

Instead: one sentence the visitor must understand in 3 seconds, one CTA. If the user
has not given it, ask.

### 7. Demo controls in production
`OrbitControls` with `autoRotate: true`; a "drag to explore" hint on a page that
scrolls; a GUI panel left in.

Why: it hands navigation to a control scheme the page doesn't use.

Instead: scroll drives the camera along a fixed path; pointer adds ≤ 0.15 units of
damped parallax. Free orbit is for configurators and only inside the canvas.

### 8. Everything is 3D
Nav, buttons, cards, footer all extruded or parallaxed.

Why: legibility and input cost. 3D should be the argument, not the wallpaper.

Instead: 3D in the hero and 1-2 narrative sections. DOM for everything you read or
click.

## Review checklist (human half)

- [ ] Every 3D object traces to a file in `ASSETS.md`.
- [ ] Hide the canvas: the page still reads and converts.
- [ ] The hero reads as the product in 3 seconds.
- [ ] Copy is specific. No buzzwords, no fake numbers.
- [ ] Palette traces to brand or hero asset.
- [ ] Each animation has a one-line purpose in `MOTION.md`.
- [ ] Reduced motion shows a composed still.
- [ ] Mobile: fewer beats, DPR clamped, no idle motion.
- [ ] No console errors; context loss handled with a poster.

## Code check

```bash
python scripts/3dpm.py slop ./my-project
```

Scores: ≥85 clean, 60-84 watch, <60 slop-risk. Any `high` finding exits 1 regardless of score. High findings:
`primitive-hero`, `normal-material`, `random-particles`, `lorem-ipsum`.

A finding is a signal, not a verdict. If the product *is* a sphere, say so in
`SCENE_PLAN.md` and move on — but write the reason down.
