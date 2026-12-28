"""3D design search + compatibility reasoning (Part 7) + anti-slop (Part 8).

search_3d(): natural-language search across pattern domains AND website
references, blending keyword relevance, quality score, technical confidence and
originality. Can abstain.

ReasoningEngine: classifies a brief, retrieves compatible patterns across
domains, detects conflicts (dark-vs-bright, mobile-vs-heavy-particles, etc.)
and generates a full design-system document set (Part 7 outputs).

AntiSlopEvaluator: flags generic AI-website tells and scores design originality.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from . import paths
from .knowledge import KnowledgeBase
from .store import ReferenceStore

# ------------------------- intent classification ---------------------------

_DIRECTION_SIGNALS = {
    "cinematic": ["cinematic", "film", "moody", "dramatic", "epic"],
    "minimal": ["minimal", "clean", "editorial", "restrained", "simple", "typographic"],
    "playful": ["playful", "fun", "bouncy", "cute", "friendly", "toy"],
    "luxury": ["luxury", "premium", "elegant", "high-end", "sophisticated"],
    "experimental": ["experimental", "weird", "surreal", "art", "avant"],
    "light": ["light", "bright", "airy", "white", "day"],
    "dark": ["dark", "night", "black", "neon"],
}

_PRODUCT_SIGNALS = {
    "creative-developer-portfolio": ["portfolio", "developer", "designer", "showreel", "personal"],
    "automotive-launch": ["automotive", "car", "vehicle", "auto"],
    "product-configurator": ["configurator", "configure", "customize", "customiser", "variants"],
    "3d-product-showcase": ["product", "showcase", "ecommerce", "shop", "store"],
    "art-microsite": ["art", "event", "music", "festival", "gallery", "exhibition"],
    "architecture": ["architecture", "interior", "real estate", "building", "space"],
}


def classify_brief(brief: str) -> dict:
    t = brief.lower()
    directions = [d for d, kws in _DIRECTION_SIGNALS.items() if any(k in t for k in kws)]
    product = None
    for p, kws in _PRODUCT_SIGNALS.items():
        if any(k in t for k in kws):
            product = p
            break
    wants_mobile = any(k in t for k in ["mobile", "responsive", "phone"])
    wants_scroll = any(k in t for k in ["scroll", "storytelling", "narrative"])
    wants_perf = any(k in t for k in ["fast", "performance", "lightweight", "performant"])
    return {
        "product": product or "creative-developer-portfolio",
        "directions": directions or ["minimal"],
        "wants_mobile": wants_mobile,
        "wants_scroll": wants_scroll,
        "wants_performance": wants_perf,
    }


# ---------------------------- asset gate -----------------------------------

# What a 3D build actually needs before scene decisions can be made. `needs`
# is what the gate checks for; `why` is what the agent tells the user.
ASSET_SLOTS = [
    {"kind": "model", "label": "Hero 3D model (.glb/.gltf preferred)",
     "needs": ["model", "glb", "gltf", "obj", "fbx", "blend"],
     "why": "The hero object is the composition. Without it the scene is a placeholder.",
     "if_missing": "Ask for the model; if the client has none, offer to build one from "
                   "their photos, or pull a CC0 stand-in and label it clearly."},
    {"kind": "image", "label": "Product / brand photography",
     "needs": ["image", "photo", "render", "png", "jpg", "webp", "logo", "svg"],
     "why": "Textures, posters, texture-mapped planes and the 2D layer all need real imagery.",
     "if_missing": "Ask for 3+ angles and a logo file."},
    {"kind": "hdri", "label": "Environment / HDRI",
     "needs": ["hdri", "hdr", "exr", "environment", "ibl"],
     "why": "PBR metal and gloss render black without image-based lighting.",
     "if_missing": "Pull a CC0 HDRI with `3dpm resource pull polyhaven-hdri`."},
    {"kind": "font", "label": "Typeface",
     "needs": ["font", "woff", "woff2", "typeface", "typography"],
     "why": "Type is half of the 3D composition (DOM headline + 3D text share a family).",
     "if_missing": "Use the brand font if supplied, else a Google Fonts family recorded in MASTER.md."},
    {"kind": "copy", "label": "Real copy (headline, offer, CTA, proof)",
     "needs": ["copy", "text", "content", "headline", "brief"],
     "why": "Placeholder copy produces a generic layout and is an instant AI tell.",
     "if_missing": "Ask for the one sentence the visitor must understand, plus the CTA."},
]


def asset_gate(supplied: list[dict] | None) -> dict:
    """Decide whether the brief can be designed yet.

    ``supplied`` is a list of dicts like ``{"kind": "model", "name": "chair.glb"}``
    (or plain strings). Anything not supplied is reported as missing with the
    question to ask and the licensed fallback, so the agent never silently
    substitutes a primitive.
    """
    supplied = supplied or []
    kinds: set[str] = set()
    for item in supplied:
        if isinstance(item, str):
            kinds.add(item.lower())
        elif isinstance(item, dict):
            for key in ("kind", "type", "name", "path"):
                v = item.get(key)
                if isinstance(v, str):
                    kinds.add(v.lower())
    # treat a supplied path as satisfying the slot whose `needs` it matches
    supplied_text = " ".join(kinds)

    missing, satisfied = [], []
    for slot in ASSET_SLOTS:
        hit = any(need in supplied_text for need in slot["needs"])
        (satisfied if hit else missing).append(
            {"kind": slot["kind"], "label": slot["label"], "why": slot["why"],
             **({} if hit else {"ask": slot["if_missing"]})})

    from .assets import intake_questions
    ready = not missing
    return {
        "ready": ready,
        "status": "ready" if ready else "blocked-needs-assets",
        "supplied": [m["kind"] for m in satisfied],
        "missing": missing,
        "intake_questions": intake_questions(),
        "rule": ("Do not start scene or layout work until the hero model and the "
                 "image/copy slots are answered. Never substitute default "
                 "primitives (torus knot, icosahedron, sphere, moving circle) for "
                 "a missing asset."),
    }


def _flatten(value) -> str:
    """Flatten list/dict pattern fields into one searchable string."""
    if not value:
        return ""
    if isinstance(value, dict):
        return " ".join(_flatten(v) for v in value.values())
    if isinstance(value, (list, tuple, set)):
        return " ".join(_flatten(v) for v in value)
    return str(value)


# ---------------------------- search ---------------------------------------

class Search3D:
    def __init__(self, kb: KnowledgeBase | None = None,
                 store: ReferenceStore | None = None):
        self.kb = kb or KnowledgeBase()
        self.store = store or ReferenceStore()

    def search_patterns(self, query: str, domain: str, top_k: int = 5):
        return self.kb.search_patterns(query, domain, top_k=top_k)

    def search_websites(self, query: str, top_k: int = 10,
                        min_tier: str | None = None,
                        require_realtime: bool = False,
                        types: list[str] | None = None,
                        categories: list[str] | None = None,
                        explain: bool = False) -> list[dict]:
        """Search references. Filters are applied *before* ranking and are
        never silently dropped: an empty filter result returns []."""
        from .knowledge import get_index
        from .schema import QUALITY_TIERS, REFERENCE_TYPES

        rows = [r for r in self.store.all() if r.get("status") != "rejected"]
        if types:
            bad = [t for t in types if t not in REFERENCE_TYPES]
            if bad:
                raise ValueError(f"unknown reference_type(s): {bad}; valid: {sorted(REFERENCE_TYPES)}")
            rows = [r for r in rows if r.get("reference_type", "website") in types]
        if categories:
            wanted = {c.strip().lower() for c in categories if c.strip()}
            rows = [r for r in rows
                    if wanted <= {str(c).lower() for c in (r.get("categories") or [])}]
        tier_order = {"S": 4, "A": 3, "B": 2, "C": 1, None: 0}
        if min_tier:
            if min_tier not in QUALITY_TIERS:
                raise ValueError(f"unknown tier: {min_tier!r}")
            rows = [r for r in rows
                    if tier_order.get(r.get("quality_tier")) >= tier_order.get(min_tier)]
        if require_realtime:
            rows = [r for r in rows if (r["3d_classification"] or "").startswith("real-time")]
        if not rows:
            return []

        def web_text(r: dict) -> str:
            """Index every extracted field, not just title + description."""
            dna = r.get("design_dna") or {}
            parts = [
                r.get("title") or "", r.get("host") or "", r.get("description") or "",
                " ".join(r.get("categories") or []),
                " ".join(r.get("technical_stack") or []),
                " ".join(r.get("visual_styles") or []),
                _flatten(r.get("camera_patterns")),
                _flatten(r.get("lighting_patterns")),
                _flatten(r.get("materials")),
                _flatten(r.get("motion_patterns")),
                _flatten(r.get("interaction_patterns")),
                r.get("industry") or "", r.get("3d_classification") or "",
            ]
            for section in ("identity", "visual_identity", "scene_architecture",
                            "camera_system", "lighting", "materials", "motion_design",
                            "interaction_design", "implementation_intelligence",
                            "design_reasoning"):
                node = dna.get(section) or {}
                if isinstance(node, dict):
                    parts.extend(str(v) for v in node.values() if isinstance(v, (str, int, float)))
            parts.extend(str(v) for v in (r.get("responsive_observations") or {}).values()
                         if isinstance(v, (str, int, float)))
            parts.extend(str(v) for v in (r.get("performance_observations") or {}).values()
                         if isinstance(v, (str, int, float)))
            return " ".join(p for p in parts if p)

        docs = [web_text(r) for r in rows]
        q_tokens = [t for t in re.findall(r"[a-z0-9]+", (query or "").lower()) if len(t) > 1]
        scores = get_index(docs).score(query)

        blended = []
        for r, kw, doc in zip(rows, scores, docs):
            if kw <= 0:
                continue  # relevance is a precondition, not a tiebreaker
            quality = (r.get("quality_score") or 0) / 100.0
            conf = {"confirmed": 1.0, "probable": 0.7, "unknown": 0.4}.get(
                r.get("technical_confidence"), 0.4)
            # relevance dominates: quality and confidence only order relevant hits
            blend = kw * 1.0 + quality * 0.6 + conf * 0.25
            blended.append((r, kw, round(blend, 3), doc))
        blended.sort(key=lambda t: (-t[2], t[0].get("id", "")))
        out = []
        for r, kw, blend, doc in blended[:top_k]:
            item = {
                "id": r["id"], "title": r.get("title"),
                "url": r["canonical_url"], "host": r.get("host"),
                "reference_type": r.get("reference_type", "website"),
                "categories": r.get("categories"),
                "3d_classification": r["3d_classification"],
                "technical_stack": r.get("technical_stack"),
                "technical_confidence": r.get("technical_confidence"),
                "quality_score": r.get("quality_score"),
                "quality_tier": r.get("quality_tier"),
                "description": r.get("description"),
                "source": r.get("source_gallery"),
                "_keyword_score": round(kw, 3),
                "_blended_score": blend,
            }
            if explain:
                low = doc.lower()
                matched = [t for t in dict.fromkeys(q_tokens) if t in low]
                item["_why"] = {
                    "matched_terms": matched,
                    "missing_terms": [t for t in dict.fromkeys(q_tokens) if t not in low],
                    "keyword": round(kw, 3),
                    "quality_boost": round((r.get("quality_score") or 0) / 100.0 * 0.6, 3),
                    "confidence_boost": round(
                        {"confirmed": 1.0, "probable": 0.7, "unknown": 0.4}.get(
                            r.get("technical_confidence"), 0.4) * 0.25, 3),
                }
            out.append(item)
        return out

    def abstain(self, results):
        return self.kb.abstain(results)


# ------------------------- reasoning engine --------------------------------

CONFLICT_RULES = [
    {"id": "bright-vs-dark",
     "when": lambda b: "light" in b["directions"] and "dark" in b["directions"],
     "message": "Brief mixes bright and dark direction — pick one dominant mood.",
     "resolve": "Prefer light/editorial unless the subject is inherently nocturnal."},
    {"id": "mobile-heavy-particles",
     "when": lambda b: b["wants_mobile"],
     "message": "Mobile requested — heavy particle/shader fields must be simplified.",
     "resolve": "Ship a dedicated mobile scene; cut particle counts and clamp DPR."},
    {"id": "perf-vs-spectacle",
     "when": lambda b: b["wants_performance"] and "experimental" in b["directions"],
     "message": "Performance priority conflicts with maximal experimental spectacle.",
     "resolve": "Budget assets (Draco/KTX2), lazy-init the scene, cap effects."},
    {"id": "scroll-readability",
     "when": lambda b: b["wants_scroll"],
     "message": "Scroll-driven camera can conflict with content readability.",
     "resolve": "Keep DOM reading order complete; provide reduced-motion static states."},
]


class ReasoningEngine:
    def __init__(self, search: Search3D | None = None):
        self.search = search or Search3D()

    def plan(self, brief: str, project_name: str | None = None,
             assets: list[dict] | None = None) -> dict:
        intent = classify_brief(brief)
        gate = asset_gate(assets)
        kb = self.search.kb
        # product rule
        prod_rows = kb.patterns.get("product", [])
        prod = next((p for p in prod_rows if p["id"] == intent["product"]), None)

        # retrieve compatible patterns per domain using the brief + direction
        dir_query = " ".join(intent["directions"] + [brief])
        picks = {
            "style": self.search.search_patterns(dir_query, "3d-style", 2),
            "scene": self.search.search_patterns(brief, "scene", 2),
            "camera": self.search.search_patterns(brief + " camera", "camera", 2),
            "lighting": self.search.search_patterns(dir_query + " lighting", "lighting", 2),
            "material": self.search.search_patterns(brief + " material", "material", 2),
            "motion": self.search.search_patterns(brief + " motion scroll", "motion", 2),
            "interaction": self.search.search_patterns(brief + " interaction", "interaction", 2),
            "typography": self.search.search_patterns(brief + " typography", "typography", 1),
            "composition": self.search.search_patterns(brief + " composition", "composition", 1),
            "responsive": self.search.search_patterns("mobile simplified reduced motion", "responsive-3d", 2),
            "performance": self.search.search_patterns("lazy dpr asset budget", "performance", 2),
            "accessibility": self.search.search_patterns("canvas fallback keyboard", "accessibility", 2),
        }
        # bias scene/camera toward the product rule recommendation
        if prod:
            picks["scene"] = self._prefer(picks["scene"], "scene",
                                          prod.get("recommended_scene"))
            picks["camera"] = self._prefer(picks["camera"], "camera",
                                           prod.get("recommended_camera"))
            if prod.get("recommended_direction"):
                picks["style"] = self._prefer_many(
                    picks["style"], "3d-style", prod["recommended_direction"])

        conflicts = [{"id": r["id"], "message": r["message"], "resolve": r["resolve"]}
                     for r in CONFLICT_RULES if r["when"](intent)]

        anti = self.search.search_patterns(brief, "anti-pattern", 4) or \
            kb.patterns.get("anti-pattern", [])[:4]

        resources = self.search.search_patterns(
            " ".join([brief, "hdri model texture pbr" if gate["missing"] else ""]),
            "asset-resource", 4)

        references = self.search.search_websites(
            brief, top_k=6, require_realtime=True) or \
            self.search.search_websites(brief, top_k=6)

        return {
            "project_name": project_name or "Untitled 3D Project",
            "brief": brief,
            "intent": intent,
            "product_rule": prod,
            "patterns": picks,
            "conflicts": conflicts,
            "anti_patterns": anti,
            "asset_gate": gate,
            "status": gate["status"],
            "resource_suggestions": resources,
            "reference_evidence": references,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def _prefer(self, current, domain, target_id):
        if not target_id:
            return current
        rows = self.search.kb.patterns.get(domain, [])
        tgt = next((r for r in rows if r["id"] == target_id), None)
        if not tgt:
            return current
        ids = [c["id"] for c in current]
        if target_id in ids:
            return current
        item = dict(tgt); item["_score"] = 99.0; item["_domain"] = domain
        return [item] + current[:1]

    def _prefer_many(self, current, domain, target_ids):
        rows = self.search.kb.patterns.get(domain, [])
        out = []
        for tid in target_ids:
            tgt = next((r for r in rows if r["id"] == tid), None)
            if tgt:
                item = dict(tgt); item["_score"] = 99.0; item["_domain"] = domain
                out.append(item)
        seen = {c["id"] for c in out}
        for c in current:
            if c["id"] not in seen:
                out.append(c)
        return out[:3]


# -------------------------- anti-slop --------------------------------------

_SLOP_SIGNALS = [
    ("neon-purple-gradient", [r"purple\s+gradient", r"neon\s+glow", r"from-purple", r"to-pink",
                              r"#8b5cf6", r"#a855f7", r"#7c3aed"]),
    ("forced-dark-cinematic", [r"dark\s+cinematic", r"always\s+dark", r"black\s+background"]),
    ("random-floating-spheres", [r"floating\s+spheres?", r"random\s+3d", r"floating\s+orbs?"]),
    ("generic-centered-hero", [r"centered\s+hero", r"two[-\s]column\s+hero", r"hero\s+with\s+two\s+buttons"]),
    ("glassmorphism-everywhere", [r"glassmorphism", r"frosted\s+glass\s+cards?", r"backdrop-blur"]),
    ("particles-on-mobile", [r"particles?\s+on\s+mobile", r"heavy\s+particles?"]),
]


class AntiSlopEvaluator:
    def __init__(self, kb: KnowledgeBase | None = None):
        self.kb = kb or KnowledgeBase()
        self._anti = {a["id"]: a for a in self.kb.patterns.get("anti-pattern", [])}

    def evaluate(self, text_or_plan) -> dict:
        """Evaluate a design description/plan for AI-slop tells.

        Returns flags, an originality score 0-100, and remediation advice.
        """
        if isinstance(text_or_plan, dict):
            text = self._plan_to_text(text_or_plan)
        else:
            text = str(text_or_plan)
        tl = text.lower()
        flags = []
        for anti_id, pats in _SLOP_SIGNALS:
            matched = [p for p in pats if re.search(p, tl)]
            if matched:
                rec = self._anti.get(anti_id, {})
                flags.append({
                    "anti_pattern": anti_id,
                    "name": rec.get("name", anti_id),
                    "why_bad": rec.get("why_bad"),
                    "instead": rec.get("instead"),
                    "matched": matched,
                })
        # originality: start 100, subtract per flag + repetition penalty
        penalty = len(flags) * 12
        # repetitive adjective penalty
        for word in ("futuristic", "immersive", "cutting-edge", "sleek", "modern"):
            n = len(re.findall(rf"\b{word}\b", tl))
            if n >= 3:
                penalty += 6
        originality = max(0, 100 - penalty)
        verdict = ("clean" if originality >= 80 else
                   "watch" if originality >= 55 else "slop-risk")
        return {
            "originality_score": originality,
            "verdict": verdict,
            "flags": flags,
            "passed": not flags,
        }

    def diversity(self, plans_texts: list[str]) -> dict:
        """Cross-project diversity: flag near-identical section/style reuse."""
        import difflib
        pairs = []
        for i in range(len(plans_texts)):
            for j in range(i + 1, len(plans_texts)):
                ratio = difflib.SequenceMatcher(
                    None, plans_texts[i].lower(), plans_texts[j].lower()).ratio()
                if ratio > 0.82:
                    pairs.append({"a": i, "b": j, "similarity": round(ratio, 3)})
        return {"too_similar_pairs": pairs, "diverse": not pairs}

    @staticmethod
    def _plan_to_text(plan: dict) -> str:
        parts = [plan.get("brief", "")]
        for dom, items in (plan.get("patterns") or {}).items():
            for it in items:
                parts.append(it.get("name", ""))
                parts.append(" ".join(it.get("keywords", [])))
        return " ".join(parts)
