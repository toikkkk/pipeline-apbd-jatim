"""Transformasi: join DJPK x BPS, konversi ke miliar Rp, rasio belanja, fitur lag/delta."""

import logging

import pandas as pd

from src.config import KODE_DJPK, KOMPONEN_RASIO, lake

log = logging.getLogger(__name__)
MILIAR = 1e9
MAX_LOST_RATIO = 0.05


def build_features(apbd: pd.DataFrame, bps: pd.DataFrame) -> pd.DataFrame:
    df = apbd.merge(bps, on=["nama_pemda", "tahun"], how="inner", validate="one_to_one")
    lost = len(apbd) - len(df)  # baris yang dikarantina di salah satu sumber tidak punya pasangan
    if lost > MAX_LOST_RATIO * len(apbd):
        raise ValueError(f"Join kehilangan {lost} dari {len(apbd)} baris (batas {MAX_LOST_RATIO:.0%})")
    if lost:
        log.warning("join: %d baris DJPK tanpa pasangan BPS dibuang", lost)

    for nama in KODE_DJPK.values():  # Rupiah -> miliar Rupiah
        df[nama] = df[f"{nama}_rp"] / MILIAR
    for k in KOMPONEN_RASIO:  # rasio memakai nominal DJPK; jangan andalkan jumlah subkomponen
        df[f"rasio_{k}_pct"] = df[f"blj_{k}"] / df["belanja_total"] * 100
    df["belanja_per_pdrb"] = df["belanja_total"] / df["pdrb_per_kapita"] * 1e6
    df["jenis"] = df["nama_pemda"].str.startswith("Kota").map({True: "Kota", False: "Kabupaten"})

    # lag 1 tahun hanya bila tahun sebelumnya ada (bukan sekadar baris sebelumnya)
    prev = df[["nama_pemda", "tahun", "ipm", "kemiskinan_pct"]].copy()
    prev["tahun"] += 1
    prev = prev.rename(columns={"ipm": "ipm_lag1", "kemiskinan_pct": "kemiskinan_lag1"})
    df = df.merge(prev, on=["nama_pemda", "tahun"], how="left")
    df["delta_ipm"] = df["ipm"] - df["ipm_lag1"]
    df["delta_kemiskinan"] = df["kemiskinan_pct"] - df["kemiskinan_lag1"]

    df["pembiayaan_imputed"] = False  # diisi tahap klaster bila pembiayaan dikosongkan validator
    df = df.drop(columns=[c for c in df.columns if c.endswith("_rp") or c.startswith("_")])
    return df.sort_values(["nama_pemda", "tahun"]).reset_index(drop=True)


def run() -> dict:
    staging = lake("staging")
    apbd = pd.read_parquet(staging / "djpk_valid.parquet").drop(columns=["kode_pemda"])
    bps = pd.read_parquet(staging / "bps_valid.parquet")
    out = build_features(apbd, bps)
    out.to_parquet(lake("curated") / "apbd_jatim_clean.parquet", index=False)
    log.info("transform: %d baris x %d kolom", *out.shape)
    return {"rows": len(out), "cols": out.shape[1], "pembiayaan_null": int(out["pembiayaan"].isna().sum())}
