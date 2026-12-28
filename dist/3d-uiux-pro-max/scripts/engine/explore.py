"""Bounded scroll / interaction exploration for 3D websites.

The teardown engine takes one screenshot per viewport. That cannot tell a
static page from a scroll-choreographed one. This module does what the audit
asked for, in a deliberately bounded way:

  * opens the page under the same egress policy as teardown
  * records the initial state
  * scrolls in N steps, screenshots each, and notes whether the frame changed
  * detects *structures* that indicate scroll choreography (sticky/fixed
    sections, scroll-snap, canvases, smooth-scroll libraries)
  * hovers a few safe elements and drags the canvas, capturing the result
  * stops at a wall-clock budget

It reports observations, not interpretations: "the frame changed between y=0
and y=900 with two sticky sections present" is an observation. "A cinematic
scroll-driven camera" would be an interpretation and is not emitted.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from pathlib import Path

from . import paths
from .safety import is_allowed_url


@dataclass
class ExploreConfig:
    viewport: tuple[int, int] = (1440, 900)
    nav_timeout_ms: int = 20000
    max_scroll_steps: int = 6
    settle_ms: int = 600
    max_screenshots: int = 8
    max_interactions: int = 3
    max_seconds: float = 45.0
    hover_probe: bool = True
    drag_probe: bool = True


@dataclass
class ExploreResult:
    url: str
    started_at: str
    viewport: list[int]
    doc_height: int = 0
    structures: dict = field(default_factory=dict)
    states: list[dict] = field(default_factory=list)
    interactions: list[dict] = field(default_factory=list)
    blocked_requests: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    stopped_early: str | None = None
    elapsed_s: float = 0.0
    limits: dict = field(default_factory=dict)
    observations: list[str] = field(default_factory=list)


def plan_scroll_steps(doc_height: int, viewport_h: int, steps: int) -> list[int]:
    """Evenly spaced scroll offsets from 0 to max scroll, inclusive."""
    steps = max(1, int(steps))
    max_scroll = max(0, doc_height - viewport_h)
    if max_scroll == 0:
        return [0]
    return sorted({int(round(max_scroll * i / steps)) for i in range(steps + 1)})


_STRUCTURE_JS = r"""
() => {
  const fixed = document.querySelectorAll('body *');
  let sticky = 0, fixedCount = 0, canvases = 0, snap = 0;
  const sections = new Set();
  for (const el of fixed) {
    const cs = getComputedStyle(el);
    if (cs.position === 'sticky') { sticky++; sections.add(el.parentElement); }
    if (cs.position === 'fixed') fixedCount++;
    if (el.tagName === 'CANVAS') canvases++;
  }
  const html = getComputedStyle(document.documentElement);
  const body = getComputedStyle(document.body);
  if ((html.scrollSnapType || '').includes('y')) snap++;
  if ((body.scrollSnapType || '').includes('y')) snap++;
  const gl = !!document.querySelector('canvas');
  return {
    sticky, fixed: fixedCount, canvases, scroll_snap: snap,
    lenis: document.documentElement.classList.contains('lenis') ||
           !!document.querySelector('.lenis'),
    scroll_trigger: typeof window.ScrollTrigger !== 'undefined',
    gsap: typeof window.gsap !== 'undefined',
    section_count: document.querySelectorAll('section').length,
    canvas_present: gl,
  };
}
"""


def _sha(b: bytes) -> str:
    return hashlib.sha1(b).hexdigest()[:12]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def classify_motion(result: dict) -> dict:
    """Turn one ExploreResult into conservative motion labels.

    Labels are named after what was observed. Nothing here claims a camera
    path, an axis, a duration or a coordinate.
    """
    st = result.get("structures") or {}
    states = result.get("states") or []
    steps = max(0, len(states) - 1)
    changed = sum(1 for x in states[1:] if x.get("changed"))
    ratio = (changed / steps) if steps else 0.0
    canvas = bool(st.get("canvas_present"))
    pinned = int(st.get("sticky") or 0)
    drag = next((i for i in (result.get("interactions") or []) if i["type"] == "drag"), None)
    last_state_sha = states[-1].get("sha") if states else None
    drag_changed = bool(drag and last_state_sha and drag.get("sha") != last_state_sha)

    labels: list[dict] = []
    if pinned:
        labels.append({"label": "pinned-scroll-sections", "confidence": "confirmed",
                       "evidence": f"{pinned} element(s) computed position:sticky"})
    if st.get("fixed"):
        labels.append({"label": "fixed-overlay-layer", "confidence": "confirmed",
                       "evidence": f"{st['fixed']} element(s) computed position:fixed"})
    if canvas and pinned and ratio >= 0.4:
        labels.append({"label": "scroll-scrubbed-canvas", "confidence": "probable",
                       "evidence": f"canvas present, {pinned} sticky element(s), "
                                   f"{changed}/{steps} scroll steps changed the frame"})
    if canvas and drag_changed:
        labels.append({"label": "pointer-responsive-canvas", "confidence": "probable",
                       "evidence": "drag on canvas produced a different frame"})
    if canvas and not pinned and ratio >= 0.6:
        labels.append({"label": "scroll-reactive-canvas", "confidence": "probable",
                       "evidence": f"{changed}/{steps} scroll steps changed a canvas page"})
    if st.get("scroll_trigger") or st.get("lenis"):
        labels.append({"label": "smooth-scroll-library", "confidence": "probable",
                       "evidence": "ScrollTrigger" if st.get("scroll_trigger") else "lenis"})
    if canvas:
        labels.append({"label": "canvas-scene", "confidence": "confirmed",
                       "evidence": "canvas element present"})

    return {"labels": labels, "frame_changes": f"{changed}/{steps}",
            "change_ratio": round(ratio, 2), "pinned_sections": pinned,
            "canvas": canvas, "drag_changed_frame": drag_changed,
            "note": "observations only; no camera coordinates or durations are claimed"}


def compact(result: dict) -> dict:
    """Small, storable summary of an exploration (no screenshot bytes)."""
    motion = classify_motion(result)
    return {"doc_height": result.get("doc_height"),
            "states": [{"scroll_y": s_["scroll_y"], "changed": s_["changed"],
                        "screenshot": s_["screenshot"]} for s_ in result.get("states", [])],
            "interactions": [{"type": i["type"], "target": i["target"]}
                             for i in result.get("interactions", [])],
            "structures": result.get("structures"),
            "motion": motion,
            "errors": result.get("errors", []),
            "stopped_early": result.get("stopped_early")}


def explore(url: str, out_dir: str | Path | None = None,
            config: ExploreConfig | None = None, *, run_id: str | None = None) -> dict:
    """Explore one page. Returns a JSON-serialisable result dict."""
    from playwright.sync_api import sync_playwright

    cfg = config or ExploreConfig()
    # Loopback is refused by the egress policy. Tests of this module run against
    # a local fixture server, so they opt in explicitly; production never sets this.
    local_ok = os.environ.get("3DPM_ALLOW_LOCAL") == "1" and url.startswith(
        ("http://127.0.0.1", "http://localhost"))

    def allowed(u: str) -> bool:
        return is_allowed_url(u) or (local_ok and u.startswith(
            ("http://127.0.0.1", "http://localhost")))

    if not allowed(url):
        raise ValueError(f"url blocked by egress policy: {url}")
    out = Path(out_dir) if out_dir else paths.DATA_DIR / "explore"
    out.mkdir(parents=True, exist_ok=True)
    run_id = run_id or hashlib.sha1(url.encode()).hexdigest()[:12]
    shots = paths.DATA_DIR / "screenshots" / run_id
    shots.mkdir(parents=True, exist_ok=True)

    res = ExploreResult(url=url, started_at=_now(), viewport=list(cfg.viewport),
                        limits=asdict(cfg))
    t0 = time.monotonic()
    blocked: list[str] = []

    def elapsed() -> float:
        return time.monotonic() - t0

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
        try:
            ctx = browser.new_context(viewport={"width": cfg.viewport[0], "height": cfg.viewport[1]},
                                      accept_downloads=False, device_scale_factor=1)
            page = ctx.new_page()

            def guard(route):
                req = route.request
                try:
                    main = req.is_navigation_request() and req.frame == page.main_frame
                except Exception:
                    main = False
                if main or allowed(req.url):
                    route.continue_()
                else:
                    blocked.append(req.url[:200])
                    route.abort()

            page.route("**/*", guard)
            page.goto(url, timeout=cfg.nav_timeout_ms, wait_until="domcontentloaded")
            page.wait_for_timeout(cfg.settle_ms)

            res.doc_height = page.evaluate("document.documentElement.scrollHeight")
            res.structures = page.evaluate(_STRUCTURE_JS) or {}

            def shot(name: str) -> tuple[str, bytes]:
                data = page.screenshot(type="png")
                p = shots / f"{name}.png"
                p.write_bytes(data)
                return str(p), data

            prev_hash = None
            steps = plan_scroll_steps(res.doc_height, cfg.viewport[1], cfg.max_scroll_steps)
            for i, y in enumerate(steps):
                if len(res.states) >= cfg.max_screenshots:
                    res.stopped_early = "max_screenshots"
                    break
                if i and elapsed() > cfg.max_seconds:
                    res.stopped_early = "time_budget"
                    break
                if i:
                    page.evaluate("(y) => window.scrollTo(0, y)", y)
                    page.wait_for_timeout(cfg.settle_ms)
                path, data = shot(f"explore-{i:02d}")
                h = _sha(data)
                res.states.append({
                    "index": i, "scroll_y": y, "screenshot": path,
                    "sha": h, "changed": (prev_hash is not None and h != prev_hash),
                })
                prev_hash = h

            # hover probes on safe targets only
            if cfg.hover_probe and elapsed() < cfg.max_seconds:
                targets = page.evaluate(r"""
                () => {
                  const out = [];
                  const sel = 'canvas, [data-cursor], [data-hover], a, button';
                  for (const el of document.querySelectorAll(sel)) {
                    const r = el.getBoundingClientRect();
                    if (r.width > 40 && r.height > 20) {
                      out.push({x: r.left + r.width / 2, y: r.top + r.height / 2,
                                tag: el.tagName.toLowerCase(),
                                cls: (el.className || '').toString().slice(0, 60)});
                    }
                    if (out.length >= 3) break;
                  }
                  return out;
                }
                """) or []
                for j, t in enumerate(targets[: cfg.max_interactions]):
                    if elapsed() > cfg.max_seconds:
                        res.stopped_early = res.stopped_early or "time_budget"
                        break
                    page.mouse.move(t["x"], t["y"])
                    page.wait_for_timeout(cfg.settle_ms)
                    path, data = shot(f"hover-{j:02d}")
                    res.interactions.append({"type": "hover", "target": t["tag"],
                                             "class": t.get("cls", ""), "x": t["x"], "y": t["y"],
                                             "screenshot": path, "sha": _sha(data)})

            # drag probe on the canvas only (never on links or forms)
            if cfg.drag_probe and res.structures.get("canvas_present") and elapsed() < cfg.max_seconds:
                box = page.evaluate(r"""
                () => {
                  const c = document.querySelector('canvas');
                  if (!c) return null;
                  const r = c.getBoundingClientRect();
                  if (r.width < 80 || r.height < 80) return null;
                  return {x: r.left + r.width / 2, y: r.top + r.height / 2};
                }
                """)
                if box:
                    page.mouse.move(box["x"], box["y"])
                    page.mouse.down()
                    page.mouse.move(box["x"] + 120, box["y"], steps=8)
                    page.mouse.up()
                    page.wait_for_timeout(cfg.settle_ms)
                    path, data = shot("drag-00")
                    res.interactions.append({"type": "drag", "target": "canvas",
                                             "screenshot": path, "sha": _sha(data)})

            # observations are stated as observations only
            st = res.structures
            if st.get("sticky"):
                res.observations.append(f"{st['sticky']} sticky element(s) present (scroll-pinned structure)")
            if st.get("fixed"):
                res.observations.append(f"{st['fixed']} fixed-position element(s) present")
            if st.get("canvas_present"):
                res.observations.append("canvas element present; drag probe on canvas only")
            if st.get("scroll_trigger"):
                res.observations.append("window.ScrollTrigger defined")
            if st.get("lenis"):
                res.observations.append("lenis smooth-scroll marker present")
            changed = sum(1 for s in res.states if s["changed"])
            res.observations.append(
                f"{changed} of {max(0, len(res.states) - 1)} scroll steps changed the captured frame")
        except Exception as exc:  # noqa: BLE001 - report, never crash a batch
            res.errors.append(f"{type(exc).__name__}: {str(exc)[:300]}")
        finally:
            browser.close()

    res.blocked_requests = blocked[:20]
    res.elapsed_s = round(elapsed(), 2)
    payload = asdict(res)
    (out / f"{run_id}.json").write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return payload
