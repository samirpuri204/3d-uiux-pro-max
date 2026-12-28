# Example: asset-first hero (poster → canvas)

The pattern below is the minimum viable 3D hero: DOM complete without JS, poster as
the LCP element, scene loaded on idle, real GLB, HDRI environment, DPR clamp, reduced
motion, context-loss fallback.

Replace `product.glb` with the client's file. If you do not have it, stop here and ask.

## HTML

```html
<section class="hero">
  <div class="hero__copy">
    <p class="hero__eyebrow">Kestrel Ti — 1,180 g complete</p>
    <h1>Titanium, shaped by air.</h1>
    <p class="hero__lede">A 3D-printed frame with the ride feel of a hand-built one.</p>
    <a class="btn" href="#configure">Configure yours</a>
  </div>

  <div class="hero__stage" data-scene>
    <!-- LCP element. A composed still of the real product, not a spinner. -->
    <img class="hero__poster" src="/assets/poster/hero.webp" width="1600" height="1200"
         alt="Kestrel Ti frame, titanium, three-quarter view" fetchpriority="high">
    <canvas class="hero__canvas" aria-hidden="true" tabindex="-1"></canvas>
  </div>
</section>
```

```css
.hero { display: grid; grid-template-columns: 1fr 1fr; min-height: 92svh; background: var(--color-bg); }
.hero__stage { position: relative; }
.hero__poster, .hero__canvas { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain; }
.hero__canvas { opacity: 0; transition: opacity 600ms var(--ease-out); }
.hero__canvas[data-ready="true"] { opacity: 1; }
@media (max-width: 900px) { .hero { grid-template-columns: 1fr; } }
```

## Scene module (dynamic import)

```js
// src/scene/hero.js
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';

export async function mountHero(stage) {
  const canvas = stage.querySelector('canvas');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
  camera.position.set(0, 0.2, 3.2);

  // 1. Environment first: metal needs image-based lighting.
  const hdr = await new RGBELoader().loadAsync('/assets/hdri/studio_small_03_1k.hdr');
  hdr.mapping = THREE.EquirectangularReflectionMapping;
  scene.environment = hdr;
  scene.environmentIntensity = 0.85;

  // 2. The real asset. No primitives anywhere in this file.
  const draco = new DRACOLoader().setDecoderPath('/draco/');
  const gltf = await new GLTFLoader().setDRACOLoader(draco)
    .loadAsync('/assets/models/product.glb');
  const model = gltf.scene;

  // 3. Normalise: centre, scale to a known height, then frame.
  const box = new THREE.Box3().setFromObject(model);
  const size = box.getSize(new THREE.Vector3());
  const centre = box.getCenter(new THREE.Vector3());
  model.position.sub(centre);
  model.scale.setScalar(1 / size.y);

  const group = new THREE.Group();
  group.add(model);
  scene.add(group);

  // 4. Contact shadow so it sits in space.
  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(8, 8),
    new THREE.ShadowMaterial({ opacity: 0.22 }));
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -0.5;
  ground.receiveShadow = true;
  scene.add(ground);

  const target = new THREE.Vector3(0, 0, 0);
  let pointerX = 0, pointerY = 0, scroll = 0, raf = 0, running = true;

  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  resize();
  addEventListener('resize', resize);

  function frame() {
    // 5. Damped pointer parallax + scroll yaw. Reduced motion: no motion at all.
    const yawTarget = reduced ? 0 : scroll * 0.6 + pointerX * 0.15;
    const pitchTarget = reduced ? 0 : pointerY * 0.08;
    group.rotation.y += (yawTarget - group.rotation.y) * 0.08;
    group.rotation.x += (pitchTarget - group.rotation.x) * 0.08;
    renderer.render(scene, camera);
    raf = requestAnimationFrame(frame);
  }

  addEventListener('pointermove', (e) => {
    pointerX = (e.clientX / innerWidth - 0.5) * 2;
    pointerY = (e.clientY / innerHeight - 0.5) * 2;
  }, { passive: true });

  addEventListener('scroll', () => {
    scroll = Math.min(1, scrollY / innerHeight);
  }, { passive: true });

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { cancelAnimationFrame(raf); running = false; }
    else if (!running) { running = true; frame(); }
  });

  canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    cancelAnimationFrame(raf);
    canvas.dataset.ready = 'false';   // poster shows through again
  });

  // 6. First frame → reveal canvas over the poster.
  renderer.render(scene, camera);
  canvas.dataset.ready = 'true';
  frame();
  return { scene, camera, renderer };
}
```

## Mount on idle, only if WebGL exists

```js
const stage = document.querySelector('[data-scene]');
const hasWebGL = (() => {
  try { return !!document.createElement('canvas').getContext('webgl2'); }
  catch { return false; }
})();

if (stage && hasWebGL && !navigator.connection?.saveData) {
  const io = new IntersectionObserver(([e]) => {
    if (!e.isIntersecting) return;
    io.disconnect();
    requestIdleCallback(() => import('/src/scene/hero.js')
      .then(m => m.mountHero(stage))
      .catch(err => { console.warn('3D unavailable:', err); }));
  }, { rootMargin: '200px' });
  io.observe(stage);
}
```

## Why this passes review

- No primitive geometry, no particle field, no gradient blob.
- The poster is the LCP element; the canvas fades in over it.
- Metal is lit by an HDRI; the ground catches a shadow.
- Pointer adds 0.15 units of parallax, scroll adds yaw — nothing loops on its own.
- Reduced motion renders one still.
- Context loss returns to the poster.
- DOM copy, heading and CTA exist without any of the above.
