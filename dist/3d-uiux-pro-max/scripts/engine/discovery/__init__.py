"""Discovery adapters: extract ORIGINAL destination websites from galleries.

Each adapter yields dicts: {title, url, creator, description, listing_url,
categories}. The ingest pipeline rejects aggregator/self links and dedupes.
"""
from __future__ import annotations

from .base import DiscoveryResult  # noqa: F401
from . import (mesh3d, threejsai, generic_outbound, curated_studios,  # noqa: F401
               mesh3d_experiments, threejs_community)

ADAPTERS = {
    "mesh3d": mesh3d,
    "threejsai": threejsai,
    "threejsresources": generic_outbound,
    "godly": generic_outbound,
    "savedesign": generic_outbound,
    "motion3d": generic_outbound,
    "webmotion3d": generic_outbound,
    "mesh3d_experiments": mesh3d_experiments,
    "threejs_community": threejs_community,
    "curated_studios": curated_studios,
}
