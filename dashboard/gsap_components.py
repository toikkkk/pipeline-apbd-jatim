"""Komponen HTML + GSAP (dirender di iframe Streamlit).

Peningkatan progresif: semua elemen terlihat penuh tanpa JavaScript; GSAP (CDN) hanya menambahkan
animasi masuk, penghitung KPI, dan loop gerak halus. Jika CDN tak terjangkau, tampilan tetap lengkap.
"""

import json

import streamlit as st
import streamlit.components.v1 as components

GSAP = "https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js"
BASE_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:transparent;color:#e6edf7;font-family:'Plus Jakarta Sans','Inter',system-ui,sans-serif;overflow:hidden;padding-bottom:2px}
.mono{font-family:'JetBrains Mono',ui-monospace,monospace}
"""


def _render(html: str, css: str, js: str, height: int, key: str, data: dict | None = None) -> None:
    page = f"""<!doctype html><html><head><meta charset="utf-8"><script src="{GSAP}"></script>
<style>{BASE_CSS}{css}</style></head><body>{html}
<script>const DATA = {json.dumps(data or {}, ensure_ascii=False).replace('</', '<' + chr(92) + '/')};
try {{ if (window.gsap) {{ {js} }} }} catch (e) {{ console.warn('gsap fallback', e); }}
// iframe sama-origin: sesuaikan tinggi dengan konten agar tidak terpotong di layar sempit
const fit = () => {{ try {{ const h = Math.ceil(document.body.getBoundingClientRect().height) + 4 + 'px'; window.frameElement.style.height = h;
    window.frameElement.parentElement.style.height = h; }} catch (e) {{}} }};
new ResizeObserver(fit).observe(document.body); window.addEventListener('load', fit); fit();</script></body></html>"""
    with st.container(key=f"gsap_{key}"):  # key unik: elemen DOM tidak dipakai ulang antar halaman
        if hasattr(st, "iframe"):  # Streamlit >= 1.5x; components.html dihapus pada rilis mendatang
            st.iframe(page, height=height)
        else:
            components.html(page, height=height, scrolling=False)


# --------------------------------------------------------------------------------------- HERO
def hero(kpis: list[dict], judul: str, subjudul: str) -> None:
    cards = "".join(
        f"""<div class="kpi"><div class="kl">{k['label']}</div>
<div class="kv"><span class="num" data-v="{k['value']}" data-d="{k.get('dec', 0)}">{k['value']:.{k.get('dec', 0)}f}</span><small>{k.get('suffix', '')}</small></div>
<div class="kn">{k.get('note', '')}</div></div>"""
        for k in kpis
    )
    words = "".join(f'<span class="w"><span class="wi">{w}</span></span> ' for w in judul.split())
    html = f"""<div class="hero">
<svg class="blobs" viewBox="0 0 1200 360" preserveAspectRatio="xMidYMid slice">
 <defs><filter id="b"><feGaussianBlur stdDeviation="46"/></filter></defs>
 <g filter="url(#b)"><circle class="bl" cx="210" cy="120" r="150" fill="#2dd4bf" opacity=".42"/>
 <circle class="bl" cx="760" cy="70" r="170" fill="#7c5cff" opacity=".38"/>
 <circle class="bl" cx="1040" cy="270" r="140" fill="#fbbf24" opacity=".26"/></g></svg>
<div class="inner"><div class="eyebrow">DATA PROCESSING WORKFLOW · APBD JAWA TIMUR 2013–2018</div>
<h1>{words}</h1><p class="sub">{subjudul}</p>
<div class="kpis">{cards}</div></div></div>"""
    css = """
.hero{position:relative;min-height:340px;border-radius:22px;overflow:hidden;border:1px solid rgba(255,255,255,.09);
 background:linear-gradient(135deg,#0d1730 0%,#0a1224 60%,#0c1a2e 100%)}
.blobs{position:absolute;inset:0;width:100%;height:100%}
.inner{position:relative;padding:30px 34px}
.eyebrow{font-size:11px;letter-spacing:.22em;color:#7dd3c8;font-weight:700}
h1{font-size:40px;line-height:1.08;margin:10px 0 8px;font-weight:800;letter-spacing:-.02em}
.w{display:inline-block;overflow:hidden;vertical-align:top}.wi{display:inline-block}
.sub{color:#9fb3cf;font-size:14.5px;max-width:720px;line-height:1.55}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:22px}
.kpi{background:rgba(255,255,255,.055);border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:14px 16px;
 backdrop-filter:blur(8px);transform-style:preserve-3d;will-change:transform}
.kl{font-size:11px;color:#8aa0bd;letter-spacing:.08em;text-transform:uppercase;font-weight:600}
.kv{font-size:32px;font-weight:800;margin-top:4px;letter-spacing:-.02em}.kv small{font-size:14px;color:#7dd3c8;margin-left:3px;font-weight:600}
.kn{font-size:11.5px;color:#8aa0bd;margin-top:2px}
@media(max-width:760px){h1{font-size:26px}.kpis{grid-template-columns:repeat(2,1fr)}}
"""
    js = """
gsap.from('.wi',{yPercent:115,opacity:0,duration:.95,stagger:.07,ease:'power4.out'});
gsap.from(['.eyebrow','.sub'],{y:14,opacity:0,duration:.8,stagger:.15,delay:.25,ease:'power2.out'});
gsap.from('.kpi',{y:34,opacity:0,scale:.96,duration:.8,stagger:.1,delay:.45,ease:'back.out(1.5)'});
document.querySelectorAll('.num').forEach(el=>{
  const end=+el.dataset.v, dec=+el.dataset.d, o={v:0};
  gsap.to(o,{v:end,duration:1.7,delay:.6,ease:'power2.out',onUpdate:()=>{el.textContent=o.v.toFixed(dec)}});
});
document.querySelectorAll('.bl').forEach(b=>gsap.to(b,{x:'random(-60,60)',y:'random(-40,40)',duration:'random(5,9)',
  repeat:-1,yoyo:true,ease:'sine.inOut'}));
document.querySelectorAll('.kpi').forEach(c=>{
  c.addEventListener('mousemove',e=>{const r=c.getBoundingClientRect();
    gsap.to(c,{rotateY:((e.clientX-r.left)/r.width-.5)*14,rotateX:-((e.clientY-r.top)/r.height-.5)*14,duration:.35,transformPerspective:600});});
  c.addEventListener('mouseleave',()=>gsap.to(c,{rotateX:0,rotateY:0,duration:.6,ease:'elastic.out(1,.6)'}));
});
"""
    _render(html, css, js, height=350, key="hero")


# --------------------------------------------------------------------------------------- BARS
def comparison_bars(rows: list[dict], height: int | None = None) -> None:
    """rows: [{label, cur, rec}] dalam persen belanja. Bar animasi: saat ini vs rekomendasi."""
    mx = max(max(r["cur"], r["rec"]) for r in rows) * 1.12
    body = ""
    for i, r in enumerate(rows):
        d = r["rec"] - r["cur"]
        cls = "up" if d > 0.05 else "dn" if d < -0.05 else "eq"
        body += f"""<div class="row"><div class="lb">{r['label']}</div><div class="bars">
<div class="track"><div class="bar cur" data-w="{r['cur'] / mx * 100:.2f}" style="width:{r['cur'] / mx * 100:.2f}%"></div>
<span class="val"><b class="n" data-v="{r['cur']:.2f}">{r['cur']:.2f}</b>%</span></div>
<div class="track"><div class="bar rec" data-w="{r['rec'] / mx * 100:.2f}" style="width:{r['rec'] / mx * 100:.2f}%"></div>
<span class="val"><b class="n" data-v="{r['rec']:.2f}">{r['rec']:.2f}</b>%</span></div></div>
<div class="chip {cls}">{d:+.2f} pp</div></div>"""
    html = f"""<div class="legend"><i class="c"></i>Saat ini (2018) <i class="r"></i>Rekomendasi model</div>{body}"""
    css = """
.legend{font-size:12px;color:#9fb3cf;margin:2px 0 10px;display:flex;gap:16px;align-items:center}
.legend i{width:11px;height:11px;border-radius:3px;display:inline-block;margin-right:6px}.c{background:#64748b}.r{background:linear-gradient(90deg,#2dd4bf,#38bdf8)}
.row{display:grid;grid-template-columns:128px 1fr 78px;gap:14px;align-items:center;margin-bottom:13px}
.lb{font-size:13px;font-weight:600;color:#dbe6f5}
.track{position:relative;height:17px;background:rgba(255,255,255,.05);border-radius:9px;margin:3px 0;overflow:hidden}
.bar{height:100%;border-radius:9px}.cur{background:#64748b}.rec{background:linear-gradient(90deg,#2dd4bf,#38bdf8)}
.val{position:absolute;right:9px;top:0;line-height:17px;font-size:11px;color:#e6edf7}
.chip{font-size:12px;font-weight:700;text-align:center;padding:5px 0;border-radius:999px}
.up{background:rgba(45,212,191,.16);color:#5eead4}.dn{background:rgba(251,113,133,.16);color:#fda4af}.eq{background:rgba(148,163,184,.14);color:#94a3b8}
"""
    js = """
gsap.from('.bar',{width:0,duration:1.15,stagger:.07,ease:'power3.out'});
gsap.from('.row',{y:16,opacity:0,duration:.6,stagger:.08,ease:'power2.out'});
gsap.from('.chip',{scale:.4,opacity:0,duration:.6,stagger:.08,delay:.5,ease:'back.out(2)'});
document.querySelectorAll('.n').forEach(el=>{const e=+el.dataset.v,o={v:0};
  gsap.to(o,{v:e,duration:1.2,ease:'power2.out',onUpdate:()=>{el.textContent=o.v.toFixed(2)}});});
"""
    _render(html, css, js, height=height or (len(rows) * 62 + 44), key="bars")


# --------------------------------------------------------------------------------------- PIPELINE
NODES = {  # id: (kolom, baris, judul, subjudul)
    "ingest_djpk": (0, 0, "Ingest DJPK", "CSV → Parquet"),
    "ingest_bps": (0, 1, "Ingest BPS", "CSV → Parquet"),
    "validate_djpk": (1, 0, "Validasi", "kontrak data"),
    "validate_bps": (1, 1, "Validasi", "kontrak data"),
    "transform": (2, 0.5, "Transformasi", "join · rasio · lag"),
    "cluster": (3, 0.5, "K-Means", "klaster + imputasi"),
    "load_warehouse": (4, 0.5, "DuckDB", "star schema"),
    "dq_checks": (5, 0.5, "DQ Gate", "16 aturan SQL"),
    "train_models": (6, 0.5, "Random Forest", "per klaster"),
    "recommend": (7, 0.5, "Rekomendasi", "optimasi alokasi"),
    "export": (8, 0.5, "Dashboard", "dataset analitik"),
}
EDGES = [
    ("ingest_djpk", "validate_djpk"),
    ("ingest_bps", "validate_bps"),
    ("validate_djpk", "transform"),
    ("validate_bps", "transform"),
    ("transform", "cluster"),
    ("cluster", "load_warehouse"),
    ("load_warehouse", "dq_checks"),
    ("dq_checks", "train_models"),
    ("train_models", "recommend"),
    ("recommend", "export"),
]


def pipeline_flow(status: dict[str, dict]) -> None:
    """status: task -> {'status': success|failed|None, 'seconds': float}. Aliran data beranimasi."""
    W, H, bw, bh, x0, dx = 1320, 250, 118, 58, 8, 146
    pos = {k: (x0 + c * dx, 28 + r * 118) for k, (c, r, _, _) in NODES.items()}
    col = {"success": "#2dd4bf", "failed": "#fb7185", None: "#475569"}
    edges = ""
    for a, b in EDGES:
        (ax, ay), (bx, by) = pos[a], pos[b]
        sx, sy, ex, ey = ax + bw, ay + bh / 2, bx, by + bh / 2
        mx = (sx + ex) / 2
        edges += f'<path class="edge" d="M{sx},{sy} C{mx},{sy} {mx},{ey} {ex},{ey}"/>'
    nodes = ""
    for k, (c, r, t, s) in NODES.items():
        x, y = pos[k]
        st = (status.get(k) or {}).get("status")
        sec = (status.get(k) or {}).get("seconds")
        nodes += f"""<g class="node" transform="translate({x},{y})"><rect width="{bw}" height="{bh}" rx="13" class="nb" style="stroke:{col[st]}"/>
<circle cx="14" cy="15" r="4.5" fill="{col[st]}" class="dot"/><text x="26" y="19" class="t">{t}</text>
<text x="14" y="38" class="s">{s}</text><text x="14" y="52" class="s2">{'' if sec is None else f'{sec:.1f} s'}</text></g>"""
    html = f'<svg viewBox="0 0 {W} {H}" width="100%">{edges}{nodes}</svg>'
    css = """
.edge{fill:none;stroke:rgba(125,211,200,.55);stroke-width:1.6;stroke-dasharray:6 8}
.nb{fill:rgba(255,255,255,.05);stroke-width:1.5}
.t{fill:#eaf1fb;font-size:13px;font-weight:700}.s{fill:#8aa0bd;font-size:10.5px}.s2{fill:#5eead4;font-size:10px}
.node{cursor:default}
"""
    js = """
gsap.from('.node',{y:18,opacity:0,scale:.9,transformOrigin:'50% 50%',duration:.7,stagger:.09,ease:'back.out(1.6)'});
gsap.from('.edge',{opacity:0,duration:.8,stagger:.08,delay:.4});
gsap.to('.edge',{strokeDashoffset:-28,duration:1.1,repeat:-1,ease:'none'});
gsap.to('.dot',{scale:1.5,transformOrigin:'50% 50%',duration:.9,repeat:-1,yoyo:true,ease:'sine.inOut',stagger:.15});
document.querySelectorAll('.node').forEach(n=>{
  n.addEventListener('mouseenter',()=>gsap.to(n,{y:-4,duration:.25}));
  n.addEventListener('mouseleave',()=>gsap.to(n,{y:0,duration:.35,ease:'bounce.out'}));});
"""
    _render(html, css, js, height=262, key="flow")
