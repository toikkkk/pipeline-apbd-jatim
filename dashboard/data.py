"""Akses data dashboard: koneksi DuckDB read-only singkat (agar tidak mengunci penulis pipeline)."""

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import LOG_DIR, MODEL_PATH, REPORT_DIR, WAREHOUSE_PATH  # noqa: E402
from src.warehouse.load import connect  # noqa: E402


def ready() -> bool:
    return WAREHOUSE_PATH.exists() and MODEL_PATH.exists()


@st.cache_data(show_spinner=False, ttl=60)
def q(sql: str) -> pd.DataFrame:
    con = connect(read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


def analitik() -> pd.DataFrame:
    return q("SELECT * FROM v_analitik_apbd ORDER BY nama_pemda, tahun")


def rekomendasi() -> pd.DataFrame:
    return q("SELECT r.*, c.cluster_label FROM fact_rekomendasi r JOIN dim_cluster c ON c.cluster_id = r.cluster")


def clusters() -> pd.DataFrame:
    return q("SELECT * FROM dim_cluster ORDER BY cluster_id")


def metrics() -> pd.DataFrame:
    return q("SELECT * FROM fact_model_metrics")


def importance() -> pd.DataFrame:
    return q("SELECT * FROM fact_model_importance")


def quarantine() -> pd.DataFrame:
    return q("SELECT * FROM audit_quarantine")


@st.cache_resource(show_spinner=False)
def models() -> dict:
    return pd.read_pickle(MODEL_PATH)


def dq_results() -> dict:
    p = REPORT_DIR / "dq_results.json"
    return json.loads(p.read_text()) if p.exists() else {}


def jsonl(name: str) -> pd.DataFrame:
    p = LOG_DIR / name
    if not p.exists():
        return pd.DataFrame()
    return pd.DataFrame([json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()])
