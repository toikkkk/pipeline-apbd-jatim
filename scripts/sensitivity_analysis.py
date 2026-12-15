"""Analisis sensitivitas formulasi model (leave-one-year-out). Menjawab: apakah komposisi belanja
menambah daya prediksi perubahan IPM/kemiskinan? Hasil -> reports/sensitivity.csv

    python scripts/sensitivity_analysis.py        (setelah pipeline dijalankan)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import FITUR_RASIO, REPORT_DIR, lake  # noqa: E402
from src.modeling.regression import RF_PARAMS  # noqa: E402

CTX = ["ipm_lag1", "kemiskinan_lag1", "tpt", "log_pdrb"]


def loyo(d: pd.DataFrame, feats: list[str], target: str, per_cluster: bool = True) -> tuple[float, float, float]:
    pred, base = pd.Series(index=d.index, dtype=float), pd.Series(index=d.index, dtype=float)
    for y in sorted(d["tahun"].unique()):
        tr, te = d[d["tahun"] != y], d[d["tahun"] == y]
        groups = (
            [(tr[tr["cluster"] == c], te[te["cluster"] == c]) for c in d["cluster"].unique()]
            if per_cluster
            else [(tr, te)]
        )
        for a, b in groups:
            m = RandomForestRegressor(**RF_PARAMS).fit(a[feats], a[target])
            pred[b.index], base[b.index] = m.predict(b[feats]), a[target].mean()
    y = d[target]
    return r2_score(y, pred), mean_absolute_error(y, pred), r2_score(y, base)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # konsol Windows (cp1252) tidak memuat simbol Δ
    df = pd.read_parquet(lake("curated") / "apbd_jatim_clustered.parquet").sort_values(["nama_pemda", "tahun"])
    df["log_pdrb"] = np.log1p(df["pdrb_per_kapita"])
    g = df.groupby("nama_pemda")
    for f in FITUR_RASIO:
        df[f + "_L1"] = g[f].shift(1)
    df["delta_ipm_L1"] = g["delta_ipm"].shift(1)
    rl = [f + "_L1" for f in FITUR_RASIO]
    d14 = df[df["tahun"] >= 2014].dropna(subset=CTX + ["delta_ipm"])
    d15 = df[df["tahun"] >= 2015].dropna(subset=CTX + rl + ["delta_ipm", "delta_ipm_L1"])
    dk = d14.dropna(subset=["delta_kemiskinan"])
    exps = [
        ("A  ΔIPM ~ rasio(t) + konteks [model utama]", d14, FITUR_RASIO + CTX, "delta_ipm", True),
        ("A0 ΔIPM ~ konteks saja (tanpa rasio)", d14, CTX, "delta_ipm", True),
        ("B  ΔIPM ~ rasio(t-1) + konteks [efek tertunda]", d15, rl + CTX, "delta_ipm", True),
        ("B0 ΔIPM ~ konteks saja (2015+)", d15, CTX, "delta_ipm", True),
        ("C  ΔIPM ~ rasio(t-1) + konteks + ΔIPM(t-1)", d15, rl + CTX + ["delta_ipm_L1"], "delta_ipm", True),
        ("C0 ΔIPM ~ konteks + ΔIPM(t-1)", d15, CTX + ["delta_ipm_L1"], "delta_ipm", True),
        ("D  Δkemiskinan ~ rasio(t) + konteks", dk, FITUR_RASIO + CTX, "delta_kemiskinan", True),
        ("D0 Δkemiskinan ~ konteks saja", dk, CTX, "delta_kemiskinan", True),
        ("E  ΔIPM ~ rasio(t) + konteks [model global, tanpa klaster]", d14, FITUR_RASIO + CTX, "delta_ipm", False),
    ]
    rows = []
    for name, d, feats, target, pc in exps:
        r2, mae, r2_base = loyo(d, feats, target, pc)
        rows.append(
            {
                "eksperimen": name,
                "n": len(d),
                "r2": round(r2, 3),
                "mae": round(mae, 3),
                "r2_baseline_rata2": round(r2_base, 3),
            }
        )
    out = pd.DataFrame(rows)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    out.to_csv(REPORT_DIR / "sensitivity.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
