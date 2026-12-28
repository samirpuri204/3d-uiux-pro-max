import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.discovery import threejs_community, mesh3d_experiments  # noqa: E402
from engine.store import ReferenceStore  # noqa: E402
from engine.schema import validate_reference  # noqa: E402


def test_threejs_community_parse_filters_non_sites():
    html = '''
    <a href="https://studio.example/">Studio Example</a>
    <a href="https://someone.github.io/demo">demo</a>
    <a href="https://itch.io/game">game</a>
    <a href="https://studio.example/">dupe</a>
    <a href="https://github.com/mrdoob/three.js">gh</a>
    '''
    rows = list(threejs_community.parse(html))
    assert [r.url for r in rows] == ["https://studio.example"]
    assert rows[0].title == "Studio Example"
    assert rows[0].reference_type == "community-demo"


def test_mesh3d_experiment_parse():
    html = '''
    <script type="application/ld+json">{"@type":"WebPage","name":"Moss","description":"A rock."}</script>
    <a target="_blank" data-umami-event-target="visit_experiment"
       aria-label="Visit Moss" href="https://mrdoob.github.io/codevember/05?utm_source=mesh3d.gallery">Visit</a>
    '''
    res = mesh3d_experiments.parse_detail(html, "https://mesh3d.gallery/experiment/moss")
    assert res.title == "Moss" and res.description == "A rock."
    assert res.url == "https://mrdoob.github.io/codevember/05"
    assert res.reference_type == "experiment"


def test_mesh3d_experiment_without_link_is_none():
    assert mesh3d_experiments.parse_detail("<p>nothing</p>", "u") is None


def test_store_is_valid_and_large_enough():
    store = ReferenceStore()
    recs = store.all()
    assert len(recs) >= 1000
    bad = [(r["id"], validate_reference(r)) for r in recs if validate_reference(r)]
    assert bad == []
    types = {}
    for r in recs:
        types[r.get("reference_type", "website")] = types.get(r.get("reference_type", "website"), 0) + 1
    assert types.get("website", 0) >= 600
    assert types.get("experiment", 0) >= 150
    assert types.get("community-demo", 0) >= 300
    assert len({r["canonical_key"] for r in recs}) == len(recs)


def test_every_reference_has_attribution():
    recs = ReferenceStore().all()
    for r in recs:
        assert r["source_attribution"], r["id"]
        assert r["canonical_url"].startswith("http")
