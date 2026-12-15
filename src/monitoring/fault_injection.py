"""Pembuat berkas sumber 'rusak' untuk demonstrasi kegagalan (tidak mengubah berkas asli)."""

from pathlib import Path

import pandas as pd

ABSURD_PEMBIAYAAN_RP = "-1.7890035E+16"  # = -17.890.035 miliar Rp, nilai salah-parse scraper lama


def absurd_pembiayaan(src: Path, dst: Path) -> Path:
    """Banyuwangi 2018: pembiayaan tidak masuk akal. Diharapkan: dikarantina + diimputasi."""
    df = pd.read_csv(src, dtype=str)
    m = (df["provinsi"] == "13") & (df["wilayah"] == "Kab. Banyuwangi") & (df["tahun"] == "2018")
    assert m.sum() == 1, "baris sasaran tidak ditemukan"
    df.loc[m, "600_r"] = ABSURD_PEMBIAYAAN_RP
    df.to_csv(dst, index=False)
    return dst


def schema_drift_bps(src: Path, dst: Path) -> Path:
    """Kolom 'ipm' berganti nama di sumber BPS. Diharapkan: ingestion gagal + alert."""
    pd.read_csv(src, encoding="utf-8-sig").rename(columns={"ipm": "indeks_pembangunan_manusia"}).to_csv(
        dst, index=False
    )
    return dst


def invalid_ipm_bps(src: Path, dst: Path) -> Path:
    """IPM = -5 pada Kab. Pacitan 2015. Diharapkan: baris ditolak, gerbang DQ menolak grid tidak lengkap."""
    df = pd.read_csv(src, encoding="utf-8-sig")
    df.loc[(df["nama_pemda"] == "Kab. Pacitan") & (df["tahun"] == 2015), "ipm"] = -5
    df.to_csv(dst, index=False)
    return dst
