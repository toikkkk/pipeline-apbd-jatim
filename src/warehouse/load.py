"""Muat data curated ke DuckDB (star schema). Rebuild penuh => idempotent."""

import logging

import duckdb
import pandas as pd

from src.config import KOMPONEN_RASIO, PROJECT_ROOT, WAREHOUSE_PATH, lake

log = logging.getLogger(__name__)
SQL_DIR = PROJECT_ROOT / "sql"
KOMPONEN = {  # nama -> (kode DJPK, kelompok)
    "pegawai": ("511", "Belanja Tidak Langsung"),
    "hibah": ("514", "Belanja Tidak Langsung"),
    "bansos": ("515", "Belanja Tidak Langsung"),
    "bantuan_keu": ("517", "Belanja Tidak Langsung"),
    "barang_jasa": ("522", "Belanja Langsung"),
    "modal": ("523", "Belanja Langsung"),
}
assert set(KOMPONEN) == set(KOMPONEN_RASIO)


def connect(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    WAREHOUSE_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(WAREHOUSE_PATH), read_only=read_only)


def _view_sql() -> str:
    pivot = ",\n  ".join(
        f"MAX(CASE WHEN k.nama_komponen = '{n}' THEN b.nilai_miliar END) AS blj_{n}" for n in KOMPONEN
    ) + ",\n  " + ",\n  ".join(
        f"MAX(CASE WHEN k.nama_komponen = '{n}' THEN b.rasio_pct END) AS rasio_{n}_pct" for n in KOMPONEN
    )
    return f"""
CREATE VIEW v_analitik_apbd AS
WITH komp AS (
  SELECT b.pemda_key, b.tahun_key,
  {pivot}
  FROM fact_belanja_komponen b JOIN dim_komponen k USING (komponen_key)
  GROUP BY b.pemda_key, b.tahun_key
)
SELECT p.nama_pemda, p.jenis, c.cluster_id, c.cluster_label, t.tahun,
       f.pendapatan_total, f.belanja_total, f.blj_tdk_langsung, f.blj_langsung,
       f.blj_bagi_hasil, f.blj_tdk_terduga, f.pembiayaan, f.pembiayaan_imputed,
       komp.* EXCLUDE (pemda_key, tahun_key),
       f.ipm, f.tpt, f.kemiskinan_pct, f.pdrb_per_kapita,
       f.ipm_lag1, f.kemiskinan_lag1, f.delta_ipm, f.delta_kemiskinan, f.belanja_per_pdrb
FROM fact_apbd f
JOIN dim_pemda p USING (pemda_key)
JOIN dim_cluster c USING (cluster_id)
JOIN dim_tahun t USING (tahun_key)
JOIN komp USING (pemda_key, tahun_key)
"""


def write_table(con, name: str, df: pd.DataFrame) -> None:
    con.register("_df", df)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _df")
    con.unregister("_df")


def run() -> dict:
    df = pd.read_parquet(lake("curated") / "apbd_jatim_clustered.parquet")
    cl = pd.read_pickle(lake("curated") / "clustering.pkl")
    pemda = df[["nama_pemda", "jenis", "cluster"]].drop_duplicates().sort_values("nama_pemda").reset_index(drop=True)
    pemda.insert(0, "pemda_key", pemda.index + 1)
    pk = pemda.set_index("nama_pemda")["pemda_key"]
    df["pemda_key"] = df["nama_pemda"].map(pk)

    dim_cluster = pd.DataFrame([
        {"cluster_id": c, "cluster_label": p["label"], "ciri": p["ciri"], "n_pemda": p["n_pemda"],
         "ipm_rata2": p["rata_rata"]["ipm"], "kemiskinan_rata2": p["rata_rata"]["kemiskinan_pct"],
         "pdrb_rata2": p["rata_rata"]["pdrb_per_kapita"]} for c, p in cl["profiles"].items()])
    dim_tahun = pd.DataFrame({"tahun": sorted(df["tahun"].unique())})
    dim_tahun.insert(0, "tahun_key", dim_tahun["tahun"])
    dim_tahun["is_training"] = dim_tahun["tahun"] >= 2014
    dim_komp = pd.DataFrame([{"komponen_key": i + 1, "kode_djpk": kode, "nama_komponen": n, "kelompok": g}
                             for i, (n, (kode, g)) in enumerate(KOMPONEN.items())])
    kk = dim_komp.set_index("nama_komponen")["komponen_key"]

    fact = df.assign(tahun_key=df["tahun"])[[
        "pemda_key", "tahun_key", "pendapatan_total", "belanja_total", "blj_tdk_langsung", "blj_langsung",
        "blj_bagi_hasil", "blj_tdk_terduga", "pembiayaan", "pembiayaan_imputed", "ipm", "tpt", "kemiskinan_pct",
        "pdrb_per_kapita", "ipm_lag1", "kemiskinan_lag1", "delta_ipm", "delta_kemiskinan", "belanja_per_pdrb"]]
    long = pd.concat([
        df.assign(tahun_key=df["tahun"], komponen_key=kk[n], nilai_miliar=df[f"blj_{n}"], rasio_pct=df[f"rasio_{n}_pct"])
        [["pemda_key", "tahun_key", "komponen_key", "nilai_miliar", "rasio_pct"]] for n in KOMPONEN])

    qfiles = list((lake("quarantine")).glob("*.parquet"))
    q = pd.concat([pd.read_parquet(f) for f in qfiles], ignore_index=True) if qfiles else pd.DataFrame()
    q = (q.rename(columns={"_source": "source", "_action": "action", "_reason": "reason"})
         [["source", "nama_pemda", "tahun", "action", "reason"]] if len(q) else
         pd.DataFrame(columns=["source", "nama_pemda", "tahun", "action", "reason"]))
    q["tahun"] = pd.to_numeric(q["tahun"]).astype("Int64")

    con = connect()
    try:
        con.execute("BEGIN")
        con.execute((SQL_DIR / "01_schema.sql").read_text(encoding="utf-8"))
        for name, frame in [("dim_cluster", dim_cluster), ("dim_pemda", pemda.rename(columns={"cluster": "cluster_id"})),
                            ("dim_tahun", dim_tahun), ("dim_komponen", dim_komp), ("fact_apbd", fact),
                            ("fact_belanja_komponen", long), ("audit_quarantine", q)]:
            con.register("_df", frame)
            con.execute(f"INSERT INTO {name} SELECT * FROM _df")
            con.unregister("_df")
        con.execute(_view_sql())
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    log.info("warehouse: fact_apbd=%d fact_belanja_komponen=%d quarantine=%d", len(fact), len(long), len(q))
    return {"fact_apbd": len(fact), "fact_belanja_komponen": len(long), "quarantine": len(q)}


def publish_model_tables() -> dict:
    """Tulis metrik model & rekomendasi ke warehouse (dipanggil setelah training/skoring)."""
    cur = lake("curated")
    con = connect()
    try:
        out = {}
        pem = con.execute("SELECT pemda_key, nama_pemda FROM dim_pemda").df()
        if (cur / "model_metrics.parquet").exists():
            write_table(con, "fact_model_metrics", pd.read_parquet(cur / "model_metrics.parquet"))
            write_table(con, "fact_model_importance", pd.read_parquet(cur / "model_importance.parquet"))
            out["metrics"] = True
        if (cur / "rekomendasi.parquet").exists():
            rec = pd.read_parquet(cur / "rekomendasi.parquet").merge(pem, on="nama_pemda")
            write_table(con, "fact_rekomendasi", rec)
            out["rekomendasi"] = len(rec)
        return out
    finally:
        con.close()
