"""Build the static dashboard (docs/index.html, served by GitHub Pages)."""
from __future__ import annotations

import json

from . import store
from .checker import all_time_low, item_best

DOCS = store.REPO / "docs"


def payload() -> dict:
    wl, hist = store.load(), store.history()
    items = []
    for it in wl["items"]:
        best = item_best(it, hist)
        items.append({
            "id": it["id"], "name": it["name"], "target": it.get("target"), "image": it.get("image", ""),
            "notes": it.get("notes", ""), "added": it.get("added", ""),
            "best": {"price": best[0], "store": best[1]["store"], "url": best[1]["url"]} if best else None,
            "low": all_time_low(it, hist),
            "offers": [{"store": o.get("store", ""), "url": o["url"], "checked": o.get("checked", ""),
                        "error": o.get("error", ""), "manual": bool(o.get("manual")), "regular": o.get("regular"),
                        "points": hist.get(o["url"], [])} for o in it["offers"]],
        })
    return {"updated": wl.get("updated", ""), "items": items}


def build() -> str:
    DOCS.mkdir(exist_ok=True)
    data = json.dumps(payload(), ensure_ascii=False).replace("<", "\\u003c")
    out = DOCS / "index.html"
    out.write_text(TEMPLATE.replace("/*DATA*/null", data), encoding="utf8")
    (DOCS / ".nojekyll").touch()
    return str(out)


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Price Watch</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'><path d='M4 4h12l12 12-12 12L4 16z' fill='%23257de0'/><circle cx='10' cy='10' r='2.5' fill='white'/></svg>">
<style>
:root{
  color-scheme:light;
  --bg:#f6f6f4; --surface:#ffffff; --ink:#191919; --ink-2:#666666; --ink-3:#8a8a8a; --line:#e7e7e7; --line-2:#d6d6d6;
  --good:#006c10; --good-bg:#e7f4e8; --bad:#b3261e; --warn-bg:#fff4dc;
  --s1:#257de0; --s2:#f47230; --s3:#00b894; --s4:#f2a600; --s5:#ee7fac; --s6:#008a17; --s7:#6a4ce2; --s8:#ec4647;
  --radius:14px;
}
@media (prefers-color-scheme:dark){:root{
  color-scheme:dark;
  --bg:#111111; --surface:#191919; --ink:#efefef; --ink-2:#9c9c9c; --ink-3:#7a7a7a; --line:#303030; --line-2:#3c3c3c;
  --good:#5fd06f; --good-bg:#14301a; --bad:#ff8a80; --warn-bg:#33290f;
  --s1:#338ced; --s2:#e76624; --s3:#00a888; --s4:#d28e05; --s5:#e24d8b; --s6:#0aac23; --s7:#9887ef; --s8:#eb6263;
}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:1040px;margin:0 auto;padding:40px 20px 80px}
header{display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:28px}
h1{font-size:28px;letter-spacing:-.02em;margin:0}
.sub{color:var(--ink-2);font-size:14px}
.summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:28px}
.stat{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:14px 16px}
.stat .k{color:var(--ink-2);font-size:13px}
.stat .v{font-size:24px;font-weight:650;letter-spacing:-.01em;font-variant-numeric:tabular-nums}
.tools{display:flex;gap:8px;margin-bottom:16px;flex-wrap:wrap}
.tools button{font:inherit;font-size:13px;border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:999px;padding:5px 12px;cursor:pointer}
.tools button[aria-pressed=true]{background:var(--ink);color:var(--surface);border-color:var(--ink)}
.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);padding:20px;margin-bottom:16px}
.card.deal{border-color:var(--good);box-shadow:0 0 0 1px var(--good) inset}
.top{display:grid;grid-template-columns:64px 1fr auto;gap:16px;align-items:center}
.thumb{width:64px;height:64px;border-radius:10px;background:#fff;object-fit:contain;border:1px solid var(--line)}
.thumb.empty{background:var(--bg)}
.name{font-weight:620;font-size:17px;line-height:1.3;margin:0 0 4px}
.meta{color:var(--ink-2);font-size:13px;display:flex;gap:10px;flex-wrap:wrap}
.price{text-align:right}
.price .v{font-size:28px;font-weight:700;font-variant-numeric:tabular-nums;letter-spacing:-.02em}
.price .at{font-size:13px;color:var(--ink-2)}
.price a{color:inherit}
.badge{display:inline-flex;align-items:center;gap:4px;font-size:12px;font-weight:600;border-radius:999px;padding:2px 8px}
.badge.good{background:var(--good-bg);color:var(--good)}
.badge.warn{background:var(--warn-bg);color:var(--ink)}
.chart{margin-top:16px;position:relative}
.chart svg{display:block;width:100%;height:auto;overflow:visible}
.chart text{font-size:11px;fill:var(--ink-2);font-variant-numeric:tabular-nums}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--ink-2);margin-top:6px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.tip{position:absolute;pointer-events:none;background:var(--surface);border:1px solid var(--line-2);border-radius:8px;padding:8px 10px;font-size:12px;box-shadow:0 4px 16px rgb(0 0 0/.12);white-space:nowrap;display:none;z-index:2}
.tip b{display:block;margin-bottom:2px;color:var(--ink)}
.tip div{display:flex;justify-content:space-between;gap:14px;color:var(--ink-2)}
.tip div span:last-child{color:var(--ink);font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse;margin-top:14px;font-size:13.5px}
th{text-align:left;font-weight:500;color:var(--ink-2);font-size:12px;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:8px;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums;vertical-align:top}
tr:last-child td{border-bottom:0}
td.num,th.num{text-align:right}
td a{color:var(--ink)}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px}
.muted{color:var(--ink-3)}
.down{color:var(--good)} .up{color:var(--bad)}
.empty-state{background:var(--surface);border:1px dashed var(--line-2);border-radius:var(--radius);padding:40px;text-align:center;color:var(--ink-2)}
code{font:12.5px ui-monospace,Consolas,monospace;background:var(--bg);padding:2px 6px;border-radius:5px}
footer{color:var(--ink-3);font-size:12.5px;margin-top:32px}
@media (max-width:640px){.top{grid-template-columns:48px 1fr}.thumb{width:48px;height:48px}.price{grid-column:1/-1;text-align:left}.hide-sm{display:none}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <h1>Price Watch</h1>
  <div class="sub" id="updated"></div>
</header>
<div class="summary" id="summary"></div>
<div class="tools" id="tools" role="group" aria-label="Filter"></div>
<main id="items"></main>
<footer>Prices are read from each store's product page (or its public API) once or twice a day. Confirm on the store before buying. Stores that block automated checks are refreshed by Claude in your browser.</footer>
</div>
<div class="tip" id="tip"></div>
<script>
const DATA = /*DATA*/null;
const $ = (s, el=document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl = u => /^https:\/\//.test(u||"") ? u : "#";
const money = p => p == null ? "—" : "$" + p.toLocaleString("en-US",{minimumFractionDigits: p % 1 ? 2 : 0, maximumFractionDigits:2});
const fmtDate = t => t ? new Date(t).toLocaleDateString("en-US",{month:"short",day:"numeric"}) : "";
const ago = t => { if(!t) return "never"; const h=(Date.now()-new Date(t))/36e5; return h<1?"just now":h<24?Math.round(h)+"h ago":Math.round(h/24)+"d ago"; };
const SERIES = 8;
let filter = "all";

function isDeal(it){ return it.best && it.target && it.best.price <= it.target; }

function render(){
  $("#updated").textContent = DATA.updated ? "Last checked " + new Date(DATA.updated).toLocaleString("en-US",{month:"short",day:"numeric",hour:"numeric",minute:"2-digit"}) : "";
  const items = DATA.items;
  const deals = items.filter(isDeal).length;
  const offers = items.reduce((n,i)=>n+i.offers.length,0);
  const savings = items.reduce((s,i)=>{ const reg=Math.max(0,...i.offers.flatMap(o=>o.points.map(p=>p.p))); return s + (i.best && reg>i.best.price ? reg-i.best.price : 0); },0);
  $("#summary").innerHTML = [
    ["Tracking", items.length + (items.length===1?" item":" items")],
    ["Store listings", offers],
    ["At or under target", deals],
    ["Below highest seen", money(Math.round(savings))],
  ].map(([k,v])=>`<div class="stat"><div class="k">${k}</div><div class="v">${esc(v)}</div></div>`).join("");

  $("#tools").innerHTML = items.length ? [["all","All"],["deals","Deals"],["errors","Needs a check"]].map(([k,l])=>`<button data-f="${k}" aria-pressed="${filter===k}">${l}</button>`).join("") : "";
  document.querySelectorAll("#tools button").forEach(b=>b.onclick=()=>{filter=b.dataset.f;render();});

  const shown = items.filter(i => filter==="all" || (filter==="deals" ? isDeal(i) : i.offers.some(o=>o.error)));
  const host = $("#items");
  if(!items.length){ host.innerHTML = `<div class="empty-state">Nothing tracked yet. Ask Claude: <code>/prices track &lt;product URL&gt;</code></div>`; return; }
  if(!shown.length){ host.innerHTML = `<div class="empty-state">Nothing here.</div>`; return; }
  host.innerHTML = shown.map(card).join("");
  shown.forEach(it => drawChart(it, document.getElementById("c-"+it.id)));
}

function card(it){
  const b = it.best, deal = isDeal(it);
  const badges = [];
  if(deal) badges.push(`<span class="badge good">✓ At target</span>`);
  if(b && it.low != null && b.price <= it.low && it.offers.reduce((n,o)=>n+o.points.length,0) > 2) badges.push(`<span class="badge good">↓ Lowest seen</span>`);
  if(it.offers.some(o=>o.error)) badges.push(`<span class="badge warn">! ${it.offers.filter(o=>o.error).length} need a check</span>`);
  const rows = it.offers.map((o,i)=>{
    const pts=o.points, cur=pts[pts.length-1], prev=pts[pts.length-2];
    const low = pts.length ? Math.min(...pts.map(p=>p.p)) : null;
    const delta = cur && prev ? cur.p - prev.p : 0;
    const stock = !cur ? "" : cur.s===false ? `<span class="up">Out of stock</span>` : cur.s===true ? "In stock" : `<span class="muted">—</span>`;
    return `<tr>
      <td><span class="dot" style="background:var(--s${(i%SERIES)+1})"></span><a href="${esc(safeUrl(o.url))}" target="_blank" rel="noopener">${esc(o.store)}</a>${o.error?`<div class="muted" style="font-size:12px">${esc(o.error)}</div>`:""}</td>
      <td class="num"><b>${money(cur?.p)}</b>${o.regular && cur && o.regular>cur.p?` <span class="muted"><s>${money(o.regular)}</s></span>`:""}</td>
      <td class="num ${delta<0?"down":delta>0?"up":"muted"}">${delta?(delta<0?"↓ ":"↑ ")+money(Math.abs(delta)):"—"}</td>
      <td class="num hide-sm">${money(low)}</td>
      <td class="hide-sm">${stock}</td>
      <td class="muted hide-sm">${ago(o.checked)}</td></tr>`;
  }).join("");
  const toTarget = b && it.target ? b.price - it.target : null;
  return `<section class="card${deal?" deal":""}">
    <div class="top">
      ${it.image?`<img class="thumb" src="${esc(safeUrl(it.image))}" alt="" loading="lazy" referrerpolicy="no-referrer">`:`<div class="thumb empty"></div>`}
      <div><h2 class="name">${esc(it.name)}</h2>
        <div class="meta">${it.target?`<span>Target ${money(it.target)}</span>`:""}${it.low!=null?`<span>Low ${money(it.low)}</span>`:""}${toTarget!=null&&toTarget>0?`<span>${money(toTarget)} to go</span>`:""}${badges.join("")}</div></div>
      <div class="price">${b?`<div class="v">${money(b.price)}</div><div class="at">at <a href="${esc(safeUrl(b.url))}" target="_blank" rel="noopener">${esc(b.store)}</a></div>`:`<div class="at">No price yet</div>`}</div>
    </div>
    <div class="chart" id="c-${esc(it.id)}"></div>
    <table><thead><tr><th>Store</th><th class="num">Price</th><th class="num">Change</th><th class="num hide-sm">Low</th><th class="hide-sm">Stock</th><th class="hide-sm">Checked</th></tr></thead><tbody>${rows}</tbody></table>
  </section>`;
}

function drawChart(it, el){
  const series = it.offers.map((o,i)=>({o, i, pts:o.points.map(p=>({t:+new Date(p.t), p:p.p, s:p.s}))})).filter(s=>s.pts.length);
  if(!series.length){ el.remove(); return; }
  const all = series.flatMap(s=>s.pts);
  const now = Math.max(Date.now(), ...all.map(p=>p.t));
  let t0 = Math.min(...all.map(p=>p.t)); if(now - t0 < 2*864e5) t0 = now - 2*864e5;
  const vals = all.map(p=>p.p).concat(it.target?[it.target]:[]);
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad = Math.max((hi-lo)*0.15, hi*0.03, 1); lo = Math.max(0, lo-pad); hi += pad;
  const W = 960, H = 170, L = 8, R = series.length<=4 ? 120 : 16, T = 10, B = 22;
  const x = t => L + (t-t0)/(now-t0)*(W-L-R), y = v => T + (1-(v-lo)/(hi-lo))*(H-T-B);
  const ticks = niceTicks(lo, hi, 3);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Price history for ${esc(it.name)}">`;
  svg += ticks.map(v=>`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)" stroke-width="1"/><text x="${L}" y="${y(v)-4}">${money(v)}</text>`).join("");
  [t0, (t0+now)/2, now].forEach((t,k)=> svg += `<text x="${x(t)}" y="${H-4}" text-anchor="${["start","middle","end"][k]}">${fmtDate(t)}</text>`);
  if(it.target) svg += `<line x1="${L}" x2="${W-R}" y1="${y(it.target)}" y2="${y(it.target)}" stroke="var(--good)" stroke-width="1.5" stroke-dasharray="4 4"/><text x="${W-R-4}" y="${y(it.target)-5}" text-anchor="end" style="fill:var(--good)">Target ${money(it.target)}</text>`;
  const ends = [];
  series.forEach(s=>{
    const c = `var(--s${(s.i%SERIES)+1})`;
    let d = "";
    s.pts.forEach((p,k)=>{ d += k ? `H${x(p.t)}V${y(p.p)}` : `M${x(p.t)},${y(p.p)}`; });
    d += `H${x(now)}`;
    svg += `<path d="${d}" fill="none" stroke="${c}" stroke-width="2" stroke-linejoin="round"/>`;
    const last = s.pts[s.pts.length-1];
    svg += `<circle cx="${x(now)}" cy="${y(last.p)}" r="4" fill="${c}" stroke="var(--surface)" stroke-width="2"/>`;
    ends.push({y:y(last.p), label:`${s.o.store} ${money(last.p)}`});
  });
  if(series.length<=4){ // direct labels, nudged apart so they never overlap
    ends.sort((a,b)=>a.y-b.y); for(let k=1;k<ends.length;k++) if(ends[k].y-ends[k-1].y<13) ends[k].y=ends[k-1].y+13;
    ends.forEach(e=> svg += `<text x="${W-R+10}" y="${e.y+4}" style="fill:var(--ink)">${esc(e.label)}</text>`);
  }
  svg += `<line class="xh" y1="${T}" y2="${H-B}" stroke="var(--ink-3)" stroke-width="1" style="display:none"/><rect x="${L}" y="0" width="${W-L-R}" height="${H}" fill="transparent" class="hit"/></svg>`;
  el.innerHTML = svg + (series.length>=2 ? `<div class="legend">${series.map(s=>`<span><i style="background:var(--s${(s.i%SERIES)+1})"></i>${esc(s.o.store)}</span>`).join("")}</div>` : "");
  const sv = $("svg", el), hit = $(".hit", el), xh = $(".xh", el), tip = $("#tip");
  const move = ev => {
    const r = sv.getBoundingClientRect(), px = (ev.clientX - r.left) / r.width * W;
    const t = t0 + (Math.min(Math.max(px,L),W-R)-L)/(W-L-R)*(now-t0);
    xh.setAttribute("x1", x(t)); xh.setAttribute("x2", x(t)); xh.style.display = "";
    const rows = series.map(s=>{ const p=[...s.pts].reverse().find(p=>p.t<=t); return p?`<div><span><span class="dot" style="background:var(--s${(s.i%SERIES)+1})"></span>${esc(s.o.store)}</span><span>${money(p.p)}${p.s===false?" · out":""}</span></div>`:""; }).join("");
    tip.innerHTML = `<b>${new Date(t).toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"})}</b>${rows||'<div><span>No data yet</span></div>'}`;
    tip.style.display = "block";
    const tx = ev.pageX + 14 + tip.offsetWidth > window.scrollX + innerWidth ? ev.pageX - tip.offsetWidth - 14 : ev.pageX + 14;
    tip.style.left = tx + "px"; tip.style.top = (ev.pageY - 10) + "px";
  };
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerleave", ()=>{ xh.style.display="none"; tip.style.display="none"; });
}

function niceTicks(lo, hi, n){
  const step0 = (hi-lo)/n, mag = 10**Math.floor(Math.log10(step0)), f = step0/mag;
  const step = (f<1.5?1:f<3?2:f<7?5:10)*mag, out=[];
  for(let v=Math.ceil(lo/step)*step; v<=hi; v+=step) out.push(+v.toFixed(2));
  return out;
}
render();
</script>
</body>
</html>
"""
