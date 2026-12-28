"""3D knowledge base: domains, pattern records, and a self-contained BM25 index.

Part 6 — adds a specialized 3D data layer alongside the vendored UI/UX Pro Max
BM25 engine (which stays operational and untouched). We reuse the same BM25
math but index JSONL pattern records + website references so 3D search works
even with no embedding infrastructure.

Domains (Part 6): product, 3d-style, scene, camera, lighting, material, shader,
motion, scroll, interaction, typography, environment, composition, architecture,
responsive-3d, performance, accessibility, anti-pattern, implementation,
website-reference, asset-resource.

NOTE ON THE VENDORED BM25 (why this file has an adapter)
---------------------------------------------------------
The vendored ``BM25`` in ``skill_base/ui-ux-pro-max/scripts/core.py`` differs
from the usual textbook API in two ways that are easy to trip over:

  1. ``fit(documents)`` mutates ``self`` and returns ``None`` (not ``self``).
  2. ``score(query)`` returns ``[(doc_idx, score), ...]`` tuples, not floats.

Caching ``BM25().fit(docs)`` therefore caches ``None``, and treating the score
list as floats raises ``TypeError``. ``BM25Index`` below normalises both so the
rest of the engine can use a plain ``list[float]`` API. The vendored file is
never modified, so upstream upgrades stay drop-in.
"""
from __future__ import annotations

import hashlib
import importlib.util
import math
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from . import paths

DOMAINS = [
    "product", "3d-style", "scene", "camera", "lighting", "material", "shader",
    "motion", "scroll", "interaction", "typography", "environment",
    "composition", "architecture", "responsive-3d", "performance",
    "accessibility", "anti-pattern", "implementation", "website-reference",
    "asset-resource",
]

# Map domain -> patterns jsonl file (website-reference comes from the store,
# asset-resource comes from the resource catalog).
_PATTERN_FILES = {
    "3d-style": "visual_styles.jsonl",
    "scene": "scene_patterns.jsonl",
    "camera": "camera_patterns.jsonl",
    "lighting": "lighting_patterns.jsonl",
    "material": "materials.jsonl",
    "shader": "shader_patterns.jsonl",
    "motion": "motion_patterns.jsonl",
    "scroll": "scroll_patterns.jsonl",
    "interaction": "interactions.jsonl",
    "typography": "typography_patterns.jsonl",
    "composition": "composition_patterns.jsonl",
    "environment": "environment_patterns.jsonl",
    "architecture": "architecture_patterns.jsonl",
    "responsive-3d": "responsive_patterns.jsonl",
    "performance": "performance_patterns.jsonl",
    "accessibility": "accessibility_patterns.jsonl",
    "anti-pattern": "anti_patterns.jsonl",
    "implementation": "implementation_examples.jsonl",
    "product": "product_rules.jsonl",
}


# --------- reuse vendored BM25 implementation (keeps parity) ----------------

def _load_vendored_bm25():
    core_path = paths.SKILL_BASE_SCRIPTS / "core.py"
    spec = importlib.util.spec_from_file_location("_uupm_core", core_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.BM25


try:
    BM25 = _load_vendored_bm25()
except Exception:  # pragma: no cover - fallback if vendored layout changes
    class BM25:  # minimal fallback, same normalised contract
        def __init__(self, k1=1.5, b=0.75):
            self.k1, self.b = k1, b
            self.docs, self.df, self.idf = [], defaultdict(int), {}
            self.doclen, self.avgdl, self.N = [], 0, 0

        def tokenize(self, text):
            return re.findall(r"[a-z0-9]+", (text or "").lower())

        def fit(self, documents):
            self.docs = [self.tokenize(d) for d in documents]
            self.N = len(self.docs)
            self.doclen = [len(d) for d in self.docs]
            self.avgdl = (sum(self.doclen) / self.N) if self.N else 0
            self.df = defaultdict(int)
            for d in self.docs:
                for t in set(d):
                    self.df[t] += 1
            self.idf = {t: math.log(1 + (self.N - df + 0.5) / (df + 0.5))
                        for t, df in self.df.items()}
            return self

        def score(self, query):
            q = self.tokenize(query)
            scores = []
            for i, d in enumerate(self.docs):
                s, tf = 0.0, defaultdict(int)
                for t in d:
                    tf[t] += 1
                for t in q:
                    if t not in tf:
                        continue
                    idf = self.idf.get(t, 0)
                    denom = tf[t] + self.k1 * (1 - self.b + self.b *
                                               self.doclen[i] / (self.avgdl or 1))
                    s += idf * (tf[t] * (self.k1 + 1)) / denom
                scores.append(s)
            return scores


class BM25Index:
    """Float-score facade over the vendored BM25.

    ``fit()`` is always called on a fresh instance and the instance itself is
    kept (never its return value). ``score()`` always returns one float per
    document, in document order, regardless of which BM25 implementation is
    active.
    """

    def __init__(self, docs: list[str]):
        self.size = len(docs)
        self._bm = BM25()
        self._bm.fit(list(docs))
        # The vendored class keeps per-document state on the instance; if a
        # future upstream version changes that, scoring degrades to zeros
        # rather than raising.
        self.ok = True

    def score(self, query: str) -> list[float]:
        raw = self._bm.score(query)
        if not raw:
            return [0.0] * self.size
        first = raw[0]
        if isinstance(first, (tuple, list)):
            out = [0.0] * self.size
            for item in raw:
                try:
                    idx, val = item[0], item[1]
                except Exception:
                    continue
                if 0 <= int(idx) < self.size:
                    out[int(idx)] = float(val)
            return out
        return [float(x) for x in raw]

    def search(self, query: str, top_k: int = 5):
        scores = self.score(query)
        ranked = sorted(enumerate(scores), key=lambda t: t[1], reverse=True)
        return [(i, s) for i, s in ranked[:top_k] if s > 0]


def docs_fingerprint(docs: list[str]) -> str:
    """Stable cache key for a document set (order sensitive, bounded size)."""
    h = hashlib.sha1()
    h.update(str(len(docs)).encode())
    for d in docs:
        h.update(b"\x00")
        h.update((d or "").encode("utf-8", "replace")[:4096])
    return h.hexdigest()[:16]


@lru_cache(maxsize=64)
def _cached_index(_key: str, docs: tuple[str, ...]) -> BM25Index:
    return BM25Index(list(docs))


def get_index(docs: list[str]) -> BM25Index:
    """Build (or reuse) an index for exactly this document set.

    The cache key includes the document count *and* a content fingerprint, so a
    domain whose records changed (re-seeded patterns, filtered references)
    never reuses a stale index.
    """
    if not docs:
        return BM25Index([])
    key = f"{len(docs)}:{docs_fingerprint(docs)}"
    return _cached_index(key, tuple(docs))


def clear_index_cache() -> None:
    _cached_index.cache_clear()


# ----------------------- knowledge records ---------------------------------

def _record_text(rec: dict) -> str:
    """Searchable text blob for a pattern record."""
    parts = []
    for k in ("id", "name", "title", "keywords", "summary", "description",
              "best_for", "technique", "when_to_use", "avoid_when", "tags",
              "category", "use_for", "license"):
        v = rec.get(k)
        if isinstance(v, list):
            parts.append(" ".join(map(str, v)))
        elif v:
            parts.append(str(v))
    return " ".join(parts)


class KnowledgeBase:
    def __init__(self):
        self.patterns: dict[str, list[dict]] = {}
        self._indexes: dict[str, BM25Index] = {}
        self._load_patterns()

    def _load_patterns(self):
        for domain, fname in _PATTERN_FILES.items():
            rows = paths.read_jsonl(paths.PATTERNS_DIR / fname) \
                if (paths.PATTERNS_DIR / fname).exists() else []
            if not rows and domain in ("product",):
                rows = paths.read_jsonl(paths.REASONING_DIR / fname) \
                    if (paths.REASONING_DIR / fname).exists() else []
            self.patterns[domain] = rows
        self.patterns["asset-resource"] = self._resource_records()

    @staticmethod
    def _resource_records() -> list[dict]:
        """Flatten the pull-able asset catalog into searchable records."""
        from .assets import list_resources
        out = []
        for r in list_resources():
            out.append({
                "id": r["id"], "name": r.get("name"), "category": r.get("category"),
                "keywords": (r.get("tags") or []) + (r.get("best_for") or []),
                "summary": r.get("notes"), "license": r.get("license"),
                "provider": r.get("provider"), "pull": r.get("pull"),
                "page": r.get("page"), "api": r.get("api"),
                "example_url": r.get("example_url"),
                "verified": r.get("verified"),
            })
        return out

    def _get_index(self, domain: str, docs: list[str]) -> BM25Index:
        """Index for a domain, rebuilt whenever its document set changes."""
        key = f"{domain}:{len(docs)}:{docs_fingerprint(docs)}"
        idx = self._indexes.get(key)
        if idx is None:
            idx = get_index(docs)
            # keep the per-KB cache small; domains are few so this is bounded
            if len(self._indexes) > 128:
                self._indexes.clear()
            self._indexes[key] = idx
        return idx

    def search_patterns(self, query: str, domain: str, top_k: int = 5) -> list[dict]:
        rows = self.patterns.get(domain, [])
        if not rows:
            return []
        docs = [_record_text(r) for r in rows]
        bm = self._get_index(domain, docs)
        scores = bm.score(query)
        ranked = sorted(zip(rows, scores), key=lambda t: t[1], reverse=True)
        out = []
        for row, sc in ranked[:top_k]:
            if sc <= 0:
                continue
            item = dict(row)
            item["_score"] = round(float(sc), 3)
            item["_domain"] = domain
            out.append(item)
        return out

    def search_all(self, query: str, top_k: int = 8,
                   domains: list[str] | None = None) -> list[dict]:
        """Cross-domain search. Returns records tagged with their domain."""
        seen: set[tuple[str, str]] = set()
        merged: list[dict] = []
        for dom in (domains or list(self.patterns)):
            for item in self.search_patterns(query, dom, top_k=top_k):
                key = (dom, item.get("id", ""))
                if key in seen:
                    continue
                seen.add(key)
                merged.append(item)
        merged.sort(key=lambda r: r.get("_score", 0), reverse=True)
        return merged[:top_k]

    def domain_counts(self) -> dict[str, int]:
        return {d: len(rows) for d, rows in self.patterns.items()}

    def abstain(self, results: list[dict], min_score: float = 0.25) -> bool:
        """Search engine must be able to abstain when no good match exists."""
        return not results or (results[0].get("_score", 0) < min_score)
