# Panduan Demo (±10 menit)

## 0. Satu kalimat inti (hafalkan)

> "Saya membangun pipeline data end-to-end: data APBD dan BPS masuk sebagai Parquet, divalidasi pakai kontrak data,
> dimuat ke star schema DuckDB, dijaga 16 aturan kualitas, diorkestrasi Airflow, lalu dipakai untuk klaster daerah dan
> model rekomendasi. Hasil modelnya lemah (R² 0,06) dan saya laporkan apa adanya."

## 1. Alur data (urutan yang harus Anda ceritakan)

```
DJPK CSV ─┐                                      ┌─ quarantine (baris/nilai buruk + alasan)
          ├─ 1 ingest → Parquet raw (per tahun) ─┤
BPS CSV  ─┘            ↓                         │
              2 validate (kontrak YAML) ─────────┘
                       ↓ staging
              3 transform (miliar Rp, rasio %, lag)
                       ↓
              4 cluster (K-Means, K=2)
                       ↓
              5 load_warehouse (DuckDB star schema)
                       ↓
              6 dq_checks (16 aturan SQL)  ← gerbang: gagal = berhenti
                       ↓
              7 train_models (Random Forest per klaster)
                       ↓
              8 recommend  →  9 export  →  Dashboard
```

Tiga kata kunci yang harus bisa dijelaskan:
- **Idempotent**: dijalankan 2× hasilnya sama (partisi ditimpa, tabel DROP/CREATE).
- **Kontrak data**: aturan skema + validasi di YAML. Aksi: *quarantine* (buang baris), *nullify* (kosongkan satu nilai), *warn*.
- **Gerbang kualitas**: model hanya dilatih kalau 16/16 aturan lulus.

## 2. Persiapan SEBELUM demo (lakukan malam ini)

```powershell
cd "C:\Users\thori\Downloads\Semester 5\Data processing workblow\project"
.\.venv\Scripts\activate
$env:PYTHONUTF8 = "1"          # agar karakter Δ, ², dll. tampil di terminal Windows
python -m src.pipeline run          # pastikan sukses (±11 dtk); data dashboard siap
pytest -q                           # 47 passed, 1 skipped (±1 menit)
python scripts/demo_failure.py      # latihan skenario gagal
```

Jika ingin menampilkan **Airflow** (disarankan karena brief memintanya):
1. Nyalakan **Docker Desktop** dan tunggu sampai status *running*.
2. `copy .env.example .env`, lalu isi `POSTGRES_PASSWORD`, `AIRFLOW_ADMIN_PASSWORD`, dan `FERNET_KEY`
   (perintah pembuat key ada di komentar `.env.example`; butuh `pip install cryptography`).
3. `docker compose up airflow-init` lalu `docker compose up -d`.
4. Buka http://localhost:8080 (login sesuai `.env`) → DAG `apbd_jatim_pipeline`.
5. **Coba sampai sukses minimal sekali sebelum demo.** Airflow dan Docker belum pernah dijalankan di proyek ini,
   jadi kemungkinan ada error yang baru muncul saat itu (build image, izin folder, dsb.). Kalau macet, tampilkan
   `python -m src.pipeline run` sebagai pengganti dan jelaskan DAG lewat grafik di laporan (Gambar 3).

## 3. Skenario demo (urutan + yang diucapkan)

| Menit | Aksi | Ucapkan |
|---|---|---|
| 0–1 | Slide/laporan: Gambar 1 (arsitektur) | Masalah, dua sumber data, lapisan raw → staging → curated → warehouse |
| 1–2 | Tunjukkan folder: `contracts/`, `src/`, `dags/`, `tests/` | Modular, satu tahap satu modul |
| 2–4 | **Airflow UI**: Graph view → Trigger DAG → Grid hijau → klik satu task, lihat log | 11 task terpisah, retry 2×, backoff, jadwal Senin 02:00 |
| 4–5 | `python -m src.pipeline run` (bila tanpa Airflow) | Setiap task mencatat durasi dan hasil; DQ 16/16 |
| 5–6 | DuckDB: `python -c "import duckdb; c=duckdb.connect('warehouse/apbd.duckdb', read_only=True); print(c.sql('select nama_pemda,tahun,ipm,cluster_label from v_analitik_apbd limit 5').df())"` | Star schema, 228 baris fakta, 1.368 baris komponen |
| 6–8 | `python scripts/demo_failure.py` | (1) nilai absurd → di-nullify + imputasi, pipeline lanjut. (2) kolom `ipm` hilang → pipeline **berhenti**, alert tercatat. (3) perbaiki, jalankan ulang → pulih, tanpa duplikasi |
| 8–9 | `pytest -q` (atau tunjukkan hasil di laporan) | 47 tes: unit, data quality, idempotensi, skenario gagal, DAG |
| 9–10 | `streamlit run dashboard/app.py` → Beranda, Klaster, Rekomendasi | Insight + **keterbatasan: R² 0,064** |

Jika waktu pendek: lewati pytest (tunjukkan angkanya di laporan) dan Detail/Simulasi di dashboard.

## 4. Temuan analitik (untuk menutup demo)

- 2 klaster: **Berkembang** (27 kabupaten) dan **Maju** (11 daerah: semua kota + Gresik + Sidoarjo); silhouette 0,379.
- IPM naik ±0,65 poin/tahun (67,6 → 70,8); klaster Maju ±10 poin di atas Berkembang.
- Model Random Forest: **R² 0,064**, MAE 0,097 (baseline 0,097). Tanpa rasio belanja malah 0,071.
  → komposisi belanja **tidak** menjelaskan perubahan IPM tahunan pada data ini.
- Rekomendasi (+0,045 poin rata-rata) lebih kecil dari galat model → hanya bahan diskusi.
- Jangan menyembunyikan ini; dosen menghargai kejujuran, dan ablasi/sensitivitas Anda membuktikannya.

## 5. Pertanyaan yang mungkin ditanyakan

| Pertanyaan | Jawaban singkat |
|---|---|
| Kenapa Parquet? | Kolumnar, tipe terjaga, kecil; partisi per tahun → inkremental dan idempotent |
| Kenapa DuckDB, bukan Postgres? | Data kecil, tanpa server, SQL penuh. Postgres dipakai Airflow untuk metadata |
| Bagaimana idempotent? | Overwrite partisi, DROP/CREATE satu transaksi, seed tetap; ada tes `test_idempotency` |
| Kalau task gagal? | Task hilir tidak jalan, alert (log/JSONL/webhook), retry 2× backoff, lalu rerun dari task gagal (`--from`) |
| Beda quarantine/nullify/warn? | Buang baris / kosongkan satu nilai / hanya catat |
| Kenapa RobustScaler dan log PDRB? | Outlier Kediri & Surabaya; tanpa log, K=3 membuat klaster tunggal Kediri |
| Kenapa leave-one-year-out? | Menghindari bocoran antar-tahun; meniru prediksi tahun yang belum terlihat |
| Kenapa R² rendah, apa gunanya? | ΔIPM kecil dan banyak faktor tak ada di data; nilai proyek ada di pipeline, bukan modelnya |
| Anomali Banyuwangi −17,89 juta miliar? | Hanya ada di dataset scraping lama; di CSV DJPK mentah −178,9 miliar. Aturan `pembiayaan_wajar` tetap menangkapnya |
| Skala besar? | Executor terdistribusi, object storage, warehouse server; kontrak dan graf DAG tetap |
| Bagian mana yang belum dijalankan? | Jujur: Airflow/Docker/CI GitHub belum dieksekusi penuh bila Anda belum mencobanya sebelum demo |

## 6. Hal yang dicek 30 menit sebelum demo

- [ ] `python -m src.pipeline run` sukses (data dashboard ada)
- [ ] Docker Desktop menyala; `docker compose ps` semua *healthy* (bila pakai Airflow)
- [ ] Browser: Airflow (8080) dan dashboard (8501) terbuka
- [ ] Terminal font besar; kamera menyala (syarat brief)
- [ ] Laporan .docx dibuka di halaman Gambar 1 dan Gambar 3 sebagai cadangan
