"""Normalized website-reference data model (Part 13) + Design DNA (Part 4).

Raw browser evidence is kept separate from AI-generated interpretation.
Unknown values are null, never invented.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Optional

from . import ANALYSIS_VERSION
from .url_manager import normalize_url, stable_id, slugify

# Controlled vocabularies ---------------------------------------------------

THREED_CLASSIFICATIONS = {
    "real-time-webgl",     # live interactive 3D (Three.js / WebGL / WebGPU)
    "real-time-webgpu",
    "static-3d-render",    # pre-rendered 3D imagery in an otherwise 2D site
    "pseudo-3d-css",       # CSS 3D transforms / perspective only
    "video-3d",            # video-based "3D" experience
    "experiment-demo",     # technical experiment / lab
    "unknown",
}

TECH_CONFIDENCE = {"confirmed", "probable", "unknown"}

# Lifecycle statuses. `verified` and `dead` are kept for backward compatibility
# with records written before the queue existed.
STATUS_VALUES = {
    "discovered", "pending", "queued", "inspecting",
    "analyzed", "scored", "curated", "needs-review",
    "rejected", "failed", "temporarily-unavailable", "permanently-unavailable",
    "verified", "dead",
}

# Allowed forward transitions. A transition not listed here is a bug in the
# caller; `transition()` refuses it instead of silently corrupting a record.
STATUS_TRANSITIONS = {
    "discovered": {"pending", "queued", "rejected", "permanently-unavailable"},
    "pending": {"queued", "inspecting", "rejected", "permanently-unavailable", "needs-review"},
    "queued": {"inspecting", "pending", "rejected", "permanently-unavailable"},
    "inspecting": {"analyzed", "failed", "pending", "temporarily-unavailable"},
    "analyzed": {"scored", "needs-review", "curated", "rejected"},
    "scored": {"curated", "needs-review"},
    "needs-review": {"analyzed", "scored", "curated", "rejected"},
    "curated": {"needs-review"},
    "failed": {"queued", "pending", "temporarily-unavailable", "permanently-unavailable"},
    "temporarily-unavailable": {"queued", "pending", "failed", "permanently-unavailable"},
    "verified": {"analyzed", "pending", "rejected"},
    "dead": {"rejected"},
}


def can_transition(current: str, target: str) -> bool:
    if current == target:
        return True
    return target in STATUS_TRANSITIONS.get(current, set())


def transition(rec: dict, target: str) -> dict:
    """Move a record to a new status, refusing impossible transitions."""
    current = rec.get("status", "pending")
    if not can_transition(current, target):
        raise ValueError(f"illegal status transition: {current} -> {target} ({rec.get('id')})")
    rec["status"] = target
    return rec

QUALITY_TIERS = {"S", "A", "B", "C", None}

# What kind of thing the reference is. Kept separate from quality: an
# experiment can be brilliant, but it is not a commercial website.
REFERENCE_TYPES = {"website", "experiment", "community-demo", "studio"}

CATEGORIES = {
    "interactive-webgl", "threejs", "immersive-portfolio",
    "scroll-3d-storytelling", "3d-product-showcase", "product-configurator",
    "webgpu", "shader-generative", "3d-architecture", "experimental",
    "spatial-navigation", "other-3d",
}


def new_reference(title: Optional[str], url: str, source_gallery: str,
                  **overrides: Any) -> dict:
    """Create a schema-complete reference record with safe defaults."""
    norm = normalize_url(url)
    rec = {
        "id": stable_id(norm.canonical),
        "slug": slugify(title or norm.host),
        "title": title,
        "canonical_url": norm.normalized,
        "canonical_key": norm.canonical,
        "host": norm.host,
        "source_gallery": source_gallery,
        "reference_type": "website",
        "project_creator": None,
        "categories": [],
        "visual_styles": [],
        "3d_classification": "unknown",
        "technical_stack": [],
        "technical_confidence": "unknown",
        "screenshots": [],
        "preview_video": None,
        "design_dna": {},
        "camera_patterns": [],
        "lighting_patterns": [],
        "materials": [],
        "motion_patterns": [],
        "interaction_patterns": [],
        "responsive_observations": {},
        "performance_observations": {},
        "quality_score": 0,
        "quality_tier": None,
        "status": "pending",
        "last_verified_at": None,
        "source_attribution": [{"gallery": source_gallery, "listing_url": None}],
        "description": None,
        "analysis_version": ANALYSIS_VERSION,
    }
    rec.update(overrides)
    return rec


REQUIRED_FIELDS = (
    "id", "canonical_url", "canonical_key", "source_gallery",
    "3d_classification", "technical_confidence", "status", "quality_score",
    "analysis_version",
)


def validate_reference(rec: dict) -> list[str]:
    """Return a list of validation errors (empty == valid)."""
    errors: list[str] = []
    for fld in REQUIRED_FIELDS:
        if fld not in rec:
            errors.append(f"missing field: {fld}")
    if rec.get("3d_classification") not in THREED_CLASSIFICATIONS:
        errors.append(f"bad 3d_classification: {rec.get('3d_classification')}")
    if rec.get("technical_confidence") not in TECH_CONFIDENCE:
        errors.append(f"bad technical_confidence: {rec.get('technical_confidence')}")
    if rec.get("status") not in STATUS_VALUES:
        errors.append(f"bad status: {rec.get('status')}")
    if rec.get("quality_tier") not in QUALITY_TIERS:
        errors.append(f"bad quality_tier: {rec.get('quality_tier')}")
    score = rec.get("quality_score", 0)
    if not isinstance(score, (int, float)) or not (0 <= score <= 100):
        errors.append(f"quality_score out of range: {score}")
    if rec.get("reference_type", "website") not in REFERENCE_TYPES:
        errors.append(f"bad reference_type: {rec.get('reference_type')}")
    for lst in ("categories", "visual_styles", "technical_stack"):
        if not isinstance(rec.get(lst, []), list):
            errors.append(f"{lst} must be a list")
    return errors


# Design DNA field groups (Part 4) -----------------------------------------

DESIGN_DNA_SECTIONS = [
    "identity", "visual_identity", "scene_architecture", "camera_system",
    "lighting", "materials", "motion_design", "interaction_design",
    "implementation_intelligence", "design_reasoning",
]


def empty_design_dna() -> dict:
    return {s: {} for s in DESIGN_DNA_SECTIONS}


@dataclass
class Observation:
    """Raw browser observation record (observations.jsonl)."""
    reference_id: str
    canonical_url: str
    captured_at: str
    viewport_screenshots: dict = field(default_factory=dict)   # name -> relpath
    structure: dict = field(default_factory=dict)
    tech_evidence: dict = field(default_factory=dict)          # lib -> {confidence, evidence}
    animation: dict = field(default_factory=dict)
    camera: dict = field(default_factory=dict)
    lighting: dict = field(default_factory=dict)
    materials: dict = field(default_factory=dict)
    performance: dict = field(default_factory=dict)
    reduced_motion: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    analysis_version: str = ANALYSIS_VERSION

    def to_dict(self) -> dict:
        return asdict(self)
