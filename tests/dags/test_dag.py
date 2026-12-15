"""Pengujian DAG. Struktur diuji tanpa Airflow; DagBag penuh dijalankan bila Airflow terpasang
(di dalam image Docker). File DAG selalu diparse lewat AST agar test tetap bermakna di CI ringan."""

import ast
from graphlib import TopologicalSorter

import pytest

from src.pipeline import EDGES, TASKS
from tests.conftest import ROOT

DAG_FILE = ROOT / "dags" / "data_pipeline_dag.py"


def test_dependensi_membentuk_graf_tanpa_siklus_dan_urutan_konsisten():
    deps = {t: set() for t in TASKS}
    for up, down in EDGES:
        assert up in TASKS and down in TASKS
        deps[down].add(up)
    order = list(TopologicalSorter(deps).static_order())  # raise CycleError bila ada siklus
    assert set(order) == set(TASKS)
    pos = {t: i for i, t in enumerate(TASKS)}  # runner manual mengeksekusi urutan TASKS
    assert all(pos[u] < pos[d] for u, d in EDGES)


def test_dua_ingestion_berjalan_paralel():
    roots = {t for t in TASKS if t not in {d for _, d in EDGES}}
    assert roots == {"ingest_djpk", "ingest_bps"}


def test_file_dag_memakai_sumber_tunggal_dan_pengaturan_aman():
    src = DAG_FILE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    assert any(isinstance(n, ast.ImportFrom) and n.module == "src.pipeline" for n in ast.walk(tree))
    for needle in (
        'dag_id="apbd_jatim_pipeline"',
        "catchup=False",
        "max_active_runs=1",
        '"retries": 2',
        "on_failure_callback",
        "do_xcom_push=False",
    ):
        assert needle in src, needle


def test_dagbag_tanpa_error_impor():
    pytest.importorskip("airflow")
    from airflow.models import DagBag

    bag = DagBag(dag_folder=str(ROOT / "dags"), include_examples=False)
    assert not bag.import_errors, bag.import_errors
    dag = bag.dags["apbd_jatim_pipeline"]  # bukan get_dag(): itu query DB metadata yang kosong di CI
    assert set(dag.task_ids) == set(TASKS)
    for up, down in EDGES:
        assert down in dag.get_task(up).downstream_task_ids
