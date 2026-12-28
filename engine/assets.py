"""Asset layer: the asset-first gate, the pull-able resource catalog, downloads.

This module exists because of one failure mode: an AI agent asked for a "3D
website" will happily build a rotating torus knot out of default geometry and
call it a hero. That is the 3D equivalent of lorem ipsum.

So the skill is asset-first:

  * ``policy()`` / ``intake_questions()`` give the agent the questions it must
    ask the user before designing anything.
  * ``search_resources()`` searches a curated, licence-tagged catalog of CC0
    and free asset providers (HDRI, models, textures, fonts, video).
  * ``pull()`` actually downloads an asset from a provider API into the
    project's ``assets/`` folder and records provenance in a manifest.
  * ``slop.py`` scans generated code for the placeholder tells.

Nothing here invents an asset. If a provider has no API, the resource is
returned with ``manual: true`` and the agent is told to download it by hand.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from . import paths
from .url_manager import assert_safe_to_fetch, UnsafeURLError

RESOURCES_DIR = paths.DATA_DIR / "resources"
CATALOG_FILE = RESOURCES_DIR / "resources.json"
MANIFEST_FILE = RESOURCES_DIR / "asset_manifest.jsonl"

_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")

MAX_ASSET_BYTES = 80 * 1024 * 1024  # 80 MB per file


class ManualPullRequired(RuntimeError):
    """The provider has no public API: the agent must download by hand."""

    def __init__(self, resource: dict):
        self.resource = resource
        super().__init__(
            f"{resource['id']} has no public API — open {resource.get('page')} "
            f"and download manually, then record it in ASSETS.md")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ------------------------------- catalog -----------------------------------

def load_catalog() -> dict:
    if not CATALOG_FILE.exists():
        return {"version": "0", "policy": {}, "categories": {}, "resources": []}
    return json.loads(CATALOG_FILE.read_text(encoding="utf-8"))


def save_catalog(cat: dict) -> None:
    CATALOG_FILE.write_text(json.dumps(cat, indent=2, ensure_ascii=False),
                            encoding="utf-8")


def policy() -> dict:
    return load_catalog().get("policy", {})


def intake_questions() -> list[str]:
    return list(policy().get("user_intake_questions", []))


def hard_bans() -> list[dict]:
    return list(policy().get("hard_bans", []))


def intake_message(project_name: str | None = None) -> str:
    """A ready-to-send message asking the user to upload what the build needs."""
    who = f" for {project_name}" if project_name else ""
    qs = intake_questions()
    lines = [f"To build this properly{who}, I need real material to work with — "
             "a 3D site built without it looks like a placeholder, so I'd rather ask first.",
             "", "Can you upload or paste:"]
    for i, q in enumerate(qs, 1):
        lines.append(f"{i}. {q}")
    lines += ["",
              "Accepted: .glb / .gltf (best), .obj, .fbx, .blend, .hdr / .exr, "
              ".jpg / .png / .webp, .svg, .woff2, .mp4 / .webm.",
              "If you don't have something, say so — I'll use a clearly-labelled CC0 "
              "stand-in from the bundled library so you can see the layout, and we "
              "swap it before launch."]
    return "\n".join(lines)


def list_resources(category: str | None = None) -> list[dict]:
    rows = load_catalog().get("resources", [])
    if category:
        rows = [r for r in rows if r.get("category") == category]
    return rows


def get_resource(resource_id: str) -> dict | None:
    for r in load_catalog().get("resources", []):
        if r["id"] == resource_id:
            return r
    return None


def _resource_text(r: dict) -> str:
    parts = [r.get("id", ""), r.get("name", ""), r.get("category", ""),
             r.get("provider", ""), r.get("notes", ""), r.get("license", "")]
    for k in ("tags", "best_for"):
        v = r.get(k) or []
        parts.append(" ".join(map(str, v)))
    return " ".join(parts)


def search_resources(query: str, category: str | None = None,
                     top_k: int = 5) -> list[dict]:
    """BM25 over the resource catalog. Returns resources with a _score."""
    from .knowledge import get_index
    rows = list_resources(category)
    if not rows:
        return []
    idx = get_index([_resource_text(r) for r in rows])
    scores = idx.score(query)
    ranked = sorted(zip(rows, scores), key=lambda t: t[1], reverse=True)
    out = []
    for r, s in ranked[:top_k]:
        if s <= 0:
            continue
        item = dict(r)
        item["_score"] = round(float(s), 3)
        out.append(item)
    return out


# ------------------------------ downloads ----------------------------------

def _http_get(url: str, *, timeout: int = 60, max_bytes: int = MAX_ASSET_BYTES,
              resolve: bool = True) -> bytes:
    norm = assert_safe_to_fetch(url, resolve=resolve)
    req = urllib.request.Request(norm.normalized, headers={"User-Agent": _UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"asset exceeds {max_bytes} bytes: {url}")
    return data


def _http_json(url: str, *, timeout: int = 40) -> object:
    return json.loads(_http_get(url, timeout=timeout, max_bytes=8 * 1024 * 1024).decode("utf-8"))


def _record_manifest(entry: dict) -> None:
    RESOURCES_DIR.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_FILE, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _save(out_dir: Path, rel: str, data: bytes) -> Path:
    dest = out_dir / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest


def _rank_assets(assets: dict, query: str, limit: int) -> list[str]:
    """Rank a {id: meta} provider dict by a text query (BM25)."""
    from .knowledge import get_index
    ids = list(assets)
    docs = []
    for i in ids:
        meta = assets[i] or {}
        docs.append(" ".join([i, str(meta.get("name", "")),
                              " ".join(meta.get("tags") or []),
                              " ".join(meta.get("categories") or []),
                              str(meta.get("description", ""))[:400]]))
    scores = get_index(docs).score(query or "")
    ranked = sorted(zip(ids, scores), key=lambda t: t[1], reverse=True)
    picked = [i for i, s in ranked if s > 0][:limit]
    if not picked:  # empty query or no lexical overlap: fall back to provider order
        picked = ids[:limit]
    return picked


def _pull_polyhaven(resource_id: str, query: str, resolution: str,
                    out_dir: Path, limit: int, dry_run: bool) -> list[dict]:
    kind = {"polyhaven-hdri": "hdris", "polyhaven-models": "models",
            "polyhaven-textures": "textures"}[resource_id]
    assets = _http_json(f"https://api.polyhaven.com/assets?t={kind}")
    picked = _rank_assets(assets, query, limit)
    results = []
    for aid in picked:
        files = _http_json(f"https://api.polyhaven.com/files/{aid}")
        if kind == "hdris":
            node = files.get("hdri", {}).get(resolution, {}).get("hdr")
            if not node:
                continue
            rel = f"{aid}_{resolution}.hdr"
            if dry_run:
                results.append({"asset": aid, "url": node["url"], "path": str(out_dir / rel)})
                continue
            data = _http_get(node["url"])
            _save(out_dir, rel, data)
            results.append(_manifest(resource_id, aid, node["url"], out_dir / rel, data))
        elif kind == "models":
            node = files.get("gltf", {}).get(resolution, {}).get("gltf")
            if not node:
                continue
            if dry_run:
                results.append({"asset": aid, "url": node["url"],
                                "path": str(out_dir / aid / f"{aid}.gltf")})
                continue
            data = _http_get(node["url"])
            dest = _save(out_dir, f"{aid}/{aid}.gltf", data)
            total = len(data)
            for rel, inc in (node.get("include") or {}).items():
                blob = _http_get(inc["url"])
                _save(out_dir, f"{aid}/{rel}", blob)
                total += len(blob)
            results.append(_manifest(resource_id, aid, node["url"], dest, total))
        else:  # textures
            maps = [m for m in ("Diffuse", "nor_gl", "arm", "Rough", "Displacement")
                    if m in files]
            saved, total, first = 0, 0, None
            for m in maps:
                node = files[m].get(resolution, {}).get("jpg")
                if not node:
                    continue
                if dry_run:
                    results.append({"asset": aid, "map": m, "url": node["url"]})
                    saved += 1
                    continue
                blob = _http_get(node["url"])
                p = _save(out_dir, f"{aid}/{aid}_{m}_{resolution}.jpg", blob)
                total += len(blob)
                first = first or p
                saved += 1
            if saved and not dry_run and first:
                results.append(_manifest(resource_id, aid, files["Diffuse"][resolution]["jpg"]["url"],
                                         first, total))
    return results


def _pull_ambientcg(resource_id: str, query: str, resolution: str,
                    out_dir: Path, limit: int, dry_run: bool) -> list[dict]:
    typ = "Material" if resource_id == "ambientcg-materials" else "HDRI"
    api = ("https://ambientcg.com/api/v2/full_json?type=" + typ +
           "&limit=24&include=downloadData&q=" + urllib.request.quote(query or ""))
    data = _http_json(api)
    found = data.get("foundAssets") or []
    results = []
    for asset in found[:limit]:
        aid = asset["assetId"]
        url = f"https://ambientcg.com/get?file={aid}_{resolution}-JPG.zip"
        rel = f"{aid}_{resolution}-JPG.zip"
        if dry_run:
            results.append({"asset": aid, "url": url, "path": str(out_dir / rel)})
            continue
        blob = _http_get(url)
        _save(out_dir, rel, blob)
        results.append(_manifest(resource_id, aid, url, out_dir / rel, blob))
    return results


def _pull_khronos(resource_id: str, query: str, out_dir: Path, limit: int,
                  dry_run: bool) -> list[dict]:
    index = _http_json("https://raw.githubusercontent.com/KhronosGroup/"
                       "glTF-Sample-Assets/main/Models/model-index.json")
    names = [m["name"] if isinstance(m, dict) else str(m) for m in index]
    q = (query or "").lower()
    picked = [n for n in names if q and q in n.lower()][:limit] or names[:limit]
    results = []
    for n in picked:
        url = ("https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Assets/"
               f"main/Models/{n}/glTF-Binary/{n}.glb")
        if dry_run:
            results.append({"asset": n, "url": url, "path": str(out_dir / f"{n}.glb")})
            continue
        blob = _http_get(url)
        _save(out_dir, f"{n}.glb", blob)
        results.append(_manifest(resource_id, n, url, out_dir / f"{n}.glb", blob))
    return results


def _manifest(resource_id: str, asset: str, url: str, path: Path, payload) -> dict:
    size = len(payload) if isinstance(payload, (bytes, bytearray)) else int(payload or 0)
    entry = {
        "resource_id": resource_id,
        "asset": asset,
        "source_url": url,
        "local_path": str(path),
        "bytes": size,
        "license": (get_resource(resource_id) or {}).get("license"),
        "pulled_at": _now(),
    }
    _record_manifest(entry)
    return entry


def pull(resource_id: str, *, query: str = "", resolution: str = "1k",
         out_dir: str | Path = "assets", limit: int = 1,
         dry_run: bool = False) -> list[dict]:
    """Download asset(s) from a catalog resource into ``out_dir``.

    Returns a list of manifest entries (or previews when ``dry_run``).
    """
    res = get_resource(resource_id)
    if not res:
        raise KeyError(f"unknown resource: {resource_id}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    if resource_id.startswith("polyhaven-"):
        return _pull_polyhaven(resource_id, query, resolution, out, limit, dry_run)
    if resource_id.startswith("ambientcg-"):
        return _pull_ambientcg(resource_id, query, resolution, out, limit, dry_run)
    if resource_id == "khronos-gltf-samples":
        return _pull_khronos(resource_id, query, out, limit, dry_run)
    if res.get("example_url"):
        name = res["example_url"].rstrip("/").split("/")[-1].split("?")[0] or f"{resource_id}.bin"
        if dry_run:
            return [{"resource_id": resource_id, "url": res["example_url"],
                     "path": str(out / name)}]
        blob = _http_get(res["example_url"])
        return [_manifest(resource_id, name, res["example_url"], _save(out, name, blob), blob)]
    raise ManualPullRequired(res)


def verify_catalog(timeout: int = 20) -> dict:
    """Re-check every catalog URL; write verified/http_status/last_checked back."""
    from .discovery.fetcher import head_ok
    cat = load_catalog()
    report = {"checked": 0, "ok": 0, "failed": []}
    for r in cat.get("resources", []):
        targets = [u for u in (r.get("example_url"), r.get("api")) if u]
        if not targets and r.get("page"):
            targets = [r["page"]]
        statuses = []
        for u in targets:
            ok, code = head_ok(u, timeout=timeout, resolve=True)
            statuses.append((u, ok, code))
            report["checked"] += 1
        any_ok = any(s[1] for s in statuses)
        r["verified"] = bool(any_ok)
        r["http_status"] = [{"url": u, "ok": ok, "status": code} for u, ok, code in statuses]
        r["last_checked"] = _now()
        if any_ok:
            report["ok"] += 1
        else:
            report["failed"].append(r["id"])
    cat["updated_at"] = _now()
    save_catalog(cat)
    return report


def stats() -> dict:
    cat = load_catalog()
    rows = cat.get("resources", [])
    by_cat: dict[str, int] = {}
    for r in rows:
        by_cat[r.get("category", "?")] = by_cat.get(r.get("category", "?"), 0) + 1
    return {"resources": len(rows), "by_category": by_cat,
            "verified": sum(1 for r in rows if r.get("verified")),
            "bans": len(cat.get("policy", {}).get("hard_bans", [])),
            "intake_questions": len(cat.get("policy", {}).get("user_intake_questions", []))}
