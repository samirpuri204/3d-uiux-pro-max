# Camera and motion

## Camera

- **FOV 35°** for product (less distortion, more "photographed"). 50° only for
  interiors where you need width.
- **Damped everything.** `current += (target - current) * 0.08` per frame, or
  `MathUtils.damp(current, target, lambda, dt)`. Never assign scroll straight to the
  camera; it feels like a broken mouse wheel.
- **Fixed path, not free orbit,** on marketing pages. `CatmullRomCurve3` with
  `curveType: 'catmullrom'`, `tension: 0.5`, 4-6 control points.
- **Look-at target moves too.** Moving the camera only makes the object slide out of
  frame. Animate a target point and `camera.lookAt(target)`.
- **Near/far tight.** `near: 0.1`, `far: 100`. A 1-100000 range kills depth precision.
- **Normalise the subject.** After load: `box.setFromObject(model)`, centre it, scale
  to a known height (e.g. 1.0), then place the camera relative to that.

## Scroll choreography

Map scroll to a 0-1 progress for the section, then to camera state:

```js
const t = clamp((scrollY - start) / (end - start), 0, 1);
const eased = t * t * (3 - 2 * t);           // smoothstep
camera.position.copy(curve.getPointAt(eased));
target.copy(curve2.getPointAt(eased));
camera.lookAt(target);
```

Beats: rest → push-in → 3/4 view → detail → pull back → hold. Three beats on mobile.

Use a scroll library only if you need pinning (GSAP ScrollTrigger, Lenis for smooth
scroll). For a single scene, raw `scroll` + `requestAnimationFrame` is less to debug.
If you use Lenis, drive `ScrollTrigger.update` from its `scroll` event and do not
enable both smooth scroll and `scroll-behavior: smooth`.

## Object motion

- Idle rotation: max 0.05 rad/s, only if it aids reading the silhouette, never on
  mobile, never under reduced motion.
- Hover: 2-4° tilt or 1-2% scale, 180ms, ease-out. Not both at once.
- Material/colour transitions: 300-500ms on `color`, `roughness`, `metalness`.
- Entrance: 900-1600ms, once, on first paint. Never re-play on scroll back.

## Timing tokens

| Token | Value | Use |
|---|---|---|
| fast | 180ms | hover, focus, small UI |
| base | 420ms | section transitions |
| slow | 900ms | camera settle |
| scene | 1600ms | intro reveal |
| ease-out | `cubic-bezier(0.16, 1, 0.3, 1)` | entrances, UI |
| ease-scene | `power2.inOut` | camera and object moves |

## Reduced motion

`matchMedia('(prefers-reduced-motion: reduce)')`:

- No scroll-scrubbed camera. Render one composed still per section.
- No idle rotation, no entrance animation.
- Keep every piece of copy and every CTA.
- Durations collapse to 1ms in `tokens.css`.

## Performance of motion

- One `requestAnimationFrame` loop for the whole app. No per-component loops.
- Pause on `document.hidden` and when the canvas leaves the viewport.
- Do not animate layout properties in DOM; transform and opacity only.
- Scroll listeners: `{passive: true}`, or use IntersectionObserver + rAF.
