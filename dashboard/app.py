"""Dashboard Streamlit: Sistem Rekomendasi Alokasi Anggaran Daerah Jawa Timur.

    streamlit run dashboard/app.py
Semua data berasal dari warehouse DuckDB hasil pipeline (tidak membaca CSV sumber langsung).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.express as px  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from dashboard import data, gsap_components as gc  # noqa: E402
from src.config import FITUR_RASIO, LAKE  # noqa: E402

st.set_page_config(page_title="Anggaran Jatim · Rekomendasi", page_icon="📈", layout="wide")

PALET = ["#2dd4bf", "#a78bfa", "#fbbf24", "#fb7185", "#38bdf8", "#f472b6"]
px.defaults.color_discrete_sequence = PALET  # px menulis warna per-trace, jadi colorway layout saja tidak cukup
px.defaults.template = "plotly_dark"
NAMA_KOMPONEN = {
    "rasio_pegawai_pct": "Belanja pegawai",
    "rasio_modal_pct": "Belanja modal",
    "rasio_barang_jasa_pct": "Barang & jasa",
    "rasio_bansos_pct": "Bantuan sosial",
    "rasio_hibah_pct": "Hibah",
    "rasio_bantuan_keu_pct": "Bantuan keuangan",
}

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500&display=swap');
html, body, [class*="css"], .stMarkdown, .stSelectbox, .stSlider {font-family:'Plus Jakarta Sans',system-ui,sans-serif;}
.stApp {background:radial-gradient(1200px 600px at 10% -10%, #14213d 0%, #0b1220 55%) fixed; color:#e6edf7;}
#MainMenu, footer, header[data-testid="stHeader"] {visibility:hidden; height:0;}
.block-container {padding-top:1.6rem; max-width:1240px;}
section[data-testid="stSidebar"] {background:rgba(255,255,255,.03); border-right:1px solid rgba(255,255,255,.07);}
section[data-testid="stSidebar"] * {color:#dbe6f5;}
h1,h2,h3 {letter-spacing:-.02em; font-weight:800;}
h2 {font-size:1.5rem; margin-top:.4rem;}
.card {background:rgba(255,255,255,.045); border:1px solid rgba(255,255,255,.09); border-radius:18px; padding:18px 20px; height:100%;
       transition:transform .25s ease, border-color .25s ease;}
.card:hover {transform:translateY(-3px); border-color:rgba(45,212,191,.45);}
.card .k {font-size:11px; letter-spacing:.12em; text-transform:uppercase; color:#8aa0bd; font-weight:700;}
.card .v {font-size:26px; font-weight:800; margin:4px 0 2px; letter-spacing:-.02em;}
.card .d {font-size:13px; color:#9fb3cf; line-height:1.5;}
.pill {display:inline-block; font-size:11px; padding:3px 10px; border-radius:999px; background:rgba(45,212,191,.14); color:#5eead4; font-weight:700;}
.warnbox {border:1px solid rgba(251,191,36,.35); background:rgba(251,191,36,.07); border-radius:14px; padding:12px 16px; color:#fde68a; font-size:13.5px; line-height:1.55;}
div[data-testid="stMetric"] {background:rgba(255,255,255,.045); border:1px solid rgba(255,255,255,.09); border-radius:16px; padding:12px 16px;}
div[data-testid="stMetricLabel"] p {color:#8aa0bd !important; font-size:12px;}
.stSlider [data-baseweb="slider"] div[role="slider"] {background:#2dd4bf !important;}
</style>
""",
    unsafe_allow_html=True,
)


def style(fig: go.Figure, h: int = 380) -> go.Figure:
    fig.update_layout(
        template="plotly_dark",
        height=h,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Plus Jakarta Sans, sans-serif", color="#cbd8ea"),
        margin=dict(l=8, r=8, t=36, b=8),
        legend=dict(orientation="h", y=-0.3, x=0, title_text=""),
        colorway=PALET,
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,.06)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.06)", zeroline=False)
    return fig


def card(k: str, v: str, d: str = "") -> str:
    return f'<div class="card"><div class="k">{k}</div><div class="v">{v}</div><div class="d">{d}</div></div>'


# ------------------------------------------------------------------------------------------ sidebar
st.sidebar.markdown("### 📈 Anggaran Jatim")
st.sidebar.caption("Rekomendasi komposisi belanja APBD 38 kab/kota · 2013–2018")
HALAMAN = ["Beranda", "Klaster Daerah", "Detail Daerah", "Rekomendasi", "Simulasi", "Kualitas & Pipeline"]
page = st.sidebar.radio("Navigasi", HALAMAN, label_visibility="collapsed")
st.sidebar.markdown("---")
st.sidebar.caption(
    "Sumber: DJPK Kemenkeu (realisasi APBD) & BPS Jawa Timur. Hasil model bersifat eksploratif, "
    "bukan jaminan kausal."
)

if not data.ready():
    st.markdown("## Data belum tersedia")
    st.info("Jalankan pipeline terlebih dahulu: `python -m src.pipeline run` (atau trigger DAG di Airflow).")
    st.stop()

df = data.analitik()
last = int(df["tahun"].max())
cl = data.clusters()
met = data.metrics()
dq = data.dq_results()
rf_all = met[(met["model"] == "rf_klaster") & (met["klaster"] == "semua")].iloc[0]
base_all = met[(met["model"] == "baseline_rata2") & (met["klaster"] == "semua")].iloc[0]


# ------------------------------------------------------------------------------------------ Beranda
if page == "Beranda":
    gc.hero(
        [
            {"label": "Kab/kota dianalisis", "value": df["nama_pemda"].nunique(), "note": "Provinsi Jawa Timur"},
            {"label": "Observasi pemda-tahun", "value": len(df), "note": f"{df['tahun'].min()}–{last}"},
            {
                "label": "Aturan DQ lulus",
                "value": dq.get("passed", 0),
                "suffix": f"/{dq.get('total', 0)}",
                "note": "gerbang kualitas data",
            },
            {"label": "R² model (uji tahun)", "value": float(rf_all["r2"]), "dec": 2, "note": "leave-one-year-out"},
        ],
        "Rekomendasi Alokasi Anggaran Daerah Jawa Timur",
        "Pipeline end-to-end dari realisasi APBD DJPK dan indikator BPS menjadi gudang data DuckDB, klaster daerah "
        "(K-Means) dan model Random Forest per klaster untuk menguji hubungan komposisi belanja dengan perbaikan IPM.",
    )
    st.write("")
    ipm0 = df[df["tahun"] == df["tahun"].min()]["ipm"].mean()
    ipm1 = df[df["tahun"] == last]["ipm"].mean()
    peg = df[df["tahun"] == last].groupby("cluster_label")["rasio_pegawai_pct"].mean()
    c1, c2, c3 = st.columns(3)
    c1.markdown(
        card(
            "Temuan 1",
            f"IPM +{ipm1 - ipm0:.1f} poin",
            f"Rata-rata IPM kab/kota naik dari {ipm0:.1f} ke {ipm1:.1f} "
            f"({(ipm1 - ipm0) / (last - df['tahun'].min()):.2f} poin/tahun).",
        ),
        unsafe_allow_html=True,
    )
    c2.markdown(
        card(
            "Temuan 2",
            f"{peg.max() - peg.min():.1f} pp",
            f"Selisih porsi belanja pegawai antar klaster ({last}): "
            f"{peg.idxmax().split(' - ')[1]} {peg.max():.1f}% vs {peg.idxmin().split(' - ')[1]} {peg.min():.1f}%.",
        ),
        unsafe_allow_html=True,
    )
    c3.markdown(
        card(
            "Temuan 3 · keterbatasan",
            f"R² {rf_all['r2']:.2f}",
            f"Komposisi belanja nyaris tidak menambah daya prediksi "
            f"perubahan IPM tahunan (MAE {rf_all['mae']:.3f} vs baseline {base_all['mae']:.3f}).",
        ),
        unsafe_allow_html=True,
    )
    st.write("")
    a, b = st.columns([1.15, 1])
    trend = df.groupby(["tahun", "cluster_label"], as_index=False)["ipm"].mean()
    a.plotly_chart(
        style(
            px.line(
                trend,
                x="tahun",
                y="ipm",
                color="cluster_label",
                markers=True,
                title="Rata-rata IPM per klaster",
                labels={"ipm": "IPM", "tahun": "", "cluster_label": ""},
            )
        ),
        width="stretch",
    )
    mix = (
        df[df["tahun"] == last].groupby("cluster_label")[FITUR_RASIO].mean().rename(columns=NAMA_KOMPONEN).reset_index()
    )
    mix = mix.melt("cluster_label", var_name="Komponen", value_name="Porsi (%)")
    b.plotly_chart(
        style(
            px.bar(
                mix,
                x="Porsi (%)",
                y="cluster_label",
                color="Komponen",
                orientation="h",
                barmode="stack",
                title=f"Komposisi belanja per klaster ({last})",
                labels={"cluster_label": ""},
            )
        ),
        width="stretch",
    )

# ------------------------------------------------------------------------------------------ Klaster
elif page == "Klaster Daerah":
    st.markdown("## Klaster Daerah")
    st.caption(
        "K-Means pada profil rata-rata 2013–2018: 6 rasio belanja + IPM, kemiskinan, TPT, log PDRB (RobustScaler)."
    )
    cols = st.columns(len(cl))
    for col, (_, r) in zip(cols, cl.iterrows()):
        col.markdown(
            card(
                r["cluster_label"],
                f"{r['n_pemda']} daerah",
                f"IPM rata-rata {r['ipm_rata2']:.1f} · kemiskinan "
                f"{r['kemiskinan_rata2']:.1f}% · PDRB/kapita Rp{r['pdrb_rata2'] / 1000:.0f} juta · {r['ciri']}",
            ),
            unsafe_allow_html=True,
        )
    st.write("")
    snap = df[df["tahun"] == last]
    a, b = st.columns(2)
    fig = px.scatter(
        snap,
        x="pdrb_per_kapita",
        y="ipm",
        color="cluster_label",
        size="belanja_total",
        hover_name="nama_pemda",
        log_x=True,
        title=f"IPM vs PDRB per kapita ({last}) (ukuran = belanja)",
        labels={"pdrb_per_kapita": "PDRB per kapita (ribu Rp, log)", "ipm": "IPM", "cluster_label": ""},
    )
    a.plotly_chart(style(fig, 430), width="stretch")
    tm = px.treemap(
        snap,
        path=["cluster_label", "nama_pemda"],
        values="belanja_total",
        color="ipm",
        color_continuous_scale=["#fb7185", "#fbbf24", "#2dd4bf"],
        title=f"Belanja total ({last}) · warna = IPM",
    )
    tm.update_traces(root_color="rgba(0,0,0,0)")
    b.plotly_chart(style(tm, 430), width="stretch")
    ks = LAKE / "curated" / "kmeans_k_selection.parquet"
    if ks.exists():
        k = pd.read_parquet(ks)
        f2 = go.Figure()
        f2.add_trace(
            go.Scatter(
                x=k["k"], y=k["inertia"], name="Inertia (elbow)", mode="lines+markers", line=dict(color=PALET[1])
            )
        )
        f2.add_trace(
            go.Scatter(
                x=k["k"],
                y=k["silhouette"],
                name="Silhouette",
                mode="lines+markers",
                yaxis="y2",
                line=dict(color=PALET[0]),
            )
        )
        f2.update_layout(
            title="Pemilihan K: elbow + silhouette (K terbaik = silhouette tertinggi)",
            yaxis2=dict(overlaying="y", side="right", gridcolor="rgba(0,0,0,0)"),
            xaxis_title="K",
        )
        st.plotly_chart(style(f2, 300), width="stretch")
    for _, r in cl.iterrows():
        with st.expander(f"{r['cluster_label']} · anggota"):
            st.write(", ".join(sorted(snap[snap["cluster_id"] == r["cluster_id"]]["nama_pemda"])))

# ------------------------------------------------------------------------------------------ Detail
elif page == "Detail Daerah":
    st.markdown("## Detail Daerah")
    nama = st.selectbox("Pilih kab/kota", sorted(df["nama_pemda"].unique()), index=0)
    d = df[df["nama_pemda"] == nama].sort_values("tahun")
    now, prev = d.iloc[-1], d.iloc[-2]
    st.markdown(f'<span class="pill">{now["cluster_label"]}</span>', unsafe_allow_html=True)
    m = st.columns(4)
    m[0].metric(f"IPM {last}", f"{now['ipm']:.2f}", f"{now['ipm'] - prev['ipm']:+.2f}")
    m[1].metric(
        "Kemiskinan",
        f"{now['kemiskinan_pct']:.2f}%",
        f"{now['kemiskinan_pct'] - prev['kemiskinan_pct']:+.2f}",
        delta_color="inverse",
    )
    m[2].metric(
        "Belanja total",
        f"Rp{now['belanja_total']:,.0f} M",
        f"{(now['belanja_total'] / prev['belanja_total'] - 1) * 100:+.1f}%",
    )
    m[3].metric("PDRB/kapita", f"Rp{now['pdrb_per_kapita'] / 1000:,.1f} jt")
    a, b = st.columns(2)
    mix = d.melt("tahun", value_vars=FITUR_RASIO, var_name="Komponen", value_name="Porsi (%)")
    mix["Komponen"] = mix["Komponen"].map(NAMA_KOMPONEN)
    a.plotly_chart(
        style(
            px.area(mix, x="tahun", y="Porsi (%)", color="Komponen", title="Komposisi belanja (% dari belanja total)")
        ),
        width="stretch",
    )
    f2 = go.Figure()
    f2.add_trace(
        go.Scatter(x=d["tahun"], y=d["ipm"], name="IPM", mode="lines+markers", line=dict(color=PALET[0], width=3))
    )
    f2.add_trace(
        go.Scatter(
            x=d["tahun"],
            y=d["kemiskinan_pct"],
            name="Kemiskinan (%)",
            mode="lines+markers",
            yaxis="y2",
            line=dict(color=PALET[3], width=3),
        )
    )
    f2.update_layout(
        title="Capaian sosial-ekonomi", yaxis2=dict(overlaying="y", side="right", gridcolor="rgba(0,0,0,0)")
    )
    b.plotly_chart(style(f2), width="stretch")
    f3 = go.Figure(
        [
            go.Bar(x=d["tahun"], y=d["pendapatan_total"], name="Pendapatan", marker_color=PALET[4]),
            go.Bar(x=d["tahun"], y=d["belanja_total"], name="Belanja", marker_color=PALET[2]),
        ]
    )
    f3.update_layout(barmode="group", title="Pendapatan vs belanja (miliar Rp)")
    st.plotly_chart(style(f3, 320), width="stretch")
    with st.expander("Data tabel"):
        st.dataframe(d.drop(columns=["jenis", "cluster_id"]).round(2), width="stretch", hide_index=True)

# ------------------------------------------------------------------------------------------ Rekomendasi
elif page == "Rekomendasi":
    st.markdown("## Rekomendasi Alokasi")
    rec = data.rekomendasi().sort_values("estimasi_gain_ipm", ascending=False)
    st.markdown(
        f'<div class="warnbox"><b>Baca dengan hati-hati.</b> Model hanya menjelaskan R² = {rf_all["r2"]:.2f} dari variasi perubahan IPM '
        f'(leave-one-year-out); estimasi kenaikan di bawah ini ({rec["estimasi_gain_ipm"].mean():.2f} poin rata-rata) '
        f'setara dengan galat model (MAE {rf_all["mae"]:.2f}). Gunakan sebagai bahan diskusi, bukan keputusan anggaran.</div>',
        unsafe_allow_html=True,
    )
    st.write("")
    nama = st.selectbox(
        "Pilih kab/kota", rec["nama_pemda"].tolist(), index=0, help="Urut dari estimasi kenaikan IPM terbesar"
    )
    r = rec[rec["nama_pemda"] == nama].iloc[0]
    m = st.columns(4)
    m[0].metric("Klaster", r["cluster_label"].split(" - ")[1])
    m[1].metric("Prediksi ΔIPM saat ini", f"{r['pred_delta_saat_ini']:+.3f}")
    m[2].metric("Prediksi ΔIPM rekomendasi", f"{r['pred_delta_rekomendasi']:+.3f}", f"{r['estimasi_gain_ipm']:+.3f}")
    m[3].metric("Kandidat alokasi valid", f"{int(r['kandidat_valid'])}")
    rows = [{"label": NAMA_KOMPONEN[f], "cur": r[f"saat_ini_{f}"], "rec": r[f"rekom_{f}"]} for f in FITUR_RASIO]
    st.write("")
    a, b = st.columns([1.5, 1])
    with a:
        gc.comparison_bars(rows)
    nom = pd.DataFrame(
        {
            "Komponen": [x["label"] for x in rows],
            "Realisasi 2018 (M)": [x["cur"] / 100 * r["belanja_total"] for x in rows],
            "Rekomendasi (M)": [x["rec"] / 100 * r["belanja_total"] for x in rows],
        }
    )
    nom["Selisih (M)"] = nom["Rekomendasi (M)"] - nom["Realisasi 2018 (M)"]
    b.markdown("**Nilai nominal (miliar Rp)** — belanja total dijaga tetap")
    b.dataframe(nom.round(1), hide_index=True, width="stretch")
    top = rec.head(12).iloc[::-1]
    st.plotly_chart(
        style(
            px.bar(
                top,
                x="estimasi_gain_ipm",
                y="nama_pemda",
                orientation="h",
                color="cluster_label",
                title="12 daerah dengan estimasi kenaikan ΔIPM terbesar",
                labels={"estimasi_gain_ipm": "ΔIPM (poin)", "nama_pemda": "", "cluster_label": ""},
            ),
            400,
        ),
        width="stretch",
    )

# ------------------------------------------------------------------------------------------ Simulasi
elif page == "Simulasi":
    st.markdown("## Simulasi What-If")
    st.caption(
        "Ubah porsi belanja (% dari belanja total) dan lihat prediksi ΔIPM dari Random Forest klaster daerah tersebut."
    )
    mdl = data.models()
    nama = st.selectbox("Pilih kab/kota", sorted(df["nama_pemda"].unique()), index=0)
    row = df[(df["nama_pemda"] == nama) & (df["tahun"] == last)].iloc[0]
    cid = int(row["cluster_id"])
    bnd = mdl["bounds"][cid]
    ctx = {
        "ipm_lag1": row["ipm_lag1"],
        "kemiskinan_lag1": row["kemiskinan_lag1"],
        "tpt": row["tpt"],
        "log_pdrb": float(np.log1p(row["pdrb_per_kapita"])),
    }
    cur = {f: float(row[f]) for f in FITUR_RASIO}
    cols = st.columns(3)
    sim = {}
    for i, f in enumerate(FITUR_RASIO):
        lo, hi = bnd[f]
        with cols[i % 3]:
            sim[f] = st.slider(NAMA_KOMPONEN[f], 0.0, max(60.0, hi + 5), float(round(cur[f], 2)), 0.1, key=f"s_{f}")
    reg = mdl["regressors"][cid]
    pred = lambda r_: float(reg.predict(pd.DataFrame([{**r_, **ctx}])[mdl["features"]])[0])  # noqa: E731
    p0, p1 = pred(cur), pred(sim)
    out_of_range = [NAMA_KOMPONEN[f] for f in FITUR_RASIO if not (bnd[f][0] - 1e-9 <= sim[f] <= bnd[f][1] + 1e-9)]
    m = st.columns(4)
    m[0].metric(
        "Total 6 komponen", f"{sum(sim.values()):.1f}%", f"{sum(sim.values()) - sum(cur.values()):+.1f} pp vs saat ini"
    )
    m[1].metric("Prediksi ΔIPM (saat ini)", f"{p0:+.3f}")
    m[2].metric("Prediksi ΔIPM (simulasi)", f"{p1:+.3f}", f"{p1 - p0:+.3f}")
    m[3].metric("Prediksi IPM tahun berikutnya", f"{row['ipm'] + p1:.2f}", f"{p1 - p0:+.3f}")
    if out_of_range:
        st.markdown(
            f'<div class="warnbox">Di luar rentang historis klaster (P10–P90): <b>{", ".join(out_of_range)}</b>. '
            "Random Forest tidak mengekstrapolasi; prediksi pada area ini kurang dapat dipercaya.</div>",
            unsafe_allow_html=True,
        )
    imp = data.importance()
    imp = imp[imp["klaster"] == cid].sort_values("importance")
    st.plotly_chart(
        style(
            px.bar(
                imp,
                x="importance",
                y="fitur",
                orientation="h",
                title="Fitur terpenting model klaster ini",
                labels={"fitur": "", "importance": "Importance"},
            ),
            330,
        ),
        width="stretch",
    )

# ------------------------------------------------------------------------------------------ Kualitas
else:
    st.markdown("## Kualitas Data & Pipeline")
    runs = data.jsonl("pipeline_runs.jsonl")
    status = {}
    if not runs.empty:
        lastrun = runs[runs["run_id"] == runs["run_id"].iloc[-1]]
        status = {r["task"]: {"status": r["status"], "seconds": r["seconds"]} for _, r in lastrun.iterrows()}
        st.caption(f"Run terakhir: `{runs['run_id'].iloc[-1]}` · {len(lastrun)} task")
    gc.pipeline_flow(status)
    a, b = st.columns(2)
    with a:
        st.markdown("#### Aturan data quality (SQL pada warehouse)")
        v = pd.DataFrame(dq.get("violations", {}).items(), columns=["Aturan", "Pelanggaran"])
        v["Status"] = np.where(v["Pelanggaran"] == 0, "✅ lulus", "❌ gagal")
        st.dataframe(v, hide_index=True, width="stretch", height=330)
    with b:
        st.markdown("#### Karantina (baris/nilai bermasalah)")
        qdf = data.quarantine()
        if qdf.empty:
            st.success(
                "Tidak ada baris dikarantina pada run terakhir. Skenario kegagalan: `python scripts/demo_failure.py`."
            )
        else:
            st.dataframe(qdf, hide_index=True, width="stretch")
        al = data.jsonl("alerts.jsonl")
        st.markdown("#### Alert kegagalan")
        st.dataframe(
            (
                al.tail(8)[["ts", "task", "error_type", "message"]]
                if not al.empty
                else pd.DataFrame({"info": ["belum ada alert"]})
            ),
            hide_index=True,
            width="stretch",
        )
    if not runs.empty:
        rr = runs[runs["status"] == "success"].groupby("task", as_index=False)["seconds"].mean()
        st.plotly_chart(
            style(
                px.bar(
                    rr,
                    x="task",
                    y="seconds",
                    title="Durasi rata-rata per task (detik)",
                    labels={"task": "", "seconds": "detik"},
                ),
                280,
            ),
            width="stretch",
        )
    st.markdown("#### Evaluasi model (leave-one-year-out, target ΔIPM)")
    t = met.copy()
    t["model"] = t["model"].map(
        {
            "rf_klaster": "RF per klaster (rasio belanja + konteks)",
            "rf_tanpa_belanja": "RF tanpa rasio belanja (ablasi)",
            "baseline_rata2": "Baseline rata-rata klaster",
        }
    )
    st.dataframe(t.round(3), hide_index=True, width="stretch")
    st.caption(
        "RF dengan rasio belanja tidak lebih baik daripada RF tanpa rasio belanja → komposisi belanja tidak menambah informasi prediktif pada data ini."
    )
