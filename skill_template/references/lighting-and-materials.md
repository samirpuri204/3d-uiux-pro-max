# Lighting and materials

## Start with an HDRI, not with lights

An HDRI gives you reflections, ambient fill and a plausible colour cast in one file.
Metal without IBL renders black. Gloss without IBL renders plastic.

```js
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';

const hdr = await new RGBELoader().loadAsync('/assets/hdri/studio_small_03_1k.hdr');
hdr.mapping = THREE.EquirectangularReflectionMapping;
scene.environment = hdr;
scene.background = null;            // transparent canvas over CSS background
scene.environmentIntensity = 0.8;

renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.outputColorSpace = THREE.SRGBColorSpace;
```

R3F:

```jsx
<Environment files="/assets/hdri/studio_small_03_1k.hdr" environmentIntensity={0.8} />
```

Rules:
- 1k on mobile, 2k on desktop. 4k only for a hero close-up on a large screen.
- Studio HDRI for products, outdoor for architecture/automotive exteriors.
- `background = null` + CSS background is usually better than showing the HDRI:
  it keeps the page palette and avoids a visible horizon line.
- `environmentIntensity` 0.6-1.0. Over 1.2 everything blows out.

## Adding lights on top

Only to shape. A key light at 30-45° off-axis, 1-2 stops over the environment.
Shadows: one directional light with `shadow.mapSize 1024-2048`, tight
`shadow.camera` bounds around the subject, `shadow.bias -0.0005`.

Do not add three point lights and an ambient "because the tutorial did".

## PBR values that read correctly

| Material | metalness | roughness | Notes |
|---|---|---|---|
| Brushed metal | 1.0 | 0.25-0.4 | Needs HDRI or it's black |
| Polished chrome | 1.0 | 0.05-0.12 | Use a sharp HDRI, avoid blurring |
| Plastic | 0.0 | 0.4-0.6 | Add `clearcoat` for gloss plastic |
| Rubber / matte | 0.0 | 0.8-0.95 | |
| Ceramic | 0.0 | 0.15-0.3 | `clearcoat: 1`, `clearcoatRoughness: 0.1` |
| Glass | 0.0 | 0.0-0.1 | `transmission: 1`, `ior: 1.5`, `thickness` > 0 |
| Fabric | 0.0 | 0.9-1.0 | `sheen` for velvet |

- Always set `colorSpace = SRGBColorSpace` on albedo/emissive maps; leave normal,
  roughness, metalness, AO as linear (`NoColorSpace`).
- Textures: 1k-2k, KTX2 for production. `anisotropy = renderer.capabilities.getMaxAnisotropy()`.
- Never `MeshNormalMaterial` in a deliverable.
- `flatShading` is a style choice — use it deliberately on low-poly, not by accident.

## Ground and contact

A shadow catcher is what makes an object sit in a space:

```js
const ground = new THREE.Mesh(
  new THREE.PlaneGeometry(20, 20),
  new THREE.ShadowMaterial({ opacity: 0.25 })
);
ground.rotation.x = -Math.PI / 2;
ground.receiveShadow = true;
```

Or bake a contact shadow into the poster. Floating objects with no shadow read as
stickers.

## Colour management checklist

- [ ] `renderer.outputColorSpace = SRGBColorSpace`
- [ ] `renderer.toneMapping = ACESFilmicToneMapping`, exposure 0.8-1.2
- [ ] Albedo maps marked sRGB; data maps linear
- [ ] `scene.environment` set from a real HDRI
- [ ] Background either transparent or a designed colour, never default black
- [ ] No pure `#000` / `#fff` in the DOM palette (use near-black / off-white)
