"""Konfigurasi terpusat: path, rentang tahun, dan pemetaan kode DJPK.

Semua path berbasis PROJECT_ROOT (env var atau lokasi file ini), tidak ada path hardcode.
"""

import os
from pathlib import Path

PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", Path(__file__).resolve().parents[1]))
DATA_DIR = Path(os.getenv("DATA_DIR", PROJECT_ROOT / "data"))
LAKE = Path(os.getenv("LAKE_DIR", PROJECT_ROOT / "lake"))  # raw/staging/curated/quarantine
WAREHOUSE_PATH = Path(os.getenv("WAREHOUSE_PATH", PROJECT_ROOT / "warehouse" / "apbd.duckdb"))
MODEL_PATH = Path(os.getenv("MODEL_PATH", PROJECT_ROOT / "models" / "ml_models.pkl"))
LOG_DIR = Path(os.getenv("LOG_DIR", PROJECT_ROOT / "logs"))
REPORT_DIR = Path(os.getenv("REPORT_DIR", PROJECT_ROOT / "reports"))
CONTRACT_DIR = PROJECT_ROOT / "contracts"

SRC_DJPK = Path(os.getenv("SRC_DJPK", DATA_DIR / "source" / "djpk_apbd_2010_2020.csv"))
SRC_BPS = Path(os.getenv("SRC_BPS", DATA_DIR / "source" / "bps_indikator_jatim_2013_2018.csv"))

KODE_PROVINSI_JATIM = "13"  # kode provinsi di berkas DJPK
TAHUN_MIN, TAHUN_MAX = 2013, 2018  # irisan DJPK (realisasi) dan BPS
JUMLAH_PEMDA = 38

# kode akun DJPK (kolom <kode>_r = realisasi, Rupiah) -> nama kolom
KODE_DJPK = {
    "400": "pendapatan_total",
    "500": "belanja_total",
    "510": "blj_tdk_langsung",
    "511": "blj_pegawai",
    "514": "blj_hibah",
    "515": "blj_bansos",
    "516": "blj_bagi_hasil",
    "517": "blj_bantuan_keu",
    "518": "blj_tdk_terduga",
    "520": "blj_langsung",
    "522": "blj_barang_jasa",
    "523": "blj_modal",
    "600": "pembiayaan",
}
KOLOM_RP = [f"{v}_rp" for v in KODE_DJPK.values()]

# enam komponen belanja yang dipakai sebagai rasio (% dari belanja_total)
KOMPONEN_RASIO = ["pegawai", "modal", "barang_jasa", "bansos", "hibah", "bantuan_keu"]
FITUR_RASIO = [f"rasio_{k}_pct" for k in KOMPONEN_RASIO]
FITUR_SOSEK = ["ipm", "kemiskinan_pct", "tpt", "pdrb_per_kapita"]


def lake(layer: str) -> Path:
    p = LAKE / layer
    p.mkdir(parents=True, exist_ok=True)
    return p
