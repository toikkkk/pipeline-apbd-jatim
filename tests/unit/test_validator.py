import copy

import numpy as np
import pandas as pd
import pytest

from src.validation.validator import DataContractError, load_contract, validate


def _contract():
    c = copy.deepcopy(load_contract("djpk_apbd"))
    c.pop("expected_entities")  # frame uji hanya berisi beberapa pemda
    return c


def _frame(n=40):
    rows = []
    for i in range(n):
        rows.append(
            {
                "nama_pemda": f"Kab. Uji {i}",
                "tahun": 2015,
                "pendapatan_total_rp": 1.0e12,
                "belanja_total_rp": 1.0e12,
                "blj_tdk_langsung_rp": 6e11,
                "blj_pegawai_rp": 4e11,
                "blj_hibah_rp": 1e10,
                "blj_bansos_rp": 1e9,
                "blj_bagi_hasil_rp": 0.0,
                "blj_bantuan_keu_rp": 1e10,
                "blj_tdk_terduga_rp": 1e9,
                "blj_langsung_rp": 4e11,
                "blj_barang_jasa_rp": 2e11,
                "blj_modal_rp": 2e11,
                "pembiayaan_rp": 5e10,
            }
        )
    return pd.DataFrame(rows)


def test_frame_valid_tanpa_karantina():
    res = validate(_frame(), _contract())
    assert len(res.valid) == 40 and res.quarantine.empty and not res.warnings


def test_kolom_wajib_hilang_fatal():
    with pytest.raises(DataContractError, match="kolom wajib hilang"):
        validate(_frame().drop(columns=["belanja_total_rp"]), _contract())


def test_nilai_di_luar_rentang_ditolak_dengan_alasan():
    df = _frame()
    df.loc[3, "belanja_total_rp"] = -5.0
    res = validate(df, _contract())
    assert len(res.valid) == 39
    rej = res.quarantine[res.quarantine["_action"] == "rejected"]
    assert "belanja_total_rp:< 10000000000" in rej.iloc[0]["_reason"]


def test_duplikat_kunci_ditolak():
    df = pd.concat([_frame(), _frame(1)], ignore_index=True)
    res = validate(df, _contract())
    assert len(res.valid) == 40
    assert res.quarantine["_reason"].str.contains("duplikat").any()


def test_pembiayaan_absurd_dikosongkan_bukan_dibuang():
    df = _frame()
    df.loc[7, "pembiayaan_rp"] = -1.789e16  # kasus Banyuwangi 2018 pada scraper lama
    res = validate(df, _contract())
    assert len(res.valid) == 40
    assert np.isnan(res.valid.loc[7, "pembiayaan_rp"])
    q = res.quarantine
    assert list(q["_action"]) == ["nullified"] and "pembiayaan_wajar" in q.iloc[0]["_reason"]


def test_selisih_total_hanya_peringatan():
    df = _frame()
    df.loc[1, "blj_langsung_rp"] = 1e11  # tdk_langsung+langsung = 70% total
    res = validate(df, _contract())
    assert len(res.valid) == 40 and res.warnings[0]["rule"] == "tdk_langsung_plus_langsung_sama_total"


def test_terlalu_banyak_karantina_menghentikan_pipeline():
    df = _frame()
    df.loc[:5, "belanja_total_rp"] = -1.0  # 6/40 = 15% > 5%
    with pytest.raises(DataContractError, match="melebihi batas"):
        validate(df, _contract())


def test_jumlah_entitas_dicek():
    c = load_contract("djpk_apbd")  # mengharapkan 38 pemda
    with pytest.raises(DataContractError, match="diharapkan 38"):
        validate(_frame(), c)
