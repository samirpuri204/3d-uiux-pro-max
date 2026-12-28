"""P0 regression tests: filter fallback, stats consistency, egress policy."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import cli  # noqa: E402
from engine.reasoning import Search3D  # noqa: E402
from engine.store import ReferenceStore  # noqa: E402
from engine.stats import compute, assert_consistent, is_active  # noqa: E402
from engine.schema import can_transition, transition  # noqa: E402
from engine.safety import is_allowed_url, validate_redirect_target, strip_ipv6_mapped  # noqa: E402
from engine.url_manager import UnsafeURLError  # noqa: E402


# ------------------------- reference filter fallback ------------------------

def test_type_filter_never_falls_back_to_all_rows():
    """Regression: `[r for r in rows if ...] or rows` returned every row when
    the filter matched nothing."""
    s = Search3D()
    experiments = s.search_websites("studio portfolio", top_k=5, types=["experiment"])
    assert experiments, "expected at least one experiment"
    assert all(r["reference_type"] == "experiment" for r in experiments)


def test_type_filter_can_legitimately_return_empty():
    s = Search3D()
    rows = s.search_websites("zzzqqq xxyyzz", top_k=5, types=["experiment"])
    assert rows == []


def test_category_filter_requires_all_categories():
    s = Search3D()
    rows = s.search_websites("interactive portfolio", top_k=10, categories=["interactive-webgl"])
    assert rows
    for r in rows:
        assert "interactive-webgl" in [c.lower() for c in (r["categories"] or [])]


def test_invalid_type_raises():
    with pytest.raises(ValueError):
        Search3D().search_websites("studio", types=["not-a-type"])


def test_invalid_tier_raises():
    with pytest.raises(ValueError):
        Search3D().search_websites("studio", min_tier="Z")


def test_cli_refs_type_filter_returns_only_that_type(capsys):
    rc = cli.main(["refs", "studio portfolio", "--type", "experiment", "--top", "3", "--json"])
    assert rc in (0, 1)
    out = capsys.readouterr().out
    import json
    rows = json.loads(out)
    assert rows and all(r["reference_type"] == "experiment" for r in rows)


def test_cli_refs_invalid_category_exit_code(capsys):
    assert cli.main(["refs", "studio", "--category", "nope"]) == 2
    assert "unknown --category" in capsys.readouterr().out


def test_cli_refs_no_result_message_mentions_filters(capsys):
    rc = cli.main(["refs", "zzzqqq xyzlophone", "--type", "experiment"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "No reference matched" in out and "type=experiment" in out


def test_no_similar_or_fallback_left_in_cli():
    src = (Path(__file__).resolve().parents[1] / "engine" / "cli.py").read_text()
    assert "or rows" not in src


# ------------------------------ ranking -------------------------------------

def test_irrelevant_quality_cannot_win_without_keyword_match():
    rows = Search3D().search_websites("xylophone horticulture", top_k=5)
    assert rows == []


def test_results_are_deterministic():
    a = Search3D().search_websites("scroll driven camera", top_k=5)
    b = Search3D().search_websites("scroll driven camera", top_k=5)
    assert [r["id"] for r in a] == [r["id"] for r in b]


def test_explain_why_is_attached():
    rows = Search3D().search_websites("studio portfolio", top_k=3, explain=True)
    assert rows and "_why" in rows[0]
    assert "matched_terms" in rows[0]["_why"]


# ------------------------------- stats --------------------------------------

def test_stats_are_internally_consistent():
    s = compute(ReferenceStore().all())
    assert_consistent(s)
    assert s["pending"] + s["inspected"] <= s["active"]
    assert s["scored"] <= s["inspected"]
    assert sum(s["by_tier"].values()) == s["scored"]
    assert s["websites"] + s["community_demos"] + s["experiments"] == s["active"]


def test_stats_total_matches_store():
    recs = ReferenceStore().all()
    s = compute(recs)
    assert s["total"] == len(recs)
    assert s["active"] == sum(1 for r in recs if is_active(r))


def test_duplicate_keys_are_detected():
    recs = [
        {"id": "a", "canonical_key": "x.com", "status": "pending", "reference_type": "website"},
        {"id": "b", "canonical_key": "x.com", "status": "pending", "reference_type": "website"},
    ]
    s = compute(recs)
    assert s["duplicate_records"] == 1
    assert s["unique_canonical_urls"] == 1


def test_rejected_records_do_not_count_as_active_or_scored():
    recs = [
        {"id": "a", "canonical_key": "a.com", "status": "agent", "reference_type": "website",
         "quality_score": 80, "quality_tier": "B"},
        {"id": "b", "canonical_key": "b.com", "status": "rejected", "reference_type": "website",
         "quality_score": 90, "quality_tier": "A"},
    ]
    s = compute(recs)
    assert s["active"] == 1 and s["rejected"] == 1
    assert s["scored"] == 1 and s["high_quality"] == 0


def test_summary_uses_canonical_stats():
    from engine.exports import summary
    s = summary(ReferenceStore())
    assert s["generated_from"] == "engine.stats.compute"


# --------------------------- status transitions -----------------------------

def test_legal_transitions():
    assert can_transition("pending", "queued")
    assert can_transition("queued", "inspecting")
    assert can_transition("inspecting", "analyzed")
    assert can_transition("analyzed", "scored")


def test_illegal_transitions_are_refused():
    rec = {"id": "x", "status": "rejected"}
    with pytest.raises(ValueError):
        transition(rec, "analyzed")
    assert rec["status"] == "rejected"


# ------------------------------ egress policy --------------------------------

@pytest.mark.parametrize("url", [
    "http://169.254.169.254/latest/meta-data/",
    "http://10.0.0.5/",
    "http://127.0.0.1:8080/",
    "http://[::ffff:127.0.0.1]/",
    "http://[::1]/",
    "http://2130706433/",
    "http://localhost/",
    "http://metadata.google.internal/",
    "https://evil.com@169.254.169.254/",
    "ftp://example.com/file",
    "file:///etc/passwd",
])
def test_egress_policy_blocks(url):
    assert is_allowed_url(url) is False


@pytest.mark.parametrize("url", [
    "https://example.com/", "http://example.com/a.png",
    "data:image/png;base64,AAAA", "blob:https://example.com/abc",
])
def test_egress_policy_allows(url):
    assert is_allowed_url(url) is True


def test_ipv4_mapped_ipv6_is_unwrapped():
    assert strip_ipv6_mapped("::ffff:127.0.0.1") == "127.0.0.1"
    assert strip_ipv6_mapped("example.com") is None


def test_redirect_to_metadata_is_blocked():
    with pytest.raises(UnsafeURLError):
        validate_redirect_target("https://example.com", "http://169.254.169.254/")


def test_redirect_to_private_range_is_blocked():
    with pytest.raises(UnsafeURLError):
        validate_redirect_target("https://example.com", "http://192.168.1.1/")


def test_redirect_to_public_host_is_allowed(monkeypatch):
    import engine.safety as safety
    monkeypatch.setattr(safety, "assert_safe_to_fetch",
                        lambda url, resolve=True: type("N", (), {"normalized": url})())
    assert safety.validate_redirect_target("https://example.com", "https://example.com/next")
