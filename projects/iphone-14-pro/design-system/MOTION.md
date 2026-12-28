# MOTION.md — iPhone 14 Pro Max

- Motion pattern: **Scroll-Scrubbed Timeline** — GSAP timeline scrubbed by scroll; pin sections during the sequence.
- Scroll pattern: **—** — 

## Choreography

| Scroll % | Camera | Subject | UI |
| --- | --- | --- | --- |
| 0–15 | Rest position, slow push-in | Hero at 0° yaw | Headline + single CTA |
| 15–35 | Dolly to 3/4 view | Rotate 25° on Y | Subhead fades, caption appears |
| 35–60 | Detail framing | Highlight real feature node | Feature copy replaces subhead |
| 60–80 | Pull back | Return to front | Proof / numbers |
| 80–100 | Hold | Still | CTA + footer, DOM only |

## Timing

| Token | Value | Use |
| --- | --- | --- |
| --dur-fast | 180ms | Hover, focus, small UI |
| --dur-base | 420ms | Section transitions |
| --dur-slow | 900ms | Camera settle |
| --dur-scene | 1600ms | Intro reveal |
| --ease-out | cubic-bezier(0.16, 1, 0.3, 1) | Entrances, UI |
| --ease-scene | power2.inOut | Camera and object moves |

## Reduced motion

`prefers-reduced-motion: reduce` → no scroll-scrubbed camera, no idle rotation. Show one composed still per section (the poster frame), keep all copy and CTAs. Durations collapse to 1ms via tokens.css.

## Mobile

- Same story, fewer beats: 3 camera states instead of 5.
- No pointer parallax; device orientation only with permission and ±3°.
- Idle motion off. Scroll-driven only, clamped to 60fps target.
