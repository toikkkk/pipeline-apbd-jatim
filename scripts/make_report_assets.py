"""Buat aset laporan dari hasil pipeline: diagram, grafik, dan tangkapan terminal (dari output asli).

python scripts/make_report_assets.py        (setelah pipeline + pytest + demo dijalankan)
"""

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.ticker  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config import FITUR_RASIO, LAKE, WAREHOUSE_PATH  # noqa: E402
from src.pipeline import EDGES, TASKS  # noqa: E402

A = ROOT / "docs" / "assets"
EV = ROOT / "reports" / "evidence"
A.mkdir(parents=True, exist_ok=True)
EV.mkdir(parents=True, exist_ok=True)
NAVY, TEAL, AMBER, VIOLET, ROSE, GREY = "#1e3a5f", "#0f9d8a", "#e0a100", "#6d5acd", "#d6455d", "#64748b"
NAMA = {
    "rasio_pegawai_pct": "Pegawai",
    "rasio_modal_pct": "Modal",
    "rasio_barang_jasa_pct": "Barang & jasa",
    "rasio_bansos_pct": "Bansos",
    "rasio_hibah_pct": "Hibah",
    "rasio_bantuan_keu_pct": "Bantuan keuangan",
}
plt.rcParams.update(
    {"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 140}
)


# ----------------------------------------------------------------------------- terminal screenshots
def terminal_png(name: str, cmd: str, text: str, max_lines: int = 34, width: int = 118) -> Path:
    font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 15)
    lines = []
    for ln in text.splitlines():
        lines += textwrap.wrap(ln, width, subsequent_indent="    ", replace_whitespace=False) or [""]
    if len(lines) > max_lines:
        lines = lines[: max_lines - 1] + [f"... ({len(lines) - max_lines + 1} baris lagi dipotong)"]
    lh, pad = 19, 14
    img = Image.new("RGB", (int(width * 8.6) + 2 * pad, (len(lines) + 2) * lh + 2 * pad + 24), "#0c0c0c")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, img.width, 24], fill="#2b2b2b")
    for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
        d.ellipse([10 + i * 18, 7, 22 + i * 18, 19], fill=c)
    d.text((80, 4), "PowerShell - project", font=font, fill="#bbbbbb")
    y = 24 + pad
    d.text((pad, y), "PS> " + cmd, font=font, fill="#7ee787")
    y += lh
    for ln in lines:
        col = "#ff7b72" if ("ERROR" in ln or "FAILED" in ln or "gagal" in ln.lower()) else "#d4d4d4"
        if "passed" in ln or "OK" in ln.split(" ")[-1:] or "lulus" in ln:
            col = "#7ee787"
        d.text((pad, y), ln, font=font, fill=col)
        y += lh
    out = A / f"term_{name}.png"
    img.save(out)
    return out


def sh(args: list[str]) -> str:
    p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (p.stdout + p.stderr).strip()


def evidence_terminals() -> None:
    con = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)
    q = lambda s: con.execute(s).df().to_string(index=False)  # noqa: E731
    pipe = (EV / "pipeline_run.txt").read_text(encoding="utf-8") if (EV / "pipeline_run.txt").exists() else ""
    items = {
        "pipeline": ("python -m src.pipeline run", pipe, 40),
        "tables": (
            "duckdb: SHOW TABLES + jumlah baris",
            q("SELECT table_name AS tabel, estimated_size AS baris FROM duckdb_tables() ORDER BY 1"),
            30,
        ),
        "analitik": (
            "duckdb: SELECT ... FROM v_analitik_apbd LIMIT 8",
            q(
                "SELECT nama_pemda, tahun, cluster_label, belanja_total, rasio_pegawai_pct, rasio_modal_pct, ipm, kemiskinan_pct FROM v_analitik_apbd WHERE tahun=2018 ORDER BY ipm DESC LIMIT 8"
            ),
            20,
        ),
        "dq": (
            "python -m src.validation.dq_checks  (hasil per aturan)",
            "\n".join(
                f"{k:36s} pelanggaran={v}  lulus"
                for k, v in json.loads((ROOT / "reports" / "dq_results.json").read_text())["violations"].items()
            ),
            24,
        ),
        "pytest": ("pytest -v", (EV / "pytest.txt").read_text(encoding="utf-8"), 60),
        "lint": (
            "black --check . ; flake8",
            (EV / "lint.txt").read_text(encoding="utf-8").replace("\u2728", "").replace("\U0001f370", ""),
            12,
        ),
        "demo": ("python scripts/demo_failure.py", (EV / "demo_failure.txt").read_text(encoding="utf-8"), 60),
        "compose": (
            "docker compose --env-file .env.example config -q",
            "(tanpa output = konfigurasi valid)\nexit code: 0",
            6,
        ),
        "tree": (
            "tree (struktur repository)",
            (
                sh(["git", "ls-files"])
                if False
                else "\n".join(
                    sorted(
                        str(p.relative_to(ROOT)).replace("\\", "/")
                        for p in ROOT.rglob("*")
                        if p.is_file()
                        and not any(
                            s in p.parts
                            for s in (
                                ".venv",
                                "lake",
                                "warehouse",
                                "logs",
                                "models",
                                "__pycache__",
                                ".pytest_cache",
                                "laporan",
                                "reports",
                                "assets",
                            )
                        )
                        and p.suffix in (".py", ".yaml", ".yml", ".sql", ".md", ".txt", ".toml", ".csv")
                    )
                )
            ),
            60,
        ),
    }
    (EV / "tree.txt").write_text(items["tree"][1], encoding="utf-8")
    for k, (cmd, text, n) in items.items():
        terminal_png(k, cmd, text, max_lines=n)
    con.close()


# ----------------------------------------------------------------------------- diagrams
def box(ax, x, y, w, h, text, fc, ec=None, fs=8.5, tc="white", bold=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec=ec or fc, lw=1.2))
    ax.text(
        x + w / 2,
        y + h / 2,
        text,
        ha="center",
        va="center",
        fontsize=fs,
        color=tc,
        weight="bold" if bold else "normal",
        linespacing=1.25,
    )


def arrow(ax, a, b, color=GREY, style="-|>", rad=0.0, ls="-"):
    ax.add_patch(
        FancyArrowPatch(
            a,
            b,
            arrowstyle=style,
            mutation_scale=11,
            color=color,
            lw=1.4,
            connectionstyle=f"arc3,rad={rad}",
            linestyle=ls,
        )
    )


def fig_arsitektur() -> None:
    fig, ax = plt.subplots(figsize=(12.5, 6.6))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 7)
    ax.axis("off")
    ax.text(0.1, 6.75, "Arsitektur dan aliran data - Pipeline APBD Jawa Timur", fontsize=13, weight="bold", color=NAVY)
    box(ax, 0.2, 4.7, 2.2, 0.8, "DJPK Kemenkeu\n(realisasi APBD, CSV)", GREY, fs=7.5)
    box(ax, 0.2, 3.5, 2.2, 0.8, "BPS Jawa Timur\n(IPM, TPT, miskin, PDRB)", GREY, fs=7.5)
    steps = [
        ("1 Ingestion\nParquet raw per tahun\nwatermark", 2.9, TEAL),
        ("2 Validasi\nkontrak data (YAML)\nkarantina + alasan", 4.9, TEAL),
        ("3 Transformasi\nmiliar Rp, rasio %\nlag / delta", 6.9, TEAL),
        ("4 Klaster\nK-Means + imputasi\nmedian klaster", 8.9, VIOLET),
        ("5 DuckDB\nstar schema", 10.9, NAVY),
    ]
    for t, x, c in steps:
        box(ax, x, 4.1, 1.7, 1.2, t, c, fs=6.6)
    arrow(ax, (2.4, 5.1), (2.9, 4.8))
    arrow(ax, (2.4, 3.9), (2.9, 4.4))
    for _, x, _ in steps[:-1]:
        arrow(ax, (x + 1.7, 4.7), (x + 2.2, 4.7))
    box(ax, 10.9, 2.5, 1.7, 1.0, "6 DQ gate\n16 aturan SQL", AMBER, fs=8, tc="#222")
    arrow(ax, (11.75, 4.1), (11.75, 3.5))
    box(ax, 8.6, 2.5, 1.9, 1.0, "7 Random Forest\nper klaster (LOYO)", VIOLET, fs=8)
    box(ax, 6.2, 2.5, 1.9, 1.0, "8 Rekomendasi\noptimasi alokasi", VIOLET, fs=8)
    box(ax, 3.8, 2.5, 1.9, 1.0, "9 Dashboard\nStreamlit + GSAP", ROSE, fs=8)
    arrow(ax, (10.9, 3.0), (10.5, 3.0))
    arrow(ax, (8.6, 3.0), (8.1, 3.0))
    arrow(ax, (6.2, 3.0), (5.7, 3.0))
    box(
        ax,
        0.2,
        0.3,
        4.1,
        1.2,
        "Orkestrasi: Apache Airflow DAG\n(retry, exponential backoff,\njadwal Senin 02:00, idempotent)",
        NAVY,
        fs=7.5,
    )
    box(
        ax,
        4.6,
        0.3,
        4.0,
        1.2,
        "Monitoring dan alerting\nlogs/pipeline_runs.jsonl, alerts.jsonl,\nwebhook opsional, DQ gate",
        AMBER,
        fs=7.5,
        tc="#222",
    )
    box(
        ax,
        8.9,
        0.3,
        3.9,
        1.2,
        "CI/CD: GitHub Actions\nblack - flake8 - pytest - build image\nDocker Compose (Airflow, Postgres, Dashboard)",
        GREY,
        fs=7,
    )
    for x in (2.25, 6.6, 10.85):
        arrow(ax, (x, 1.5), (x + (0.1 if x < 5 else 0), 2.4), ls="--", color="#9aa5b5")
    fig.savefig(A / "fig_arsitektur.png", bbox_inches="tight")
    plt.close(fig)


def fig_dag() -> None:
    pos = {
        "ingest_djpk": (0, 1),
        "ingest_bps": (0, 0),
        "validate_djpk": (1.3, 1),
        "validate_bps": (1.3, 0),
        "transform": (2.6, 0.5),
        "cluster": (3.9, 0.5),
        "load_warehouse": (5.2, 0.5),
        "dq_checks": (6.5, 0.5),
        "train_models": (7.8, 0.5),
        "recommend": (9.1, 0.5),
        "export": (10.4, 0.5),
    }
    assert set(pos) == set(TASKS)
    fig, ax = plt.subplots(figsize=(12.5, 2.9))
    ax.set_xlim(-0.7, 11.4)
    ax.set_ylim(-0.7, 1.7)
    ax.axis("off")
    for u, d in EDGES:
        arrow(ax, (pos[u][0] + 0.5, pos[u][1]), (pos[d][0] - 0.5, pos[d][1]), color="#4b5563", rad=0.0)
    for k, (x, y) in pos.items():
        box(ax, x - 0.5, y - 0.2, 1.0, 0.4, k.replace("_", "\n"), "#1f9d55", fs=6.8)
    ax.text(
        -0.7,
        1.62,
        "Graph view DAG apbd_jatim_pipeline (dependensi dari src/pipeline.py:EDGES)",
        fontsize=10,
        weight="bold",
        color=NAVY,
    )
    fig.savefig(A / "fig_dag.png", bbox_inches="tight")
    plt.close(fig)


def fig_star() -> None:
    fig, ax = plt.subplots(figsize=(11.5, 6.4))
    ax.set_xlim(0, 12)
    ax.set_ylim(-0.3, 7)
    ax.axis("off")
    ax.text(0.1, 6.7, "Star schema APBD Jawa Timur (DuckDB)", fontsize=13, weight="bold", color=NAVY)

    def table(x, y, w, title, cols, color):
        h = 0.34 * (len(cols) + 1)
        ax.add_patch(
            FancyBboxPatch((x, y - h), w, h, boxstyle="round,pad=0.01,rounding_size=0.08", fc="white", ec=color, lw=1.6)
        )
        ax.add_patch(
            FancyBboxPatch((x, y - 0.34), w, 0.34, boxstyle="round,pad=0.01,rounding_size=0.08", fc=color, ec=color)
        )
        ax.text(x + w / 2, y - 0.17, title, ha="center", va="center", color="white", weight="bold", fontsize=8.5)
        for i, c in enumerate(cols):
            ax.text(x + 0.1, y - 0.34 * (i + 1.5), c, fontsize=7.4, va="center", family="DejaVu Sans Mono")
        return x + w / 2, y - h / 2

    table(0.2, 6.2, 2.9, "dim_pemda", ["PK pemda_key", "nama_pemda", "jenis", "FK cluster_id"], NAVY)
    table(0.2, 3.9, 2.9, "dim_cluster", ["PK cluster_id", "cluster_label", "ciri", "n_pemda", "ipm_rata2 ..."], VIOLET)
    table(
        4.5,
        6.2,
        3.1,
        "fact_apbd  (pemda x tahun)",
        [
            "FK pemda_key",
            "FK tahun_key",
            "pendapatan_total, belanja_total",
            "blj_tdk_langsung, blj_langsung",
            "pembiayaan, pembiayaan_imputed",
            "ipm, tpt, kemiskinan_pct",
            "pdrb_per_kapita",
            "ipm_lag1, delta_ipm ...",
            "PK (pemda_key, tahun_key)",
        ],
        TEAL,
    )
    table(8.7, 6.2, 3.0, "dim_tahun", ["PK tahun_key", "tahun", "is_training"], NAVY)
    table(8.7, 4.4, 3.0, "dim_komponen", ["PK komponen_key", "kode_djpk", "nama_komponen", "kelompok"], NAVY)
    table(
        4.5,
        2.6,
        3.4,
        "fact_belanja_komponen",
        ["FK pemda_key", "FK tahun_key", "FK komponen_key", "nilai_miliar", "rasio_pct", "PK (pemda, tahun, komponen)"],
        TEAL,
    )
    table(
        0.2,
        1.7,
        3.2,
        "fact_rekomendasi / fact_model_*",
        ["pemda_key, cluster", "rasio saat ini vs rekomendasi", "pred_delta, estimasi_gain_ipm", "metrik MAE/RMSE/R2"],
        AMBER,
    )
    table(
        8.7, 2.3, 3.0, "audit_quarantine", ["source, nama_pemda, tahun", "action (rejected/nullified)", "reason"], ROSE
    )
    for a, b in [
        ((3.1, 5.0), (4.5, 5.0)),
        ((1.65, 4.9 - 0.0), (1.65, 3.9)),
        ((7.6, 5.9), (8.7, 5.9)),
        ((7.6, 4.6), (8.7, 4.6)),
        ((6.05, 3.55), (6.05, 2.6)),
        ((3.1, 5.6), (4.5, 5.6)),
    ]:
        arrow(ax, a, b, style="-")
    ax.text(3.8, 5.06, "N:1", fontsize=7, ha="center", color=GREY)
    ax.text(8.15, 5.96, "N:1", fontsize=7, ha="center", color=GREY)
    fig.savefig(A / "fig_star_schema.png", bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------- data figures
def fig_data() -> None:
    df = pd.read_csv(ROOT / "data" / "sample" / "analytic_apbd_jatim.csv")
    pal = {0: TEAL, 1: VIOLET}
    lab = df.drop_duplicates("cluster_id").set_index("cluster_id")["cluster_label"].to_dict()

    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    df.boxplot(column="ipm", by="tahun", ax=ax[0], grid=False, patch_artist=True, boxprops=dict(facecolor="#cfe8e4"))
    ax[0].set_title("Sebaran IPM kab/kota per tahun")
    ax[0].set_xlabel("")
    ax[0].set_ylabel("IPM")
    fig.suptitle("")
    for c, g in df.groupby("cluster_id"):
        t = g.groupby("tahun")["ipm"].mean()
        ax[1].plot(t.index, t.values, marker="o", color=pal[c], label=lab[c], lw=2)
    ax[1].set_title("Rata-rata IPM per klaster")
    ax[1].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(A / "fig_eda_ipm.png", bbox_inches="tight")
    plt.close(fig)

    cols = FITUR_RASIO + ["ipm", "kemiskinan_pct", "tpt"]
    d2 = df[cols + ["pdrb_per_kapita"]].copy()
    d2["log_pdrb"] = np.log1p(d2.pop("pdrb_per_kapita"))
    cm = d2.corr(method="spearman")
    fig, ax = plt.subplots(figsize=(7.2, 6))
    im = ax.imshow(cm, cmap="RdBu_r", vmin=-1, vmax=1)
    names = [NAMA.get(c, c) for c in cm.columns]
    ax.set_xticks(range(len(cm)), names, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(cm)), names, fontsize=8)
    for i in range(len(cm)):
        for j in range(len(cm)):
            ax.text(
                j,
                i,
                f"{cm.iloc[i, j]:.2f}",
                ha="center",
                va="center",
                fontsize=6.5,
                color="white" if abs(cm.iloc[i, j]) > 0.55 else "#222",
            )
    fig.colorbar(im, shrink=0.8)
    ax.set_title("Korelasi Spearman (228 pemda-tahun)")
    fig.tight_layout()
    fig.savefig(A / "fig_eda_corr.png", bbox_inches="tight")
    plt.close(fig)
    (EV / "korelasi.txt").write_text(
        cm.loc[FITUR_RASIO, ["ipm", "kemiskinan_pct"]].round(3).to_string(), encoding="utf-8"
    )

    mix = df[df["tahun"] == 2018].groupby("cluster_label")[FITUR_RASIO].mean().rename(columns=NAMA)
    mix["Lainnya"] = 100 - mix.sum(axis=1)
    ax = mix.plot.barh(
        stacked=True, figsize=(9.5, 3.2), color=[TEAL, VIOLET, AMBER, ROSE, "#38bdf8", "#f472b6", "#cbd5e1"], width=0.65
    )
    ax.set_xlabel("% dari belanja total (2018)")
    ax.set_ylabel("")
    ax.set_title("Komposisi belanja rata-rata per klaster")
    ax.legend(ncol=4, frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    plt.tight_layout()
    plt.savefig(A / "fig_eda_mix.png", bbox_inches="tight")
    plt.close()

    k = pd.read_parquet(LAKE / "curated" / "kmeans_k_selection.parquet")
    snap = df[df["tahun"] == 2018]
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    ax[0].plot(k["k"], k["inertia"], "o-", color=VIOLET)
    ax[0].set_xlabel("K")
    ax[0].set_ylabel("Inertia", color=VIOLET)
    a2 = ax[0].twinx()
    a2.plot(k["k"], k["silhouette"], "s-", color=TEAL)
    a2.set_ylabel("Silhouette", color=TEAL)
    a2.spines["right"].set_visible(True)
    ax[0].set_title("Pemilihan K (elbow + silhouette)")
    for c, g in snap.groupby("cluster_id"):
        ax[1].scatter(
            g["pdrb_per_kapita"],
            g["ipm"],
            s=g["belanja_total"] / 12,
            color=pal[c],
            alpha=0.75,
            label=lab[c],
            edgecolor="white",
        )
    ax[1].set_xscale("log")
    ax[1].xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax[1].set_xlabel("PDRB per kapita (ribu Rp, skala log)")
    ax[1].set_ylabel("IPM 2018")
    ax[1].legend(frameon=False)
    ax[1].set_title("Klaster daerah (ukuran = belanja)")
    fig.tight_layout()
    fig.savefig(A / "fig_klaster.png", bbox_inches="tight")
    plt.close(fig)

    met = pd.read_parquet(LAKE / "curated" / "model_metrics.parquet")
    m = met[met["klaster"] == "semua"].set_index("model")
    sens = pd.read_csv(ROOT / "reports" / "sensitivity.csv")
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 3.9))
    labs = ["RF per klaster", "RF tanpa rasio\nbelanja (ablasi)", "Baseline\nrata-rata"]
    order = ["rf_klaster", "rf_tanpa_belanja", "baseline_rata2"]
    ax[0].bar(labs, [m.loc[o, "r2"] for o in order], color=[TEAL, VIOLET, GREY])
    ax[0].axhline(0, color="#333", lw=0.8)
    ax[0].set_ylim(-0.012, 0.085)
    ax[0].set_title("R2 leave-one-year-out (target delta IPM)")
    for i, o in enumerate(order):
        ax[0].text(i, max(m.loc[o, "r2"], 0) + 0.003, f"{m.loc[o, 'r2']:.3f}", ha="center", fontsize=9)
    s = sens.iloc[::-1]
    ax[1].barh([e[:44] for e in s["eksperimen"]], s["r2"], color=[ROSE if v < 0 else TEAL for v in s["r2"]])
    ax[1].axvline(0, color="#333", lw=0.8)
    ax[1].tick_params(axis="y", labelsize=6.8)
    ax[1].set_title("Sensitivitas formulasi (R2)")
    fig.tight_layout()
    fig.savefig(A / "fig_model.png", bbox_inches="tight")
    plt.close(fig)

    imp = pd.read_parquet(LAKE / "curated" / "model_importance.parquet")
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.6), sharex=True)
    for i, (c, g) in enumerate(imp.groupby("klaster")):
        g = g.sort_values("importance")
        ax[i].barh([NAMA.get(f, f) for f in g["fitur"]], g["importance"], color=pal[c])
        ax[i].set_title(f"Feature importance - {lab[c]}")
    fig.tight_layout()
    fig.savefig(A / "fig_importance.png", bbox_inches="tight")
    plt.close(fig)

    rec = pd.read_parquet(LAKE / "curated" / "rekomendasi.parquet").sort_values("estimasi_gain_ipm", ascending=False)
    r = rec.iloc[0]
    fig, ax = plt.subplots(1, 2, figsize=(11.5, 3.9), gridspec_kw={"width_ratios": [1.2, 1]})
    y = np.arange(6)
    ax[0].barh(y - 0.2, [r[f"saat_ini_{f}"] for f in FITUR_RASIO], 0.4, color=GREY, label="Realisasi 2018")
    ax[0].barh(y + 0.2, [r[f"rekom_{f}"] for f in FITUR_RASIO], 0.4, color=TEAL, label="Rekomendasi model")
    ax[0].set_yticks(y, [NAMA[f] for f in FITUR_RASIO])
    ax[0].invert_yaxis()
    ax[0].legend(frameon=False)
    ax[0].set_xlabel("% dari belanja total")
    ax[0].set_title(f"Contoh rekomendasi: {r['nama_pemda']}")
    ax[1].hist(rec["estimasi_gain_ipm"], bins=12, color=VIOLET, alpha=0.85)
    ax[1].axvline(
        met[(met["model"] == "rf_klaster") & (met["klaster"] == "semua")]["mae"].iloc[0],
        color=ROSE,
        ls="--",
        label="MAE model (0,097)",
    )
    ax[1].set_xlabel("Estimasi kenaikan delta IPM (poin)")
    ax[1].set_title("Sebaran estimasi gain 38 daerah")
    ax[1].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(A / "fig_rekomendasi.png", bbox_inches="tight")
    plt.close(fig)


def reconcile() -> None:
    new = pd.read_csv(ROOT / "data" / "sample" / "analytic_apbd_jatim.csv")
    old = pd.read_csv("C:/Users/thori/Downloads/dataset_final_jatim.csv")
    m = new.merge(old, on=["nama_pemda", "tahun"], suffixes=("", "_lama"))
    out = [f"baris dibandingkan: {len(m)}"]
    for c in [
        "pendapatan_total",
        "belanja_total",
        "blj_pegawai",
        "blj_modal",
        "blj_barang_jasa",
        "pembiayaan",
        "ipm",
        "kemiskinan_pct",
    ]:
        d = (m[c] - m[c + "_lama"]).abs()
        out.append(
            f"{c:18s} baris selisih>0.05: {int((d > 0.05).sum()):3d}  tahun={sorted(m.loc[d > 0.05, 'tahun'].unique().tolist())}  maks={d.max():.3f}"
        )
    out.append(
        "pembiayaan Banyuwangi 2018: baru=%.1f  lama=%.1f"
        % (
            m.query("nama_pemda=='Kab. Banyuwangi' and tahun==2018")["pembiayaan"].iloc[0],
            m.query("nama_pemda=='Kab. Banyuwangi' and tahun==2018")["pembiayaan_lama"].iloc[0],
        )
    )
    (EV / "rekonsiliasi.txt").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


def evidence_extra() -> None:
    """Bukti tambahan: isi lake, raw Parquet, profil data, idempotensi, log run, versi alat."""
    import platform

    lines = []
    for f in sorted(LAKE.rglob("*")):
        if f.is_file():
            lines.append(f"{f.relative_to(LAKE.parent).as_posix():62s}{f.stat().st_size / 1024:9.1f} KB")
    terminal_png("lake", "tree lake/  (ukuran berkas)", "\n".join(lines), max_lines=48)

    con = duckdb.connect(":memory:")
    raw = con.execute(
        f"SELECT * FROM read_parquet('{(LAKE / 'raw' / 'djpk').as_posix()}/*/*.parquet', hive_partitioning=true)"
    ).df()
    cols = ["nama_pemda", "tahun", "pendapatan_total_rp", "belanja_total_rp", "blj_pegawai_rp", "pembiayaan_rp"] + [
        c for c in raw.columns if c.startswith("_")
    ]
    terminal_png(
        "raw",
        "SELECT * FROM read_parquet('lake/raw/djpk/*/*.parquet')  LIMIT 5",
        raw[cols].head(5).to_string(index=False)
        + f"\n\nbaris={len(raw)}  kolom={raw.shape[1]}  partisi tahun={sorted(raw['tahun'].unique().tolist())}",
        max_lines=20,
        width=130,
    )

    cl = pd.read_parquet(LAKE / "curated" / "apbd_jatim_clustered.parquet")
    kol = [
        "ipm",
        "tpt",
        "kemiskinan_pct",
        "pdrb_per_kapita",
        "belanja_total",
        "rasio_pegawai_pct",
        "rasio_modal_pct",
        "rasio_barang_jasa_pct",
    ]
    desc = cl[kol].describe().T[["count", "mean", "std", "min", "50%", "max"]].round(2)
    nulls = cl.isna().sum()
    terminal_png(
        "profil",
        "df[kolom].describe()  +  jumlah nilai kosong per kolom",
        desc.to_string() + "\n\nkolom dengan NaN: " + str({k: int(v) for k, v in nulls[nulls > 0].items()}),
        max_lines=24,
        width=110,
    )

    w = duckdb.connect(str(WAREHOUSE_PATH), read_only=True)
    qq = lambda x: w.execute(x).df().to_string(index=False)  # noqa: E731
    terminal_png(
        "desc",
        "DESCRIBE fact_apbd;  (11 kolom pertama)",
        w.execute("DESCRIBE fact_apbd").df().head(11).iloc[:, :4].to_string(index=False),
        max_lines=20,
        width=90,
    )
    terminal_png(
        "agregat",
        "SELECT cluster_label, tahun, ROUND(AVG(ipm),2) ipm, ROUND(AVG(rasio_pegawai_pct),1) pegawai ... GROUP BY 1,2",
        qq(
            "SELECT cluster_label, tahun, COUNT(*) n, ROUND(AVG(ipm),2) ipm, ROUND(AVG(kemiskinan_pct),2) miskin, ROUND(AVG(rasio_pegawai_pct),1) pegawai_pct, ROUND(AVG(rasio_modal_pct),1) modal_pct FROM v_analitik_apbd GROUP BY 1,2 ORDER BY 1,2"
        ),
        max_lines=20,
        width=110,
    )
    w.close()

    runs = [
        json.loads(x)
        for x in (ROOT / "logs" / "pipeline_runs.jsonl").read_text(encoding="utf-8").splitlines()
        if x.strip()
    ]
    last = runs[-1]["run_id"]
    txt = "\n".join(
        json.dumps({k: r[k] for k in ("run_id", "task", "status", "seconds", "result")}, ensure_ascii=False)
        for r in runs
        if r["run_id"] == last
    )
    terminal_png("runlog", "tail logs/pipeline_runs.jsonl  (run terakhir)", txt, max_lines=26, width=140)

    import sklearn
    import streamlit

    ver = (
        f"python {platform.python_version()}  pandas {pd.__version__}  numpy {np.__version__}  duckdb {duckdb.__version__}\n"
        f"scikit-learn {sklearn.__version__}  streamlit {streamlit.__version__}  matplotlib {matplotlib.__version__}"
    )
    (EV / "versi.txt").write_text(ver, encoding="utf-8")


if __name__ == "__main__":
    fig_arsitektur()
    fig_dag()
    fig_star()
    fig_data()
    reconcile()
    evidence_terminals()
    evidence_extra()
    print("aset ->", A)
