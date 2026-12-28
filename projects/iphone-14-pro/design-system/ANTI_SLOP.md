# ANTI_SLOP.md — iPhone 14 Pro Max

The rules below are enforced twice: written here, and checked by `python scripts/3dpm.py slop <project-dir>`.

## Banned

| Tell | Why | Instead |
| --- | --- | --- |
| TorusKnot / Icosahedron / Sphere / Torus hero | Placeholder geometry, #1 AI tell | Real GLB or ask for one |
| Moving circle / triangle / blob backdrop | Decoration with no role | Narrative motion or a still |
| Random particle cloud | No content, heavy on mobile | Meaningful particles only |
| MeshNormalMaterial / wireframe default | Unfinished prototype look | PBR + HDRI |
| Neon purple→pink gradient | Default AI palette | Brand or asset-sampled palette |
| Lorem ipsum / 'futuristic, immersive' | Hides missing content | Real copy or ask |
| OrbitControls autoRotate | Demo habit, removes control | Scroll or user-driven |

## Review checklist

- [ ] Every 3D element is a real asset listed in ASSETS.md.
- [ ] The hero reads as the product in under 3 seconds with the canvas hidden.
- [ ] Copy is real and specific; no buzzwords.
- [ ] Colour palette traces to brand or hero asset.
- [ ] Motion has a stated purpose in MOTION.md.
- [ ] Reduced-motion path shows a composed still.
- [ ] Mobile: same story, fewer beats, DPR clamped.
- [ ] No console errors; context loss handled.

## Automatic check

```bash
python scripts/3dpm.py slop ./my-project
```

Exit code 1 on any `high` finding or when the score is below 60.
