"""Anti-slop scanner for generated 3D front-end code.

The written guidance in SKILL.md says "do not build a hero out of a rotating
torus knot". This module is the part that actually checks.

It scans source files for the placeholder tells that show up in AI-generated
3D sites, classifies them, and returns a 0-100 originality score with concrete
fixes. It is deliberately conservative: findings are *signals* for a human or
agent to confirm, not a compiler.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from pathlib import Path

CODE_EXT = {".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".html", ".css",
            ".scss", ".glsl", ".vert", ".frag"}

SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next", ".svelte-kit",
             "coverage", ".venv", "venv", "__pycache__", "vendor", "third_party"}


@dataclass
class Finding:
    rule: str
    severity: str          # "high" | "medium" | "low"
    file: str
    line: int
    snippet: str
    message: str
    fix: str


# rule -> (regex, severity, message, fix)
RULES: dict[str, tuple[str, str, str, str]] = {
    "primitive-hero": (
        r"\b(TorusKnotGeometry|IcosahedronGeometry|TorusGeometry|DodecahedronGeometry|"
        r"OctahedronGeometry|CapsuleGeometry|TetrahedronGeometry)\b",
        "high",
        "Default primitive geometry in the scene. This is the #1 AI-generated 3D tell.",
        "Replace with the client's GLB/GLTF model, or ask for one. If the shape is "
        "genuinely the product, say why in SCENE_PLAN.md.",
    ),
    "placeholder-sphere": (
        r"\bnew\s+THREE\.SphereGeometry\b",
        "medium",
        "SphereGeometry is the default stand-in for 'a 3D thing'.",
        "Use it only for a real sphere (a ball product, a planet, a light probe). "
        "Otherwise load a real asset.",
    ),
    "normal-material": (
        r"\bMeshNormalMaterial\b",
        "high",
        "Rainbow normal material is a debug view, never a finished look.",
        "Use MeshStandardMaterial/MeshPhysicalMaterial with a real texture set "
        "(see `3dpm resource search pbr texture`).",
    ),
    "wireframe-look": (
        r"wireframe\s*:\s*true",
        "medium",
        "Wireframe on default geometry reads as 'unfinished prototype'.",
        "Keep wireframe only as a deliberate technical aesthetic, on a real model, "
        "with a typographic system around it.",
    ),
    "random-particles": (
        r"(Math\.random\(\)[^\n]{0,80}(position|positions|attributes\.position))|"
        r"(positions\[[^\]]+\]\s*=\s*[^\n]{0,40}Math\.random)",
        "high",
        "Random particle cloud as the main visual — no content, heavy on mobile.",
        "If particles carry meaning, seed them from a real distribution or a texture; "
        "otherwise delete them.",
    ),
    "neon-purple-gradient": (
        r"(#8b5cf6|#a855f7|#7c3aed|#d946ef|from-purple-\d|to-pink-\d|"
        r"purple\s*(?:to|-)\s*pink)",
        "medium",
        "The default AI purple/pink gradient palette.",
        "Derive the palette from the brand or the hero asset's dominant colours.",
    ),
    "css-blob-backdrop": (
        r"(border-radius\s*:\s*50%[^\n]{0,120}(blur|filter))|"
        r"(animate-(?:blob|float|spin-slow)[^\n]{0,60}(absolute|fixed))",
        "medium",
        "Decorative animated blob/circle backdrop.",
        "Replace with the real scene or a still from it. Motion must carry meaning.",
    ),
    "autorotate-orbit": (
        r"(autoRotate\s*[:=]\s*true)",
        "low",
        "OrbitControls autoRotate is a demo habit; it removes user control.",
        "Drive rotation from scroll or pointer intent, or let the user drag.",
    ),
    "lorem-ipsum": (
        r"(lorem\s+ipsum|dolor\s+sit\s+amet)",
        "high",
        "Placeholder copy shipped into the design.",
        "Write real copy from the brief; if the brief has none, ask.",
    ),
    "buzzword-copy": (
        r"\b(futuristic|cutting[- ]edge|immersive experience|next[- ]level|"
        r"unleash|revolutionary|seamlessly)\b",
        "low",
        "Generic AI marketing vocabulary.",
        "Say what the product does in concrete nouns and numbers.",
    ),
    "default-clear-color": (
        r"(scene\.background\s*=\s*new\s+THREE\.Color\(\s*0x0?000000\s*\))|"
        r"(renderer\.setClearColor\(\s*0x0?000000)",
        "low",
        "Pure black clear colour with no environment lighting.",
        "Set an HDRI environment and a background derived from it, or use a "
        "designed colour with a reason.",
    ),
}

_COMPILED = {k: re.compile(v[0], re.I) for k, v in RULES.items()}


def _iter_files(root: Path, include: set[str]):
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in include:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        yield p


def scan_text(text: str, filename: str = "<inline>") -> list[Finding]:
    findings: list[Finding] = []
    lines = text.splitlines()
    for rule, rx in _COMPILED.items():
        _, severity, message, fix = RULES[rule]
        for i, line in enumerate(lines, start=1):
            if rx.search(line):
                findings.append(Finding(rule=rule, severity=severity, file=filename,
                                        line=i, snippet=line.strip()[:160],
                                        message=message, fix=fix))
    return findings


def scan_path(path: str | Path, include: set[str] | None = None) -> dict:
    root = Path(path)
    files = [root] if root.is_file() else list(_iter_files(root, include or CODE_EXT))
    findings: list[Finding] = []
    scanned = 0
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        scanned += 1
        rel = str(f.relative_to(root)) if root.is_dir() else f.name
        findings.extend(scan_text(text, rel))

    # Context awareness: a scene that explicitly declares procedural/shader
    # authorship is allowed to use simple geometry. The finding is kept but
    # downgraded to informational so it is not scored as slop.
    procedural = bool(re.search(r"(ShaderMaterial|RawShaderMaterial|glsl|#version|fbm|simplex|noise\()",
                               text, re.I))
    if procedural:
        for f in findings:
            if f.rule in ("primitive-hero", "placeholder-sphere", "wireframe-look") and f.severity == "high":
                f.severity = "info"
                f.fix = ("procedural/shader source detected — confirm the geometry is intentional "
                         "authoring, not a placeholder; if so, record it in SCENE_PLAN.md")

    # Combination rule: several different medium tells in the same file read as
    # the generic generated hero even when each one alone would pass.
    med_rules = {f.rule for f in findings if f.severity == "medium"}
    if len(med_rules) >= 3:
        findings.append(Finding(rule="generic-composition", severity="high",
                                file="<project>", line=0,
                                snippet="", message=f"{len(med_rules)} different placeholder tells in the scanned code: {sorted(med_rules)}",
                                fix="Rebuild the hero around the real asset; remove the decorative layer."))

    weights = {"high": 18, "medium": 9, "low": 4, "info": 0}
    penalty = sum(weights[f.severity] for f in findings)
    # Cap: many low-severity hits should not zero the score on their own.
    score = max(0, 100 - min(penalty, 100))
    high = sum(1 for f in findings if f.severity == "high")
    if high:
        verdict = "slop-risk"
    else:
        verdict = "clean" if score >= 85 else ("watch" if score >= 60 else "slop-risk")
    by_rule: dict[str, int] = {}
    for f in findings:
        by_rule[f.rule] = by_rule.get(f.rule, 0) + 1
    return {
        "path": str(root),
        "files_scanned": scanned,
        "findings": [asdict(f) for f in findings],
        "by_rule": by_rule,
        "score": score,
        "verdict": verdict,
        "passed": score >= 60 and high == 0,
    }


def asset_presence(project_dir: str | Path) -> dict:
    """Is there any real asset in the project, or only code?"""
    root = Path(project_dir)
    exts = {".glb", ".gltf", ".hdr", ".exr", ".ktx2", ".webp", ".png", ".jpg",
            ".jpeg", ".mp4", ".webm", ".woff2", ".woff", ".obj", ".fbx"}
    found: list[str] = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts and not any(
                part in SKIP_DIRS for part in p.parts):
            found.append(str(p.relative_to(root)))
    return {"assets": found, "count": len(found), "has_assets": bool(found)}
