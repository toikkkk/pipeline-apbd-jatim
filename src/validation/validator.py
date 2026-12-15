"""Validator berbasis kontrak data (YAML).

Aksi pelanggaran per aturan:
  quarantine -> baris ditolak, dipindah ke karantina beserta alasan
  nullify    -> nilai kolom dikosongkan, baris asli dicatat di karantina
  warn       -> hanya dicatat sebagai peringatan
Pelanggaran skema (kolom wajib hilang) dan data tidak lengkap bersifat fatal.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.config import CONTRACT_DIR, lake

log = logging.getLogger(__name__)
DTYPES = {"str": "object", "int": "Int64", "float": "float64"}


class DataContractError(Exception):
    """Pelanggaran kontrak yang membuat pipeline harus berhenti."""


@dataclass
class ValidationResult:
    valid: pd.DataFrame
    quarantine: pd.DataFrame
    warnings: list[dict] = field(default_factory=list)


def load_contract(name: str) -> dict:
    return yaml.safe_load((CONTRACT_DIR / f"{name}.yaml").read_text(encoding="utf-8"))


def _coerce(df: pd.DataFrame, columns: dict) -> pd.DataFrame:
    df = df.copy()
    for col, spec in columns.items():
        if spec["dtype"] in ("int", "float"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
            if spec["dtype"] == "int":
                df[col] = df[col].astype("Int64")
        else:
            df[col] = df[col].astype("object")
    return df


def _append(reasons: dict, idx, text: str) -> None:
    for i in idx:
        reasons.setdefault(i, []).append(text)


def validate(df: pd.DataFrame, contract: dict) -> ValidationResult:
    cols = contract["columns"]
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise DataContractError(f"[{contract['name']}] kolom wajib hilang: {missing}")

    df = _coerce(df, cols).reset_index(drop=True)
    rejected: dict[int, list[str]] = {}
    nullified: dict[int, list[str]] = {}
    warnings: list[dict] = []

    for col, spec in cols.items():
        s = df[col]
        if spec.get("required"):
            _append(rejected, df.index[s.isna()], f"{col}:null")
        if "min" in spec:
            _append(rejected, df.index[s.notna() & (s.astype(float) < spec["min"])], f"{col}:< {spec['min']}")
        if "max" in spec:
            _append(rejected, df.index[s.notna() & (s.astype(float) > spec["max"])], f"{col}:> {spec['max']}")

    dup = df.duplicated(contract["key"], keep="first")
    _append(rejected, df.index[dup], f"duplikat:{'+'.join(contract['key'])}")

    for chk in contract.get("checks", []):
        # ekspresi berasal dari berkas kontrak di repo (tepercaya), tanpa builtins
        ns = {c: df[c] for c in df.columns} | {"abs": np.abs, "isna": pd.isna}
        ok = pd.Series(eval(chk["expr"], {"__builtins__": {}}, ns), index=df.index).fillna(False).astype(bool)
        bad = df.index[~ok]
        if len(bad) == 0:
            continue
        action = chk["on_violation"]
        if action == "quarantine":
            _append(rejected, bad, chk["name"])
        elif action == "nullify":
            _append(nullified, bad, f"{chk['name']}:{chk['column']}")
            df.loc[bad, chk["column"]] = float("nan")
        else:
            warnings.append(
                {"rule": chk["name"], "rows": int(len(bad)), "keys": df.loc[bad, contract["key"]].to_dict("records")}
            )

    q_rej = _quarantine_frame(df, rejected, "rejected")
    q_null = _quarantine_frame(df, nullified, "nullified", exclude=set(rejected))
    valid = df.drop(index=list(rejected)).reset_index(drop=True)
    quarantine = pd.concat([q_rej, q_null], ignore_index=True)

    ratio = len(rejected) / max(len(df), 1)
    if ratio > contract.get("max_quarantine_ratio", 0.05):
        raise DataContractError(
            f"[{contract['name']}] {ratio:.1%} baris dikarantina, melebihi batas {contract['max_quarantine_ratio']:.0%}"
        )
    ent = contract.get("expected_entities")
    if ent and valid[ent["column"]].nunique() != ent["count"]:
        raise DataContractError(
            f"[{contract['name']}] jumlah {ent['column']} = {valid[ent['column']].nunique()}, diharapkan {ent['count']}"
        )

    log.info(
        "%s: valid=%d karantina=%d (ditolak=%d, dikosongkan=%d) peringatan=%d",
        contract["name"],
        len(valid),
        len(quarantine),
        len(rejected),
        len(nullified),
        len(warnings),
    )
    return ValidationResult(valid, quarantine, warnings)


def _quarantine_frame(df, reasons: dict, action: str, exclude: set = frozenset()) -> pd.DataFrame:
    idx = [i for i in reasons if i not in exclude]
    q = df.loc[idx].copy()
    q["_action"] = action
    q["_reason"] = ["; ".join(reasons[i]) for i in idx]
    return q


def run(dataset: str, contract_name: str) -> dict:
    """Task pipeline: raw -> staging (valid) + quarantine. Menimpa output sebelumnya."""
    from src.ingestion.common import read_raw

    raw = read_raw(dataset)
    res = validate(raw, load_contract(contract_name))
    res.valid.to_parquet(lake("staging") / f"{dataset}_valid.parquet", index=False)
    q = res.quarantine.copy()
    q.insert(0, "_source", dataset)
    qpath: Path = lake("quarantine") / f"{dataset}.parquet"
    q.to_parquet(qpath, index=False)
    return {"valid": len(res.valid), "quarantine": len(q), "warnings": res.warnings}
