"""Skenario kegagalan: deteksi, alert, dan pemulihan (juga dipakai di demo)."""

import json

import duckdb

from src.monitoring import fault_injection as fi
from tests.conftest import ROOT, make_env, run_pipeline

SRC_DJPK = ROOT / "data" / "source" / "djpk_apbd_2010_2020.csv"
SRC_BPS = ROOT / "data" / "source" / "bps_indikator_jatim_2013_2018.csv"


def _alerts(base):
    p = base / "logs" / "alerts.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_nilai_pembiayaan_absurd_dikarantina_dan_diimputasi(tmp_path):
    bad = fi.absurd_pembiayaan(SRC_DJPK, tmp_path / "djpk_bad.csv")
    env = make_env(tmp_path, SRC_DJPK=bad)
    proc = run_pipeline(env)
    assert proc.returncode == 0, proc.stdout + proc.stderr  # pipeline tetap lanjut
    c = duckdb.connect(env["WAREHOUSE_PATH"], read_only=True)
    q = c.execute("SELECT nama_pemda, tahun, action, reason FROM audit_quarantine").fetchall()
    row = c.execute(
        "SELECT pembiayaan, pembiayaan_imputed FROM v_analitik_apbd WHERE nama_pemda='Kab. Banyuwangi' AND tahun=2018"
    ).fetchone()
    c.close()
    assert q == [("Kab. Banyuwangi", 2018, "nullified", "pembiayaan_wajar:pembiayaan_rp")]
    assert row[1] is True and abs(row[0]) < 1000  # diimputasi dengan median klaster


def test_schema_drift_gagal_beralert_lalu_pulih(tmp_path):
    drift = fi.schema_drift_bps(SRC_BPS, tmp_path / "bps_drift.csv")
    env_bad = make_env(tmp_path, SRC_BPS=drift)
    proc = run_pipeline(env_bad)
    assert proc.returncode == 1
    alert = _alerts(tmp_path)[-1]
    assert alert["task"] == "ingest_bps" and "Kolom sumber BPS hilang" in alert["message"]

    # pemulihan: sumber diperbaiki, jalankan ulang -> sukses tanpa duplikasi
    env_ok = make_env(tmp_path)
    assert run_pipeline(env_ok).returncode == 0
    c = duckdb.connect(env_ok["WAREHOUSE_PATH"], read_only=True)
    assert c.execute("SELECT COUNT(*) FROM fact_apbd").fetchone()[0] == 228
    c.close()
    runs = [json.loads(x) for x in (tmp_path / "logs" / "pipeline_runs.jsonl").read_text().splitlines()]
    assert {r["status"] for r in runs} == {"failed", "success"}


def test_ipm_tidak_valid_ditolak_dan_gerbang_dq_menahan_publikasi(tmp_path):
    bad = fi.invalid_ipm_bps(SRC_BPS, tmp_path / "bps_bad.csv")
    env = make_env(tmp_path, SRC_BPS=bad)
    proc = run_pipeline(env)
    assert proc.returncode == 1
    alert = _alerts(tmp_path)[-1]
    assert alert["task"] == "dq_checks" and "grid_lengkap_pemda_x_tahun" in alert["message"]
    c = duckdb.connect(env["WAREHOUSE_PATH"], read_only=True)
    reasons = c.execute("SELECT reason FROM audit_quarantine WHERE source='bps'").fetchall()
    c.close()
    assert reasons == [("ipm:< 40",)]
    assert not (tmp_path / "models" / "ml_models.pkl").exists()  # training tidak jalan pada data cacat
