"""Fixture bersama. Pipeline dijalankan lewat subprocess dengan semua path diarahkan ke tmp,
sehingga test tidak menyentuh lake/ dan warehouse/ milik pengguna."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def make_env(base: Path, **overrides) -> dict:
    env = os.environ.copy()
    env.update(
        PROJECT_ROOT=str(ROOT),
        DATA_DIR=str(base / "data"),
        LAKE_DIR=str(base / "lake"),
        WAREHOUSE_PATH=str(base / "warehouse" / "apbd.duckdb"),
        MODEL_PATH=str(base / "models" / "ml_models.pkl"),
        LOG_DIR=str(base / "logs"),
        REPORT_DIR=str(base / "reports"),
        SRC_DJPK=str(ROOT / "data" / "source" / "djpk_apbd_2010_2020.csv"),
        SRC_BPS=str(ROOT / "data" / "source" / "bps_indikator_jatim_2013_2018.csv"),
    )
    env.update({k: str(v) for k, v in overrides.items()})
    return env


def run_pipeline(env: dict, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "src.pipeline", "run", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


@pytest.fixture(scope="session")
def pipeline_env(tmp_path_factory):
    """Jalankan pipeline penuh sekali; kembalikan (env, base_dir)."""
    base = tmp_path_factory.mktemp("pipeline")
    env = make_env(base)
    proc = run_pipeline(env)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return env, base
