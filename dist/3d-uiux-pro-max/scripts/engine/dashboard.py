"""Static dashboard: one self-contained HTML file, no server, no CDN.

`3dpm dashboard` writes dashboard/index.html with the reference store, the
pattern counts, the resource catalog and the anti-slop policy embedded as JSON.
Open it in any browser; it works offline.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import paths
from .store import ReferenceStore

_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>3D UI/UX Pro Max — Dashboard</title>
<style>
  :root{
    --bg:#08090b; --surface:#101216; --surface2:#15181d; --ink:#f2f3f5;
    --muted:#98a0ac; --line:#22262d; --accent:#d8ff3e; --warn:#ffb020; --bad:#ff5c5c; --good:#6ee7a8;
    --mono:ui-monospace,SFMono-Regular,Menlo,monospace;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
    font:14px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;}
  a{color:inherit}
  header{padding:28px 32px 8px;border-bottom:1px solid var(--line)}
  h1{font-size:22px;letter-spacing:-.02em;margin:0 0 4px}
  .sub{color:var(--muted);font-size:13px}
  main{padding:24px 32px 64px;max-width:1500px}
  .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:20px 0 28px}
  .card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
  .card .k{font:11px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
  .card .v{font-size:26px;letter-spacing:-.02em;margin-top:8px}
  .card .v small{font-size:12px;color:var(--muted);letter-spacing:0}
  .grid2{display:grid;grid-template-columns:1fr 1fr;gap:20px}
  @media(max-width:900px){.grid2{grid-template-columns:1fr}}
  section{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:20px}
  h2{font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:0 0 14px;font-weight:600}
  .bar{display:grid;grid-template-columns:150px 1fr 56px;gap:10px;align-items:center;margin:6px 0;font-size:13px}
  .bar .track{height:8px;background:var(--surface2);border-radius:4px;overflow:hidden}
  .bar .fill{height:100%;background:var(--accent);border-radius:4px}
  .bar .n{text-align:right;font-family:var(--mono);color:var(--muted);font-size:12px}
  .bar .lbl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .tools{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}
  input,select{background:var(--surface2);border:1px solid var(--line);color:var(--ink);
    border-radius:8px;padding:8px 10px;font:13px/1.2 inherit;min-width:120px}
  input{flex:1;min-width:220px}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th{text-align:left;font:11px/1 var(--mono);letter-spacing:.06em;text-transform:uppercase;
    color:var(--muted);padding:8px 10px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--surface)}
  td{padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
  tr:hover td{background:var(--surface2)}
  .tag{display:inline-block;font:11px/1 var(--mono);padding:3px 6px;border-radius:5px;
    border:1px solid var(--line);color:var(--muted);white-space:nowrap}
  .tag.S{color:#0b0b0b;background:var(--accent);border-color:var(--accent)}
  .tag.A{color:var(--good);border-color:var(--good)}
  .tag.hi{color:var(--ink)}
  .desc{color:var(--muted);font-size:12px;max-width:520px}
  .scroll{max-height:560px;overflow:auto}
  .ban{border-left:2px solid var(--bad);padding:6px 12px;margin:10px 0}
  .ban b{display:block;font-size:13px}
  .ban span{color:var(--muted);font-size:12px}
  code{font-family:var(--mono);font-size:12px;background:var(--surface2);padding:1px 5px;border-radius:4px}
  .muted{color:var(--muted)}
  footer{padding:0 32px 40px;color:var(--muted);font-size:12px}
</style>
</head>
<body>
<header>
  <h1>3D UI/UX Pro Max</h1>
  <div class="sub">Reference store, pattern library, asset catalog and anti-slop policy. Generated __GENERATED__.</div>
</header>
<main>
  <div class="cards" id="cards"></div>
  <div class="grid2">
    <section><h2>References by type</h2><div id="byType"></div></section>
    <section><h2>References by source</h2><div id="bySource"></div></section>
    <section><h2>By 3D classification</h2><div id="byClass"></div></section>
    <section><h2>Quality tiers</h2><div id="byTier"></div></section>
  </div>

  <section>
    <h2>References <span class="muted" id="count"></span></h2>
    <div class="tools">
      <input id="q" placeholder="Filter by title, host, stack, category…">
      <select id="fType"><option value="">All types</option></select>
      <select id="fTier"><option value="">All tiers</option></select>
      <select id="fClass"><option value="">All classifications</option></select>
    </div>
    <div class="scroll"><table>
      <thead><tr><th>Score</th><th>Site</th><th>Type</th><th>Class</th><th>Stack</th><th>Source</th><th>Description</th></tr></thead>
      <tbody id="rows"></tbody>
    </table></div>
  </section>

  <div class="grid2">
    <section>
      <h2>Anti-slop policy</h2>
      <div id="bans"></div>
    </section>
    <section>
      <h2>Asset catalog <span class="muted">__N_RES__ resources</span></h2>
      <div id="res"></div>
    </section>
  </div>

  <section id="queue-section">
    <h2>Analysis queue <span class="muted" id="qsum"></span></h2>
    <div class="muted" id="qnote" style="font-size:12px;margin-bottom:8px"></div>
    <div class="scroll" style="max-height:260px"><table>
      <thead><tr><th>Job</th><th>Reference</th><th>State</th><th>Tries</th><th>Error</th><th></th></tr></thead>
      <tbody id="qrows"></tbody>
    </table></div>
  </section>

  <section>
    <h2>Pattern library <span class="muted">__N_PAT__ records</span></h2>
    <div id="patterns"></div>
  </section>
</main>
<footer>Data lives in <code>data/</code>. Regenerate with <code>python scripts/3dpm.py dashboard</code>.</footer>
<script>
const DATA = __DATA__;

const fmt = n => n.toLocaleString();
const el = (t, c, h) => { const e = document.createElement(t); if(c) e.className = c; if(h!==undefined) e.innerHTML = h; return e; };

function cards(){
  const s = DATA.summary, host = document.getElementById('cards');
  const items = [
    ['References', fmt(s.total), ''],
    ['Websites', fmt(s.by_type.website||0), ''],
    ['Experiments + demos', fmt((s.by_type.experiment||0)+(s.by_type['community-demo']||0)), ''],
    ['Analysed', fmt(s.analyzed), 'avg ' + s.avg_score],
    ['Unique hosts', fmt(s.unique_hosts), ''],
    ['Patterns', fmt(DATA.patterns.length), DATA.patterns.length + ' records'],
    ['Resources', fmt(DATA.resources.length), 'asset catalog'],
    ['Bans', fmt(DATA.policy.hard_bans.length), 'hard rules'],
    ['Queue', fmt(DATA.queue.total), (DATA.queue.due_now||0) + ' due'],
  ];
  items.forEach(([k,v,sub]) => {
    const c = el('div','card'); c.appendChild(el('div','k',k));
    c.appendChild(el('div','v', v + (sub ? ' <small>'+sub+'</small>' : '')));
    host.appendChild(c);
  });
}

function bars(target, obj, order){
  const host = document.getElementById(target);
  const keys = order || Object.keys(obj).sort((a,b)=>obj[b]-obj[a]);
  const max = Math.max(1, ...keys.map(k=>obj[k]||0));
  keys.forEach(k => {
    const row = el('div','bar');
    row.appendChild(el('div','lbl', k));
    const track = el('div','track'); const fill = el('div','fill');
    fill.style.width = Math.round(((obj[k]||0)/max)*100) + '%';
    track.appendChild(fill); row.appendChild(track);
    row.appendChild(el('div','n', fmt(obj[k]||0)));
    host.appendChild(row);
  });
}

function fillSelect(id, values){
  const sel = document.getElementById(id);
  values.forEach(v => { const o = document.createElement('option'); o.value = v; o.textContent = v || '—'; sel.appendChild(o); });
}

let rows = DATA.references;
function render(){
  const q = document.getElementById('q').value.toLowerCase();
  const t = document.getElementById('fType').value;
  const tier = document.getElementById('fTier').value;
  const cls = document.getElementById('fClass').value;
  const body = document.getElementById('rows'); body.innerHTML = '';
  const f = rows.filter(r => {
    if (t && (r.reference_type||'website') !== t) return false;
    if (tier && (r.quality_tier||'') !== tier) return false;
    if (cls && (r.classification||'') !== cls) return false;
    if (!q) return true;
    return (r.host+' '+r.title+' '+r.stack+' '+r.categories+' '+r.description).toLowerCase().includes(q);
  });
  document.getElementById('count').textContent = '· ' + fmt(f.length) + ' shown';
  f.slice(0, 400).forEach(r => {
    const tr = el('tr');
    tr.appendChild(el('td','', '<span class="tag '+(r.quality_tier||'')+'">'+(r.quality_score||0)+'</span>'));
    const td = el('td'); const a = el('a'); a.href = r.url; a.target='_blank'; a.rel='noopener';
    a.textContent = r.host; td.appendChild(a);
    if (r.title) td.appendChild(el('div','desc', r.title));
    tr.appendChild(td);
    tr.appendChild(el('td','', '<span class="tag">'+(r.reference_type||'website')+'</span>'));
    tr.appendChild(el('td','', r.classification||'—'));
    tr.appendChild(el('td','', (r.stack||'').split(';').filter(Boolean).slice(0,4).map(x=>'<span class="tag">'+x.trim()+'</span>').join(' ') || '—'));
    tr.appendChild(el('td','', r.source||'—'));
    tr.appendChild(el('td','desc', (r.description||'').slice(0,180)));
    body.appendChild(tr);
  });
}

function bans(){
  const host = document.getElementById('bans');
  DATA.policy.hard_bans.forEach(b => {
    const d = el('div','ban');
    d.appendChild(el('b','', b.id));
    d.appendChild(el('span','', b.rule + ' <em>Instead:</em> ' + b.instead));
    host.appendChild(d);
  });
}

function resources(){
  const host = document.getElementById('res');
  DATA.resources.forEach(r => {
    const d = el('div','ban'); d.style.borderLeftColor = 'var(--accent)';
    d.appendChild(el('b','', r.name + '  <span class="tag">'+r.category+'</span> <span class="tag">'+r.license+'</span>'));
    d.appendChild(el('span','', r.notes||''));
    const a = el('a','', ' source'); a.href = r.page; a.target='_blank'; a.rel='noopener'; a.className='muted';
    d.appendChild(a);
    host.appendChild(d);
  });
}

function patterns(){
  const host = document.getElementById('patterns');
  const by = {};
  DATA.patterns.forEach(p => { const f = p._file; by[f] = (by[f]||0)+1; });
  bars('patterns', by);
}

let QUEUE = {queue: DATA.queue, jobs: DATA.queue_jobs || []};
function drawQueue(){
  const body = document.getElementById('qrows'); if(!body) return;
  body.innerHTML='';
  const st = QUEUE.queue || {};
  document.getElementById('qsum').textContent = '· ' + (st.total||0) + ' jobs, ' + (st.due_now||0) + ' due';
  (QUEUE.jobs||[]).forEach(j => {
    const tr = el('tr');
    tr.appendChild(el('td','', '<code>'+j.job_id+'</code>'));
    tr.appendChild(el('td','', '<code>'+j.ref_id+'</code>'));
    tr.appendChild(el('td','', '<span class="tag">'+j.state+'</span>'));
    tr.appendChild(el('td','', String(j.attempts||0)));
    tr.appendChild(el('td','desc', (j.last_error||'').slice(0,80)));
    const td = el('td');
    ['retry','skip'].forEach(a => {
      const b = el('button','', a); b.style.cssText='margin-right:6px;background:var(--surface2);border:1px solid var(--line);color:var(--ink);border-radius:6px;padding:4px 8px;cursor:pointer';
      b.onclick = () => act(a, j.job_id); td.appendChild(b);
    });
    tr.appendChild(td); body.appendChild(tr);
  });
  if (!(QUEUE.jobs||[]).length) body.appendChild(el('tr','', '<td colspan="6" class="desc">No jobs yet. Enqueue with <code>3dpm queue enqueue</code>.</td>'));
}
async function act(action, jobId){
  try {
    const r = await fetch('/api/queue/'+action, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({job_id: jobId})});
    if (!r.ok) throw new Error('HTTP '+r.status);
    await refreshQueue();
  } catch(e) {
    document.getElementById('qnote').textContent = 'Action failed (' + e.message + '). Queue actions need `3dpm dashboard --serve`.';
  }
}
async function refreshQueue(){
  const r = await fetch('/api/status'); if(!r.ok) throw new Error('HTTP '+r.status);
  const d = await r.json(); QUEUE = {queue: d.queue, jobs: d.jobs}; drawQueue();
}
async function initQueue(){
  drawQueue();
  try { await refreshQueue(); document.getElementById('qnote').textContent='Live queue data from local server.'; }
  catch(e){ document.getElementById('qnote').textContent='Static snapshot — run `3dpm dashboard --serve` for live queue control.'; }
}
initQueue();

cards();
bars('byType', DATA.summary.by_type);
bars('bySource', DATA.summary.by_source);
bars('byClass', DATA.summary.by_classification);
bars('byTier', DATA.summary.by_tier);
fillSelect('fType', [...new Set(rows.map(r=>r.reference_type||'website'))].sort());
fillSelect('fTier', [...new Set(rows.map(r=>r.quality_tier||''))].sort().reverse());
fillSelect('fClass', [...new Set(rows.map(r=>r.classification||''))].sort());
['q','fType','fTier','fClass'].forEach(id => document.getElementById(id).addEventListener('input', render));
bans(); resources(); patterns(); render();
</script>
</body>
</html>
"""


def _payload() -> dict:
    from .exports import summary
    from .assets import load_catalog
    store = ReferenceStore()
    recs = [r for r in store.all() if r.get("status") != "rejected"]
    refs = []
    for r in recs:
        refs.append({
            "id": r["id"], "title": r.get("title") or "", "url": r["canonical_url"],
            "host": r.get("host"), "reference_type": r.get("reference_type", "website"),
            "source": r.get("source_gallery"), "classification": r.get("3d_classification"),
            "stack": "; ".join(r.get("technical_stack") or []),
            "categories": "; ".join(r.get("categories") or []),
            "quality_score": r.get("quality_score", 0),
            "quality_tier": r.get("quality_tier") or "",
            "description": (r.get("description") or "")[:400],
        })
    patterns = []
    for f in sorted(paths.PATTERNS_DIR.glob("*.jsonl")):
        for row in paths.read_jsonl(f):
            patterns.append({"_file": f.name, "id": row.get("id"), "name": row.get("name")})
    from .queue import WorkQueue
    try:
        q = WorkQueue().stats()
    except Exception:
        q = {"total": 0, "by_state": {}, "due_now": 0}
    cat = load_catalog()
    try:
        jobs = [{"job_id": j["job_id"], "ref_id": j["ref_id"], "state": j["state"],
                 "attempts": j.get("attempts", 0), "last_error": j.get("last_error")}
                for j in sorted(WorkQueue().jobs.values(), key=lambda x: x["job_id"])[:100]]
    except Exception:
        jobs = []
    return {"summary": summary(store), "queue": q, "queue_jobs": jobs,
            "references": refs, "patterns": patterns,
            "resources": cat.get("resources", []),
            "policy": {"hard_bans": cat.get("policy", {}).get("hard_bans", []),
                       "intake_questions": cat.get("policy", {}).get("user_intake_questions", [])}}


def build(out_path: str | Path | None = None) -> str:
    out = Path(out_path) if out_path else paths.output_root() / "dashboard" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    data = _payload()
    html = (_TEMPLATE
            .replace("__DATA__", json.dumps(data, ensure_ascii=False))
            .replace("__GENERATED__", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
            .replace("__N_RES__", str(len(data["resources"])))
            .replace("__N_PAT__", str(len(data["patterns"]))))
    out.write_text(html, encoding="utf-8")
    return str(out)
