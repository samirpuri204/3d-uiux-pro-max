"""Seed the 3D pattern knowledge base with curated, source-attributed records.

These patterns encode real creative-development techniques. Each record keeps
source attribution (observed references / well-known public techniques) and
distinguishes observed appearance from inferred parameters. Run:
    python -m engine.seed_patterns
"""
from __future__ import annotations

from . import paths

VISUAL_STYLES = [
    {"id": "cinematic-dark-atmosphere", "name": "Cinematic Dark Atmosphere",
     "keywords": ["cinematic", "dark", "atmospheric", "moody", "volumetric", "depth of field"],
     "summary": "Low-key lighting, deep contrast, volumetric fog and shallow depth of field for a filmic hero scene.",
     "best_for": ["brand launches", "automotive", "film/entertainment", "immersive portfolios"],
     "avoid_when": ["content-heavy docs", "accessibility-first dashboards", "bright playful brands"],
     "source": "common in Active Theory / Lusion case studies"},
    {"id": "minimal-editorial-3d", "name": "Minimal Editorial 3D",
     "keywords": ["minimal", "editorial", "typographic", "light", "whitespace", "restrained"],
     "summary": "A restrained light canvas where a single 3D object anchors strong editorial typography.",
     "best_for": ["studio portfolios", "typography-led sites", "luxury minimal brands"],
     "avoid_when": ["needs dense data", "spectacle-driven campaigns"],
     "source": "14islands / Studio Freight editorial direction"},
    {"id": "playful-soft-3d", "name": "Playful Soft 3D",
     "keywords": ["playful", "soft", "rounded", "pastel", "bouncy", "claymorphism", "toy"],
     "summary": "Rounded soft-shaded geometry with bouncy physics and pastel palettes.",
     "best_for": ["consumer apps", "education", "fintech onboarding", "mascot brands"],
     "avoid_when": ["serious enterprise", "luxury", "editorial seriousness"],
     "source": "Bonhomme / playful R3F experiences"},
    {"id": "luxury-product-3d", "name": "Luxury Product 3D",
     "keywords": ["luxury", "product", "premium", "chrome", "glass", "slow", "elegant"],
     "summary": "Slow orbit around a hero product with chrome/glass materials and controlled rim light.",
     "best_for": ["watches", "cosmetics", "automotive", "premium devices"],
     "avoid_when": ["budget products", "information-dense pages"],
     "source": "observed across product-showcase references"},
    {"id": "generative-shader-art", "name": "Generative Shader Art",
     "keywords": ["generative", "shader", "glsl", "noise", "fluid", "particles", "abstract"],
     "summary": "Full-viewport GLSL field (noise/fluid/particles) reacting to pointer, as living background.",
     "best_for": ["art microsites", "event brands", "music", "creative labs"],
     "avoid_when": ["mobile-first low-power", "readability-critical content"],
     "source": "Codrops shader tutorials / creative-dev showcases"},
]

SCENE_PATTERNS = [
    {"id": "spatial-hero", "name": "Interactive Spatial Hero",
     "keywords": ["hero", "spatial", "interactive", "landing", "first-view"],
     "technique": "A single interactive 3D scene fills the first viewport; content reveals on scroll.",
     "best_for": ["portfolios", "brand launches"], "source": "observed"},
    {"id": "object-inspection", "name": "Hero Object Inspection",
     "keywords": ["product", "orbit", "inspect", "rotate", "single object"],
     "technique": "One hero object centered, orbit/drag to inspect, sections annotate features.",
     "best_for": ["product showcase", "configurator"], "source": "observed"},
    {"id": "scene-per-chapter", "name": "Scene-per-Chapter Narrative",
     "keywords": ["scroll", "chapter", "narrative", "scene transition", "storytelling"],
     "technique": "Each scroll chapter swaps/morphs the scene; camera moves between staged setups.",
     "best_for": ["scroll storytelling", "campaigns"], "source": "observed"},
    {"id": "explorable-world", "name": "Explorable World",
     "keywords": ["world", "explore", "navigate", "map", "spatial navigation", "wander"],
     "technique": "A navigable environment the user moves through (WASD/drag/teleport nodes).",
     "best_for": ["spatial navigation", "experiential brand"], "source": "Bruno Simon portfolio"},
]

CAMERA_PATTERNS = [
    {"id": "mouse-parallax-perspective", "name": "Mouse-Parallax Perspective",
     "keywords": ["perspective", "mouse", "parallax", "subtle", "cursor"],
     "technique": "Perspective camera with damped offset following the cursor for depth without nausea.",
     "note": "Clamp offset and ease; honor reduced-motion.", "source": "observed widely"},
    {"id": "scroll-dolly", "name": "Scroll-Driven Dolly",
     "keywords": ["scroll", "dolly", "camera", "forward", "zoom", "scrolltrigger"],
     "technique": "Camera position mapped to scroll progress (dolly in/out between waypoints).",
     "note": "Keep DOM reading order complete; provide static fallback.", "source": "GSAP ScrollTrigger pattern"},
    {"id": "slow-orbit", "name": "Slow Product Orbit",
     "keywords": ["orbit", "slow", "turntable", "product", "rotation"],
     "technique": "Automatic slow orbit with optional drag-to-pause for premium products.",
     "source": "luxury product references"},
    {"id": "fixed-staged", "name": "Fixed Staged Camera",
     "keywords": ["fixed", "static", "composition", "staged", "readable"],
     "technique": "Camera locked per section for composition control and guaranteed readability.",
     "note": "Best when content comprehension outranks spectacle.", "source": "editorial 3D"},
]

LIGHTING_PATTERNS = [
    {"id": "hdr-studio", "name": "HDR Studio Lighting",
     "keywords": ["hdr", "environment", "studio", "reflections", "product"],
     "technique": "HDRI environment map drives reflections + soft fill; key rim light on hero.",
     "best_for": ["product", "chrome/glass materials"], "source": "standard PBR product setup"},
    {"id": "low-key-rim", "name": "Low-Key Rim Lighting",
     "keywords": ["low-key", "rim", "dark", "cinematic", "contrast", "silhouette"],
     "technique": "Dark ambient + strong rim light to carve silhouette against negative space.",
     "best_for": ["cinematic", "automotive"], "source": "cinematic references"},
    {"id": "soft-ambient-pastel", "name": "Soft Ambient Pastel",
     "keywords": ["soft", "ambient", "even", "pastel", "playful", "flat shadows"],
     "technique": "High ambient, soft directional, gentle contact shadows for friendly tone.",
     "best_for": ["playful", "consumer"], "source": "playful references"},
]

MATERIALS = [
    {"id": "glass-refraction", "name": "Refractive Glass",
     "keywords": ["glass", "refraction", "transmission", "dispersion", "frosted"],
     "observed_appearance": "transparent with background distortion and edge highlights",
     "inferred_params": "MeshPhysicalMaterial transmission/ior (inferred, not measured)",
     "source": "observed; params inferred"},
    {"id": "chrome-metal", "name": "Chrome / Polished Metal",
     "keywords": ["chrome", "metal", "metallic", "reflective", "mirror"],
     "observed_appearance": "mirror-like reflections of environment",
     "inferred_params": "metalness≈1, low roughness, needs env map (inferred)",
     "source": "observed; params inferred"},
    {"id": "soft-matte", "name": "Soft Matte",
     "keywords": ["matte", "soft", "diffuse", "clay", "non-reflective"],
     "observed_appearance": "even diffuse shading, minimal specular",
     "inferred_params": "high roughness, low metalness (inferred)", "source": "observed"},
    {"id": "liquid-metaball", "name": "Liquid / Metaball",
     "keywords": ["liquid", "fluid", "metaball", "blob", "gooey", "viscous"],
     "observed_appearance": "merging organic surfaces with specular highlights",
     "inferred_params": "raymarched SDF or marching cubes (inferred)", "source": "shader references"},
]

MOTION_PATTERNS = [
    {"id": "scroll-scrub-timeline", "name": "Scroll-Scrubbed Timeline",
     "keywords": ["scroll", "scrub", "timeline", "gsap", "scrolltrigger", "pin"],
     "technique": "GSAP timeline scrubbed by scroll; pin sections during the sequence.",
     "note": "Provide reduced-motion static states.", "source": "GSAP pattern"},
    {"id": "entrance-stagger", "name": "Entrance Stagger",
     "keywords": ["entrance", "stagger", "reveal", "fade", "intro"],
     "technique": "Staggered reveal of elements/objects on load or in-view.", "source": "common"},
    {"id": "pointer-reactive-field", "name": "Pointer-Reactive Field",
     "keywords": ["pointer", "cursor", "reactive", "particles", "ripple", "interactive"],
     "technique": "Particle/shader field reacts to pointer position/velocity.", "source": "shader references"},
]

SCROLL_PATTERNS = [
    {"id": "smooth-scroll-lenis", "name": "Smooth Scroll (Lenis)",
     "keywords": ["smooth", "scroll", "lenis", "inertia", "momentum"],
     "technique": "Lenis-driven inertial scroll synced with RAF render loop.",
     "note": "Keep native scroll accessible; respect reduced-motion.", "source": "Studio Freight Lenis"},
    {"id": "pinned-sections", "name": "Pinned Sections",
     "keywords": ["pin", "sticky", "scroll", "section", "sequence"],
     "technique": "Pin a section while an animation/scene advances, then release.", "source": "ScrollTrigger"},
]

INTERACTIONS = [
    {"id": "drag-orbit", "name": "Drag to Orbit",
     "keywords": ["drag", "orbit", "rotate", "inspect", "pointer"],
     "technique": "Pointer drag orbits the camera/object; inertia on release.", "source": "OrbitControls"},
    {"id": "hover-highlight-3d", "name": "3D Hover Highlight",
     "keywords": ["hover", "raycast", "highlight", "pick", "pointer"],
     "technique": "Raycast pointer to highlight/scale hovered objects.", "source": "raycaster pattern"},
    {"id": "cursor-companion", "name": "Cursor Companion",
     "keywords": ["cursor", "custom", "magnetic", "follow", "companion"],
     "technique": "Custom cursor element with magnetic pull toward interactive targets.", "source": "creative-dev common"},
]

TYPOGRAPHY_PATTERNS = [
    {"id": "editorial-in-scene", "name": "Editorial Type in Scene",
     "keywords": ["typography", "editorial", "3d text", "integrated", "kinetic"],
     "technique": "Large editorial headlines composited with/into the 3D scene for depth.",
     "note": "Keep real DOM text for a11y; don't bake critical copy into canvas.", "source": "observed"},
    {"id": "kinetic-type", "name": "Kinetic Typography",
     "keywords": ["kinetic", "animated text", "split", "variable font", "motion type"],
     "technique": "Animated/variable-font type reacting to scroll or pointer.", "source": "Codrops"},
]

COMPOSITION_PATTERNS = [
    {"id": "negative-space-hero", "name": "Negative-Space Hero",
     "keywords": ["negative space", "composition", "focal", "minimal", "balance"],
     "technique": "Single focal object offset in generous negative space; type balances the frame.",
     "source": "editorial references"},
    {"id": "rule-of-thirds-stage", "name": "Rule-of-Thirds Stage",
     "keywords": ["rule of thirds", "composition", "staging", "balance"],
     "technique": "Stage the hero on a thirds intersection; camera framed for the focal.", "source": "art direction"},
]

ENVIRONMENT_PATTERNS = [
    {"id": "infinite-void", "name": "Infinite Void",
     "keywords": ["void", "infinite", "dark", "floor", "fog", "horizon"],
     "technique": "Object floats in a fog-faded infinite ground plane for focus.", "source": "observed"},
    {"id": "gradient-sky-dome", "name": "Gradient Sky Dome",
     "keywords": ["sky", "gradient", "dome", "atmosphere", "environment"],
     "technique": "Gradient dome / sky shader sets atmosphere and ambient tint.", "source": "observed"},
]

ARCHITECTURE_PATTERNS = [
    {"id": "walkthrough-interior", "name": "Interior Walkthrough",
     "keywords": ["architecture", "interior", "walkthrough", "navigate", "space"],
     "technique": "First/third-person navigation through an architectural interior.",
     "best_for": ["architecture", "real estate"], "source": "architectural 3D"},
]

RESPONSIVE_PATTERNS = [
    {"id": "mobile-simplified-scene", "name": "Mobile Simplified Scene",
     "keywords": ["mobile", "responsive", "simplified", "fallback", "performance"],
     "technique": "Reduce particle counts/resolution and swap to a lighter scene on mobile.",
     "note": "Dedicated mobile scene beats scaling a heavy desktop scene.", "source": "best practice"},
    {"id": "reduced-motion-static", "name": "Reduced-Motion Static",
     "keywords": ["reduced motion", "accessibility", "static", "fallback"],
     "technique": "Render each scene in its final readable state under prefers-reduced-motion.",
     "source": "WCAG / UI/UX Pro Max rules"},
]

PERFORMANCE_PATTERNS = [
    {"id": "lazy-scene-init", "name": "Lazy Scene Init",
     "keywords": ["lazy", "performance", "init", "defer", "intersection"],
     "technique": "Defer WebGL init until the canvas is in view; pause RAF when offscreen.", "source": "best practice"},
    {"id": "dpr-clamp", "name": "DPR Clamp",
     "keywords": ["dpr", "pixel ratio", "performance", "resolution", "clamp"],
     "technique": "Clamp devicePixelRatio (e.g. ≤2) to cap fragment cost on retina/mobile.", "source": "R3F/three best practice"},
    {"id": "asset-budget", "name": "Asset Budget",
     "keywords": ["assets", "budget", "draco", "ktx2", "compression", "size"],
     "technique": "Compress GLTF (Draco/meshopt) + KTX2 textures; keep under a kb budget.", "source": "best practice"},
]

ACCESSIBILITY_PATTERNS = [
    {"id": "canvas-a11y-fallback", "name": "Canvas A11y Fallback",
     "keywords": ["accessibility", "canvas", "fallback", "aria", "screen reader"],
     "technique": "Provide real DOM content + aria for anything conveyed only in canvas.",
     "source": "WCAG"},
    {"id": "keyboard-3d-controls", "name": "Keyboard 3D Controls",
     "keywords": ["keyboard", "controls", "focus", "accessible", "navigation"],
     "technique": "Expose keyboard equivalents for drag/orbit; visible focus on 3D UI.", "source": "WCAG"},
]

IMPLEMENTATION_EXAMPLES = [
    {"id": "r3f-hero-starter", "name": "R3F Spatial Hero Starter",
     "keywords": ["react", "r3f", "drei", "hero", "canvas", "implementation"],
     "stack": ["react", "@react-three/fiber", "@react-three/drei"],
     "summary": "Canvas with perspective camera, Environment HDRI, OrbitControls (damped), dpr clamp, Suspense GLTF.",
     "source": "composed from drei docs"},
    {"id": "three-scroll-dolly", "name": "Three.js Scroll Dolly",
     "keywords": ["three", "gsap", "scrolltrigger", "dolly", "camera", "implementation"],
     "stack": ["three", "gsap", "ScrollTrigger"],
     "summary": "Map scroll progress to camera.position along a waypoint curve; static fallback under reduced-motion.",
     "source": "composed from GSAP docs"},
    {"id": "shader-pointer-field", "name": "GLSL Pointer Field",
     "keywords": ["glsl", "shader", "pointer", "raw-webgl", "ogl", "implementation"],
     "stack": ["ogl", "glsl"],
     "summary": "Fullscreen quad fragment shader with uMouse/uTime uniforms; simplex noise displacement.",
     "source": "composed from Codrops tutorials"},
]

PRODUCT_RULES = [
    {"id": "creative-developer-portfolio", "name": "Creative Developer Portfolio",
     "keywords": ["portfolio", "creative developer", "showreel", "studio"],
     "recommended_direction": ["cinematic-dark-atmosphere", "minimal-editorial-3d"],
     "recommended_scene": "spatial-hero", "recommended_camera": "mouse-parallax-perspective",
     "note": "3D must showcase craft; keep content readable and fast."},
    {"id": "automotive-launch", "name": "Automotive Launch",
     "keywords": ["automotive", "car", "launch", "cinematic", "vehicle"],
     "recommended_direction": ["cinematic-dark-atmosphere", "luxury-product-3d"],
     "recommended_scene": "scene-per-chapter", "recommended_camera": "scroll-dolly",
     "note": "Slow reveals, rim light, scroll-driven camera around the vehicle."},
    {"id": "product-configurator", "name": "Product Configurator",
     "keywords": ["configurator", "customize", "product", "ecommerce", "variants"],
     "recommended_direction": ["luxury-product-3d", "minimal-editorial-3d"],
     "recommended_scene": "object-inspection", "recommended_camera": "slow-orbit",
     "note": "Real-time material/color swaps; HDR studio lighting."},
    {"id": "art-microsite", "name": "Art / Event Microsite",
     "keywords": ["art", "event", "music", "microsite", "generative"],
     "recommended_direction": ["generative-shader-art", "playful-soft-3d"],
     "recommended_scene": "explorable-world", "recommended_camera": "mouse-parallax-perspective",
     "note": "Spectacle-forward; still ship a reduced-motion + mobile fallback."},
]

ANTI_PATTERNS = [
    {"id": "random-floating-spheres", "name": "Random Floating Spheres",
     "keywords": ["floating spheres", "random 3d", "meaningless", "decorative"],
     "why_bad": "3D objects with no relationship to content read as generic AI filler.",
     "instead": "Tie every 3D element to a concept, product, or narrative beat."},
    {"id": "neon-purple-gradient", "name": "Unnecessary Neon/Purple Gradient",
     "keywords": ["neon", "purple gradient", "ai slop", "glow", "cyberpunk default"],
     "why_bad": "Default AI aesthetic; signals lack of art direction.",
     "instead": "Derive palette from the brand/subject; justify every glow."},
    {"id": "forced-dark-cinematic", "name": "Forced Dark Cinematic",
     "keywords": ["dark", "cinematic", "forced", "every project", "default mood"],
     "why_bad": "Not every brand is moody; dark-by-default harms many products.",
     "instead": "Choose mood from audience + content; allow light/editorial directions."},
    {"id": "generic-centered-hero", "name": "Generic Centered Hero",
     "keywords": ["centered hero", "two column", "template", "generic", "repetitive"],
     "why_bad": "Identical centered headline + subtext + two buttons across unrelated sites.",
     "instead": "Vary composition; use asymmetry/negative space tied to the concept."},
    {"id": "3d-on-content-heavy", "name": "3D on Content-Heavy Page",
     "keywords": ["3d", "content heavy", "docs", "readability", "unnecessary"],
     "why_bad": "Heavy 3D on text/docs pages wrecks readability and performance.",
     "instead": "Reserve 3D for hero/marketing; keep content pages 2D and fast."},
    {"id": "particles-on-mobile", "name": "Heavy Particles on Mobile",
     "keywords": ["particles", "mobile", "performance", "battery", "heavy"],
     "why_bad": "Drains battery, drops frames, overheats devices.",
     "instead": "Simplified mobile scene; cut particle counts and DPR."},
    {"id": "glassmorphism-everywhere", "name": "Glassmorphism Everywhere",
     "keywords": ["glassmorphism", "blur", "frosted", "overused", "repetitive cards"],
     "why_bad": "Blur-on-everything is a tell of templated AI design.",
     "instead": "Use blur sparingly where depth genuinely helps hierarchy."},
    {"id": "animation-blocks-reading", "name": "Animation That Blocks Reading",
     "keywords": ["animation", "blocks", "reading", "scroll hijack", "usability"],
     "why_bad": "Scroll-hijack and endless intros stop users from getting content.",
     "instead": "Motion serves comprehension; keep content reachable and skippable."},
]


def seed():
    paths.ensure_dirs()
    mapping = {
        "visual_styles.jsonl": VISUAL_STYLES,
        "scene_patterns.jsonl": SCENE_PATTERNS,
        "camera_patterns.jsonl": CAMERA_PATTERNS,
        "lighting_patterns.jsonl": LIGHTING_PATTERNS,
        "materials.jsonl": MATERIALS,
        "motion_patterns.jsonl": MOTION_PATTERNS,
        "scroll_patterns.jsonl": SCROLL_PATTERNS,
        "interactions.jsonl": INTERACTIONS,
        "typography_patterns.jsonl": TYPOGRAPHY_PATTERNS,
        "composition_patterns.jsonl": COMPOSITION_PATTERNS,
        "environment_patterns.jsonl": ENVIRONMENT_PATTERNS,
        "architecture_patterns.jsonl": ARCHITECTURE_PATTERNS,
        "responsive_patterns.jsonl": RESPONSIVE_PATTERNS,
        "performance_patterns.jsonl": PERFORMANCE_PATTERNS,
        "accessibility_patterns.jsonl": ACCESSIBILITY_PATTERNS,
        "shader_patterns.jsonl": [m for m in MATERIALS if "shader" in " ".join(m.get("keywords", []))]
                                 + [{"id": "fbm-noise-field", "name": "FBM Noise Field",
                                     "keywords": ["fbm", "noise", "shader", "glsl", "generative", "background"],
                                     "technique": "Fractal Brownian motion noise drives a flowing color field.",
                                     "source": "Codrops / book of shaders"}],
        "anti_patterns.jsonl": ANTI_PATTERNS,
        "implementation_examples.jsonl": IMPLEMENTATION_EXAMPLES,
    }
    counts = {}
    for fname, rows in mapping.items():
        counts[fname] = paths.write_jsonl(paths.PATTERNS_DIR / fname, rows)
    paths.write_jsonl(paths.REASONING_DIR / "product_rules.jsonl", PRODUCT_RULES)
    counts["product_rules.jsonl"] = len(PRODUCT_RULES)
    return counts


if __name__ == "__main__":
    c = seed()
    total = sum(c.values())
    for k, v in c.items():
        print(f"{v:4d}  {k}")
    print(f"TOTAL pattern records: {total}")
