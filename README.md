# Pipeline Data APBD Jawa Timur — Rekomendasi Alokasi Anggaran Daerah

Proyek akhir *Praktikum Data Processing Workflow* (PENS, Sains Data Terapan). Pipeline end-to-end dari realisasi APBD
(DJPK Kemenkeu) dan indikator sosial-ekonomi (BPS Jawa Timur) untuk 38 kab/kota, 2013–2018, sampai analitik
(klaster daerah + Random Forest) dan dashboard.

> **Temuan utama (jujur):** komposisi belanja **hampir tidak menambah daya prediksi** perubahan IPM tahunan
> (R² leave-one-year-out = 0,064; model tanpa rasio belanja 0,071). "Rekomendasi" alokasi (rata-rata +0,045 poin IPM)
> setara dengan galat model (MAE 0,097), jadi **hanya bahan diskusi, bukan keputusan anggaran**. Lihat `reports/evidence/sensitivity.txt`.

## 1. Arsitektur

```mermaid
flowchart LR
  A[DJPK APBD CSV] --> I1[ingest_djpk]
  B[BPS indikator CSV] --> I2[ingest_bps]
  I1 --> V1[validate_djpk]
  I2 --> V2[validate_bps]
  V1 --> T[transform]
  V2 --> T
  T --> C[cluster K-Means]
  C --> W[(DuckDB star schema)]
  W --> Q{dq_checks 16 aturan}
  Q --> M[train_models RF per klaster]
  M --> R[recommend]
  R --> E[export dataset analitik]
  W --> D[Dashboard Streamlit]
  V1 -. baris buruk .-> X[(quarantine)]
```

Lapisan data lake (`lake/`): `raw/` (Parquet, partisi per tahun, + metadata sumber/hash/waktu) → `staging/` (lolos kontrak)
→ `curated/` (fitur) → `quarantine/` (ditolak + alasan). Warehouse: `warehouse/apbd.duckdb` (star schema, lihat `sql/01_schema.sql`).
Diagram lengkap: `docs/assets/fig_arsitektur.png`, `fig_star_schema.png`, `fig_dag.png`.

## 2. Dataset

| | DJPK (APBD) | BPS Jawa Timur |
|---|---|---|
| Berkas | `data/source/djpk_apbd_2010_2020.csv` (5.680 × 157) | `data/source/bps_indikator_jatim_2013_2018.csv` (228 baris) |
| Isi | realisasi pendapatan, belanja (kode 400–600) per pemda-tahun | IPM, TPT, kemiskinan %, PDRB per kapita |
| Pemilik | Ditjen Perimbangan Keuangan, Kemenkeu | BPS Provinsi Jawa Timur |
| Cakupan dipakai | provinsi kode `13`, 38 kab/kota, 2013–2018 | sama |
| Satuan | Rupiah → diubah ke **miliar Rp** | IPM (0–100), % , % , ribu Rp |
| Lisensi / akses | data publik; **lisensi eksplisit belum diverifikasi — TODO isi URL & tanggal akses** | kompilasi manual dari 7 berkas xlsx BPS Jatim |
| Keterbatasan | 2019 tidak tersedia; sebagian nilai berformat ilmiah 6 digit (presisi hilang); realisasi ≠ anggaran | hasil kompilasi manual, rawan salah salin |

Sampel hasil pipeline: `data/sample/analytic_apbd_jatim.csv` (228 baris). Kamus data: `docs/data_dictionary.md`.

**Catatan anomali.** `pembiayaan` Banyuwangi 2018 = −17.890.035 miliar hanya ada pada dataset hasil scraping lama
(`dataset_final_jatim.csv`); pada CSV DJPK mentah nilainya −178,9 miliar (wajar). Rekonsiliasi: `reports/evidence/rekonsiliasi.txt`.
Aturan kontrak `pembiayaan_wajar` tetap men-nullify nilai absurd dan mengimputnya dengan median klaster-tahun (`pembiayaan_imputed=True`).

## 3. Stack

Python 3.11 · pandas · PyArrow/Parquet · DuckDB · scikit-learn · Apache Airflow 2.10 (LocalExecutor + Postgres) ·
Streamlit + Plotly + GSAP · pytest · black · flake8 · Docker Compose · GitHub Actions.

## 4. Menjalankan

### Lokal (tanpa Docker)
```bash
python -m venv .venv && .venv/Scripts/activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt -r requirements-dashboard.txt
python -m src.pipeline run                            # seluruh pipeline (~11 dtk)
python -m src.pipeline run --from ingest_bps          # lanjut dari task tertentu (recovery)
streamlit run dashboard/app.py                        # dashboard http://localhost:8501
pytest                                                # 47 lulus, 1 dilewati (DagBag butuh Airflow)
black --check . && flake8
python scripts/demo_failure.py                        # demo kegagalan + recovery
```

### Docker Compose (Airflow + Postgres + dashboard)
```bash
cp .env.example .env            # ganti nilai placeholder; .env tidak di-commit
docker compose up airflow-init
docker compose up -d
# Airflow UI http://localhost:8080 (DAG: apbd_jatim_pipeline), dashboard http://localhost:8501
```
Tidak ada secret di repo; semua kredensial dari `.env` (lihat `.env.example`). Webhook alert opsional: `ALERT_WEBHOOK_URL`.

## 5. Orkestrasi, idempotensi, monitoring

* DAG `dags/data_pipeline_dag.py`: 11 task terpisah, jadwal `0 2 * * 1`, `catchup=False`, `max_active_runs=1`,
  retry 2× dengan exponential backoff, `on_failure_callback` → `src/monitoring/alerts.py`. Graf dependensi satu sumber
  (`src/pipeline.py:EDGES`) dipakai DAG, CLI, dan tes.
* Idempotent: ingestion menimpa partisi per tahun; warehouse DROP/CREATE dalam satu transaksi; run ulang → hasil identik (diuji).
* Gagal cepat: schema drift, jumlah entitas ≠ 38, atau karantina > 5 % menghentikan pipeline (`DataContractError`). Nilai buruk
  tunggal dikarantina/di-nullify dan dicatat di `audit_quarantine`.
* Log: `logs/pipeline_runs.jsonl`, `logs/alerts.jsonl`.

## 6. Struktur repo

```
contracts/   kontrak data YAML          src/ingestion|validation|transformation|warehouse|modeling|analytics|monitoring
dags/        DAG Airflow                sql/         skema star schema
tests/       unit, data_quality, dags   dashboard/   Streamlit + GSAP
scripts/     demo_failure, sensitivity, aset laporan
.github/workflows/ci.yml   lint + tes + build image (+ publish GHCR di main)
```

## 7. Perbedaan dari `CLAUDE.md` awal

Pipeline ini mengikuti brief praktikum (bukan aplikasi web). Tidak dibangun FastAPI/React; diganti dashboard Streamlit.
Dipertahankan: K-Means + RF per klaster, `RobustScaler`, fitur rasio, tahun 2013 tidak dipakai training, dataset asli tidak diubah.
Ditambah: `log1p(PDRB)` sebelum scaling (tanpa itu K=3 menghasilkan klaster singleton Kota Kediri). `delta_ipm`/`delta_kemiskinan`
tidak dipakai sebagai fitur karena bocor (target = `delta_ipm`).

## 8. Keterbatasan

* Model tidak menjelaskan perubahan IPM (R² ≈ 0,06); hubungan korelasional, bukan kausal; hanya 6 tahun × 38 daerah.
* Alokasi rekomendasi dibatasi rentang historis klaster (P10–P90) dan ±8 pp; Random Forest tidak mengekstrapolasi.
* Airflow dan Docker Compose divalidasi statis (`docker compose config`) dan lewat tes graf DAG; **belum dijalankan penuh**
  di mesin pengembang (Docker daemon mati) — jalankan sendiri dan lampirkan tangkapan layar Airflow UI & CI.
* Belum ada git history / remote; CI belum pernah berjalan di GitHub.
