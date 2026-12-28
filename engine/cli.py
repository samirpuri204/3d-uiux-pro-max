"""Unified CLI: `python -m engine.cli <cmd>` / `python scripts/3dpm.py <cmd>`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import paths


def _print_json(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


# ------------------------------- commands ----------------------------------

def cmd_gate(args) -> int:
    from .reasoning import asset_gate
    assets = [{"path": a, "kind": a} for a in (args.assets or [])]
    gate = asset_gate(assets, context=getattr(args, "context", None),
                      brief=getattr(args, "brief", None))
    if args.json:
        _print_json(gate)
        return 0 if gate["ready"] else 2
    print(f"Asset gate: {gate['status'].upper()}  (context: {gate['context']})")
    print("")
    for s_ in gate["slots"]:
        mark = "ok" if s_["satisfied"] else ("MISSING" if s_["level"] == "required" else "absent")
        print(f"  [{s_['level']:<16}] {s_['slot']:<10} {mark}")
    for r in gate.get("rejected") or []:
        print(f"  rejected: {r['asset']} — {r['reason']}")
    if gate["missing"]:
        print("\nBlocking — ask the user for:")
        for m in gate["missing"]:
            print(f"  • {m['label']}")
            print(f"      why: {m['why']}")
        print("\nQuestions to send:")
        for q in gate["intake_questions"]:
            print(f"  - {q}")
    if gate.get("missing_recommended"):
        print("\nRecommended, not blocking: " +
              ", ".join(m["label"] for m in gate["missing_recommended"]))
    print(f"\nRule: {gate['rule']}")
    return 0 if gate["ready"] else 2


def cmd_intake(args) -> int:
    from .assets import intake_message
    print(intake_message(args.name))
    return 0


def cmd_plan(args) -> int:
    from .reasoning import ReasoningEngine
    from .design_system import generate, slugify
    assets = [{"path": a, "kind": a} for a in (args.assets or [])]
    plan = ReasoningEngine().plan(args.brief, args.name, assets=assets,
                                  context=getattr(args, "context", None))
    slug = args.slug or slugify(args.name or args.brief)
    out_dir = args.out or str(paths.output_root() / "design-system" / slug)
    written = generate(plan, out_dir, slug=slug, assets=assets, force=args.force)
    if args.json:
        _print_json({"status": plan["status"], "dir": written["_dir"],
                     "files": [k for k in written if not k.startswith("_")]})
        return 0
    print(f"Status: {plan['status']}")
    print(f"Wrote {written['_dir']}:")
    for k in written:
        if not k.startswith("_"):
            print(f"  {k}")
    if plan["status"] != "ready":
        print("\nBLOCKED on assets. Missing: " +
              ", ".join(m["slot"] for m in plan["asset_gate"]["missing"]))
        print("Ask the user, then re-run with --assets <files>.")
    return 0


def cmd_docs(args) -> int:
    args.assets = getattr(args, "assets", None)
    return cmd_plan(args)


def cmd_search(args) -> int:
    from .knowledge import KnowledgeBase
    if args.domain in ("website", "websites", "reference", "references"):
        from .reasoning import Search3D
        rows = Search3D().search_websites(args.query, top_k=args.top, explain=True)
        if args.json:
            _print_json(rows)
            return 0 if rows else 1
        if not rows:
            print("No reference matched.")
            return 1
        for r in rows:
            print(f"{r['host']}  [{(r.get('_why') or {}).get('matched_terms')}]  {r['url']}")
        return 0
    kb = KnowledgeBase()
    if args.domain:
        rows = kb.search_patterns(args.query, args.domain, top_k=args.top)
    else:
        rows = kb.search_all(args.query, top_k=args.top)
    if args.json:
        _print_json(rows)
        return 0
    if not rows:
        print("No match. (The index abstains rather than guessing.)")
        return 1
    for r in rows:
        print(f"[{r.get('_domain', '?')}] {r.get('name') or r.get('id')}  ({r.get('_score')})")
        summary = r.get("summary") or r.get("technique") or r.get("why_bad") or r.get("note") or ""
        if summary:
            print(f"    {summary}")
    return 0


def cmd_refs(args) -> int:
    from .reasoning import Search3D
    from .schema import CATEGORIES, REFERENCE_TYPES

    if args.type and args.type not in REFERENCE_TYPES:
        print(f"error: unknown --type {args.type!r}. valid: {', '.join(sorted(REFERENCE_TYPES))}")
        return 2
    if args.category:
        bad = [c for c in args.category if c not in CATEGORIES]
        if bad:
            print(f"error: unknown --category {bad}. valid: {', '.join(sorted(CATEGORIES))}")
            return 2

    try:
        rows = Search3D().search_websites(
            args.query, top_k=args.top, min_tier=args.tier,
            require_realtime=args.realtime,
            types=[args.type] if args.type else None,
            categories=args.category or None,
            explain=args.explain)
    except ValueError as exc:
        print(f"error: {exc}")
        return 2

    if args.json:
        _print_json(rows)
        return 0 if rows else 1
    if not rows:
        filters = []
        if args.type:
            filters.append(f"type={args.type}")
        if args.category:
            filters.append("category=" + ",".join(args.category))
        if args.tier:
            filters.append(f"tier>={args.tier}")
        suffix = f" (filters: {', '.join(filters)})" if filters else ""
        print(f"No reference matched{suffix}. Filters are never dropped — "
              f"try removing one or broadening the query.")
        return 1
    for r in rows:
        print(f"{r['quality_score']:>3} {r.get('quality_tier') or '-':1} "
              f"{r.get('reference_type', 'website'):<15} {r['host']:<32} "
              f"{r['3d_classification']:<18} {r['url']}")
        if r.get("description"):
            print(f"    {r['description'][:160]}")
        if args.explain and r.get("_why"):
            w = r["_why"]
            print(f"    why: matched {w['matched_terms'] or '[' + ' '.join(w['missing_terms']) + ']'}, "
                  f"kw={w['keyword']}, quality+{w['quality_boost']}, conf+{w['confidence_boost']}")
    return 0


def cmd_resource(args) -> int:
    from . import assets as A
    if args.resource_cmd == "search":
        rows = A.search_resources(args.query, category=args.category, top_k=args.top)
        if args.json:
            _print_json(rows)
            return 0
        for r in rows:
            print(f"{r['id']:<24} {r['category']:<8} {r['license']:<28} {r['name']}")
            print(f"    {r.get('notes', '')[:150]}")
        return 0
    if args.resource_cmd == "list":
        rows = A.list_resources(args.category)
        if args.json:
            _print_json(rows)
            return 0
        for r in rows:
            print(f"{r['id']:<24} {r['category']:<8} {'ok' if r.get('verified') else '??':<3} {r['name']}")
        return 0
    if args.resource_cmd == "pull":
        try:
            res = A.pull(args.id, query=args.query, resolution=args.resolution,
                         out_dir=args.out, limit=args.limit, dry_run=args.dry_run)
        except A.ManualPullRequired as e:
            print(str(e))
            return 3
        except Exception as e:  # network / size
            print(f"pull failed: {e}")
            return 1
        _print_json(res)
        return 0
    if args.resource_cmd == "verify":
        _print_json(A.verify_catalog())
        return 0
    if args.resource_cmd == "policy":
        _print_json(A.policy())
        return 0
    if args.resource_cmd == "stats":
        _print_json(A.stats())
        return 0
    return 1


def cmd_slop(args) -> int:
    from .slop import scan_path, asset_presence
    res = scan_path(args.path)
    if args.assets_dir:
        res["assets"] = asset_presence(args.assets_dir)
    if args.json:
        _print_json(res)
    else:
        print(f"slop score {res['score']}/100 — {res['verdict']} "
              f"({res['files_scanned']} files)")
        for f in res["findings"][:40]:
            print(f"  [{f['severity']}] {f['rule']} {f['file']}:{f['line']}")
            print(f"      {f['message']}")
            print(f"      fix: {f['fix']}")
        if len(res["findings"]) > 40:
            print(f"  … {len(res['findings']) - 40} more")
        if res.get("assets"):
            a = res["assets"]
            print(f"assets: {a['count']} files" + ("" if a["has_assets"] else "  (NONE — asset gate)"))
    return 0 if res["passed"] else 1


def cmd_export(args) -> int:
    from .exports import export_all
    r = export_all(args.out)
    _print_json({"dir": r["dir"], "files": list(r["files"]), "summary": r["summary"]})
    return 0


def cmd_dashboard(args) -> int:
    from .dashboard import build
    print(build(args.out))
    if getattr(args, "serve", False):
        from .dashboard_server import serve
        serve(port=args.port)
    return 0


def cmd_stats(args) -> int:
    from .store import ReferenceStore
    from .stats import compute
    from .knowledge import KnowledgeBase
    from . import assets as A
    s = compute(ReferenceStore().all())
    s["patterns"] = sum(KnowledgeBase().domain_counts().values())
    s["resources"] = A.stats()
    _print_json(s)
    return 0


def cmd_ingest(args) -> int:
    from .ingest import ingest
    report = ingest(args.adapters, args.limit_per, resolve=not args.no_resolve)
    _print_json(report)
    return 0


def cmd_analyze(args) -> int:
    from .analyze import run
    report = run(args.limit, only_pending=not args.all, viewports=args.viewports,
                 reduced_motion=not args.no_reduced_motion, settle_ms=args.settle_ms,
                 per_site_timeout=args.per_site_timeout, ref_ids=args.ids or None,
                 explore_scroll=not getattr(args, "no_explore", False))
    _print_json(report)
    return 0


def cmd_queue(args) -> int:
    from .queue import WorkQueue, enqueue_pending
    from .store import ReferenceStore
    q = WorkQueue()
    sub = args.queue_cmd
    if sub == "status":
        _print_json(q.stats())
        return 0
    if sub == "enqueue":
        if args.ids:
            res = q.enqueue(args.ids, priority=args.priority or 0)
        else:
            res = enqueue_pending(ReferenceStore(), limit=args.limit or 50,
                                  reference_types=args.types or None, queue=q)
        _print_json(res)
        return 0
    if sub == "retry":
        print(json.dumps(q.retry(args.job_id)))
        return 0
    if sub == "skip":
        print(json.dumps(q.skip(args.job_id)))
        return 0
    if sub == "run":
        import subprocess
        import sys
        from .store import ReferenceStore
        reclaimed = q.recover_stale(timeout_seconds=args.stale_after)
        claimed = q.claim(limit=args.jobs or 1)
        if not claimed:
            print("queue: nothing due")
            return 0
        ok = failed = 0
        results = []
        for job in claimed:
            # One subprocess per site: a hung page can be killed without taking
            # the batch (or the queue file) with it.
            cmd = [sys.executable, "-m", "engine.cli", "analyze", "--ids", job["ref_id"],
                   "--settle-ms", str(args.settle_ms), "--no-reduced-motion"]
            if args.viewports:
                cmd += ["--viewports", *args.viewports]
            try:
                proc = subprocess.run(cmd, timeout=args.per_site_timeout,
                                      capture_output=True, text=True,
                                      env={**__import__("os").environ, "PYTHONPATH": "."})
                timed_out = False
            except subprocess.TimeoutExpired:
                timed_out = True
            rec = next((r for r in ReferenceStore().all() if r["id"] == job["ref_id"]), {})
            if not timed_out and rec.get("status") == "analyzed":
                q.finish(job["job_id"], True); ok += 1
                results.append({"job": job["job_id"], "state": "done"})
            else:
                err = "timeout" if timed_out else "not analyzed"
                q.finish(job["job_id"], False, err); failed += 1
                results.append({"job": job["job_id"], "state": "failed", "error": err})
        _print_json({"recovered": reclaimed, "claimed": len(claimed), "ok": ok,
                     "failed": failed, "results": results, "queue": q.stats()})
        return 0 if failed == 0 else 1
    return 1


def cmd_validate(args) -> int:
    from .validate import ValidateConfig, validate, write_report
    try:
        rep = validate(args.url, args.dir, ValidateConfig(settle_ms=args.settle_ms))
    except Exception as exc:
        print(f"validate failed: {exc}")
        return 1
    if args.save:
        print(write_report(rep))
    if args.json:
        _print_json(rep)
        return 0 if rep["verdict"] == "pass" else 1
    print(f"{rep['target']}  score={rep['score']}  verdict={rep['verdict']}")
    for c in rep["checks"]:
        mark = {"pass": "ok  ", "warn": "warn", "fail": "FAIL"}[c["status"]]
        print(f"  [{mark}] {c['id']:<24} {c['detail']}")
    if rep["improvements"]:
        print("Improvements:")
        for i in rep["improvements"]:
            print(f"  - {i}")
    return 0 if rep["verdict"] == "pass" else 1


def cmd_loop(args) -> int:
    import subprocess
    import sys as _sys
    from .validate import ValidateConfig, validate, write_report
    best = None
    for i in range(1, args.iterations + 1):
        if args.build_cmd:
            r = subprocess.run(args.build_cmd, shell=True, capture_output=True, text=True)
            if r.returncode != 0:
                print(f"[{i}] build failed: {r.stderr[-300:]}")
                return 1
        rep = validate(args.url, args.dir, ValidateConfig(settle_ms=args.settle_ms))
        rep["iteration"] = i
        write_report(rep, args.out)
        print(f"[{i}] score={rep['score']} verdict={rep['verdict']} "
              f"issues={len(rep['improvements'])}")
        if best is not None and rep["score"] <= best:
            print("no improvement vs previous iteration; stopping")
            return 0 if rep["verdict"] == "pass" else 1
        best = rep["score"]
        if rep["verdict"] == "pass":
            return 0
        if not args.build_cmd:
            print("no --build-cmd given: the loop can measure but cannot change the build, "
                  "so it stops after one pass")
            return 1
    return 1


def cmd_cluster(args) -> int:
    from .cluster import write_clusters
    from .store import ReferenceStore
    res = write_clusters(ReferenceStore().all(), min_support=args.min_support)
    if args.json:
        _print_json(json.loads(open(res["path"]).read()))
    else:
        print(f"{res['clusters']} clusters (min support {args.min_support}) -> {res['path']}")
        for c in json.loads(open(res["path"]).read())["clusters"][:12]:
            print(f"  [{c['support']:>2}] {c['domain']:<12} {c['observation']:<32} "
                  f"mean={c['mean_quality']} conf={c['confidence']}")
    return 0


def cmd_explore(args) -> int:
    from .explore import ExploreConfig, explore
    cfg = ExploreConfig(max_scroll_steps=args.steps, max_screenshots=args.screenshots,
                        settle_ms=args.settle_ms, max_seconds=args.max_seconds,
                        hover_probe=not args.no_hover, drag_probe=not args.no_drag)
    try:
        res = explore(args.url, out_dir=args.out, config=cfg)
    except Exception as exc:
        print(f"explore failed: {exc}")
        return 1
    if args.json:
        _print_json(res)
    else:
        print(f"{res['url']}  doc_height={res['doc_height']}  states={len(res['states'])}  "
              f"interactions={len(res['interactions'])}  {res['elapsed_s']}s")
        for o in res["observations"]:
            print(f"  · {o}")
        for s_ in res["states"]:
            print(f"  y={s_['scroll_y']:>6}  changed={s_['changed']}  {s_['screenshot']}")
        for e in res["errors"]:
            print(f"  ! {e}")
    return 0 if not res["errors"] else 1


def cmd_skill(args) -> int:
    from .skillgen import build
    r = build(args.dist)
    _print_json(r)
    return 0


def cmd_serve(args) -> int:
    from .mcp_server import serve
    serve()
    return 0


# ------------------------------- parser ------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="3dpm", description="3D UI/UX Pro Max")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("gate", help="asset gate")
    p.add_argument("--assets", nargs="*", default=[])
    p.add_argument("--context", default=None)
    p.add_argument("--brief", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_gate)

    p = sub.add_parser("intake", help="print the upload-request message for the user")
    p.add_argument("--name", default=None)
    p.set_defaults(func=cmd_intake)

    for name in ("plan", "docs"):
        p = sub.add_parser(name, help="plan + design-system docs")
        p.add_argument("brief")
        p.add_argument("--name", default=None)
        p.add_argument("--slug", default=None)
        p.add_argument("--assets", nargs="*", default=[])
        p.add_argument("--out", default=None)
        p.add_argument("--context", default=None)
        p.add_argument("--force", action="store_true")
        p.add_argument("--json", action="store_true")
        p.set_defaults(func=cmd_plan if name == "plan" else cmd_docs)

    p = sub.add_parser("search", help="search pattern knowledge")
    p.add_argument("query")
    p.add_argument("--domain", default=None)
    p.add_argument("--top", type=int, default=5)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("refs", help="search website references")
    p.add_argument("query")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--tier", default=None, choices=["S", "A", "B", "C"])
    p.add_argument("--type", default=None,
                   choices=["website", "experiment", "community-demo", "studio"])
    p.add_argument("--realtime", action="store_true")
    p.add_argument("--category", nargs="*", default=None,
                   help="require these categories (all must match)")
    p.add_argument("--explain", action="store_true",
                   help="print why each result was retrieved")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_refs)

    p = sub.add_parser("resource", help="asset catalog")
    rsub = p.add_subparsers(dest="resource_cmd", required=True)
    q = rsub.add_parser("search"); q.add_argument("query"); q.add_argument("--category"); q.add_argument("--top", type=int, default=5); q.add_argument("--json", action="store_true"); q.set_defaults(func=cmd_resource)
    q = rsub.add_parser("list"); q.add_argument("--category"); q.add_argument("--json", action="store_true"); q.set_defaults(func=cmd_resource)
    q = rsub.add_parser("pull"); q.add_argument("id"); q.add_argument("--query", default=""); q.add_argument("--resolution", default="1k"); q.add_argument("--out", default="assets"); q.add_argument("--limit", type=int, default=1); q.add_argument("--dry-run", action="store_true"); q.set_defaults(func=cmd_resource)
    q = rsub.add_parser("verify"); q.set_defaults(func=cmd_resource)
    q = rsub.add_parser("policy"); q.set_defaults(func=cmd_resource)
    q = rsub.add_parser("stats"); q.set_defaults(func=cmd_resource)

    p = sub.add_parser("slop", help="anti-slop scan of generated code")
    p.add_argument("path")
    p.add_argument("--assets-dir", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_slop)

    p = sub.add_parser("export", help="CSV/JSON/top-100")
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("dashboard", help="static HTML dashboard (or --serve for live controls)")
    p.add_argument("--out", default=None)
    p.add_argument("--serve", action="store_true")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(func=cmd_dashboard)

    p = sub.add_parser("stats", help="counts")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("ingest", help="re-crawl discovery adapters")
    p.add_argument("--adapters", nargs="*", default=None)
    p.add_argument("--limit-per", type=int, default=None)
    p.add_argument("--no-resolve", action="store_true")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("analyze", help="teardown + DNA + score (Playwright)")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--all", action="store_true")
    p.add_argument("--viewports", nargs="*", default=None)
    p.add_argument("--no-reduced-motion", action="store_true")
    p.add_argument("--settle-ms", type=int, default=2500)
    p.add_argument("--per-site-timeout", type=int, default=0)
    p.add_argument("--ids", nargs="*", default=None, help="only these reference ids")
    p.add_argument("--no-explore", action="store_true")
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("validate", help="deterministic checks on a built site")
    p.add_argument("--url", default=None)
    p.add_argument("--dir", default=None)
    p.add_argument("--settle-ms", type=int, default=1500)
    p.add_argument("--save", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("loop", help="build -> validate, repeated until pass/limit")
    p.add_argument("--url", default=None)
    p.add_argument("--dir", default=None)
    p.add_argument("--build-cmd", default=None)
    p.add_argument("--iterations", type=int, default=3)
    p.add_argument("--settle-ms", type=int, default=1500)
    p.add_argument("--out", default=None)
    p.set_defaults(func=cmd_loop)

    p = sub.add_parser("cluster", help="derive evidence-backed pattern clusters")
    p.add_argument("--min-support", type=int, default=3)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_cluster)

    p = sub.add_parser("explore", help="bounded scroll/interaction exploration")
    p.add_argument("url")
    p.add_argument("--steps", type=int, default=6)
    p.add_argument("--screenshots", type=int, default=8)
    p.add_argument("--settle-ms", type=int, default=600)
    p.add_argument("--max-seconds", type=float, default=45.0)
    p.add_argument("--no-hover", action="store_true")
    p.add_argument("--no-drag", action="store_true")
    p.add_argument("--out", default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_explore)

    p = sub.add_parser("queue", help="resumable reference analysis queue")
    qsub = p.add_subparsers(dest="queue_cmd", required=True)
    q1 = qsub.add_parser("status"); q1.set_defaults(func=cmd_queue)
    q2 = qsub.add_parser("enqueue")
    q2.add_argument("--ids", nargs="*", default=None)
    q2.add_argument("--limit", type=int, default=50)
    q2.add_argument("--priority", type=int, default=0)
    q2.add_argument("--types", nargs="*", default=None)
    q2.set_defaults(func=cmd_queue)
    q3 = qsub.add_parser("run")
    q3.add_argument("--jobs", type=int, default=3)
    q3.add_argument("--viewports", nargs="*", default=None)
    q3.add_argument("--no-reduced-motion", action="store_true")
    q3.add_argument("--settle-ms", type=int, default=1200)
    q3.add_argument("--per-site-timeout", type=int, default=60)
    q3.add_argument("--stale-after", type=int, default=600)
    q3.set_defaults(func=cmd_queue)
    q4 = qsub.add_parser("retry"); q4.add_argument("job_id"); q4.set_defaults(func=cmd_queue)
    q5 = qsub.add_parser("skip"); q5.add_argument("job_id"); q5.set_defaults(func=cmd_queue)

    p = sub.add_parser("skill", help="build the distributable skill folder + zip")
    p.add_argument("--dist", default=None)
    p.set_defaults(func=cmd_skill)

    p = sub.add_parser("serve", help="MCP server on stdio")
    p.set_defaults(func=cmd_serve)

    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
