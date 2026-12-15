"""Demo skenario kegagalan: deteksi -> alert -> pemulihan. Berjalan di folder sementara (data asli aman).

python scripts/demo_failure.py
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.monitoring import fault_injection as fi  # noqa: E402

SRC_DJPK = ROOT / "data" / "source" / "djpk_apbd_2010_2020.csv"
SRC_BPS = ROOT / "data" / "source" / "bps_indikator_jatim_2013_2018.csv"


def env_for(base: Path, **over) -> dict:
    e = os.environ.copy()
    e.update(
        PROJECT_ROOT=str(ROOT),
        DATA_DIR=str(base / "data"),
        LAKE_DIR=str(base / "lake"),
        WAREHOUSE_PATH=str(base / "warehouse" / "apbd.duckdb"),
        MODEL_PATH=str(base / "models" / "m.pkl"),
        LOG_DIR=str(base / "logs"),
        REPORT_DIR=str(base / "reports"),
        SRC_DJPK=str(SRC_DJPK),
        SRC_BPS=str(SRC_BPS),
    )
    e.update({k: str(v) for k, v in over.items()})
    return e


def run(env: dict, *args: str) -> int:
    p = subprocess.run(
        [sys.executable, "-m", "src.pipeline", "run", *args], cwd=ROOT, env=env, text=True, capture_output=True
    )
    lines = [ln for ln in (p.stdout + p.stderr).splitlines() if ("task:" in ln or "ALERT" in ln or "selesai" in ln)]
    print("\n".join("   " + ln for ln in lines[-14:]))
    return p.returncode


def sql(env: dict, query: str):
    import duckdb

    c = duckdb.connect(env["WAREHOUSE_PATH"], read_only=True)
    try:
        return c.execute(query).fetchall()
    finally:
        c.close()


def main() -> None:
    base = Path(tempfile.mkdtemp(prefix="demo_failure_"))
    print(f"Folder kerja sementara: {base}\n")

    print("== 1. Skenario lunak: nilai pembiayaan tidak masuk akal (Banyuwangi 2018 = -17.890.035 miliar) ==")
    bad = fi.absurd_pembiayaan(SRC_DJPK, base / "djpk_bad.csv")
    rc = run(env_for(base, SRC_DJPK=bad))
    print(f"   exit code = {rc} (pipeline tetap lanjut)")
    print("   audit_quarantine:", sql(env_for(base), "SELECT nama_pemda, tahun, action, reason FROM audit_quarantine"))
    print(
        "   hasil imputasi  :",
        sql(
            env_for(base),
            "SELECT pembiayaan, pembiayaan_imputed FROM v_analitik_apbd "
            "WHERE nama_pemda='Kab. Banyuwangi' AND tahun=2018",
        ),
    )

    print("\n== 2. Skenario keras: schema drift (kolom 'ipm' pada sumber BPS berganti nama) ==")
    drift = fi.schema_drift_bps(SRC_BPS, base / "bps_drift.csv")
    rc = run(env_for(base, SRC_BPS=drift))
    print(f"   exit code = {rc} (pipeline berhenti)")
    alert = json.loads((base / "logs" / "alerts.jsonl").read_text().splitlines()[-1])
    print("   alert terakhir  :", {k: alert[k] for k in ("ts", "task", "error_type", "message")})

    print("\n== 3. Pemulihan: sumber diperbaiki, jalankan ulang dari task yang gagal ==")
    rc = run(env_for(base), "--from", "ingest_bps")
    print(f"   exit code = {rc}")
    print("   fact_apbd       :", sql(env_for(base), "SELECT COUNT(*) FROM fact_apbd"), "baris (tanpa duplikasi)")
    print(
        "   audit_quarantine:",
        sql(env_for(base), "SELECT COUNT(*) FROM audit_quarantine"),
        "(bersih setelah sumber benar)",
    )


if __name__ == "__main__":
    main()
