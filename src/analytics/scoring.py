"""Rekomendasi komposisi belanja: cari alokasi yang memaksimalkan prediksi delta_ipm.

Pencarian acak di sekitar alokasi tahun dasar, dengan batasan:
  - jumlah enam rasio tetap (sisa belanja, mis. bagi hasil/tak terduga, tidak diubah)
  - tiap rasio di dalam rentang P10-P90 klaster dan perubahan <= MAX_SHIFT poin persen
Hasil adalah *prediksi berbasis asosiasi historis*, bukan jaminan kausal.
"""

import logging

import numpy as np
import pandas as pd

from src.config import FITUR_RASIO, MODEL_PATH, lake
from src.modeling.regression import FITUR, FITUR_KONTEKS

log = logging.getLogger(__name__)
MAX_SHIFT = 8.0  # poin persen per komponen
N_CANDIDATES = 3000
SEED = 7


def load_models() -> dict:
    return pd.read_pickle(MODEL_PATH)


def predict_delta(models: dict, cluster: int, rasio: dict, konteks: dict) -> float:
    x = pd.DataFrame([{**rasio, **konteks}])[FITUR]
    return float(models["regressors"][int(cluster)].predict(x)[0])


def recommend_one(models: dict, cluster: int, row: pd.Series, rng: np.random.Generator) -> dict:
    r0 = row[FITUR_RASIO].astype(float).to_numpy()
    total = r0.sum()
    lo = np.array([min(models["bounds"][cluster][f][0], v) for f, v in zip(FITUR_RASIO, r0)])
    hi = np.array([max(models["bounds"][cluster][f][1], v) for f, v in zip(FITUR_RASIO, r0)])
    lo, hi = np.maximum(lo, r0 - MAX_SHIFT), np.minimum(hi, r0 + MAX_SHIFT)

    cand = rng.dirichlet(np.maximum(r0 / total, 1e-3) * 40, size=N_CANDIDATES) * total
    cand = cand[((cand >= lo) & (cand <= hi)).all(axis=1)]
    cand = np.vstack([r0, cand])  # baris 0 = alokasi saat ini

    ctx = np.tile(row[FITUR_KONTEKS].astype(float).to_numpy(), (len(cand), 1))
    X = pd.DataFrame(np.hstack([cand, ctx]), columns=FITUR)
    pred = models["regressors"][cluster].predict(X)
    best = int(pred.argmax())
    return {
        "pred_delta_saat_ini": float(pred[0]),
        "pred_delta_rekomendasi": float(pred[best]),
        "kandidat_valid": int(len(cand) - 1),
        **{f"saat_ini_{f}": float(v) for f, v in zip(FITUR_RASIO, r0)},
        **{f"rekom_{f}": float(v) for f, v in zip(FITUR_RASIO, cand[best])},
    }


def run(base_year: int = 2018) -> dict:
    models = load_models()
    df = pd.read_parquet(lake("curated") / "apbd_jatim_clustered.parquet")
    df["log_pdrb"] = np.log1p(df["pdrb_per_kapita"])
    base = df[df["tahun"] == base_year].dropna(subset=FITUR)
    rng = np.random.default_rng(SEED)
    rows = []
    for _, r in base.iterrows():
        out = recommend_one(models, int(r["cluster"]), r, rng)
        rows.append(
            {
                "nama_pemda": r["nama_pemda"],
                "tahun_dasar": base_year,
                "cluster": int(r["cluster"]),
                "belanja_total": float(r["belanja_total"]),
                **out,
            }
        )
    rec = pd.DataFrame(rows)
    rec["estimasi_gain_ipm"] = rec["pred_delta_rekomendasi"] - rec["pred_delta_saat_ini"]
    rec.to_parquet(lake("curated") / "rekomendasi.parquet", index=False)
    log.info("rekomendasi: %d pemda, rata2 gain=%.3f", len(rec), rec["estimasi_gain_ipm"].mean())
    return {
        "n_pemda": len(rec),
        "gain_rata2": round(float(rec["estimasi_gain_ipm"].mean()), 3),
        "gain_maks": round(float(rec["estimasi_gain_ipm"].max()), 3),
    }
