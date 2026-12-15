"""Helper ingestion: hash berkas, tulis partisi Parquet per tahun (idempotent), watermark."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.config import LAKE


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def add_metadata(df: pd.DataFrame, source: Path) -> pd.DataFrame:
    df = df.copy()
    df["_source_file"] = source.name
    df["_source_sha256"] = sha256_file(source)[:16]
    df["_ingested_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return df


def write_partitions(df: pd.DataFrame, dataset: str) -> list[int]:
    """Tulis tahun=YYYY/part.parquet. Menimpa partisi yang sama => aman diulang."""
    base = LAKE / "raw" / dataset
    years = sorted(int(y) for y in df["tahun"].unique())
    for y in years:
        part = base / f"tahun={y}"
        part.mkdir(parents=True, exist_ok=True)
        df[df["tahun"] == y].to_parquet(part / "part.parquet", index=False)
    return years


def read_raw(dataset: str) -> pd.DataFrame:
    files = sorted((LAKE / "raw" / dataset).glob("tahun=*/part.parquet"))
    if not files:
        raise FileNotFoundError(f"Raw layer kosong untuk '{dataset}'. Jalankan ingestion dahulu.")
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


# --- watermark (tahun terakhir yang sudah dimuat per sumber) -------------------
def _wm_path() -> Path:
    p = LAKE / "state"
    p.mkdir(parents=True, exist_ok=True)
    return p / "watermark.json"


def get_watermark(dataset: str) -> int | None:
    p = _wm_path()
    return json.loads(p.read_text()).get(dataset) if p.exists() else None


def set_watermark(dataset: str, year: int) -> None:
    p = _wm_path()
    state = json.loads(p.read_text()) if p.exists() else {}
    state[dataset] = int(year)
    p.write_text(json.dumps(state, indent=2))
