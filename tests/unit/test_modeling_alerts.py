import json

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

from src.config import FITUR_RASIO
from src.modeling import clustering
from src.modeling.regression import FITUR, TARGET
from src.analytics import scoring
from src.monitoring import alerts


def _toy_models(seed=0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(rng.uniform(5, 40, (120, len(FITUR))), columns=FITUR)
    y = 0.02 * X["rasio_modal_pct"] - 0.01 * X["rasio_pegawai_pct"] + rng.normal(0, 0.01, 120)
    rf = RandomForestRegressor(n_estimators=50, random_state=0).fit(X, y)
    bounds = {0: {f: (float(X[f].quantile(0.1)), float(X[f].quantile(0.9))) for f in FITUR_RASIO}}
    return {"regressors": {0: rf}, "bounds": bounds, "target": TARGET}


def test_rekomendasi_menjaga_total_dan_batas():
    models = _toy_models()
    row = pd.Series(
        {**{f: 20.0 for f in FITUR_RASIO}, "ipm_lag1": 65.0, "kemiskinan_lag1": 12.0, "tpt": 4.0, "log_pdrb": 10.0}
    )
    out = scoring.recommend_one(models, 0, row, np.random.default_rng(1))
    rec = np.array([out[f"rekom_{f}"] for f in FITUR_RASIO])
    cur = np.array([out[f"saat_ini_{f}"] for f in FITUR_RASIO])
    assert np.isclose(rec.sum(), cur.sum())  # total rasio tetap
    assert (np.abs(rec - cur) <= scoring.MAX_SHIFT + 1e-9).all()
    assert (rec >= 0).all()
    assert out["pred_delta_rekomendasi"] >= out["pred_delta_saat_ini"]  # alokasi saat ini ikut jadi kandidat


def test_imputasi_pembiayaan_median_klaster_tahun():
    df = pd.DataFrame({"cluster": [0, 0, 0, 1], "tahun": [2018] * 4, "pembiayaan": [10.0, 30.0, np.nan, 99.0]})
    out = clustering.impute_pembiayaan(df)
    assert out.loc[2, "pembiayaan"] == 20.0 and out["pembiayaan_imputed"].tolist() == [False, False, True, False]


def test_pilih_k_deterministik_dan_dalam_rentang():
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(0, 0.3, (15, 3)), rng.normal(5, 0.3, (15, 3))])
    k1, t = clustering.choose_k(X)
    k2, _ = clustering.choose_k(X)
    assert k1 == k2 == 2 and set(t["k"]) == set(clustering.K_RANGE)


def test_alert_ditulis_ke_jsonl(tmp_path, monkeypatch):
    monkeypatch.setattr(alerts, "LOG_DIR", tmp_path)
    monkeypatch.delenv("ALERT_WEBHOOK_URL", raising=False)
    alerts.notify_failure("transform", ValueError("kolom hilang"), run_id="r1")
    rec = json.loads((tmp_path / "alerts.jsonl").read_text().splitlines()[0])
    assert rec["task"] == "transform" and rec["error_type"] == "ValueError" and rec["run_id"] == "r1"


def test_webhook_gagal_tidak_menutupi_error(tmp_path, monkeypatch):
    monkeypatch.setattr(alerts, "LOG_DIR", tmp_path)
    monkeypatch.setenv("ALERT_WEBHOOK_URL", "http://127.0.0.1:9/tidak-ada")  # port tertutup
    alerts.notify_failure("x", "boom")  # tidak boleh melempar
    assert (tmp_path / "alerts.jsonl").exists()
