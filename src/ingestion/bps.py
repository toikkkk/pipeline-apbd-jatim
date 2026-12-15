"""Ingestion indikator sosial-ekonomi BPS Jawa Timur -> raw layer (Parquet)."""

import logging
from pathlib import Path

import pandas as pd

from src.config import SRC_BPS, TAHUN_MAX, TAHUN_MIN
from src.ingestion.common import add_metadata, get_watermark, set_watermark, write_partitions

log = logging.getLogger(__name__)
KOLOM = ["nama_pemda", "tahun", "ipm", "tpt", "kemiskinan_pct", "pdrb_per_kapita"]


def run(incremental: bool = False, source: Path = SRC_BPS) -> dict:
    df = pd.read_csv(source, encoding="utf-8-sig")
    missing = set(KOLOM) - set(df.columns)
    if missing:
        raise ValueError(f"Kolom sumber BPS hilang: {sorted(missing)}")
    df = df[KOLOM]
    df = df[df["tahun"].between(TAHUN_MIN, TAHUN_MAX)]
    wm = get_watermark("bps")
    if incremental and wm is not None:
        df = df[df["tahun"] > wm]
    if df.empty:
        return {"rows": 0, "years": [], "watermark": wm}
    years = write_partitions(add_metadata(df, source), "bps")
    set_watermark("bps", max(years))
    log.info("bps: %d baris, tahun %s", len(df), years)
    return {"rows": int(len(df)), "years": years, "watermark": max(years)}
