# Stack notes

## Choose the smallest thing that does the job

| Situation | Use |
|---|---|
| One product, rotate + zoom, nothing else | `<model-viewer>` (a11y, poster, AR for free) |
| Static site, one hero scene | vanilla three.js module, dynamic import |
| Existing React/Next app | React Three Fiber + drei |
| Configurator with lots of state | R3F (state lives in React) or vanilla + a small store |
| Video-like 3D that must be pixel-identical everywhere | pre-rendered video / image sequence |

Do not reach for R3F in a plain HTML page just because the examples are React.

## three.js (vanilla)

```js
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';

const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;

const draco = new DRACOLoader().setDecoderPath('/draco/');
const gltf = new GLTFLoader().setDRACOLoader(draco);
```

Import from `three/examples/jsm/...` (or `three/addons/...` in newer versions) — never
from a CDN in production. Bundle it.

## React Three Fiber

```jsx
import { Canvas } from '@react-three/fiber';
import { Environment, useGLTF, useProgress } from '@react-three/drei';
import { Suspense } from 'react';

<Canvas dpr={[1, 1.75]} gl={{ antialias: true, alpha: true }} camera={{ fov: 35 }}>
  <Suspense fallback={null}>
    <Environment files="/assets/hdri/studio_1k.hdr" environmentIntensity={0.8} />
    <Hero url="/assets/models/product.glb" />
  </Suspense>
</Canvas>
```

- `useGLTF.preload('/assets/models/product.glb')` for the hero.
- `dpr={[1, 1.75]}` lets drei clamp for you.
- Do not wrap the whole page in `<Canvas>`; the canvas is a layer.
- `frameloop="demand"` when the scene is static — it stops the idle loop.

## model-viewer

```html
<script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/4.0.0/model-viewer.min.js"></script>
<model-viewer src="/assets/models/product.glb" poster="/assets/poster.webp"
  camera-controls auto-rotate-delay="0" shadow-intensity="1" exposure="1"
  alt="Kestrel Ti frame, titanium, side view"></model-viewer>
```

Self-host the script for production. It gives you poster, a11y, AR and a fallback
without writing a renderer. It cannot do scroll-driven camera paths.

## Scroll

- Raw scroll + rAF: fine for one section.
- **GSAP ScrollTrigger**: pinning, timelines, precise start/end. Set
  `scrub: 0.5-1` for smoothing; do not also use CSS smooth scroll.
- **Lenis**: inertial scroll. Drive ScrollTrigger from it:

```js
const lenis = new Lenis();
lenis.on('scroll', ScrollTrigger.update);
gsap.ticker.add((t) => lenis.raf(t * 1000));
```

Pick one smooth-scroll mechanism. Two of them fight.

## Loaders and compression

- `DRACOLoader` for `.glb` with Draco; copy `draco_decoder.wasm` into `public/draco/`.
- `KTX2Loader` for `.ktx2` textures; needs `basis_transcoder.wasm`.
- `MeshoptDecoder` if you compressed with meshopt.
- Convert: `gltf-transform optimize in.glb out.glb --texture-compress ktx2`.

## File layout

```
public/assets/{models,hdri,textures,poster}/   shipped assets
src/scene/                                     renderer code, no DOM
src/dom/                                       copy, nav, CTA
design-system/<slug>/                          decisions
```

Assets in `public/`, not `src/`, so they are not bundled into JS.
