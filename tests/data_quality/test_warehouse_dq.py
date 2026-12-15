"""Data quality test pada warehouse hasil pipeline penuh (end-to-end)."""

import duckdb
import pytest

from src.validation.dq_checks import CHECKS


@pytest.fixture(scope="module")
def con(pipeline_env):
    env, _ = pipeline_env
    c = duckdb.connect(env["WAREHOUSE_PATH"], read_only=True)
    yield c
    c.close()


@pytest.mark.parametrize("name", list(CHECKS))
def test_aturan_dq_tanpa_pelanggaran(con, name):
    assert con.execute(CHECKS[name]).fetchone()[0] == 0, name


def test_star_schema_lengkap(con):
    tables = {r[0] for r in con.execute("SHOW TABLES").fetchall()}
    assert {
        "dim_pemda",
        "dim_tahun",
        "dim_komponen",
        "dim_cluster",
        "fact_apbd",
        "fact_belanja_komponen",
        "fact_model_metrics",
        "fact_rekomendasi",
        "audit_quarantine",
    } <= tables


def test_dataset_analitik_38_pemda_6_tahun(con):
    n, pemda, tahun = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT nama_pemda), COUNT(DISTINCT tahun) FROM v_analitik_apbd"
    ).fetchone()
    assert (n, pemda, tahun) == (228, 38, 6)


def test_banyuwangi_2018_pembiayaan_wajar(con):
    v = con.execute(
        "SELECT pembiayaan FROM v_analitik_apbd WHERE nama_pemda='Kab. Banyuwangi' AND tahun=2018"
    ).fetchone()[0]
    assert -1000 < v < 1000  # miliar Rp; bukan -17.890.035


def test_hasil_analitik_dapat_ditelusuri(con):
    # rekomendasi mengacu ke pemda yang ada di dimensi, dan klaster konsisten dengan fakta
    bad = con.execute(
        """SELECT COUNT(*) FROM fact_rekomendasi r JOIN dim_pemda p USING (pemda_key)
                         WHERE r.cluster <> p.cluster_id"""
    ).fetchone()[0]
    assert bad == 0 and con.execute("SELECT COUNT(*) FROM fact_rekomendasi").fetchone()[0] == 38
