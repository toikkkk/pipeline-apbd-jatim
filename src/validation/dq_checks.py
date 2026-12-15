"""Data quality test berbasis SQL terhadap warehouse. Tiap cek = jumlah pelanggaran (harus 0)."""

import json
import logging

from src.config import JUMLAH_PEMDA, REPORT_DIR, TAHUN_MAX, TAHUN_MIN
from src.warehouse.load import connect

log = logging.getLogger(__name__)
N_TAHUN = TAHUN_MAX - TAHUN_MIN + 1

# nama -> SQL yang mengembalikan satu angka: jumlah pelanggaran
CHECKS = {
    "jumlah_pemda_38": f"SELECT ABS(COUNT(*) - {JUMLAH_PEMDA}) FROM dim_pemda",
    "grid_lengkap_pemda_x_tahun": f"SELECT ABS(COUNT(*) - {JUMLAH_PEMDA * N_TAHUN}) FROM fact_apbd",
    "pk_fact_apbd_unik": "SELECT COUNT(*) - COUNT(DISTINCT (pemda_key, tahun_key)) FROM fact_apbd",
    "fk_pemda_valid": "SELECT COUNT(*) FROM fact_apbd f LEFT JOIN dim_pemda p USING (pemda_key) WHERE p.pemda_key IS NULL",
    "fk_tahun_valid": "SELECT COUNT(*) FROM fact_apbd f LEFT JOIN dim_tahun t USING (tahun_key) WHERE t.tahun_key IS NULL",
    "fk_komponen_valid": "SELECT COUNT(*) FROM fact_belanja_komponen f LEFT JOIN dim_komponen k USING (komponen_key) WHERE k.komponen_key IS NULL",
    "fk_cluster_valid": "SELECT COUNT(*) FROM dim_pemda p LEFT JOIN dim_cluster c USING (cluster_id) WHERE c.cluster_id IS NULL",
    "enam_komponen_per_pemda_tahun": "SELECT COUNT(*) FROM (SELECT 1 FROM fact_belanja_komponen GROUP BY pemda_key, tahun_key HAVING COUNT(*) <> 6)",
    "ipm_0_100": "SELECT COUNT(*) FROM fact_apbd WHERE ipm NOT BETWEEN 0 AND 100",
    "persen_0_100": "SELECT COUNT(*) FROM fact_apbd WHERE tpt NOT BETWEEN 0 AND 100 OR kemiskinan_pct NOT BETWEEN 0 AND 100",
    "nilai_uang_positif": "SELECT COUNT(*) FROM fact_apbd WHERE belanja_total <= 0 OR pendapatan_total <= 0 OR pdrb_per_kapita <= 0",
    "rasio_wajar_55_110": "SELECT COUNT(*) FROM (SELECT SUM(rasio_pct) s FROM fact_belanja_komponen GROUP BY pemda_key, tahun_key) WHERE s < 55 OR s > 110",
    "pembiayaan_tidak_null": "SELECT COUNT(*) FROM fact_apbd WHERE pembiayaan IS NULL",
    "lag_null_hanya_2013": f"SELECT COUNT(*) FROM fact_apbd WHERE tahun_key > {TAHUN_MIN} AND (ipm_lag1 IS NULL OR delta_ipm IS NULL)",
    "ipm_naik_turun_wajar": "SELECT COUNT(*) FROM fact_apbd WHERE ABS(delta_ipm) > 3",
    "pembiayaan_tidak_absurd": "SELECT COUNT(*) FROM fact_apbd WHERE ABS(pembiayaan) > belanja_total",
}


class DataQualityError(Exception):
    pass


def run(raise_on_fail: bool = True) -> dict:
    con = connect()
    try:
        results = {name: int(con.execute(sql).fetchone()[0]) for name, sql in CHECKS.items()}
    finally:
        con.close()
    failed = {k: v for k, v in results.items() if v != 0}
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / "dq_results.json").write_text(
        json.dumps({"passed": len(results) - len(failed), "total": len(results), "violations": results}, indent=2)
    )
    log.info("DQ: %d/%d lulus", len(results) - len(failed), len(results))
    if failed and raise_on_fail:
        raise DataQualityError(f"Data quality gagal: {failed}")
    return {"passed": len(results) - len(failed), "total": len(results), "failed": failed}
