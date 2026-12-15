# Kamus Data — `data/sample/analytic_apbd_jatim.csv` / view `v_analitik_apbd`

Satu baris = satu kab/kota × satu tahun (38 × 6 = 228). Nilai uang dalam **miliar Rp**; rasio dalam **% dari belanja_total**.

| Kolom | Tipe | Satuan | Keterangan |
|---|---|---|---|
| nama_pemda, jenis | teks | — | Nama pemda; Kabupaten / Kota |
| cluster_id, cluster_label | int, teks | — | Hasil K-Means (0 Berkembang, 1 Maju) |
| tahun | int | — | 2013–2018 |
| pendapatan_total, belanja_total | float | miliar Rp | Realisasi DJPK (kode 400, 500) |
| blj_tdk_langsung, blj_langsung | float | miliar Rp | Kode 510, 520 |
| blj_bagi_hasil, blj_tdk_terduga | float | miliar Rp | Kode 516, 518 (tidak masuk rasio) |
| pembiayaan | float | miliar Rp | Kode 600; nilai absurd di-nullify lalu diimput median klaster-tahun |
| pembiayaan_imputed | bool | — | True bila hasil imputasi |
| blj_pegawai, blj_hibah, blj_bansos, blj_bantuan_keu, blj_barang_jasa, blj_modal | float | miliar Rp | Kode 511, 514, 515, 517, 522, 523 |
| rasio_*_pct (6 kolom) | float | % | Komponen ÷ belanja_total × 100 |
| ipm | float | 0–100 | BPS |
| tpt | float | % | Tingkat pengangguran terbuka, BPS |
| kemiskinan_pct | float | % | BPS |
| pdrb_per_kapita | float | ribu Rp | BPS |
| ipm_lag1, kemiskinan_lag1 | float | seperti induk | Nilai tahun sebelumnya; NaN hanya di 2013 (by design) |
| delta_ipm, delta_kemiskinan | float | poin / pp | Selisih thd tahun sebelumnya; NaN di 2013; `delta_ipm` = target model |
| belanja_per_pdrb | float | — | belanja_total ÷ pdrb_per_kapita × 10⁶ (indikator relatif) |

Aturan validasi lengkap: `contracts/djpk_apbd.yaml`, `contracts/bps_indikator.yaml`, `src/validation/dq_checks.py`.
