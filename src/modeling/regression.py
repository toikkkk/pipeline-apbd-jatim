"""Random Forest per klaster: prediksi delta_ipm (perbaikan IPM) dari komposisi belanja.

Fitur: 6 rasio belanja (%), ipm_lag1, kemiskinan_lag1, tpt, log(pdrb). delta_ipm/delta_kemiskinan
tahun berjalan tidak dipakai sebagai fitur karena merupakan hasil (kebocoran target).
Tahun 2013 dikeluarkan (lag tidak ada, bukan bug).
"""

import logging

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from src.config import FITUR_RASIO, MODEL_PATH, lake

log = logging.getLogger(__name__)
TARGET = "delta_ipm"
FITUR_KONTEKS = ["ipm_lag1", "kemiskinan_lag1", "tpt", "log_pdrb"]
FITUR = FITUR_RASIO + FITUR_KONTEKS
RF_PARAMS = dict(n_estimators=300, min_samples_leaf=3, max_features=0.6, random_state=42, n_jobs=1)


def training_frame(df: pd.DataFrame) -> pd.DataFrame:
    d = df[df["tahun"] >= 2014].copy()  # 2013 tidak punya lag
    d["log_pdrb"] = np.log1p(d["pdrb_per_kapita"])
    return d.dropna(subset=FITUR + [TARGET]).reset_index(drop=True)


def fit_per_cluster(d: pd.DataFrame, features: list[str] = FITUR) -> dict[int, RandomForestRegressor]:
    return {int(c): RandomForestRegressor(**RF_PARAMS).fit(g[features], g[TARGET]) for c, g in d.groupby("cluster")}


def _metrics(y, p) -> dict:
    return {"mae": mean_absolute_error(y, p), "rmse": mean_squared_error(y, p) ** 0.5, "r2": r2_score(y, p)}


def evaluate_loyo(d: pd.DataFrame) -> pd.DataFrame:
    """Leave-one-year-out: latih pada 4 tahun, uji pada 1 tahun; hasil digabung."""
    preds = {"rf_klaster": [], "rf_tanpa_belanja": [], "baseline_rata2": []}
    for year in sorted(d["tahun"].unique()):
        tr, te = d[d["tahun"] != year], d[d["tahun"] == year]
        full, lag_only = fit_per_cluster(tr), fit_per_cluster(tr, FITUR_KONTEKS)
        mean_by_c = tr.groupby("cluster")[TARGET].mean()
        for c, g in te.groupby("cluster"):
            preds["rf_klaster"].append(pd.Series(full[int(c)].predict(g[FITUR]), index=g.index))
            preds["rf_tanpa_belanja"].append(pd.Series(lag_only[int(c)].predict(g[FITUR_KONTEKS]), index=g.index))
            preds["baseline_rata2"].append(pd.Series(mean_by_c[c], index=g.index))
    rows = []
    for name, parts in preds.items():
        p = pd.concat(parts).sort_index()
        y = d.loc[p.index, TARGET]
        rows.append({"model": name, "klaster": "semua", "n": len(p), **_metrics(y, p)})
        for c in sorted(d["cluster"].unique()):
            m = d.loc[p.index, "cluster"] == c
            rows.append({"model": name, "klaster": str(c), "n": int(m.sum()), **_metrics(y[m], p[m])})
    return pd.DataFrame(rows)


def run() -> dict:
    df = pd.read_parquet(lake("curated") / "apbd_jatim_clustered.parquet")
    d = training_frame(df)
    metrics = evaluate_loyo(d)
    models = fit_per_cluster(d)
    importance = pd.DataFrame(
        [
            {"klaster": c, "fitur": f, "importance": float(i)}
            for c, m in models.items()
            for f, i in zip(FITUR, m.feature_importances_)
        ]
    )
    cl = pd.read_pickle(lake("curated") / "clustering.pkl")
    bounds = {
        int(c): {f: (float(g[f].quantile(0.10)), float(g[f].quantile(0.90))) for f in FITUR_RASIO}
        for c, g in d.groupby("cluster")
    }
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(
        {
            "scaler": cl["scaler"],
            "kmeans": cl["kmeans"],
            "regressors": models,
            "cluster_profiles": cl["profiles"],
            "features": FITUR,
            "target": TARGET,
            "bounds": bounds,
        },
        MODEL_PATH,
    )
    metrics.to_parquet(lake("curated") / "model_metrics.parquet", index=False)
    importance.to_parquet(lake("curated") / "model_importance.parquet", index=False)
    best = metrics[(metrics["klaster"] == "semua")].set_index("model")
    log.info("RF klaster R2=%.3f | baseline R2=%.3f", best.loc["rf_klaster", "r2"], best.loc["baseline_rata2", "r2"])
    return {
        "n_train": len(d),
        "r2_rf": round(float(best.loc["rf_klaster", "r2"]), 3),
        "mae_rf": round(float(best.loc["rf_klaster", "mae"]), 3),
        "mae_baseline": round(float(best.loc["baseline_rata2", "mae"]), 3),
    }
