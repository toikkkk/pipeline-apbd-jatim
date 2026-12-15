"""DAG Airflow: pipeline APBD Jawa Timur (DJPK x BPS) -> DuckDB -> klaster + rekomendasi.

Dependensi dan fungsi task diambil dari src.pipeline (sama dengan runner manual).
Jadwal: tiap Senin 02:00. Manual: `airflow dags trigger apbd_jatim_pipeline`.
Idempotent: tiap task menimpa output-nya sendiri, jadi aman di-retry / di-clear.
"""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from src.monitoring.alerts import airflow_failure_callback
from src.pipeline import EDGES, TASKS

default_args = {
    "owner": "toriq",
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
    "retry_exponential_backoff": True,
    "on_failure_callback": airflow_failure_callback,
}

with DAG(
    dag_id="apbd_jatim_pipeline",
    description="Ingest -> validasi -> transformasi -> DuckDB -> klaster -> RF -> rekomendasi",
    start_date=datetime(2026, 1, 1),
    schedule="0 2 * * 1",
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["data-processing-workflow", "apbd", "jatim"],
    doc_md=__doc__,
) as dag:
    ops = {
        name: PythonOperator(task_id=name, python_callable=fn, do_xcom_push=False)  # data lewat lake/, bukan XCom
        for name, fn in TASKS.items()
    }
    for upstream, downstream in EDGES:
        ops[upstream] >> ops[downstream]
