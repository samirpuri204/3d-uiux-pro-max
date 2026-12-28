"""Design-system document generator for 3D projects.

Turns a ReasoningEngine plan into the document set an agent (or a human team)
actually works from:

    design-system/<slug>/MASTER.md      source of truth
    design-system/<slug>/SCENE_PLAN.md  section-by-section 3D plan
    design-system/<slug>/ASSETS.md      asset inventory + provenance
    design-system/<slug>/MOTION.md      scroll/motion choreography
    design-system/<slug>/PERFORMANCE.md budget + loading strategy
    design-system/<slug>/ANTI_SLOP.md   bans + review checklist
    design-system/<slug>/tokens.json    machine-readable tokens
    design-system/<slug>/tokens.css     CSS custom properties

Everything is derived from the plan. Nothing is invented: missing brand
colours or assets are emitted as explicit REQUIRED tokens / blockers, which is
the whole point of the asset gate.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import paths

# Direction -> palette. Neutral by construction: these are *derived* starting
# points, clearly marked so a brand palette can replace them.
_PALETTES = {
    "dark": {"bg": "#08090B", "surface": "#111317", "ink": "#F4F5F7",
             "muted": "#9AA1AC", "line": "#22262D", "accent": "#E8FF59"},
    "light": {"bg": "#F7F6F3", "surface": "#FFFFFF", "ink": "#14161A",
              "muted": "#5C6470", "line": "#E2E0DA", "accent": "#1F3DFF"},
    "cinematic": {"bg": "#050506", "surface": "#0E0F12", "ink": "#F2F1EE",
                  "muted": "#8D8F96", "line": "#1E2025", "accent": "#D8FF3E"},
    "minimal": {"bg": "#FAFAF8", "surface": "#FFFFFF", "ink": "#111111",
                "muted": "#6B6B6B", "line": "#E4E4E0", "accent": "#111111"},
    "luxury": {"bg": "#0B0A09", "surface": "#141210", "ink": "#F5F1E8",
               "muted": "#A79E8F", "line": "#26221C", "accent": "#C8A45C"},
    "playful": {"bg": "#FFFDF7", "surface": "#FFFFFF", "ink": "#171717",
                "muted": "#6A6A6A", "line": "#EDE7DA", "accent": "#FF5A1F"},
    "experimental": {"bg": "#0A0A0A", "surface": "#121212", "ink": "#FAFAFA",
                     "muted": "#9B9B9B", "line": "#242424", "accent": "#FF3B30"},
}


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "project").lower()).strip("-")
    return s[:60] or "project"


def _palette_for(intent: dict) -> tuple[str, dict]:
    dirs = intent.get("directions") or []
    for key in ("cinematic", "luxury", "playful", "experimental", "minimal", "dark", "light"):
        if key in dirs:
            return key, _PALETTES[key]
    return "minimal", _PALETTES["minimal"]


def _first(plan: dict, domain: str) -> dict:
    items = (plan.get("patterns") or {}).get(domain) or []
    return items[0] if items else {}


def _names(plan: dict, domain: str, limit: int = 3) -> list[str]:
    return [i.get("name") or i.get("id") for i in (plan.get("patterns") or {}).get(domain, [])[:limit]]


# ------------------------------ sections -----------------------------------

_SECTION_TEMPLATES = {
    "creative-developer-portfolio": [
        ("hero", "Positioning + reel", "Hero object / typographic 3D", "model"),
        ("work", "Selected work", "Per-project spatial transition", "image"),
        ("capabilities", "What you do", "Restrained 3D or none", None),
        ("about", "Who you are", "Portrait/plane with depth", "image"),
        ("contact", "Start a project", "Type-led, minimal 3D", None),
    ],
    "automotive-launch": [
        ("hero", "The car, one angle", "Vehicle model, studio HDRI", "model"),
        ("performance", "Numbers", "Camera on detail surfaces", "model"),
        ("design", "Exterior/interior", "Scroll-driven dolly around body", "model"),
        ("trim", "Configure", "Material swap on real model", "model"),
        ("reserve", "Reserve / CTA", "Type-led, quiet", None),
    ],
    "product-configurator": [
        ("hero", "The product", "Product GLB on neutral HDRI", "model"),
        ("configure", "Variants", "Material/colour swap, hot-spots", "model"),
        ("details", "Close-ups", "Macro camera on real geometry", "model"),
        ("specs", "Specs", "Flat DOM, optional callout overlay", None),
        ("buy", "Buy / CTA", "Type-led", None),
    ],
    "3d-product-showcase": [
        ("hero", "The product", "Product GLB, single HDRI", "model"),
        ("feature", "Feature 1", "Camera to detail", "model"),
        ("feature-2", "Feature 2", "Camera to detail", "model"),
        ("proof", "Reviews / numbers", "Still or none", None),
        ("buy", "Buy", "Type-led", None),
    ],
    "art-microsite": [
        ("hero", "The work", "Signature scene", "model"),
        ("statement", "Why it exists", "Type over scene, low motion", None),
        ("chapters", "Chapters", "Scroll camera between states", "model"),
        ("credits", "Credits / dates", "Flat", None),
        ("enter", "Enter / RSVP", "Type-led", None),
    ],
    "architecture": [
        ("hero", "The space", "Building/interior model, daylight HDRI", "model"),
        ("plan", "Plan", "Orthographic camera, plan view", "model"),
        ("walkthrough", "Walkthrough", "Dolly path, no free orbit", "model"),
        ("materials", "Materials", "Swatch planes", "image"),
        ("enquire", "Enquire", "Type-led", None),
    ],
}


def _sections(plan: dict) -> list[dict]:
    intent = plan.get("intent") or {}
    product = intent.get("product") or "creative-developer-portfolio"
    tpl = _SECTION_TEMPLATES.get(product) or _SECTION_TEMPLATES["creative-developer-portfolio"]
    out = []
    for i, (slug, purpose, role, asset_kind) in enumerate(tpl):
        out.append({
            "index": i + 1, "slug": slug, "purpose": purpose, "role": role,
            "asset": asset_kind, "camera": _first(plan, "camera").get("name", "—"),
            "lighting": _first(plan, "lighting").get("name", "—"),
            "motion": _first(plan, "motion").get("name", "—"),
            "fallback": "static poster frame + full DOM copy" if asset_kind else "DOM only",
        })
    return out


# ------------------------------- tokens ------------------------------------

def build_tokens(plan: dict) -> dict:
    intent = plan.get("intent") or {}
    key, pal = _palette_for(intent)
    return {
        "meta": {"palette_source": f"derived:{key}", "brand_palette_supplied": False,
                 "project": plan.get("project_name"),
                 "generated_at": datetime.now(timezone.utc).isoformat()},
        "color": {
            "brand": {"bg": pal["bg"], "surface": pal["surface"], "ink": pal["ink"],
                      "muted": pal["muted"], "line": pal["line"], "accent": pal["accent"],
                      "_note": "REQUIRED: replace with brand palette before ship."},
        },
        "type": {
            "display": {"family": "var(--font-display)", "weight": 500,
                        "tracking": "-0.02em", "clamp": "clamp(2.6rem, 7vw, 7rem)"},
            "body": {"family": "var(--font-body)", "weight": 400, "size": "1.0625rem",
                     "leading": 1.55, "measure": "62ch"},
            "mono": {"family": "var(--font-mono)", "size": "0.8125rem",
                     "tracking": "0.08em", "case": "uppercase"},
        },
        "space": {"unit": 4, "scale": [4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192]},
        "radius": {"sm": 2, "md": 6, "lg": 14, "pill": 999},
        "motion": {"fast": 180, "base": 420, "slow": 900, "scene": 1600,
                   "ease": "cubic-bezier(0.16, 1, 0.3, 1)", "ease_scene": "power2.inOut"},
        "scene": {"fov": 35, "near": 0.1, "far": 200, "dpr_max_desktop": 1.75,
                  "dpr_max_mobile": 1.5, "exposure": 1.0,
                  "hdri": "REQUIRED: set after asset pull",
                  "environment_intensity": 0.8},
        "budget": {"triangles_desktop": 150000, "triangles_mobile": 60000,
                   "draw_calls": 80, "texture_max_px": 2048, "hdri_max_mobile": "1k",
                   "lcp_ms": 2500, "js_gzip_kb": 260},
    }


def tokens_css(tokens: dict) -> str:
    c = tokens["color"]["brand"]
    t = tokens["type"]
    m = tokens["motion"]
    s = tokens["scene"]
    return f"""/* 3D UI/UX Pro Max — generated tokens. Brand palette is REQUIRED to be replaced. */
:root {{
  --color-bg: {c['bg']};
  --color-surface: {c['surface']};
  --color-ink: {c['ink']};
  --color-muted: {c['muted']};
  --color-line: {c['line']};
  --color-accent: {c['accent']};

  --font-display: "Inter Tight", "Inter", system-ui, sans-serif;
  --font-body: "Inter", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, monospace;

  --step-display: {t['display']['clamp']};
  --text-body: {t['body']['size']};
  --leading-body: {t['body']['leading']};
  --measure: {t['body']['measure']};

  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 24px; --space-6: 32px; --space-7: 48px; --space-8: 64px;
  --space-9: 96px; --space-10: 128px;

  --radius-sm: {tokens['radius']['sm']}px;
  --radius-md: {tokens['radius']['md']}px;
  --radius-lg: {tokens['radius']['lg']}px;

  --dur-fast: {m['fast']}ms; --dur-base: {m['base']}ms;
  --dur-slow: {m['slow']}ms; --dur-scene: {m['scene']}ms;
  --ease-out: {m['ease']};
  --ease-scene: {m['ease_scene']};

  /* 3D scene tokens (read by the renderer, not CSS-only) */
  --scene-fov: {s['fov']};
  --scene-dpr-max-desktop: {s['dpr_max_desktop']};
  --scene-dpr-max-mobile: {s['dpr_max_mobile']};
  --scene-exposure: {s['exposure']};
}}

@media (prefers-reduced-motion: reduce) {{
  :root {{ --dur-fast: 1ms; --dur-base: 1ms; --dur-slow: 1ms; --dur-scene: 1ms; }}
}}
"""


# ------------------------------- documents ---------------------------------

def _table(headers: list[str], rows: list[list[str]]) -> str:
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |")
    return "\n".join(out)


def _master(plan: dict, tokens: dict, sections: list[dict]) -> str:
    gate = plan.get("asset_gate") or {}
    intent = plan.get("intent") or {}
    prod = plan.get("product_rule") or {}
    key, pal = _palette_for(intent)
    L: list[str] = []
    L.append(f"# MASTER.md — {plan.get('project_name')}")
    L.append("")
    L.append(f"> Generated by 3D UI/UX Pro Max on {datetime.now(timezone.utc).strftime('%Y-%m-%d')}. "
             f"Status: **{plan.get('status', 'unknown')}**.")
    L.append("")
    L.append(f"**Brief:** {plan.get('brief')}")
    L.append("")
    L.append(f"**Product type:** {intent.get('product')}  ·  "
             f"**Direction:** {', '.join(intent.get('directions') or [])}  ·  "
             f"**Palette seed:** {key}")
    L.append("")

    L.append("## 0. Asset gate (read this first)")
    L.append("")
    if gate.get("ready"):
        L.append(f"Assets supplied: **{', '.join(x['slot'] for x in gate.get('supplied') or [])}**. "
                 "Proceed with scene work.")
    else:
        L.append("**BLOCKED — the brief has no assets yet.** Do not build a scene from "
                 "default primitives. Ask the user for the items below, then re-run "
                 "`3dpm plan --assets <files>`.")
        L.append("")
        L.append(f"Context: **{gate.get('context', 'generic')}** — "
                 f"slots are graded required / recommended / optional / not-applicable.")
        L.append("")
        L.append(_table(["Blocking slot", "Level", "Why it matters"],
                        [[m["label"], m.get("level", "required"), m["why"]]
                         for m in gate.get("missing", [])]))
        if gate.get("missing_recommended"):
            L.append("")
            L.append("Recommended, not blocking: " +
                     ", ".join(m["label"] for m in gate["missing_recommended"]))
        L.append("")
        L.append("Intake questions:")
        for q in gate.get("intake_questions", []):
            L.append(f"- {q}")
    L.append("")
    L.append(f"Rule: {gate.get('rule', '')}")
    L.append("")

    L.append("## 1. Direction")
    L.append("")
    if prod:
        L.append(f"- Product rule: **{prod.get('name', intent.get('product'))}** — {prod.get('note', '')}")
        L.append(f"- Recommended direction: {', '.join(prod.get('recommended_direction') or [])}")
    for s in (plan.get("patterns") or {}).get("style", [])[:2]:
        L.append(f"- Style **{s.get('name')}**: {s.get('summary', '')}")
    L.append("")
    L.append("## 2. Non-negotiables")
    L.append("")
    L.append("- The hero is a real asset (client model/photo/render), never a default primitive.")
    L.append("- One subject, one spatial argument. No decorative floating shapes.")
    L.append("- Copy is real. No lorem ipsum, no 'futuristic/immersive' filler.")
    L.append("- Every animation carries meaning or is removed.")
    L.append("- DOM reading order stays complete without WebGL.")
    L.append("")

    L.append("## 3. Colour")
    L.append("")
    L.append(_table(["Token", "Value", "Use"],
                    [["--color-bg", pal["bg"], "Page background / clear colour"],
                     ["--color-surface", pal["surface"], "Cards, panels, UI chrome"],
                     ["--color-ink", pal["ink"], "Primary text"],
                     ["--color-muted", pal["muted"], "Secondary text, captions"],
                     ["--color-line", pal["line"], "Hairlines, dividers"],
                     ["--color-accent", pal["accent"], "CTA, focus ring, one highlight"]]))
    L.append("")
    L.append("> Palette is **derived from the direction**, not from the brand. Replace with the "
             "brand palette (or sample it from the hero asset) before ship.")
    L.append("")

    L.append("## 4. Typography")
    L.append("")
    typ = _first(plan, "typography")
    L.append(f"- Pattern: **{typ.get('name', '—')}** — {typ.get('summary', typ.get('note', ''))}")
    L.append(f"- Display: `clamp(2.6rem, 7vw, 7rem)`, tracking -0.02em, weight 500")
    L.append(f"- Body: 1.0625rem / 1.55, measure 62ch")
    L.append(f"- Mono: 0.8125rem, uppercase, tracking 0.08em for labels and coordinates")
    L.append("")

    L.append("## 5. Scene")
    L.append("")
    for dom, label in (("scene", "Scene"), ("camera", "Camera"), ("lighting", "Lighting"),
                       ("material", "Materials"), ("composition", "Composition")):
        items = (plan.get("patterns") or {}).get(dom) or []
        if items:
            L.append(f"**{label}**")
            for it in items[:2]:
                L.append(f"- {it.get('name')}: {it.get('summary') or it.get('technique') or it.get('note', '')}")
            L.append("")

    L.append("## 6. Sections")
    L.append("")
    L.append(_table(["#", "Section", "Purpose", "3D role", "Needs"],
                    [[s["index"], s["slug"], s["purpose"], s["role"],
                      s["asset"] or "—"] for s in sections]))
    L.append("")
    L.append("Full per-section detail: `SCENE_PLAN.md`.")
    L.append("")

    L.append("## 7. Budget")
    L.append("")
    b = tokens["budget"]
    L.append(_table(["Metric", "Desktop", "Mobile"],
                    [["Triangles", f"≤ {b['triangles_desktop']:,}", f"≤ {b['triangles_mobile']:,}"],
                     ["Draw calls", f"≤ {b['draw_calls']}", f"≤ {b['draw_calls'] // 2}"],
                     ["Texture max", f"{b['texture_max_px']}px", "1024px"],
                     ["HDRI", "2k", b["hdri_max_mobile"]],
                     ["DPR clamp", str(tokens["scene"]["dpr_max_desktop"]), str(tokens["scene"]["dpr_max_mobile"])],
                     ["LCP", f"< {b['lcp_ms']} ms", f"< {b['lcp_ms']} ms"]]))
    L.append("")

    L.append("## 8. Conflicts resolved")
    L.append("")
    if plan.get("conflicts"):
        for c in plan["conflicts"]:
            L.append(f"- **{c['id']}** — {c['message']}  \n  Resolution: {c['resolve']}")
    else:
        L.append("- None detected.")
    L.append("")

    L.append("## 9. Do not build")
    L.append("")
    for a in (plan.get("anti_patterns") or [])[:6]:
        L.append(f"- **{a.get('name')}** — {a.get('why_bad')} Instead: {a.get('instead')}")
    L.append("")

    L.append("## 10. Reference evidence")
    L.append("")
    refs = plan.get("reference_evidence") or []
    if refs:
        L.append(_table(["Site", "Type", "Score", "Tier", "Why it is here"],
                        [[f"[{r.get('host')}]({r.get('url')})", r.get("3d_classification", "—"),
                          r.get("quality_score", "—"), r.get("quality_tier") or "—",
                          (r.get("description") or "")[:120]] for r in refs]))
    else:
        L.append("- No matching reference in the store yet.")
    L.append("")

    L.append("## 11. Files")
    L.append("")
    for f in ("SCENE_PLAN.md", "ASSETS.md", "MOTION.md", "PERFORMANCE.md", "ANTI_SLOP.md",
              "tokens.json", "tokens.css"):
        L.append(f"- `{f}`")
    return "\n".join(L) + "\n"


def _scene_plan(plan: dict, sections: list[dict]) -> str:
    L = [f"# SCENE_PLAN.md — {plan.get('project_name')}", ""]
    L.append("One row per scroll section. `Needs` is the asset without which the section "
             "cannot be built — do not substitute a primitive.")
    L.append("")
    L.append(_table(["#", "Section", "Camera", "Lighting", "Motion", "Fallback"],
                    [[s["index"], s["slug"], s["camera"], s["lighting"], s["motion"], s["fallback"]]
                     for s in sections]))
    L.append("")
    L.append("## Camera rig")
    L.append("")
    cam = _first(plan, "camera")
    L.append(f"- Base: **{cam.get('name', '—')}** — {cam.get('technique', '')}")
    L.append("- FOV 35°, near 0.1, far 200. Damped follow, never instant.")
    L.append("- Scroll maps to camera position along a fixed path; pointer adds ≤ 0.15 units of parallax.")
    L.append("- No free orbit on a marketing page: the user scrolls, the camera performs.")
    L.append("")
    L.append("## Scene graph (suggested)")
    L.append("")
    L.append("```")
    L.append("Scene")
    L.append("├── Environment (HDRI, background blur or matched colour)")
    L.append("├── HeroGroup            # the real asset, pivot at its visual centre")
    L.append("│   ├── <hero>.glb")
    L.append("│   └── DetailCallouts   # optional, anchored to named nodes")
    L.append("├── Ground / shadow catcher")
    L.append("└── Lights               # only if the HDRI needs shaping")
    L.append("```")
    L.append("")
    L.append("## Per-section detail")
    L.append("")
    for s in sections:
        L.append(f"### {s['index']}. {s['slug']} — {s['purpose']}")
        L.append("")
        L.append(f"- **3D role:** {s['role']}")
        L.append(f"- **Asset:** {s['asset'] or 'none — DOM only'}")
        L.append(f"- **Camera:** {s['camera']}")
        L.append(f"- **Lighting:** {s['lighting']}")
        L.append(f"- **Motion:** {s['motion']}")
        L.append(f"- **Fallback:** {s['fallback']}")
        L.append("")
    return "\n".join(L) + "\n"


def _assets_doc(plan: dict, supplied: list[dict] | None) -> str:
    gate = plan.get("asset_gate") or {}
    supplied = supplied or []
    L = [f"# ASSETS.md — {plan.get('project_name')}", ""]
    L.append("Asset inventory and provenance. Every file the scene loads is listed here with "
             "its source and licence so the client can replace or re-license it.")
    L.append("")
    L.append("## Status")
    L.append("")
    L.append(f"- Gate: **{gate.get('status')}**")
    L.append(f"- Supplied: {', '.join(x['slot'] for x in gate.get('supplied') or []) or '—'}")
    L.append(f"- Missing (blocking): {', '.join(m.get('slot', '?') for m in gate.get('missing') or []) or '—'}")
    L.append(f"- Context: {gate.get('context', 'generic')}")
    L.append("")
    L.append("## Inventory")
    L.append("")
    rows = []
    for item in supplied:
        if isinstance(item, dict):
            rows.append([item.get("kind", "—"), item.get("name") or item.get("path", "—"),
                         item.get("source", "client-supplied"),
                         item.get("license", "client-owned"), "supplied"])
    for m in gate.get("missing") or []:
        rows.append([m.get("slot", m.get("kind", "?")), "—", "—", "—",
                     f"MISSING ({m.get('level', 'required')})"])
    for m in gate.get("missing_recommended") or []:
        rows.append([m.get("slot", "?"), "—", "—", "—", "recommended, absent"])
    for r in gate.get("rejected") or []:
        rows.append(["rejected", r.get("asset", "?"), "—", "—", r.get("reason", "placeholder")])
    L.append(_table(["Kind", "File", "Source", "Licence", "Status"], rows) if rows
             else "No assets recorded yet.")
    L.append("")
    L.append("## Pulling a CC0 asset")
    L.append("")
    L.append("```bash")
    L.append("python scripts/3dpm.py resource search \"studio hdri\"")
    L.append("python scripts/3dpm.py resource pull polyhaven-hdri --query studio --resolution 1k --out assets/hdri")
    L.append("python scripts/3dpm.py resource pull ambientcg-materials --query metal --resolution 1K --out assets/textures")
    L.append("python scripts/3dpm.py resource pull khronos-gltf-samples --query helmet --out assets/models")
    L.append("```")
    L.append("")
    L.append("Every pull is appended to `data/resources/asset_manifest.jsonl` with the source URL, "
             "byte size and licence. Copy the rows you use into the table above.")
    L.append("")
    L.append("## Rules")
    L.append("")
    L.append("- Client assets first. CC0 library second. Nothing else.")
    L.append("- If a required slot is empty: stop and ask. Do not model a stand-in from primitives.")
    L.append("- Keep the original download; optimise a copy (Draco/KTX2) and note both in this file.")
    return "\n".join(L) + "\n"


def _motion_doc(plan: dict) -> str:
    m = _first(plan, "motion")
    sc = _first(plan, "scroll")
    L = [f"# MOTION.md — {plan.get('project_name')}", ""]
    L.append(f"- Motion pattern: **{m.get('name', '—')}** — {m.get('summary', m.get('technique', ''))}")
    L.append(f"- Scroll pattern: **{sc.get('name', '—')}** — {sc.get('summary', sc.get('technique', ''))}")
    L.append("")
    L.append("## Choreography")
    L.append("")
    L.append(_table(["Scroll %", "Camera", "Subject", "UI"],
                    [["0–15", "Rest position, slow push-in", "Hero at 0° yaw", "Headline + single CTA"],
                     ["15–35", "Dolly to 3/4 view", "Rotate 25° on Y", "Subhead fades, caption appears"],
                     ["35–60", "Detail framing", "Highlight real feature node", "Feature copy replaces subhead"],
                     ["60–80", "Pull back", "Return to front", "Proof / numbers"],
                     ["80–100", "Hold", "Still", "CTA + footer, DOM only"]]))
    L.append("")
    L.append("## Timing")
    L.append("")
    L.append(_table(["Token", "Value", "Use"],
                    [["--dur-fast", "180ms", "Hover, focus, small UI"],
                     ["--dur-base", "420ms", "Section transitions"],
                     ["--dur-slow", "900ms", "Camera settle"],
                     ["--dur-scene", "1600ms", "Intro reveal"],
                     ["--ease-out", "cubic-bezier(0.16, 1, 0.3, 1)", "Entrances, UI"],
                     ["--ease-scene", "power2.inOut", "Camera and object moves"]]))
    L.append("")
    L.append("## Reduced motion")
    L.append("")
    L.append("`prefers-reduced-motion: reduce` → no scroll-scrubbed camera, no idle rotation. "
             "Show one composed still per section (the poster frame), keep all copy and CTAs. "
             "Durations collapse to 1ms via tokens.css.")
    L.append("")
    L.append("## Mobile")
    L.append("")
    L.append("- Same story, fewer beats: 3 camera states instead of 5.")
    L.append("- No pointer parallax; device orientation only with permission and ±3°.")
    L.append("- Idle motion off. Scroll-driven only, clamped to 60fps target.")
    return "\n".join(L) + "\n"


def _performance_doc(plan: dict, tokens: dict) -> str:
    b = tokens["budget"]
    L = [f"# PERFORMANCE.md — {plan.get('project_name')}", ""]
    L.append(_table(["Metric", "Budget", "How"],
                    [["Triangles", f"{b['triangles_desktop']:,} desktop / {b['triangles_mobile']:,} mobile",
                      "Draco or meshopt; decimate anything over budget"],
                     ["Draw calls", f"≤ {b['draw_calls']}", "Merge static meshes, instance repeats"],
                     ["Textures", f"≤ {b['texture_max_px']}px, KTX2", "Basis Universal; no 4k on mobile"],
                     ["HDRI", "2k desktop / 1k mobile", "Preload the 1k, swap after idle"],
                     ["DPR", f"{tokens['scene']['dpr_max_desktop']} desktop / {tokens['scene']['dpr_max_mobile']} mobile",
                      "Clamp in the renderer, not in CSS"],
                     ["LCP", f"< {b['lcp_ms']}ms", "Poster image is the LCP element, canvas hydrates after"],
                     ["JS", f"< {b['js_gzip_kb']}KB gz", "Import only the three.js modules used"]]))
    L.append("")
    L.append("## Loading order")
    L.append("")
    L.append("1. HTML + CSS + poster frame (LCP).")
    L.append("2. Hero copy, CTA, nav — usable before any JS.")
    L.append("3. Dynamic import of the scene module on idle or intersection.")
    L.append("4. Load HDRI + hero GLB in parallel; decode off the main thread where possible.")
    L.append("5. Swap poster → canvas on first rendered frame (no flash).")
    L.append("")
    L.append("## Failure modes")
    L.append("")
    L.append("- No WebGL / context lost → keep poster, show a `Reload 3D` button.")
    L.append("- Slow network (`saveData`, 2G) → never download the scene.")
    L.append("- Tab hidden → pause the render loop (`visibilitychange`).")
    return "\n".join(L) + "\n"


def _anti_slop_doc(plan: dict) -> str:
    L = [f"# ANTI_SLOP.md — {plan.get('project_name')}", ""]
    L.append("The rules below are enforced twice: written here, and checked by "
             "`python scripts/3dpm.py slop <project-dir>`.")
    L.append("")
    L.append("## Banned")
    L.append("")
    L.append(_table(["Tell", "Why", "Instead"],
                    [["TorusKnot / Icosahedron / Sphere / Torus hero", "Placeholder geometry, #1 AI tell", "Real GLB or ask for one"],
                     ["Moving circle / triangle / blob backdrop", "Decoration with no role", "Narrative motion or a still"],
                     ["Random particle cloud", "No content, heavy on mobile", "Meaningful particles only"],
                     ["MeshNormalMaterial / wireframe default", "Unfinished prototype look", "PBR + HDRI"],
                     ["Neon purple→pink gradient", "Default AI palette", "Brand or asset-sampled palette"],
                     ["Lorem ipsum / 'futuristic, immersive'", "Hides missing content", "Real copy or ask"],
                     ["OrbitControls autoRotate", "Demo habit, removes control", "Scroll or user-driven"]]))
    L.append("")
    L.append("## Review checklist")
    L.append("")
    for item in [
        "Every 3D element is a real asset listed in ASSETS.md.",
        "The hero reads as the product in under 3 seconds with the canvas hidden.",
        "Copy is real and specific; no buzzwords.",
        "Colour palette traces to brand or hero asset.",
        "Motion has a stated purpose in MOTION.md.",
        "Reduced-motion path shows a composed still.",
        "Mobile: same story, fewer beats, DPR clamped.",
        "No console errors; context loss handled.",
    ]:
        L.append(f"- [ ] {item}")
    L.append("")
    L.append("## Automatic check")
    L.append("")
    L.append("```bash")
    L.append("python scripts/3dpm.py slop ./my-project")
    L.append("```")
    L.append("")
    L.append("Exit code 1 on any `high` finding or when the score is below 60.")
    return "\n".join(L) + "\n"


# ------------------------------- writer ------------------------------------

def generate(plan: dict, out_dir: str | Path | None = None, *,
             slug: str | None = None, assets: list[dict] | None = None,
             force: bool = False) -> dict:
    """Write the document set. Returns {name: path}. Refuses to clobber."""
    slug = slug or slugify(plan.get("project_name") or "project")
    base = Path(out_dir) if out_dir else paths.output_root() / "design-system" / slug
    base.mkdir(parents=True, exist_ok=True)
    if (base / "MASTER.md").exists() and not force:
        raise FileExistsError(
            f"{base / 'MASTER.md'} exists — read it first, then pass force=True to regenerate")

    tokens = build_tokens(plan)
    sections = _sections(plan)
    files = {
        "MASTER.md": _master(plan, tokens, sections),
        "SCENE_PLAN.md": _scene_plan(plan, sections),
        "ASSETS.md": _assets_doc(plan, assets),
        "MOTION.md": _motion_doc(plan),
        "PERFORMANCE.md": _performance_doc(plan, tokens),
        "ANTI_SLOP.md": _anti_slop_doc(plan),
        "tokens.css": tokens_css(tokens),
    }
    written = {}
    for name, body in files.items():
        p = base / name
        p.write_text(body, encoding="utf-8")
        written[name] = str(p)
    tp = base / "tokens.json"
    tp.write_text(json.dumps(tokens, indent=2), encoding="utf-8")
    written["tokens.json"] = str(tp)
    written["_dir"] = str(base)
    written["_sections"] = sections  # in-memory only; callers ignore
    return written
