"""Shared paths and small helpers for the 3D UI/UX Pro Max engine."""
from __future__ import annotations

import json
import os
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent
ROOT_DIR = ENGINE_DIR.parent

DATA_DIR = ROOT_DIR / "data"
WEBSITES_DIR = DATA_DIR / "websites"
PATTERNS_DIR = DATA_DIR / "patterns"
REASONING_DIR = DATA_DIR / "reasoning"
SOURCES_DIR = DATA_DIR / "sources"
INDEXES_DIR = DATA_DIR / "indexes"
SCREENSHOTS_DIR = DATA_DIR / "screenshots"
EXPORTS_DIR = ROOT_DIR / "exports"

# Vendored upstream skill (preserves original non-3D knowledge + BM25).
SKILL_BASE_DIR = ROOT_DIR / "skill_base" / "ui-ux-pro-max"
SKILL_BASE_SCRIPTS = SKILL_BASE_DIR / "scripts"

REFERENCES_FILE = WEBSITES_DIR / "references.jsonl"
OBSERVATIONS_FILE = WEBSITES_DIR / "observations.jsonl"
QUALITY_SCORES_FILE = WEBSITES_DIR / "quality_scores.jsonl"
SOURCE_REGISTRY_FILE = SOURCES_DIR / "source_registry.json"
IMPORT_HISTORY_FILE = SOURCES_DIR / "import_history.jsonl"


def output_root() -> Path:
    """Where generated output (design-system/, exports/, dashboard/) goes.

    Defaults to the current working directory so the skill writes into the
    user's project, not into its own install folder. Override with 3DPM_OUT.
    """
    env = os.environ.get("3DPM_OUT")
    return Path(env) if env else Path.cwd()


def ensure_dirs() -> None:
    for d in (
        WEBSITES_DIR, PATTERNS_DIR, REASONING_DIR, SOURCES_DIR,
        INDEXES_DIR / "bm25", INDEXES_DIR / "embeddings", SCREENSHOTS_DIR, EXPORTS_DIR,
    ):
        d.mkdir(parents=True, exist_ok=True)


def read_jsonl(path: Path) -> list[dict]:
    if not Path(path).exists():
        return []
    rows: list[dict] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> int:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(rows)


def append_jsonl(path: Path, row: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_json(path: Path, default=None):
    if not Path(path).exists():
        return default
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, obj) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
