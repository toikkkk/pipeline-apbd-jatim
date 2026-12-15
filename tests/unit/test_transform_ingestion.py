import pandas as pd
import pytest

from src.config import KODE_DJPK
from src.ingestion import common, djpk
from src.transformation.transform import build_features


def _apbd(years=(2013, 2014, 2015)):
    rows = []
    for y in years:
        r = {"nama_pemda": "Kab. Uji", "tahun": y}
        r |= {f"{n}_rp": 1e9 for n in KODE_DJPK.values()}
        r |= {"belanja_total_rp": 2e12, "blj_pegawai_rp": 1e12, "blj_modal_rp": 4e11, "pembiayaan_rp": float("nan")}
        rows.append(r)
    return pd.DataFrame(rows)


def _bps(years=(2013, 2014, 2015)):
    n = len(years)
    return pd.DataFrame(
        {
            "nama_pemda": "Kab. Uji",
            "tahun": list(years),
            "ipm": [60.0, 61.0, 61.5][:n],
            "tpt": 3.0,
            "kemiskinan_pct": [20.0, 19.0, 18.5][:n],
            "pdrb_per_kapita": 20000.0,
        }
    )


def test_konversi_miliar_dan_rasio_persen():
    out = build_features(_apbd(), _bps())
    r = out.iloc[0]
    assert r["belanja_total"] == pytest.approx(2000.0)
    assert r["rasio_pegawai_pct"] == pytest.approx(50.0)  # 1000/2000
    assert r["rasio_modal_pct"] == pytest.approx(20.0)


def test_lag_dan_delta_tahun_pertama_kosong():
    out = build_features(_apbd(), _bps())
    assert pd.isna(out.loc[out["tahun"] == 2013, "delta_ipm"]).all()
    assert out.loc[out["tahun"] == 2014, "delta_ipm"].iloc[0] == pytest.approx(1.0)
    assert out.loc[out["tahun"] == 2015, "delta_kemiskinan"].iloc[0] == pytest.approx(-0.5)


def test_lag_tidak_menyeberangi_tahun_yang_hilang():
    a, b = _apbd((2013, 2015)), _bps((2013, 2015))
    out = build_features(a, b)
    assert pd.isna(out.loc[out["tahun"] == 2015, "ipm_lag1"]).all()  # 2014 tidak ada


def test_join_kehilangan_terlalu_banyak_gagal():
    with pytest.raises(ValueError, match="Join kehilangan"):
        build_features(_apbd(), _bps((2013,)))


def test_extract_djpk_hanya_kabkota_jatim():
    df = djpk.extract()
    df = df[df["tahun"].between(2013, 2018)]
    assert df["nama_pemda"].nunique() == 38 and len(df) == 228
    assert not df["nama_pemda"].str.contains("Prov|se-").any()
    assert df["pendapatan_total_rp"].gt(0).all()  # notasi ilmiah "1.26E+12" terbaca numerik


def test_ingestion_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(common, "LAKE", tmp_path)
    monkeypatch.setattr(djpk, "get_watermark", lambda d: None)
    monkeypatch.setattr(djpk, "set_watermark", lambda d, y: None)
    df = djpk.extract()
    df = common.add_metadata(df[df["tahun"].between(2013, 2018)], djpk.SRC_DJPK)
    common.write_partitions(df, "djpk")
    first = common.read_raw("djpk").drop(columns="_ingested_at")
    common.write_partitions(df, "djpk")  # ulang => partisi ditimpa, bukan ditambah
    second = common.read_raw("djpk").drop(columns="_ingested_at")
    assert len(first) == len(second) == 228
    pd.testing.assert_frame_equal(
        first.sort_values(["nama_pemda", "tahun"]).reset_index(drop=True),
        second.sort_values(["nama_pemda", "tahun"]).reset_index(drop=True),
    )


def test_kolom_sumber_hilang_gagal(tmp_path):
    bad = tmp_path / "x.csv"
    pd.DataFrame({"wilayah": ["a"]}).to_csv(bad, index=False)
    with pytest.raises(ValueError, match="Kolom sumber DJPK hilang"):
        djpk.extract(bad)
