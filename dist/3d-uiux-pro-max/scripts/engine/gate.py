"""Context-aware asset gate.

The previous gate demanded five slots for every brief (model, image, hdri,
font, copy). That is wrong for a procedural/typographic piece, which needs no
external model at all, and it invited the exact behaviour it was meant to
prevent: someone dropping a torus knot in to make the gate pass.

Here each slot has a *level* that depends on the kind of project:

    required        blocking — the work cannot be honest without it
    recommended     produces a warning, not a blocker
    optional        fine to go without
    not-applicable  asking for it would be nonsense for this direction

A supplied asset only counts if it actually serves the project. Placeholder
primitives ("torus.glb", "sphere", "primitives", "placeholder") are listed in
``rejected`` with a reason and do not satisfy any slot.
"""
from __future__ import annotations

from .assets import intake_questions

REQUIRED, RECOMMENDED, OPTIONAL, NA = "required", "recommended", "optional", "not-applicable"

SLOTS: dict[str, dict] = {
    "model": {
        "label": "Hero 3D model (.glb/.gltf preferred)",
        "needs": ["model", "glb", "gltf", "obj", "fbx", "blend"],
        "why": "The hero object is the composition.",
    },
    "image": {
        "label": "Product / brand photography",
        "needs": ["image", "photo", "render", "png", "jpg", "jpeg", "webp", "logo", "svg"],
        "why": "Textures, posters and the 2D layer need real imagery.",
    },
    "hdri": {
        "label": "Environment / HDRI",
        "needs": ["hdri", "hdr", "exr", "environment", "ibl"],
        "why": "PBR metal and gloss render black without image-based lighting.",
    },
    "font": {
        "label": "Typeface",
        "needs": ["font", "woff", "woff2", "ttf", "otf", "typeface", "typography"],
        "why": "Type is half of a 3D composition (DOM headline + 3D text).",
    },
    "copy": {
        "label": "Real copy (headline, offer, CTA, proof)",
        "needs": ["copy", "text", "content", "headline", "brief"],
        "why": "Placeholder copy produces a generic layout and is an instant tell.",
    },
    "technique": {
        "label": "Visual technique (procedural geometry / shader / authored model)",
        "needs": ["procedural", "shader", "glsl", "tsl", "geometry", "authored",
                  "code", "generated"],
        "why": "With no external asset, the technique itself is the asset and must be named.",
    },
}

# context -> slot -> level
MATRIX: dict[str, dict[str, str]] = {
    "procedural-abstract": {"model": NA, "image": OPTIONAL, "hdri": OPTIONAL,
                            "font": REQUIRED, "copy": REQUIRED, "technique": REQUIRED},
    "interactive-typography": {"model": NA, "image": OPTIONAL, "hdri": OPTIONAL,
                               "font": REQUIRED, "copy": REQUIRED, "technique": REQUIRED},
    "automotive": {"model": REQUIRED, "image": RECOMMENDED, "hdri": REQUIRED,
                   "font": REQUIRED, "copy": REQUIRED, "technique": NA},
    "architecture": {"model": REQUIRED, "image": RECOMMENDED, "hdri": REQUIRED,
                     "font": REQUIRED, "copy": REQUIRED, "technique": NA},
    "product": {"model": REQUIRED, "image": RECOMMENDED, "hdri": REQUIRED,
                "font": REQUIRED, "copy": REQUIRED, "technique": NA},
    "portfolio": {"model": RECOMMENDED, "image": REQUIRED, "hdri": OPTIONAL,
                  "font": REQUIRED, "copy": REQUIRED, "technique": OPTIONAL},
    "generic": {"model": RECOMMENDED, "image": RECOMMENDED, "hdri": RECOMMENDED,
                "font": REQUIRED, "copy": REQUIRED, "technique": OPTIONAL},
}

_CONTEXT_SIGNALS = {
    "procedural-abstract": ["procedural", "abstract", "generative", "shader art", "audio reactive",
                            "particles", "fluid", "metaball", "raymarch", "tsl", "glsl"],
    "interactive-typography": ["typography", "type experiment", "kinetic type", "variable font",
                               "3d text", "typeface"],
    "automotive": ["automotive", "car", "vehicle", "motorcycle", "motorbike", "bike"],
    "architecture": ["architecture", "interior", "building", "real estate", "architectural"],
    "product": ["product", "ecommerce", "shop", "device", "phone", "hardware", "gadget"],
    "portfolio": ["portfolio", "studio", "agency", "showreel", "creative developer"],
}

# Names that mean "placeholder", not "asset".
_PLACEHOLDER_WORDS = ("torus", "icosahedron", "sphere", "cube", "placeholder", "primitives",
                      "dummy", "lorem")


def classify_context(brief: str, product: str | None = None) -> str:
    """Pick the requirement profile for a brief."""
    text = (brief or "").lower()
    for ctx, words in _CONTEXT_SIGNALS.items():
        if any(w in text for w in words):
            return ctx
    if product in ("automotive-launch",):
        return "automotive"
    if product in ("architecture",):
        return "architecture"
    if product in ("3d-product-showcase", "product-configurator"):
        return "product"
    if product in ("creative-developer-portfolio",):
        return "portfolio"
    if product in ("art-microsite",):
        return "procedural-abstract"
    return "generic"


def _is_placeholder(name: str) -> str | None:
    low = name.lower()
    for w in _PLACEHOLDER_WORDS:
        if w in low:
            return w
    return None


def evaluate_assets(assets: list, context: str = "generic") -> dict:
    """Evaluate supplied assets against the context matrix."""
    context = context if context in MATRIX else "generic"
    matrix = MATRIX[context]
    supplied_items = []
    for a in assets or []:
        if isinstance(a, str):
            supplied_items.append({"kind": a, "name": a})
        elif isinstance(a, dict):
            supplied_items.append({"kind": a.get("kind") or a.get("path") or "",
                                   "name": a.get("name") or a.get("path") or ""})

    rejected = []
    usable_text_parts = []
    for item in supplied_items:
        raw = f"{item['kind']} {item['name']}".strip()
        bad = _is_placeholder(raw)
        if bad:
            rejected.append({"asset": raw, "reason": f"placeholder primitive ({bad}) "
                                                      "does not count as a design asset",
                             "fix": "supply the real asset, or declare a procedural technique"})
            continue
        usable_text_parts.append(raw.lower())
    usable_text = " ".join(usable_text_parts)

    slots, missing_required, missing_recommended = [], [], []
    for key, spec in SLOTS.items():
        level = matrix.get(key, OPTIONAL)
        satisfied = any(need in usable_text for need in spec["needs"]) if usable_text else False
        entry = {"slot": key, "label": spec["label"], "level": level,
                 "satisfied": satisfied, "why": spec["why"]}
        slots.append(entry)
        if level == REQUIRED and not satisfied:
            missing_required.append(entry)
        elif level == RECOMMENDED and not satisfied:
            missing_recommended.append(entry)

    ready = not missing_required
    return {
        "context": context,
        "ready": ready,
        "status": "ready" if ready else "blocked-needs-assets",
        "slots": slots,
        "missing": [{"slot": s["slot"], "label": s["label"], "why": s["why"],
                     "level": s["level"]} for s in missing_required],
        "missing_recommended": [{"slot": s["slot"], "label": s["label"],
                                 "why": s["why"]} for s in missing_recommended],
        "supplied": [s for s in slots if s["satisfied"]],
        "rejected": rejected,
        "intake_questions": intake_questions(),
        "rule": ("Blocking slots must be answered before scene or layout work. A missing "
                 "asset is asked for, never replaced with a primitive; a procedural piece "
                 "declares its technique instead of declaring a model."),
    }
