# Accessibility

A canvas is a black box to a screen reader and a trap for a keyboard. Both are fixable.

## Structure

- The DOM carries the page: `h1`, sections, copy, CTA, footer. The canvas is
  `aria-hidden="true"` and `tabindex="-1"` — it is decoration over a complete page.
- If the 3D *is* the content (configurator, viewer), give it a labelled container
  (`role="application"` is a last resort), keyboard controls, and a text alternative
  that states the same information.
- Heading order never depends on scroll position.

## Keyboard

- Every interactive control is a real `<button>`, `<a>`, `<input>`. No clickable divs.
- Visible focus: `:focus-visible { outline: 2px solid var(--color-accent); outline-offset: 3px; }`.
- Canvas interactions (drag, orbit) have keyboard equivalents: arrows orbit, `+/-` zoom,
  `0` reset. Show the keys on screen once.
- Focus order matches visual order; no focus traps.

## Motion

- `prefers-reduced-motion: reduce` → no scrubbed camera, no idle rotation, no
  parallax; a composed still per section.
- No flashing above 3 Hz. No large-area luminance flashes.
- Nothing moves while the user reads: no auto-scrolling, no marquee over body copy.

## Colour and contrast

- Body text ≥ 4.5:1 against its actual background. Text over a canvas needs a scrim
  or a solid panel — a photo behind text is not a contrast guarantee.
- Never encode meaning in colour alone (variant swatches need a label or tick).
- Focus ring contrast ≥ 3:1 against adjacent colours.

## Fallback

- No WebGL → poster + full copy + working links.
- Images and video need `alt` / captions.
- Loading states announce themselves (`aria-busy`, live region), and errors are text,
  not a spinner that never ends.

## Test list

- [ ] Tab through the whole page: every control reachable, focus visible.
- [ ] Screen reader: the page reads in order and makes sense with the canvas hidden.
- [ ] Zoom to 200%: no clipped text, no horizontal scroll.
- [ ] Reduced motion on: no scrubbed camera.
- [ ] WebGL disabled: poster, copy, CTA all present.
- [ ] Contrast checked on text over the scene, not just on the flat palette.
