"""Curated creative-studio seeds (Part 2B).

These are hand-verified studio / known-experience domains. They are real,
publicly accessible destinations — not invented. Each is still subject to
teardown-based classification before being counted as a real-time 3D site.
"""
from __future__ import annotations

from .base import DiscoveryResult

SOURCE = "curated_studios"

# (title, url, creator)
SEEDS = [
    ("Active Theory", "https://activetheory.net", "Active Theory"),
    ("Lusion", "https://lusion.co", "Lusion"),
    ("14islands", "https://14islands.com", "14islands"),
    ("Bonhomme", "https://bonhomme.lol", "Bonhomme"),
    ("Resn", "https://resn.co.nz", "Resn"),
    ("Studio Freight", "https://studiofreight.com", "Studio Freight"),
    ("Locomotive", "https://locomotive.ca", "Locomotive"),
    ("Igloo Inc", "https://igloo.inc", "Igloo"),
    ("Unseen Studio", "https://unseen.co", "Unseen"),
    ("Immersive Garden", "https://immersive-g.com", "Immersive Garden"),
    ("Dogstudio", "https://dogstudio.co", "Dogstudio"),
    ("Hello Monday", "https://www.hellomonday.com", "Hello Monday"),
    ("Antinomy Studio", "https://antinomy.studio", "Antinomy"),
    ("Aristide Benoist", "https://aristidebenoist.com", "Aristide Benoist"),
    ("Robin Payot", "https://robinpayot.com", "Robin Payot"),
    ("Gary Simon", "https://garysimon.net", "Gary Simon"),
    ("Jesper Landberg", "https://jesper-landberg.dev", "Jesper Landberg"),
    ("Olivier Larose", "https://blog.olivierlarose.com", "Olivier Larose"),
    ("Bruno Simon", "https://bruno-simon.com", "Bruno Simon"),
    ("Three.js Journey", "https://threejs-journey.com", "Bruno Simon"),
    ("Codrops", "https://tympanus.net/codrops", "Codrops"),
    ("Luni (Awwwards devs)", "https://luni.app", None),
    ("Cuberto", "https://cuberto.com", "Cuberto"),
    ("Obys Agency", "https://obys.agency", "Obys"),
    ("Toyfight", "https://toyfight.co", "Toyfight"),
    ("Baby Jesus (studio)", "https://babyjesus.studio", None),
    ("Phantom", "https://phantom.land", "Phantom"),
    ("Basement Studio", "https://basement.studio", "Basement"),
    ("Pangram Pangram", "https://pangrampangram.com", None),
    ("Wild (studio)", "https://wild.as", "Wild"),
]


def discover(limit: int | None = None, **_):
    for i, (title, url, creator) in enumerate(SEEDS):
        if limit and i >= limit:
            return
        yield DiscoveryResult(title=title, url=url, source_gallery=SOURCE,
                              creator=creator, listing_url=None,
                              categories=["experimental"])
