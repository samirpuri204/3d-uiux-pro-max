"""Deterministic validation of a built site (the measurement half of the loop).

Given a running URL and/or a project directory this runs checks that have a
definite right answer: console errors, one h1, alt text, accessible names,
canvas hidden from assistive tech, poster before canvas, reduced-motion CSS,
viewport meta, mobile overflow, slop score, asset presence. It returns a
structured report with per-check status and concrete fixes.

It does NOT judge visual quality. That is the job of a human or a multimodal
model, and this module deliberately does not pretend otherwise.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .safety import is_allowed_url


@dataclass
class ValidateConfig:
    viewport: tuple[int, int] = (1440, 900)
    mobile: tuple[int, int] = (390, 844)
    nav_timeout_ms: int = 20000
    settle_ms: int = 1500
    max_seconds: float = 40.0


@dataclass
class Check:
    id: str
    status: str      # pass | warn | fail
    detail: str
    fix: str = ""


@dataclass
class Report:
    target: str
    kind: str
    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    checks: list[dict] = field(default_factory=list)
    score: int = 0
    verdict: str = ""
    errors: list[str] = field(default_factory=list)


_WEIGHTS = {"fail": 12, "warn": 5, "pass": 0}


def _verdict(score: int) -> str:
    return "pass" if score >= 85 else ("needs-work" if score >= 60 else "fail")


def validate_dir(project_dir: str | Path) -> list[Check]:
    from .slop import asset_presence, scan_path
    checks: list[Check] = []
    res = scan_path(project_dir)
    checks.append(Check("slop", "pass" if res["passed"] else "fail",
                        f"slop score {res['score']} ({res['verdict']}), "
                        f"{len(res['findings'])} findings",
                        "run `3dpm slop <dir>` and fix high findings" if not res["passed"] else ""))
    a = asset_presence(project_dir)
    checks.append(Check("assets", "pass" if a["has_assets"] else "warn",
                        f"{a['count']} asset file(s) in project",
                        "confirm the hero asset is a real file, not a primitive" if not a["has_assets"] else ""))
    return checks


_DOM_JS = r"""
() => {
  const html = document.documentElement;
  const css = [...document.styleSheets].map(s => {
    try { return [...s.cssRules].map(r => r.cssText).join('\n'); } catch { return ''; }
  }).join('\n');
  const imgs = [...document.images];
  return {
    title: document.title || '',
    lang: html.getAttribute('lang') || '',
    viewport_meta: !!document.querySelector('meta[name=viewport]'),
    h1_count: document.querySelectorAll('h1').length,
    imgs_total: imgs.length,
    imgs_missing_alt: imgs.filter(i => !i.hasAttribute('alt')).length,
    imgs_missing_loading: imgs.filter(i => !i.hasAttribute('loading') && !i.hasAttribute('fetchpriority')).length,
    canvas_count: document.querySelectorAll('canvas').length,
    canvas_aria_hidden: [...document.querySelectorAll('canvas')].every(c => c.getAttribute('aria-hidden') === 'true'),
    poster_before_canvas: (() => {
      const c = document.querySelector('canvas'); if (!c) return null;
      const p = c.parentElement && c.parentElement.querySelector('img');
      if (!p) return null;
      return !!(p.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING);
    })(),
    reduced_motion_css: /prefers-reduced-motion/.test(css),
    buttons_without_name: [...document.querySelectorAll('button')].filter(
      b => !b.textContent.trim() && !b.getAttribute('aria-label') && !b.getAttribute('title')).length,
    has_main: !!document.querySelector('main'),
    scroll_width: document.documentElement.scrollWidth,
    inner_width: window.innerWidth,
  };
}
"""


def validate_url(url: str, cfg: ValidateConfig | None = None) -> list[Check]:
    from playwright.sync_api import sync_playwright

    cfg = cfg or ValidateConfig()
    local_ok = os.environ.get("3DPM_ALLOW_LOCAL") == "1" and url.startswith(
        ("http://127.0.0.1", "http://localhost"))

    def allowed(u: str) -> bool:
        return is_allowed_url(u) or (local_ok and u.startswith(("http://127.0.0.1", "http://localhost")))

    if not allowed(url):
        raise ValueError(f"url blocked by egress policy: {url}")

    checks: list[Check] = []
    console_errors: list[str] = []
    page_errors: list[str] = []
    t0 = time.monotonic()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
        try:
            ctx = browser.new_context(viewport={"width": cfg.viewport[0], "height": cfg.viewport[1]})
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
                    route.abort()

            page.route("**/*", guard)
            page.on("console", lambda m: console_errors.append(m.text[:200])
                    if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)[:200]))
            page.goto(url, timeout=cfg.nav_timeout_ms, wait_until="domcontentloaded")
            page.wait_for_timeout(cfg.settle_ms)
            dom = page.evaluate(_DOM_JS) or {}

            checks.append(Check("console-errors",
                                "pass" if not (console_errors or page_errors) else "fail",
                                f"{len(console_errors) + len(page_errors)} console/page error(s)",
                                "fix the first error; list: " + "; ".join((console_errors + page_errors)[:3])
                                if (console_errors or page_errors) else ""))
            checks.append(Check("title", "pass" if dom["title"].strip() else "fail",
                                f"title={dom['title'][:60]!r}", "add a descriptive <title>"))
            checks.append(Check("lang", "pass" if dom["lang"] else "warn",
                                f"lang={dom['lang']!r}", "set <html lang=...>"))
            checks.append(Check("viewport-meta", "pass" if dom["viewport_meta"] else "fail",
                                "meta viewport present" if dom["viewport_meta"] else "missing",
                                "add <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"))
            checks.append(Check("single-h1", "pass" if dom["h1_count"] == 1 else "warn",
                                f"{dom['h1_count']} h1 element(s)", "use exactly one h1"))
            checks.append(Check("img-alt",
                                "pass" if dom["imgs_missing_alt"] == 0 else "fail",
                                f"{dom['imgs_missing_alt']} of {dom['imgs_total']} images lack alt",
                                "add alt (empty alt for decorative images)"))
            checks.append(Check("main-landmark", "pass" if dom["has_main"] else "warn",
                                "main element present" if dom["has_main"] else "no <main>",
                                "wrap primary content in <main>"))
            checks.append(Check("button-names",
                                "pass" if dom["buttons_without_name"] == 0 else "fail",
                                f"{dom['buttons_without_name']} button(s) with no accessible name",
                                "add text, aria-label or title"))
            if dom["canvas_count"]:
                checks.append(Check("canvas-hidden",
                                    "pass" if dom["canvas_aria_hidden"] else "warn",
                                    "canvas aria-hidden" if dom["canvas_aria_hidden"] else
                                    "canvas exposed to assistive tech",
                                    "set aria-hidden=\"true\" and keep content in DOM"))
                if dom["poster_before_canvas"] is not None:
                    checks.append(Check("poster-before-canvas",
                                        "pass" if dom["poster_before_canvas"] else "warn",
                                        "poster image precedes canvas" if dom["poster_before_canvas"]
                                        else "canvas comes before any image in its container",
                                        "render a poster image as the LCP element"))
            checks.append(Check("reduced-motion-css",
                                "pass" if dom["reduced_motion_css"] else "warn",
                                "prefers-reduced-motion rule present" if dom["reduced_motion_css"] else "not found",
                                "add a prefers-reduced-motion block"))

            overflow = dom["scroll_width"] > dom["inner_width"] + 1
            checks.append(Check("no-horizontal-overflow", "pass" if not overflow else "fail",
                                f"scrollWidth={dom['scroll_width']} innerWidth={dom['inner_width']}",
                                "remove the element that overflows horizontally"))

            # mobile pass
            mctx = browser.new_context(viewport={"width": cfg.mobile[0], "height": cfg.mobile[1]},
                                       is_mobile=True, device_scale_factor=2)
            mpage = mctx.new_page()
            mpage.route("**/*", guard)
            mpage.goto(url, timeout=cfg.nav_timeout_ms, wait_until="domcontentloaded")
            mpage.wait_for_timeout(min(cfg.settle_ms, 2500))
            mdom = mpage.evaluate(_DOM_JS) or {}
            m_overflow = mdom.get("scroll_width", 0) > mdom.get("inner_width", 0) + 1
            checks.append(Check("mobile-overflow", "pass" if not m_overflow else "fail",
                                f"scrollWidth={mdom.get('scroll_width')} innerWidth={mdom.get('inner_width')}",
                                "fix mobile horizontal scroll"))
        except Exception as exc:  # noqa: BLE001
            checks.append(Check("load", "fail", f"{type(exc).__name__}: {str(exc)[:160]}",
                                "check the URL is reachable from this machine"))
        finally:
            browser.close()
    elapsed = round(time.monotonic() - t0, 2)
    checks.append(Check("load-time", "pass" if elapsed < 20 else "warn", f"{elapsed}s incl. settle", ""))
    return checks


def validate(url: str | None = None, project_dir: str | Path | None = None,
             cfg: ValidateConfig | None = None) -> dict:
    checks: list[Check] = []
    if project_dir:
        checks += validate_dir(project_dir)
    if url:
        checks += validate_url(url, cfg)
    if not checks:
        raise ValueError("give a url, a project dir, or both")
    penalty = sum(_WEIGHTS[c.status] for c in checks)
    score = max(0, 100 - penalty)
    return {
        "target": url or str(project_dir),
        "kind": "url" if url else "dir",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "checks": [c.__dict__ for c in checks],
        "score": score,
        "verdict": _verdict(score),
        "improvements": [f"{c.id}: {c.fix}" for c in checks if c.status in ("fail", "warn") and c.fix],
    }


def write_report(report: dict, out_dir: str | Path | None = None) -> str:
    out = Path(out_dir) if out_dir else Path.cwd() / "validation"
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"report-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    p.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return str(p)
