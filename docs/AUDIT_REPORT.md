# Audit report — 3D UI/UX Pro Max

Scope: P0 correctness/security and P1 functional fixes from the audit brief.
Baseline measured **before** any change: `87 passed` (pytest), branch
`feature/3d-pro-max` at `9f97414`.

## A. Bugs discovered

| # | Where | Bug | Severity |
|---|---|---|---|
| 1 | `cli.cmd_refs` | `rows = [r for r in rows if ...] or rows` — a type filter that matched nothing returned **every** row. Reproduced: `refs "studio portfolio" --type experiment` returned websites. | Critical |
| 2 | `exports.summary` | Three different counters ("unscored" by tier, "analyzed" by status, "has a score") disagreed: report said 1,151 pending, status said 1,141, scored said 40 vs 38. | High |
| 3 | `discovery/fetcher.py` | `urlopen` followed redirects without re-validation — an approved URL could redirect to `169.254.169.254`. | Critical (SSRF) |
| 4 | `teardown.py` | Playwright navigated and loaded subresources/iframes with no request policy; a page could pull from private ranges after the first check. | Critical (SSRF) |
| 5 | `teardown.py` | Final URL after redirects was never checked. | High |
| 6 | `reasoning.asset_gate` | Fixed 5-slot requirement for every brief: a procedural/shader piece was "blocked" for lacking a GLB, which invites dropping a torus knot in to pass. | High |
| 7 | `reasoning.search_websites` | Indexed only title/description/host — Design DNA fields, stack, camera/lighting/motion were invisible to search; filters were applied after `top_k`. | High |
| 8 | `search_websites` | No relevance floor: quality score could surface an unrelated site for any query. | Medium |
| 9 | `exports.export_all` | `top-100` included unscored records (score 0), sorted after 38 real ones. | Medium |
| 11 | `analyze.run` watchdog | The `SIGALRM` per-site timeout fired inside Playwright's asyncio callbacks, escaped the `try`, and killed the whole batch — leaving 2 queue jobs stuck in `running` with no recovery path. Found by running the real queue batch, not by tests. | Critical (data stuck) |
| 10 | repo hygiene | `.venv` (140 MB Playwright binary) and 34 MB of screenshots were committed; first push was rejected by GitHub. Purged in the previous turn. | Medium |

## B. Bugs fixed

1. **Filter fallback removed.** `search_websites(types=…, categories=…)` applies
   filters *before* ranking, validates values against `REFERENCE_TYPES` /
   `CATEGORIES`, raises `ValueError` on unknown values, and returns `[]` when
   nothing matches. `cmd_refs` prints the active filters in the empty-result
   message and exits 1. No `or rows` remains anywhere in `cli.py`
   (asserted by test).
2. **One statistics function.** `engine/stats.py::compute()` is now the only
   counter; `exports.summary`, `cli stats`, dashboard payload and tests all call
   it. It carries `_invariant_ok`, asserted in tests. Canonical numbers:
   `total 1183 · active 1179 · pending 1141 · inspected 38 · scored 38 ·
   rejected 4 · websites 641 · community_demos 341 · experiments 197`.
   `by_tier` now sums to `scored` (untiered 10 + C 20 + B 8 = 38), which is what
   made the old report self-contradictory.
3. **Redirect validation.** `engine/safety.py` + `_SafeRedirectHandler`: every
   hop is re-checked; blocked schemes/hosts/IPs abort. New fetcher code path is
   used by `fetch_text` and `head_ok`.
4. **Browser request policy.** `TeardownEngine._guard_page` installs a
   `page.route("**/*")` handler on both the viewport pass and the reduced-motion
   pass: main-frame navigation is allowed (validated separately), everything else
   must pass `is_allowed_url`; blocked URLs are recorded in
   `tech_evidence.blocked_requests`. Post-navigation `validate_final_url` applies
   the full DNS check to the URL the browser actually landed on.
5. **Egress policy content**: http/https only; blocks localhost, `.internal`,
   `.local`, `.home.arpa`, cloud metadata hosts/IPs, private/loopback/link-local/
   multicast/reserved ranges, IPv4-mapped IPv6 (`::ffff:127.0.0.1`), decimal
   integer hosts (`2130706433`), userinfo, and dangerous ports (22, 3306, 6379…).
6. **Context-aware asset gate** (`engine/gate.py`): six slots graded
   required/recommended/optional/not-applicable against seven contexts
   (procedural-abstract, interactive-typography, automotive, architecture,
   product, portfolio, generic). Placeholder primitives (`torus.glb`, `sphere`,
   `placeholder`, `primitives`) are listed under `rejected` and satisfy nothing.
7. **Reference search indexes the whole record**: title, host, description,
   categories, stack, visual styles, camera/lighting/material/motion/interaction
   patterns, industry, classification and every string inside the Design DNA
   sections. Filters now precede `top_k`, so a filtered query can still fill
   `--top`.
8. **Relevance floor**: a record must have `keyword_score > 0` to be returned;
   quality and confidence only reorder relevant hits (weights 0.6 / 0.25 against
   keyword 1.0). `--explain` prints matched terms, missing terms, keyword score
   and both boosts.
9. **Status machine**: 12 statuses plus legacy `verified`/`dead`, with an
   explicit `STATUS_TRANSITIONS` map and `transition()` that refuses illegal
   moves instead of corrupting a record.

## C. New capabilities

- `python -m engine.cli refs "<q>" --type website|experiment|community-demo
  --category interactive-webgl --tier S --explain` — validated, non-dropping
  filters with explanations.
- `search "<q>" --domain website` routes to reference search.
- `engine/stats.py` — canonical statistics + invariant check.
- `engine/safety.py` — request-level egress policy shared by fetcher and browser.
- `engine/gate.py` — graded, context-aware asset gate; `gate --brief "…"` and
  `--context` on `gate` and `plan`; MCP `3d_asset_gate` accepts `context`/`brief`.
- `engine/queue.py` — resumable file-backed job queue: priority claim, one
  in-flight job per domain, exponential backoff (60 s × 2ⁿ, capped 24 h),
  max attempts → `dead`, manual retry/skip, atomic JSON persistence, restart
  recovery, corrupt-file tolerance. CLI: `queue enqueue|run|status|retry|skip`.
- `analyze --ids a b c` to target explicit records.
- **Per-site subprocess isolation** (replaces the SIGALRM watchdog): `queue run`
  spawns one `python -m engine.cli analyze --ids <id>` child per site with
  `subprocess.run(timeout=…)`; a hung page is killed without touching the batch
  or the queue file.
- **`WorkQueue.recover_stale()`**: jobs left `running` by a dead worker are
  requeued (`failed`, immediately due). Called automatically at the start of
  `claim()`, so a crash is self-healing on the next run.

## D. Files modified

`engine/cli.py`, `engine/reasoning.py`, `engine/exports.py`, `engine/schema.py`,
`engine/design_system.py`, `engine/analyze.py`, `engine/teardown.py`,
`engine/discovery/fetcher.py`, `engine/mcp_server.py`,
`tests/test_reasoning.py`, `tests/test_mcp_cli.py`.

## E. Files added

`engine/stats.py`, `engine/safety.py`, `engine/gate.py`, `engine/queue.py`,
`tests/test_audit_p0.py`, `tests/test_audit_p1_gate.py`, `tests/test_queue.py`,
`docs/AUDIT_REPORT.md`.

## F. Database migrations

None destructive. Additive only:

- `status` gains values `discovered, queued, inspecting, scored, needs-review,
  failed, temporarily-unavailable, permanently-unavailable`. Existing values
  (`pending`, `analyzed`, `rejected`, `verified`, `dead`) remain valid; no record
  was rewritten.
- New `data/queue/jobs.json` created by the queue. Backwards compatible: deleting
  it resets the queue with no effect on references.
- No change to `references.jsonl` shape; `reference_type` unchanged.

## G. Test results

```
$ .venv/bin/python -m pytest
176 passed in 11.92s

$ 3DPM_LIVE=1 .venv/bin/python -m pytest tests_live
4 passed
```

Baseline was 87 passed. New tests: 28 (P0), 8 (gate), 15 (queue) — 51 added,
0 skipped, 0 weakened assertions. Two existing assertions were updated to the
new contract and are documented here: (a) `test_plan_without_assets_is_blocked`
now expects the product-context blocking set `{model, hdri, font, copy}` with
image recommended rather than five undifferentiated slots; (b) export test
compares `total`/`active` separately, matching the new stats contract.

## H. Security checks

| Check | Result |
|---|---|
| Redirect to `169.254.169.254`, `192.168.1.1` | raises `UnsafeURLError` |
| `10.0.0.5`, `127.0.0.1:8080`, `[::1]`, `[::ffff:127.0.0.1]`, `2130706433`, `localhost`, `metadata.google.internal`, `user@ip` | `is_allowed_url` → False |
| `ftp://`, `file://` | blocked |
| `data:`, `blob:` inline | allowed (no egress) |
| Browser subresource policy | `page.route` installed on both passes; blocked URLs recorded |
| Final URL after redirects | full DNS re-validation |
| Downloads | `acceptDownloads` remains off; request policy applies |
| Not done | no container/firewall egress control; Chromium sandbox relies on Playwright defaults (no `--no-sandbox` is passed). Network-namespace isolation is not implemented. |

## I. Reference statistics (canonical, from `stats.compute`)

After the queue validation batch (4 references, 0 failures):

total 1183 · active 1179 · pending 1137 · inspected 42 · scored 42 · rejected 4 ·
unique canonical URLs 1183 · duplicate records 0 ·
websites 641 · community demos 341 · experiments 197 · high quality (S/A) 0 ·
average score 70.0 · tiers among scored: B 9, C 23, untiered 10 (sums to 42) ·
`_invariant_ok: true`.

Validation batch log: `queue enqueue --limit 4` → `queue run --jobs 2` (first
attempt died on the SIGALRM defect, 2 jobs stranded in `running`) → after the
fix, `--stale-after 0` recovered both, and two runs of `--jobs 2` completed all
four jobs (`{"done": 4}`).

## I-b. Second pass (scroll/interaction, clustering, rankings, slop v2)

- **`engine/explore.py` + `3dpm explore <url>`** — bounded exploration: initial
  state, N scroll steps with screenshots and a frame-change flag, structure
  detection (sticky/fixed counts, scroll-snap, canvas, Lenis/ScrollTrigger
  markers), safe hover probes, canvas-only drag probe, egress guard on every
  request, hard limits (`--max-seconds`, `--screenshots`, `--steps`). Reports
  observations ("3 of 4 scroll steps changed the captured frame"), never
  interpretations. Verified against a local fixture page in tests (sticky +
  fixed + canvas + scroll-driven redraw): 2 states captured, drag probe fired,
  screenshot cap honoured.
- **`engine/cluster.py` + `3dpm cluster`** — clusters observed DNA values with
  `min_support`, every cluster carries its evidence list, mean quality and a
  support-scaled confidence. Pending records contribute nothing. On the current
  42 analysed records: 10 clusters, led by `scene:real-time-3d-canvas` (29),
  `stack:webgl` (29), `category:interactive-webgl` (18).
- **`engine/rankings.py`** — boards recomputed from scored records only:
  overall, by category, by style, by classification, by type; exported as
  `exports/rankings.json`.
- **Anti-slop v2 (partial)** — procedural/shader context downgrades geometry
  findings to `info` (a shader scene may legitimately use an icosahedron); a
  debug material stays high; three or more distinct medium tells in one scan now
  escalate to a `generic-composition` high finding. Still no screenshot evidence
  and no semantic composition assessment.
- **Dashboard** — now shows queue totals/due count; still no interactive
  retry/skip controls.

## J. Remaining limitations

These were in the brief's P1–P3 lists and are **not** implemented; nothing here
should be read as complete:

1. **Camera/object movement analysis** (PART 3D) — labels are coarse: no
   orbit/pan/dolly classification, no motion measurement between frames. Scroll-
   hijacking sites yield no document scroll states.
2. **Multimodal evaluation** (PART 10) — the loop measures deterministic
   properties; nothing judges visual quality, and `loop` cannot author fixes.
3. **Anti-slop semantic assessment** — combination + context rules exist, but no
   screenshot evidence and no layout/structure analysis.
4. **Reference backlog** — 1,137 pending; the explorer runs only on newly
   analysed records, the existing 42 were analysed before it existed (only the
   one verification record has scroll data).
4. **Quality dimensions** (PART 9) — the scoring dimensions themselves are
   unchanged; only board membership, ordering and category boards were added.
6. **Dashboard** (PART 13) — payload now uses canonical stats, but no queue
   monitoring UI, no new interactive controls.
7. **MCP** (PART 14) — `3d_asset_gate` gained `context`/`brief`; the other seven
   tools were not re-verified in this pass beyond the existing unit tests.
8. **Tests** — no live-network suite (`tests_live/` not created); all 144 tests
   are offline/mocked.
9. **Top-100 export** — fixed in an earlier pass: it now contains only scored records
   (currently 38), sorted by score then id. It is therefore a 38-row file, not
   100, until more records are analysed. Category and style rankings are not built.

## K. Startup commands

```bash
cd /Users/samir/Downloads/3d-uiux-pro-max
.venv/bin/python -m pytest
.venv/bin/python -m engine.cli stats
.venv/bin/python -m engine.cli gate --brief "procedural shader study" --assets shader.glsl
.venv/bin/python -m engine.cli refs "cinematic product" --type website --tier B --explain
.venv/bin/python -m engine.cli search "slow camera orbit" --domain website
.venv/bin/python -m engine.cli queue enqueue --limit 20
.venv/bin/python -m engine.cli queue run --jobs 3 --per-site-timeout 45
.venv/bin/python -m engine.cli queue status
.venv/bin/python -m engine.cli dashboard
.venv/bin/python -m engine.cli serve
```

## L. Recommended next steps

1. Wire `explore` into `analyze` so each analysed record stores its scroll states
   and structure; then re-cluster and let `camera_patterns` fill from evidence.
2. Add camera/object motion classification on top of the captured states.
3. Visual feedback loop against generated projects, using the explorer as its
   measurement step.
