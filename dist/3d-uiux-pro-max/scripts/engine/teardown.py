"""Browser teardown engine (Part 3) using Playwright.

Captures multi-viewport screenshots and extracts public technical evidence of
3D libraries, animation libraries, canvas/WebGL/WebGPU contexts, structure,
and best-effort performance timings. Safe: http/https only (SSRF guarded),
navigation timeouts, no auth/CAPTCHA bypass, respectful single-visit.

Confidence levels: CONFIRMED (direct evidence), PROBABLE (strong indirect),
UNKNOWN (visual only). Values that cannot be observed are recorded as null.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from . import paths
from .safety import is_allowed_url, validate_final_url
from .url_manager import assert_safe_to_fetch, slugify
from .schema import Observation

VIEWPORTS = {
    "desktop": {"width": 1440, "height": 1000},
    "laptop": {"width": 1280, "height": 800},
    "tablet": {"width": 768, "height": 1024},
    "mobile": {"width": 390, "height": 844},
}

# JS run in the page to collect public technical evidence.
_EVIDENCE_JS = r"""
() => {
  const out = {libs: {}, canvases: [], scripts: [], globals: [], structure: {}, perf: {}};
  // ---- canvas / WebGL / WebGPU ----
  const canvases = Array.from(document.querySelectorAll('canvas'));
  out.canvases = canvases.map(c => {
    let ctxType = null;
    try {
      if (c.getContext('webgl2')) ctxType = 'webgl2';
      else if (c.getContext('webgl')) ctxType = 'webgl';
      else if (c.getContext('experimental-webgl')) ctxType = 'experimental-webgl';
    } catch (e) {}
    return {w: c.width, h: c.height, cssW: c.clientWidth, cssH: c.clientHeight, context: ctxType};
  });
  out.webgpu = !!(navigator.gpu);
  // ---- window globals (library footprints) ----
  const g = window;
  const probe = {
    'THREE': 'three',
    '__r3f': 'react-three-fiber',
    'Babylon': 'babylon',
    'BABYLON': 'babylon',
    'PIXI': 'pixi',
    'gsap': 'gsap',
    'ScrollTrigger': 'gsap-scrolltrigger',
    'Lenis': 'lenis',
    'lenis': 'lenis',
    'OGL': 'ogl',
    'Spline': 'spline',
    'LocomotiveScroll': 'locomotive-scroll',
  };
  for (const [k, lib] of Object.entries(probe)) {
    try { if (typeof g[k] !== 'undefined') out.globals.push(lib); } catch(e){}
  }
  if (g.THREE && g.THREE.REVISION) out.libs.three_revision = String(g.THREE.REVISION);
  // ---- script srcs + inline hints ----
  out.scripts = Array.from(document.scripts)
    .map(s => s.src || '').filter(Boolean).slice(0, 120);
  // ---- structure ----
  const q = sel => document.querySelector(sel);
  out.structure = {
    header: !!q('header, [role=banner]'),
    nav: !!q('nav, [role=navigation]'),
    footer: !!q('footer, [role=contentinfo]'),
    h1: (q('h1') ? q('h1').innerText.slice(0,160) : null),
    headingCount: document.querySelectorAll('h1,h2,h3').length,
    sectionCount: document.querySelectorAll('section, [data-section]').length,
    imgCount: document.images.length,
    videoCount: document.querySelectorAll('video').length,
    canvasCount: canvases.length,
    bodyClasses: (document.body.className || '').slice(0, 200),
    title: document.title,
    lang: document.documentElement.lang || null,
    reducedMotionMeta: !!q('meta[name="color-scheme"]'),
  };
  // ---- performance (best effort) ----
  try {
    const nav = performance.getEntriesByType('navigation')[0];
    if (nav) {
      out.perf.domContentLoaded = Math.round(nav.domContentLoadedEventEnd);
      out.perf.loadEvent = Math.round(nav.loadEventEnd);
      out.perf.transferKB = Math.round((nav.transferSize||0)/1024);
    }
    const lcp = performance.getEntriesByType('largest-contentful-paint');
    if (lcp && lcp.length) out.perf.lcpMs = Math.round(lcp[lcp.length-1].startTime);
    const paints = performance.getEntriesByType('paint');
    for (const p of paints) out.perf[p.name.replace(/-/g,'_')] = Math.round(p.startTime);
    const res = performance.getEntriesByType('resource') || [];
    out.perf.resourceCount = res.length;
    out.perf.largeAssets = res.filter(r => (r.transferSize||0) > 500*1024).length;
  } catch(e) {}
  return out;
}
"""

# Library signatures matched against collected script srcs (PROBABLE evidence).
_SCRIPT_SIGNATURES = {
    "three": [r"three(\.min)?\.js", r"/three@", r"three\.module"],
    "react-three-fiber": [r"react-three-fiber", r"@react-three"],
    "drei": [r"@react-three/drei", r"drei"],
    "babylon": [r"babylon(\.min)?\.js", r"babylonjs"],
    "pixi": [r"pixi(\.min)?\.js"],
    "ogl": [r"/ogl@", r"ogl\.js"],
    "gsap": [r"gsap(\.min)?\.js", r"/gsap@", r"TweenMax"],
    "gsap-scrolltrigger": [r"ScrollTrigger"],
    "lenis": [r"lenis", r"@studio-freight/lenis"],
    "locomotive-scroll": [r"locomotive-scroll"],
    "framer-motion": [r"framer-motion"],
    "motion": [r"/motion@", r"motion\.min"],
    "lottie": [r"lottie"],
    "theatre": [r"@theatre", r"theatre\.js"],
    "spline": [r"spline", r"splinetool"],
    "webxr": [r"webxr"],
}


def _classify_from_evidence(ev: dict) -> tuple[str, str, dict]:
    """Return (3d_classification, technical_confidence, tech_evidence)."""
    tech: dict = {}
    globals_found = set(ev.get("globals", []))
    scripts = " ".join(ev.get("scripts", []))
    import re as _re
    for lib, pats in _SCRIPT_SIGNATURES.items():
        hit = any(_re.search(p, scripts, _re.I) for p in pats)
        if lib in globals_found:
            tech[lib] = {"confidence": "confirmed",
                         "evidence": "window global present"}
        elif hit:
            tech[lib] = {"confidence": "probable",
                         "evidence": "script src signature"}
    if ev.get("libs", {}).get("three_revision"):
        tech["three"] = {"confidence": "confirmed",
                         "evidence": f"THREE.REVISION={ev['libs']['three_revision']}"}

    canvases = ev.get("canvases", [])
    webgl_ctx = [c for c in canvases if c.get("context") in
                 ("webgl", "webgl2", "experimental-webgl")]
    webgpu = ev.get("webgpu") and any(c for c in canvases)

    # Classification
    classification = "unknown"
    confidence = "unknown"
    if webgl_ctx:
        tech.setdefault("webgl", {"confidence": "confirmed",
                                  "evidence": f"{len(webgl_ctx)} live WebGL context(s)"})
        classification = "real-time-webgl"
        confidence = "confirmed"
        # WebGPU: only if a global/script confirms (navigator.gpu alone = support)
        if any("webgpu" in s.lower() for s in ev.get("scripts", [])):
            tech["webgpu"] = {"confidence": "probable",
                              "evidence": "webgpu in bundle + live canvas"}
            classification = "real-time-webgpu"
    elif "three" in tech or "babylon" in tech or "ogl" in tech or "react-three-fiber" in tech:
        classification = "real-time-webgl"
        confidence = "probable"
    elif canvases:
        classification = "experiment-demo"
        confidence = "probable"
        tech["canvas"] = {"confidence": "confirmed",
                          "evidence": f"{len(canvases)} canvas element(s), no readable 3D ctx"}
    elif ev.get("structure", {}).get("videoCount", 0) > 0 and ev["structure"].get("canvasCount", 0) == 0:
        classification = "video-3d"
        confidence = "probable"
    return classification, confidence, tech


class TeardownEngine:
    def __init__(self, *, screenshots_dir: Optional[Path] = None,
                 nav_timeout_ms: int = 30000, settle_ms: int = 2500,
                 full_page: bool = True):
        self.screenshots_dir = Path(screenshots_dir or paths.SCREENSHOTS_DIR)
        self.nav_timeout_ms = nav_timeout_ms
        self.settle_ms = settle_ms
        self.full_page = full_page

    def _guard_page(self, page, blocked: list) -> None:
        """Abort subresource/iframe/websocket requests that violate egress policy."""
        def handler(route):
            req = route.request
            try:
                is_main = req.is_navigation_request() and req.frame == page.main_frame
            except Exception:
                is_main = False
            if is_main or is_allowed_url(req.url):
                route.continue_()
            else:
                blocked.append(req.url[:300])
                route.abort()
        page.route("**/*", handler)

    def inspect(self, url: str, reference_id: str,
                viewports: Optional[list[str]] = None,
                reduced_motion: bool = True) -> Observation:
        norm = assert_safe_to_fetch(url, resolve=True)  # SSRF guard before nav
        vp_names = viewports or list(VIEWPORTS.keys())
        obs = Observation(
            reference_id=reference_id,
            canonical_url=norm.normalized,
            captured_at=datetime.now(timezone.utc).isoformat(),
        )
        out_dir = self.screenshots_dir / reference_id
        out_dir.mkdir(parents=True, exist_ok=True)
        blocked_requests: list[str] = []

        from playwright.sync_api import sync_playwright, Error as PWError
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=[
                "--disable-dev-shm-usage", "--no-sandbox"])
            try:
                primary_ev = None
                for vp in vp_names:
                    size = VIEWPORTS[vp]
                    ctx = browser.new_context(
                        viewport=size,
                        device_scale_factor=1,
                        is_mobile=(vp == "mobile"),
                        user_agent=("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                                    "Chrome/124.0 Safari/537.36"),
                    )
                    page = ctx.new_page()
                    self._guard_page(page, blocked_requests)
                    try:
                        page.goto(norm.normalized, timeout=self.nav_timeout_ms,
                                  wait_until="domcontentloaded")
                        validate_final_url(page.url)
                        page.wait_for_timeout(self.settle_ms)
                        shot = out_dir / f"{vp}.png"
                        page.screenshot(path=str(shot),
                                        full_page=(self.full_page and vp == "desktop"))
                        obs.viewport_screenshots[vp] = str(
                            shot.relative_to(paths.ROOT_DIR))
                        if vp == "desktop":
                            primary_ev = page.evaluate(_EVIDENCE_JS)
                    except PWError as exc:
                        obs.errors.append(f"{vp}: {str(exc)[:200]}")
                    finally:
                        ctx.close()

                if primary_ev:
                    obs.structure = primary_ev.get("structure", {})
                    obs.performance = primary_ev.get("perf", {})
                    classification, confidence, tech = _classify_from_evidence(primary_ev)
                    obs.tech_evidence = {
                        "blocked_requests": blocked_requests[:20],
                        "classification": classification,
                        "confidence": confidence,
                        "libraries": tech,
                        "canvases": primary_ev.get("canvases", []),
                        "webgpu_supported": primary_ev.get("webgpu"),
                        "globals": primary_ev.get("globals", []),
                    }
                    obs.animation = self._animation_summary(primary_ev, tech)
                    obs.camera = self._camera_summary(tech)

                # reduced-motion pass (desktop only, structural comparison)
                if reduced_motion:
                    try:
                        ctx = browser.new_context(
                            viewport=VIEWPORTS["desktop"],
                            reduced_motion="reduce")
                        page = ctx.new_page()
                        self._guard_page(page, blocked_requests)
                        page.goto(norm.normalized, timeout=self.nav_timeout_ms,
                                  wait_until="domcontentloaded")
                        page.wait_for_timeout(1500)
                        rm_shot = out_dir / "desktop-reduced-motion.png"
                        page.screenshot(path=str(rm_shot))
                        obs.reduced_motion = {
                            "captured": True,
                            "screenshot": str(rm_shot.relative_to(paths.ROOT_DIR)),
                        }
                        ctx.close()
                    except PWError as exc:
                        obs.reduced_motion = {"captured": False,
                                              "error": str(exc)[:160]}
            finally:
                browser.close()
        return obs

    @staticmethod
    def _animation_summary(ev: dict, tech: dict) -> dict:
        anim = {"libraries": [], "scroll_driven": False, "notes": []}
        if "gsap" in tech:
            anim["libraries"].append("gsap")
        if "gsap-scrolltrigger" in tech or "locomotive-scroll" in tech or "lenis" in tech:
            anim["scroll_driven"] = True
            anim["notes"].append("smooth-scroll / scroll-trigger library present")
        if "framer-motion" in tech or "motion" in tech:
            anim["libraries"].append("motion")
        if "lottie" in tech:
            anim["libraries"].append("lottie")
        if "theatre" in tech:
            anim["notes"].append("Theatre.js timeline animation")
        return anim

    @staticmethod
    def _camera_summary(tech: dict) -> dict:
        # Only qualitative — exact FOV/position not observable without reading
        # proprietary source, which we deliberately do not do.
        if "three" in tech or "react-three-fiber" in tech or "babylon" in tech:
            return {"type": "perspective (inferred)",
                    "exact_values_observed": False,
                    "note": "3D renderer present; precise camera params not "
                            "observable from public surface"}
        return {"type": None, "exact_values_observed": False}
