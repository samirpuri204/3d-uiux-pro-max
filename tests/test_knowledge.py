import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.knowledge import (  # noqa: E402
    KnowledgeBase, BM25Index, get_index, docs_fingerprint, clear_index_cache,
)


def test_vendored_bm25_returns_self_and_tuples():
    """Regression: the vendored API is fit()->None and score()->[(idx, score)]."""
    from engine.knowledge import BM25
    bm = BM25()
    assert bm.fit(["a b c", "b c d"]) is None
    raw = bm.score("b")
    assert isinstance(raw[0], tuple)


def test_index_returns_floats_not_tuples():
    idx = BM25Index(["dark cinematic lighting", "bright minimal white", "neon night"])
    scores = idx.score("dark cinematic")
    assert all(isinstance(s, float) for s in scores)
    assert len(scores) == 3
    assert scores[0] == max(scores)


def test_search_patterns_works_twice_on_same_domain():
    """The original crash: second call on a cached domain returned None/stale."""
    kb = KnowledgeBase()
    a = kb.search_patterns("dark cinematic lighting", "lighting", 3)
    b = kb.search_patterns("dark cinematic lighting", "lighting", 3)
    assert a and b
    assert [x["id"] for x in a] == [x["id"] for x in b]
    assert isinstance(a[0]["_score"], float)
    assert a[0]["_domain"] == "lighting"


def test_different_queries_reuse_index_without_stale_results():
    kb = KnowledgeBase()
    dark = kb.search_patterns("dark moody night", "lighting", 3)
    bright = kb.search_patterns("soft ambient pastel playful", "lighting", 3)
    assert dark and bright
    assert dark[0]["id"] != bright[0]["id"]


def test_index_cache_is_keyed_by_content():
    clear_index_cache()
    i1 = get_index(["alpha beta", "gamma"])
    i2 = get_index(["alpha beta", "gamma"])
    i3 = get_index(["delta epsilon"])
    assert i1 is i2
    assert i1 is not i3
    assert docs_fingerprint(["a", "b"]) != docs_fingerprint(["b", "a"])


def test_kb_index_rebuilds_when_documents_change():
    kb = KnowledgeBase()
    kb.patterns["lighting"] = kb.patterns["lighting"][:1]
    rows = kb.search_patterns("cinematic", "lighting", 5)
    assert len(rows) <= 1


def test_search_all_tags_domains():
    kb = KnowledgeBase()
    rows = kb.search_all("scroll driven camera", top_k=8)
    assert rows
    assert all("_domain" in r for r in rows)


def test_abstain_on_no_match():
    kb = KnowledgeBase()
    rows = kb.search_patterns("zzzzqqqq nonexistent token", "lighting", 3)
    assert kb.abstain(rows) is True


def test_resource_domain_is_searchable():
    kb = KnowledgeBase()
    rows = kb.search_patterns("hdri studio environment", "asset-resource", 3)
    assert rows
    assert rows[0]["id"].startswith(("polyhaven", "ambientcg"))


def test_anti_pattern_kb_contains_primitive_hero_ban():
    kb = KnowledgeBase()
    rows = kb.search_patterns("torus knot primitive placeholder hero", "anti-pattern", 3)
    assert any(r["id"] == "procedural-primitive-hero" for r in rows)
