"""K-Means klaster daerah (profil belanja + kondisi sosek) dan imputasi pembiayaan per klaster."""

import logging

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import RobustScaler

from src.config import FITUR_RASIO, FITUR_SOSEK, lake

log = logging.getLogger(__name__)
FITUR_KLASTER = FITUR_RASIO + FITUR_SOSEK
K_RANGE = range(2, 7)
SEED = 42


def pemda_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Satu baris per pemda = rata-rata 2013-2018 (klaster stabil antar tahun)."""
    return df.groupby("nama_pemda")[FITUR_KLASTER].mean()


def model_matrix(profile: pd.DataFrame) -> pd.DataFrame:
    """PDRB per kapita di-log: tanpa ini Kota Kediri (~300 ribu) membentuk klaster sendirian."""
    return profile.assign(pdrb_per_kapita=np.log1p(profile["pdrb_per_kapita"]))


def choose_k(X: np.ndarray, k_range=K_RANGE) -> tuple[int, pd.DataFrame]:
    rows = []
    for k in k_range:
        km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
        rows.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(X, km.labels_)})
    table = pd.DataFrame(rows)
    return int(table.loc[table["silhouette"].idxmax(), "k"]), table


def describe_clusters(profile: pd.DataFrame, labels: pd.Series) -> dict[int, dict]:
    """Beri nama klaster dari peringkat IPM dan komponen belanja yang paling menonjol."""
    prof = profile.assign(cluster=labels)
    mean = prof.groupby("cluster")[FITUR_KLASTER].mean()
    order = mean["ipm"].sort_values(ascending=False).index.tolist()
    names = {
        2: ["Maju", "Berkembang"],
        3: ["Maju", "Berkembang", "Tertinggal"],
        4: ["Maju", "Menengah Atas", "Menengah Bawah", "Tertinggal"],
    }
    tier = names.get(len(order), [f"Peringkat {i + 1}" for i in range(len(order))])
    z = (mean[FITUR_RASIO] - profile[FITUR_RASIO].mean()) / profile[FITUR_RASIO].std()
    out = {}
    for rank, cid in enumerate(order):
        top = z.loc[cid].idxmax().replace("rasio_", "").replace("_pct", "").replace("_", " ")
        out[int(cid)] = {
            "label": f"Klaster {cid} - {tier[rank]}",
            "ciri": f"belanja {top} menonjol",
            "n_pemda": int((labels == cid).sum()),
            "rata_rata": {k: round(float(v), 2) for k, v in mean.loc[cid].items()},
        }
    return out


def fit_clusters(df: pd.DataFrame) -> dict:
    profile = pemda_profile(df)
    scaler = RobustScaler()  # PDRB Kota Kediri/Surabaya outlier natural -> skala robust
    X = scaler.fit_transform(model_matrix(profile))
    k, k_table = choose_k(X)
    km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
    labels = pd.Series(km.labels_, index=profile.index, name="cluster")
    return {
        "scaler": scaler,
        "kmeans": km,
        "labels": labels,
        "k": k,
        "k_table": k_table,
        "profiles": describe_clusters(profile, labels),
        "profile_df": profile,
    }


def impute_pembiayaan(df: pd.DataFrame) -> pd.DataFrame:
    """Pembiayaan yang dikosongkan validator diisi median klaster pada tahun yang sama."""
    df = df.copy()
    miss = df["pembiayaan"].isna()
    df["pembiayaan_imputed"] = miss
    if miss.any():
        med = df.groupby(["cluster", "tahun"])["pembiayaan"].transform("median")
        df["pembiayaan"] = df["pembiayaan"].fillna(med).fillna(df["pembiayaan"].median())
    return df


def run() -> dict:
    df = pd.read_parquet(lake("curated") / "apbd_jatim_clean.parquet")
    res = fit_clusters(df)
    df = df.merge(res["labels"].rename("cluster").reset_index(), on="nama_pemda")
    df["cluster_label"] = df["cluster"].map({c: p["label"] for c, p in res["profiles"].items()})
    df = impute_pembiayaan(df)
    df.to_parquet(lake("curated") / "apbd_jatim_clustered.parquet", index=False)
    res["k_table"].to_parquet(lake("curated") / "kmeans_k_selection.parquet", index=False)
    res["profile_df"].assign(cluster=res["labels"]).reset_index().to_parquet(
        lake("curated") / "pemda_profile.parquet", index=False
    )
    pd.to_pickle({k: res[k] for k in ("scaler", "kmeans", "k", "profiles")}, lake("curated") / "clustering.pkl")
    log.info("klaster: K=%d silhouette=%.3f", res["k"], res["k_table"]["silhouette"].max())
    return {
        "k": res["k"],
        "silhouette": round(float(res["k_table"]["silhouette"].max()), 3),
        "imputed": int(df["pembiayaan_imputed"].sum()),
    }
