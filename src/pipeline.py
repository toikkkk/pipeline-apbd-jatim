"""Definisi task pipeline + runner lokal.

DAG Airflow (dags/data_pipeline_dag.py) memakai fungsi TASK yang sama, sehingga hasil
eksekusi manual dan terjadwal identik. Antar-task data dipertukarkan lewat file Parquet
(lake/), bukan XCom. Tiap task menimpa output-nya sendiri => aman dijalankan ulang.

    python -m src.pipeline run                 # semua task
    python -m src.pipeline run --from transform
    python -m src.pipeline run --only validate_djpk
"""

import argparse
import json
import logging
import sys
import time
import uuid
from datetime import datetime, timezone

from src.analytics import exports, scoring
from src.config import LOG_DIR
from src.ingestion import bps, djpk
from src.modeling import clustering, regression
from src.monitoring.alerts import notify_failure
from src.transformation import transform
from src.validation import dq_checks, validator
from src.warehouse import load

log = logging.getLogger("pipeline")


def _recommend() -> dict:
    out = scoring.run()
    out |= load.publish_model_tables()
    return out


TASKS = {  # urutan = urutan eksekusi; ingest_* boleh paralel (tidak saling bergantung)
    "ingest_djpk": djpk.run,
    "ingest_bps": bps.run,
    "validate_djpk": lambda: validator.run("djpk", "djpk_apbd"),
    "validate_bps": lambda: validator.run("bps", "bps_indikator"),
    "transform": transform.run,
    "cluster": clustering.run,
    "load_warehouse": load.run,
    "dq_checks": dq_checks.run,
    "train_models": regression.run,
    "recommend": _recommend,
    "export": exports.run,
}


EDGES = [  # (hulu, hilir) = dependensi DAG; satu-satunya sumber kebenaran untuk Airflow dan test
    ("ingest_djpk", "validate_djpk"),
    ("ingest_bps", "validate_bps"),
    ("validate_djpk", "transform"),
    ("validate_bps", "transform"),
    ("transform", "cluster"),
    ("cluster", "load_warehouse"),
    ("load_warehouse", "dq_checks"),
    ("dq_checks", "train_models"),
    ("train_models", "recommend"),
    ("recommend", "export"),
]


def log_run(record: dict) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOG_DIR / "pipeline_runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def run_task(name: str, run_id: str) -> dict:
    t0, start = time.perf_counter(), datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        result = TASKS[name]()
    except Exception as exc:
        log_run(
            {
                "run_id": run_id,
                "task": name,
                "status": "failed",
                "start": start,
                "seconds": round(time.perf_counter() - t0, 2),
                "error": f"{type(exc).__name__}: {exc}",
            }
        )
        notify_failure(name, exc, run_id)
        raise
    log_run(
        {
            "run_id": run_id,
            "task": name,
            "status": "success",
            "start": start,
            "seconds": round(time.perf_counter() - t0, 2),
            "result": result,
        }
    )
    return result


def run_all(only: str | None = None, start_from: str | None = None) -> str:
    names = list(TASKS)
    if only:
        names = [only]
    elif start_from:
        names = names[names.index(start_from) :]
    run_id = datetime.now(timezone.utc).strftime("manual__%Y%m%dT%H%M%S_") + uuid.uuid4().hex[:6]
    log.info("=== run %s: %s ===", run_id, " -> ".join(names))
    for n in names:
        log.info("--- task: %s", n)
        res = run_task(n, run_id)
        log.info("    selesai: %s", {k: v for k, v in res.items() if k != "warnings"})
    return run_id


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--only", choices=list(TASKS))
    r.add_argument("--from", dest="start_from", choices=list(TASKS))
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    try:
        run_all(args.only, args.start_from)
    except Exception:  # noqa: BLE001 - detail sudah di log/alert
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
