"""Menjalankan ulang pipeline penuh tidak boleh mengubah isi warehouse (idempotent)."""

import duckdb

from tests.conftest import run_pipeline


def test_pipeline_idempotent(pipeline_env):
    env, _ = pipeline_env
    q = """SELECT md5(string_agg(CAST(f.ipm AS VARCHAR) || '|' || CAST(f.belanja_total AS VARCHAR) || '|' || CAST(f.pemda_key AS VARCHAR)
                                 || '|' || CAST(f.tahun_key AS VARCHAR), ',' ORDER BY f.pemda_key, f.tahun_key)),
                  (SELECT COUNT(*) FROM fact_belanja_komponen) FROM fact_apbd f"""
    c = duckdb.connect(env["WAREHOUSE_PATH"], read_only=True)
    before = c.execute(q).fetchone()
    c.close()
    assert run_pipeline(env).returncode == 0  # jalankan ulang tanpa menghapus apa pun
    c = duckdb.connect(env["WAREHOUSE_PATH"], read_only=True)
    after = c.execute(q).fetchone()
    c.close()
    assert before == after
