"""Design DNA extraction (Part 4) and quality scoring (Part 5).

DNA is derived from raw observations + gallery metadata. Interpretation is
kept clearly separate from raw evidence (observations.jsonl holds raw; the
reference's design_dna holds interpretation, with confidence flags).
Nothing is invented: unobserved values are null/"unknown".
"""
from __future__ import annotations

from datetime import datetime, timezone

from .schema import empty_design_dna, CATEGORIES

# --- category inference from text (gallery descriptions + tech) -------------

_CATEGORY_KEYWORDS = {
    "interactive-webgl": ["interactive", "webgl", "real-time", "playground"],
    "threejs": ["three.js", "threejs", "r3f", "react three"],
    "immersive-portfolio": ["portfolio", "showreel", "studio", "agency"],
    "scroll-3d-storytelling": ["scroll", "storytelling", "narrative", "chapter", "journey"],
    "3d-product-showcase": ["product", "showcase", "sneaker", "watch", "bottle", "device"],
    "product-configurator": ["configurator", "customize", "customizer", "build your"],
    "webgpu": ["webgpu"],
    "shader-generative": ["shader", "glsl", "generative", "particles", "fluid", "noise"],
    "3d-architecture": ["architecture", "architectural", "interior", "building", "spatial model"],
    "experimental": ["experiment", "lab", "demo", "playground", "creative coding"],
    "spatial-navigation": ["spatial", "navigate", "explore", "world", "map"],
    "other-3d": [],
}


def infer_categories(text: str, tech_libs: list[str], classification: str) -> list[str]:
    text_l = (text or "").lower()
    found = []
    for cat, kws in _CATEGORY_KEYWORDS.items():
        if any(kw in text_l for kw in kws):
            found.append(cat)
    if "webgpu" in classification and "webgpu" not in found:
        found.append("webgpu")
    if ("three" in tech_libs or "react-three-fiber" in tech_libs) and "threejs" not in found:
        found.append("threejs")
    if not found:
        if classification.startswith("real-time"):
            found = ["interactive-webgl"]
        else:
            found = ["other-3d"]
    return [c for c in found if c in CATEGORIES][:5]


def extract_design_dna(reference: dict, observation: dict | None) -> dict:
    """Build a Design DNA document from a reference + its raw observation."""
    dna = empty_design_dna()
    obs = observation or {}
    te = obs.get("tech_evidence", {})
    struct = obs.get("structure", {})
    libs = list(te.get("libraries", {}).keys())
    classification = te.get("classification", reference.get("3d_classification", "unknown"))

    dna["identity"] = {
        "name": reference.get("title"),
        "canonical_url": reference.get("canonical_url"),
        "creator": reference.get("project_creator"),
        "industry": None,
        "category": reference.get("categories") or None,
        "discovery_source": reference.get("source_gallery"),
        "last_verified": reference.get("last_verified_at"),
    }
    dna["visual_identity"] = {
        "visual_style": reference.get("visual_styles") or None,
        "has_hero": bool(struct.get("h1")),
        "heading_hierarchy_depth": struct.get("headingCount"),
        "section_count": struct.get("sectionCount"),
        "media": {"images": struct.get("imgCount"),
                  "videos": struct.get("videoCount"),
                  "canvases": struct.get("canvasCount")},
        "observed": bool(struct),
    }
    dna["scene_architecture"] = {
        "scene_type": ("real-time 3D canvas" if classification.startswith("real-time")
                       else classification),
        "canvas_contexts": [c.get("context") for c in te.get("canvases", [])],
        "primary_renderer": _primary_renderer(libs),
        "inferred": True,
    }
    dna["camera_system"] = obs.get("camera") or {"type": None, "exact_values_observed": False}
    dna["lighting"] = {
        "lighting_model": "unknown (not observable from public surface)",
        "atmosphere": None,
        "note": "lighting inferred visually only; shader params not extracted",
    }
    dna["materials"] = {
        "observed_appearance": None,
        "inferred_shader_params": None,
        "note": "material appearance vs shader params kept distinct; "
                "no values invented",
    }
    dna["motion_design"] = obs.get("animation") or {}
    dna["interaction_design"] = _interactions(libs, obs)
    dna["implementation_intelligence"] = {
        "identified_stack": libs,
        "technical_confidence": te.get("confidence", "unknown"),
        "reusable_strategy": _reuse_strategy(classification, libs),
        "framework_compatibility": _framework_compat(libs),
        "asset_requirements": None,
        "performance_constraints": _perf_constraints(obs.get("performance", {})),
        "responsive_strategy": ("dedicated mobile capture compared"
                                if obs.get("viewport_screenshots") else None),
    }
    dna["design_reasoning"] = {
        "why_it_works": None,  # filled by human/LLM review; never auto-fabricated
        "memorability": None,
        "meaningful_3d": classification.startswith("real-time"),
        "appropriate_when": _appropriate_when(reference.get("categories") or []),
        "avoid_when": ["content-heavy reference/documentation sites",
                       "low-end mobile without a simplified fallback"],
        "source_evidence": reference.get("source_attribution"),
    }
    return dna


def _primary_renderer(libs: list[str]) -> str | None:
    for r in ("three", "react-three-fiber", "babylon", "ogl", "pixi"):
        if r in libs:
            return r
    if "webgl" in libs:
        return "raw-webgl"
    return None


def _interactions(libs: list[str], obs: dict) -> dict:
    scroll = obs.get("animation", {}).get("scroll_driven", False)
    return {
        "scroll": scroll,
        "pointer": "cursor-tracking likely" if _primary_renderer(libs) else None,
        "smooth_scroll": any(l in libs for l in ("lenis", "locomotive-scroll")),
        "observed": bool(obs),
    }


def _reuse_strategy(classification: str, libs: list[str]) -> str:
    if "react-three-fiber" in libs:
        return "R3F + drei component scene graph; declarative camera + controls"
    if "three" in libs:
        return "Three.js imperative scene; renderer + camera + loop, GSAP for motion"
    if classification.startswith("real-time"):
        return "WebGL canvas scene with requestAnimationFrame render loop"
    return "static/pseudo-3d; CSS transforms or pre-rendered imagery"


def _framework_compat(libs: list[str]) -> list[str]:
    out = ["html-tailwind", "nextjs", "react", "vue", "svelte", "astro"]
    if "react-three-fiber" in libs:
        return ["react", "nextjs"]
    return out


def _perf_constraints(perf: dict) -> dict | None:
    if not perf:
        return None
    return {
        "lcp_ms": perf.get("lcpMs"),
        "resource_count": perf.get("resourceCount"),
        "large_assets": perf.get("largeAssets"),
        "note": "FPS not measured here unless sampled explicitly",
    }


def _appropriate_when(categories: list[str]) -> list[str]:
    hints = {
        "immersive-portfolio": "creative/studio portfolios where craft is the product",
        "3d-product-showcase": "hero products that benefit from rotation/inspection",
        "product-configurator": "purchase decisions needing real-time variants",
        "scroll-3d-storytelling": "linear narratives / brand launches",
        "shader-generative": "art-led brand or event microsites",
    }
    out = [hints[c] for c in categories if c in hints]
    return out or ["brand or art-led experiences where motion adds meaning"]


# ---------------- Quality scoring (Part 5) ----------------------------------

SCORE_DIMENSIONS = {
    "visual_craftsmanship": 15,
    "art_direction_originality": 15,
    "scene_quality_3d": 15,
    "motion_design": 10,
    "interaction_quality": 10,
    "typography_composition": 10,
    "technical_execution": 10,
    "responsive_experience": 5,
    "performance": 5,
    "accessibility_usability": 5,
}

TIER_BOUNDS = [("S", 95), ("A", 85), ("B", 75), ("C", 65)]


def tier_for(score: float) -> str | None:
    for name, lo in TIER_BOUNDS:
        if score >= lo:
            return name
    return None  # < 65 -> not eligible for curated collection


def score_reference(reference: dict, observation: dict | None) -> dict:
    """Heuristic 0-100 score from observable signals.

    Scores are evidence-weighted; dimensions without evidence stay conservative
    (not zero, not inflated). Technical confidence is tracked SEPARATELY and
    never penalizes visual quality. Supports manual override.
    """
    obs = observation or {}
    te = obs.get("tech_evidence", {})
    struct = obs.get("structure", {})
    perf = obs.get("performance", {})
    anim = obs.get("animation", {})
    libs = list(te.get("libraries", {}).keys())
    classification = te.get("classification", "unknown")
    has_obs = bool(struct) or bool(te)

    dims: dict[str, float] = {}

    # Visual craftsmanship (baseline from being an awarded/curated gallery pick)
    base_visual = 11.0
    if reference.get("source_gallery") in ("mesh3d", "godly", "awwwards", "curated_studios"):
        base_visual = 12.5
    dims["visual_craftsmanship"] = base_visual

    # Art direction / originality: reward rich description + known studios
    ad = 10.0
    desc = (reference.get("description") or "")
    if len(desc) > 180:
        ad += 2.0
    if reference.get("project_creator"):
        ad += 1.5
    dims["art_direction_originality"] = min(ad, 15)

    # 3D scene quality: strongest evidence-driven dimension
    if classification == "real-time-webgpu":
        sq = 14.0
    elif classification == "real-time-webgl":
        sq = 12.5
    elif classification in ("experiment-demo",):
        sq = 10.0
    elif classification in ("static-3d-render", "video-3d", "pseudo-3d-css"):
        sq = 7.0
    else:
        sq = 6.0
    canvases = te.get("canvases", [])
    if any(c.get("context") in ("webgl2",) for c in canvases):
        sq += 0.5
    dims["scene_quality_3d"] = min(sq, 15)

    # Motion design
    md = 5.0
    if anim.get("libraries"):
        md += 2.0
    if anim.get("scroll_driven"):
        md += 2.0
    dims["motion_design"] = min(md, 10)

    # Interaction quality
    iq = 5.0
    if _primary_renderer(libs):
        iq += 2.5
    if any(l in libs for l in ("lenis", "locomotive-scroll")):
        iq += 1.5
    dims["interaction_quality"] = min(iq, 10)

    # Typography & composition (structural signal)
    tc = 6.0
    if struct.get("headingCount"):
        tc += 1.5
    if struct.get("sectionCount"):
        tc += 1.0
    dims["typography_composition"] = min(tc, 10)

    # Technical execution
    tx = 6.0
    if "three" in libs or "react-three-fiber" in libs or "babylon" in libs:
        tx += 2.0
    if te.get("confidence") == "confirmed":
        tx += 1.0
    dims["technical_execution"] = min(tx, 10)

    # Responsive experience
    rx = 2.5
    shots = obs.get("viewport_screenshots", {})
    if "mobile" in shots:
        rx += 1.5
    if len(shots) >= 3:
        rx += 1.0
    dims["responsive_experience"] = min(rx, 5)

    # Performance
    pf = 2.5
    lcp = perf.get("lcpMs")
    if isinstance(lcp, (int, float)):
        if lcp < 2500:
            pf += 2.0
        elif lcp < 4000:
            pf += 1.0
    large = perf.get("largeAssets")
    if isinstance(large, (int, float)) and large <= 3:
        pf += 0.5
    dims["performance"] = min(pf, 5)

    # Accessibility & usability
    ax = 2.5
    if obs.get("reduced_motion", {}).get("captured"):
        ax += 1.0
    if struct.get("lang"):
        ax += 0.5
    if struct.get("h1"):
        ax += 0.5
    dims["accessibility_usability"] = min(ax, 5)

    total = round(sum(dims.values()), 1)
    return {
        "reference_id": reference.get("id"),
        "dimensions": {k: round(v, 1) for k, v in dims.items()},
        "weights": SCORE_DIMENSIONS,
        "score": total,
        "tier": tier_for(total),
        "technical_confidence": te.get("confidence", "unknown"),
        "evidence_based": has_obs,
        "manual_override": None,
        "override_reason": None,
        "scored_at": datetime.now(timezone.utc).isoformat(),
    }


def apply_manual_override(score_row: dict, new_score: float, reason: str) -> dict:
    score_row = dict(score_row)
    score_row["manual_override"] = new_score
    score_row["override_reason"] = reason
    score_row["score"] = new_score
    score_row["tier"] = tier_for(new_score)
    return score_row
