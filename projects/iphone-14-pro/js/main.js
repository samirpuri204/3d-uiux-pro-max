import * as THREE from 'three';
import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';

/* ---------------------------------------------------------------- geometry
   Authored approximation of an iPhone 14 Pro Max: rounded-rectangle extrusion
   for the stainless band, inset glass, camera plateau with three lenses,
   Dynamic Island pill, side buttons. This is NOT Apple CAD — see footer. */

const W = 0.72, H = 1.47, D = 0.068, R = 0.115, BEVEL = 0.009;

function roundedRect(w, h, r) {
  const s = new THREE.Shape();
  const x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0, false);
  s.lineTo(x + w, y + h - r);
  s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2, false);
  s.lineTo(x + r, y + h);
  s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI, false);
  s.lineTo(x, y + r);
  s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5, false);
  return s;
}

// ShapeGeometry emits UVs in shape units, not 0..1. Without this the texture
// samples a single corner and the display renders as a grey smudge.
function normalizeUVs(geo) {
  geo.computeBoundingBox();
  const bb = geo.boundingBox;
  const sx = 1 / (bb.max.x - bb.min.x), sy = 1 / (bb.max.y - bb.min.y);
  const uv = geo.attributes.uv;
  for (let i = 0; i < uv.count; i++) {
    uv.setXY(i, (uv.getX(i) - bb.min.x) * sx, (uv.getY(i) - bb.min.y) * sy);
  }
  uv.needsUpdate = true;
  return geo;
}

function wallpaperTexture() {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 1024;
  const g = c.getContext('2d');
  g.fillStyle = '#0d0912';
  g.fillRect(0, 0, 512, 1024);
  const blobs = [
    [120, 260, 340, 'rgba(120,86,190,.55)'],
    [400, 520, 300, 'rgba(186,120,214,.34)'],
    [180, 830, 320, 'rgba(70,48,120,.55)'],
  ];
  for (const [x, y, r, col] of blobs) {
    const grd = g.createRadialGradient(x, y, 0, x, y, r);
    grd.addColorStop(0, col);
    grd.addColorStop(1, 'rgba(13,9,18,0)');
    g.fillStyle = grd;
    g.fillRect(0, 0, 512, 1024);
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

function buildPhone() {
  const phone = new THREE.Group();

  // --- stainless band ------------------------------------------------------
  const bandGeo = new THREE.ExtrudeGeometry(roundedRect(W, H, R), {
    depth: D, bevelEnabled: true, bevelThickness: BEVEL, bevelSize: BEVEL,
    bevelSegments: 4, curveSegments: 14,
  });
  bandGeo.center();
  const bandMat = new THREE.MeshPhysicalMaterial({
    color: 0x4E4459, metalness: 1, roughness: 0.3, clearcoat: 0.15,
    clearcoatRoughness: 0.25, envMapIntensity: 1.15,
  });
  const band = new THREE.Mesh(bandGeo, bandMat);
  phone.add(band);

  const halfDepth = (D + BEVEL * 2) / 2;

  // --- front glass + display ----------------------------------------------
  const glassGeo = normalizeUVs(new THREE.ShapeGeometry(roundedRect(W - 0.012, H - 0.012, R - 0.008), 20));
  const glassMat = new THREE.MeshPhysicalMaterial({
    color: 0x08070a, metalness: 0, roughness: 0.04, clearcoat: 1,
    clearcoatRoughness: 0.03, envMapIntensity: 0.45,
  });
  const glass = new THREE.Mesh(glassGeo, glassMat);
  glass.position.z = halfDepth + 0.0005;
  phone.add(glass);

  const screenGeo = normalizeUVs(new THREE.ShapeGeometry(roundedRect(W - 0.058, H - 0.058, R - 0.03), 20));
  const screenMat = new THREE.MeshPhysicalMaterial({
    map: wallpaperTexture(), roughness: 0.22, metalness: 0, clearcoat: 0.8,
    clearcoatRoughness: 0.08, envMapIntensity: 0.3,
  });
  const screen = new THREE.Mesh(screenGeo, screenMat);
  screen.position.z = halfDepth + 0.0015;
  phone.add(screen);

  // --- Dynamic Island ------------------------------------------------------
  const islandGeo = new THREE.ShapeGeometry(roundedRect(0.2, 0.056, 0.028), 16);
  const island = new THREE.Mesh(islandGeo, new THREE.MeshBasicMaterial({ color: 0x000000 }));
  island.position.set(0, H / 2 - 0.105, halfDepth + 0.0022);
  phone.add(island);

  // --- camera plateau ------------------------------------------------------
  const plateauGeo = new THREE.ExtrudeGeometry(roundedRect(0.36, 0.36, 0.085), {
    depth: 0.006, bevelEnabled: true, bevelThickness: 0.004, bevelSize: 0.004,
    bevelSegments: 3, curveSegments: 12,
  });
  plateauGeo.center();
  const plateauMat = bandMat.clone();
  plateauMat.roughness = 0.14;
  plateauMat.color.multiplyScalar(0.86);
  const plateau = new THREE.Mesh(plateauGeo, plateauMat);
  plateau.position.set(-0.145, H / 2 - 0.25, -(halfDepth + 0.006));
  phone.add(plateau);

  const lensGlass = new THREE.MeshPhysicalMaterial({
    color: 0x020207, metalness: 0.05, roughness: 0.09, clearcoat: 0.35,
    clearcoatRoughness: 0.05, envMapIntensity: 0.22,
  });
  const lensBarrel = new THREE.MeshPhysicalMaterial({
    color: 0x15131a, metalness: 1, roughness: 0.42, envMapIntensity: 0.9,
  });
  const lensZ = -(halfDepth + 0.012);
  const lensSpots = [[-0.082, 0.082], [0.082, 0.082], [-0.082, -0.082]];
  for (const [lx, ly] of lensSpots) {
    const barrel = new THREE.Mesh(new THREE.CylinderGeometry(0.078, 0.078, 0.016, 40), lensBarrel);
    barrel.rotation.x = Math.PI / 2;
    barrel.position.set(-0.145 + lx, H / 2 - 0.25 + ly, lensZ);
    phone.add(barrel);

    const glassLens = new THREE.Mesh(new THREE.CircleGeometry(0.066, 40), lensGlass);
    glassLens.rotation.y = Math.PI;
    glassLens.position.set(-0.145 + lx, H / 2 - 0.25 + ly, lensZ - 0.009);
    phone.add(glassLens);

    const rim = new THREE.Mesh(new THREE.RingGeometry(0.066, 0.078, 40), bandMat);
    rim.rotation.y = Math.PI;
    rim.position.set(-0.145 + lx, H / 2 - 0.25 + ly, lensZ - 0.0085);
    phone.add(rim);
  }
  // flash + LiDAR
  const flash = new THREE.Mesh(new THREE.CircleGeometry(0.016, 24),
    new THREE.MeshBasicMaterial({ color: 0xf6e9c8 }));
  flash.rotation.y = Math.PI;
  flash.position.set(-0.145 + 0.082, H / 2 - 0.25 - 0.082, lensZ - 0.0085);
  phone.add(flash);
  const lidar = new THREE.Mesh(new THREE.CircleGeometry(0.02, 24), lensGlass);
  lidar.rotation.y = Math.PI;
  lidar.position.set(-0.145 - 0.082, H / 2 - 0.25 + 0.0, lensZ - 0.0085);
  phone.add(lidar);

  // --- side buttons --------------------------------------------------------
  const btnMat = bandMat;
  const mk = (w, h, d, x, y) => {
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), btnMat);
    b.position.set(x, y, 0);
    phone.add(b);
  };
  mk(0.016, 0.22, 0.03, W / 2 + 0.004, 0.22);     // power
  mk(0.016, 0.11, 0.03, -W / 2 - 0.004, 0.3);     // volume up
  mk(0.016, 0.11, 0.03, -W / 2 - 0.004, 0.15);    // volume down
  mk(0.012, 0.045, 0.022, -W / 2 - 0.003, 0.44);  // mute

  // subtle floor reflection: a dark disc under the device
  phone.userData.bandMat = bandMat;
  phone.userData.plateauMat = plateauMat;
  return phone;
}

/* ------------------------------------------------------------------ scene */

async function init() {
  const stage = document.getElementById('stage');
  const canvas = stage.querySelector('.stage__canvas');
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;

  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
  } catch { return; }

  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 40);
  camera.position.set(0, 0.02, 4.55);

  // image-based lighting from a real CC0 HDRI (Poly Haven)
  const hdr = await new RGBELoader().loadAsync('assets/hdri/blocky_photo_studio_1k.hdr');
  hdr.mapping = THREE.EquirectangularReflectionMapping;
  scene.environment = hdr;
  scene.environmentIntensity = 0.8;

  // one soft key to shape the band highlight
  const key = new THREE.DirectionalLight(0xffffff, 1.1);
  key.position.set(2.4, 2.2, 3.0);
  scene.add(key);
  const fill = new THREE.DirectionalLight(0xa89ad6, 0.45);
  fill.position.set(-3, -1, 2);
  scene.add(fill);

  const phone = buildPhone();
  phone.rotation.set(0.05, 2.62, 0);
  scene.add(phone);

  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  resize();
  addEventListener('resize', resize);

  // scroll → rotation, damped
  let scrollT = 0, pointerX = 0, pointerY = 0, raf = 0, running = true;
  const hero = document.querySelector('.hero');

  function onScroll() {
    const span = Math.max(1, hero.offsetHeight * 0.9);
    scrollT = Math.min(1, Math.max(0, scrollY / span));
  }
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  stage.addEventListener('pointermove', (e) => {
    const r = stage.getBoundingClientRect();
    pointerX = ((e.clientX - r.left) / r.width - 0.5) * 2;
    pointerY = ((e.clientY - r.top) / r.height - 0.5) * 2;
  }, { passive: true });
  stage.addEventListener('pointerleave', () => { pointerX = 0; pointerY = 0; });

  // keyboard rotation (accessibility)
  let keyOffset = 0;
  stage.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowLeft') { keyOffset -= 0.18; e.preventDefault(); }
    if (e.key === 'ArrowRight') { keyOffset += 0.18; e.preventDefault(); }
    drain();
  });

  function targetYaw() {
    return 2.62 - (reduced ? 0 : scrollT * 2.2) + keyOffset;
  }

  function draw() {
    const yaw = targetYaw();
    phone.rotation.y += (yaw - phone.rotation.y) * 0.1;
    const tiltX = reduced ? 0.05 : 0.05 + pointerY * 0.05;
    phone.rotation.x += (tiltX - phone.rotation.x) * 0.08;
    const drift = reduced ? 0 : pointerX * 0.1;
    phone.position.x += (drift - phone.position.x) * 0.06;
    renderer.render(scene, camera);
  }

  function loop() {
    draw();
    raf = requestAnimationFrame(loop);
  }

  function drain() {
    if (reduced) draw();
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { cancelAnimationFrame(raf); running = false; }
    else if (!running && !reduced) { running = true; loop(); }
  });

  canvas.addEventListener('webglcontextlost', (e) => {
    e.preventDefault();
    cancelAnimationFrame(raf);
    canvas.dataset.ready = 'false';
  });

  // finishes
  const label = document.getElementById('finishLabel');
  document.querySelectorAll('.swatch').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.swatch').forEach((b) => b.setAttribute('aria-pressed', 'false'));
      btn.setAttribute('aria-pressed', 'true');
      phone.userData.bandMat.color.set(btn.dataset.color);
      phone.userData.plateauMat.color.set(btn.dataset.color).multiplyScalar(0.86);
      label.textContent = btn.dataset.name;
      if (reduced) draw();
    });
  });

  // first frame, then fade the canvas over the poster
  renderer.render(scene, camera);
  canvas.dataset.ready = 'true';
  if (!reduced) loop();
  window.__SCENE_READY = true;
}

init().catch((err) => { console.warn('3D unavailable:', err); });
