"""Ekspor artefak analitik dari warehouse: dataset analitik (sampel) dan ringkasan run."""

import logging

from src.config import DATA_DIR
from src.warehouse.load import connect

log = logging.getLogger(__name__)


def run() -> dict:
    out = DATA_DIR / "sample"
    out.mkdir(parents=True, exist_ok=True)
    con = connect(read_only=True)
    try:
        df = con.execute("SELECT * FROM v_analitik_apbd ORDER BY nama_pemda, tahun").df()
    finally:
        con.close()
    df.round(4).to_csv(out / "analytic_apbd_jatim.csv", index=False)
    log.info("export: %d baris -> %s", len(df), out / "analytic_apbd_jatim.csv")
    return {"rows": len(df), "file": "data/sample/analytic_apbd_jatim.csv"}
