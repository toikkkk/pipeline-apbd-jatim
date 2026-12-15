"""Ingestion APBD (realisasi) dari berkas ekspor DJPK Kemenkeu -> raw layer (Parquet)."""

import logging
from pathlib import Path

import pandas as pd

from src.config import (
    KODE_DJPK,
    KODE_PROVINSI_JATIM,
    SRC_DJPK,
    TAHUN_MAX,
    TAHUN_MIN,
)
from src.ingestion.common import add_metadata, get_watermark, set_watermark, write_partitions

log = logging.getLogger(__name__)
IDENTITAS = {"wilayah": "nama_pemda", "pemda": "kode_pemda", "tahun": "tahun"}


def extract(source: Path = SRC_DJPK) -> pd.DataFrame:
    """Baca CSV, ambil hanya kab/kota Jawa Timur, kolom realisasi akun terpilih."""
    needed = list(IDENTITAS) + ["provinsi"] + [f"{k}_r" for k in KODE_DJPK]
    df = pd.read_csv(source, dtype=str, usecols=lambda c: c in needed)
    missing = set(needed) - set(df.columns)
    if missing:
        raise ValueError(f"Kolom sumber DJPK hilang: {sorted(missing)}")
    # baris 'pemda' = 0 adalah provinsi, '--' adalah agregat se-provinsi => bukan kab/kota
    df = df[(df["provinsi"] == KODE_PROVINSI_JATIM) & ~df["pemda"].isin(["0", "--"])]
    df = df.rename(columns=IDENTITAS)
    df["tahun"] = pd.to_numeric(df["tahun"], errors="coerce").astype("Int64")
    for kode, nama in KODE_DJPK.items():
        # nilai bisa berformat ilmiah ("1.26126E+12") -> to_numeric menanganinya
        df[f"{nama}_rp"] = pd.to_numeric(df[f"{kode}_r"], errors="coerce")
    keep = ["nama_pemda", "kode_pemda", "tahun"] + [f"{n}_rp" for n in KODE_DJPK.values()]
    return df[keep].reset_index(drop=True)


def run(incremental: bool = False, source: Path = SRC_DJPK) -> dict:
    """incremental=True: hanya tahun > watermark. Default: muat ulang semua (menimpa partisi)."""
    df = extract(source)
    df = df[df["tahun"].between(TAHUN_MIN, TAHUN_MAX)]
    wm = get_watermark("djpk")
    if incremental and wm is not None:
        df = df[df["tahun"] > wm]
    if df.empty:
        log.info("djpk: tidak ada data baru (watermark=%s)", wm)
        return {"rows": 0, "years": [], "watermark": wm}
    years = write_partitions(add_metadata(df, source), "djpk")
    set_watermark("djpk", max(years))
    log.info("djpk: %d baris, tahun %s", len(df), years)
    return {"rows": int(len(df)), "years": years, "watermark": max(years)}
