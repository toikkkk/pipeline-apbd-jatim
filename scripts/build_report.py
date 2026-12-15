"""Bangun laporan akhir (.docx) dengan gaya mengikuti 'Praktikum Data Processing Workflow.docx'.

python scripts/build_report.py      (setelah scripts/make_report_assets.py)
"""

import ast
import json
import re
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
A = ROOT / "docs" / "assets"
EV = ROOT / "reports" / "evidence"
OUT = ROOT / "laporan" / "Laporan Akhir - Pipeline Data APBD Jawa Timur.docx"
FONT = "Times New Roman"
BLUE, YELLOW, GREYFILL, PLACEHOLDER = "5B9BD5", "FFC000", "EEF2F7", "FFF2CC"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Inches(8.5), Inches(11)
for m in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, m, Cm(2.54))

st = doc.styles["Normal"]
st.font.name, st.font.size = FONT, Pt(12)
st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.15
for name in ("List Bullet", "List Number", "Caption"):
    doc.styles[name].font.name = FONT
    doc.styles[name].font.size = Pt(12 if name != "Caption" else 10)
    doc.styles[name].font.color.rgb = RGBColor(0, 0, 0)

fig_no = [0]
tab_no = [0]


# ------------------------------------------------------------------ helpers
def shade(cell, hex_fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def run(p, text, bold=False, italic=False, size=None, color=None):
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    r.font.name = FONT
    r._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    if size:
        r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    return r


def para(text="", bold=False, italic=False, align="justify", size=None, after=None, container=None):
    p = (container or doc).add_paragraph()
    p.alignment = {
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "left": WD_ALIGN_PARAGRAPH.LEFT,
    }[align]
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    _rich(p, text, bold, italic, size)
    return p


def _rich(p, text, bold=False, italic=False, size=None):
    """Mendukung **tebal**, *miring*, dan `kode` secara sederhana."""
    for tok in re.split(r"(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*?\*)", text):
        if not tok:
            continue
        if tok.startswith("**"):
            run(p, tok[2:-2], bold=True, italic=italic, size=size)
        elif tok.startswith("`"):
            r = run(p, tok[1:-1], bold=bold, italic=italic, size=(size or 12) - 1)
            r.font.name = "Courier New"
            r._element.rPr.rFonts.set(qn("w:eastAsia"), "Courier New")
        elif tok.startswith("*") and len(tok) > 2:
            run(p, tok[1:-1], bold=bold, italic=True, size=size)
        else:
            run(p, tok, bold=bold, italic=italic, size=size)


def h1(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(14), Pt(6)
    p.paragraph_format.keep_with_next = True
    run(p, text.upper(), bold=True, size=14)


def h2(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(8), Pt(4)
    p.paragraph_format.keep_with_next = True
    run(p, text, bold=True, size=12)


def bullets(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(2)
        _rich(p, it)


def numbered(items):
    for i, it in enumerate(items, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(0.9), Cm(-0.6)
        p.paragraph_format.space_after = Pt(2)
        _rich(p, f"{i}. {it}")


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_picture(container_paragraph, path, width_in=6.3, max_h_in=6.4):
    w, h = Image.open(path).size
    width = min(width_in, max_h_in * w / h)
    container_paragraph.add_run().add_picture(str(path), width=Inches(width))


def caption(kind, text):
    n = fig_no if kind == "Gambar" else tab_no
    n[0] += 1
    p = para(f"{kind} {n[0]}. {text}", italic=True, align="center", size=10, after=10)
    p.paragraph_format.keep_with_next = kind == "Tabel"
    return p


def figure(name, text, width=6.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    add_picture(p, A / name, width)
    caption("Gambar", text)


def table(header, rows, widths=None, size=10, title=None):
    if title:
        caption("Tabel", title)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        shade(c, BLUE)
        c.paragraphs[0].paragraph_format.space_after = Pt(0)
        run(c.paragraphs[0], h, bold=True, size=size, color="FFFFFF")
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].paragraphs[0].paragraph_format.space_after = Pt(0)
            _rich(cells[i].paragraphs[0], str(v), size=size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    if len(rows) <= 16:
        keep_together(t)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return t


def evidence(image, analysis, title="Input & Output", width=6.2):
    """Tabel 1 kolom ala laporan referensi: header biru, gambar, baris 'Analisis' kuning, teks."""
    t = doc.add_table(rows=4, cols=1)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    shade(t.rows[0].cells[0], BLUE)
    t.rows[0].cells[0].paragraphs[0].paragraph_format.space_after = Pt(0)
    run(t.rows[0].cells[0].paragraphs[0], title, bold=True, color="FFFFFF")
    p = t.rows[1].cells[0].paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    add_picture(p, A / image if not str(image).startswith("/") else image, width, max_h_in=6.0)
    shade(t.rows[2].cells[0], YELLOW)
    t.rows[2].cells[0].paragraphs[0].paragraph_format.space_after = Pt(0)
    run(t.rows[2].cells[0].paragraphs[0], "Analisis", bold=True)
    c = t.rows[3].cells[0]
    c.paragraphs[0].paragraph_format.space_after = Pt(2)
    chunks = analysis if isinstance(analysis, list) else [analysis]
    _rich(c.paragraphs[0], chunks[0])
    c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for extra in chunks[1:]:
        q = c.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        q.paragraph_format.space_after = Pt(2)
        _rich(q, extra)
    for r in (0, 2):
        t.rows[r].cells[0].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
    for r in range(3):  # header + gambar + label Analisis selalu satu halaman dengan awal teks
        for q in t.rows[r].cells[0].paragraphs:
            q.paragraph_format.keep_with_next = True
        t.rows[r]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def keep_together(t, last_free=True):
    """Baris tidak terpotong dan menempel ke baris berikutnya (kecuali baris terakhir)."""
    n = len(t.rows)
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if i < n - 1:
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True


def todo_box(text):
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    shade(t.rows[0].cells[0], PLACEHOLDER)
    p = t.rows[0].cells[0].paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    run(p, "[BUKTI YANG HARUS DILAMPIRKAN MAHASISWA] ", bold=True, size=10, color="9C2A00")
    run(p, text, size=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def code(path, func=None, lines=None, title=None, max_lines=48, note=None):
    """Kutipan kode dari repo (dibaca saat build, jadi selalu sama dengan berkas aktual)."""
    f = ROOT / path
    src = f.read_text(encoding="utf-8")
    if func:
        node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == func)
        txt = "\n".join(src.splitlines()[node.lineno - 1 : node.end_lineno])
    elif lines:
        txt = "\n".join(src.splitlines()[lines[0] - 1 : lines[1]])
    else:
        txt = src.rstrip()
    rows = txt.splitlines()
    if len(rows) > max_lines:
        rows = rows[:max_lines] + [f"# ... ({len(txt.splitlines()) - max_lines} baris lagi, lihat berkas)"]
    t = doc.add_table(rows=2, cols=1)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    shade(t.rows[0].cells[0], BLUE)
    t.rows[0].cells[0].paragraphs[0].paragraph_format.space_after = Pt(0)
    t.rows[0].cells[0].paragraphs[0].paragraph_format.keep_with_next = True
    run(
        t.rows[0].cells[0].paragraphs[0],
        f"Kode: {path}" + (f"  ::  {func}()" if func else ""),
        bold=True,
        size=10,
        color="FFFFFF",
    )
    shade(t.rows[1].cells[0], "F4F4F4")
    p = t.rows[1].cells[0].paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    for k, ln in enumerate(rows):
        r = run(p, ln.replace("\t", "    ") + ("\n" if k < len(rows) - 1 else ""), size=7.5)
        r.font.name = "Courier New"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Courier New")
    if note:
        para(note, italic=True, size=10, after=2)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


# ------------------------------------------------------------------ data
met = pd.read_parquet(ROOT / "lake" / "curated" / "model_metrics.parquet")
rec = pd.read_parquet(ROOT / "lake" / "curated" / "rekomendasi.parquet")
sens = pd.read_csv(ROOT / "reports" / "sensitivity.csv")
dq = json.loads((ROOT / "reports" / "dq_results.json").read_text())
m_all = met[met["klaster"] == "semua"].set_index("model")
GAIN_MEAN, GAIN_MAX = rec["estimasi_gain_ipm"].mean(), rec["estimasi_gain_ipm"].max()
assert abs(GAIN_MEAN - 0.045) < 0.001 and dq["passed"] == dq["total"] == 16

# ================================================================== COVER
para("", after=30)
para("LAPORAN AKHIR", bold=True, align="center", size=14, after=0)
para("Praktikum Data Processing Workflow", bold=True, align="center", size=14, after=12)
para(
    "Pipeline Data End-to-End Realisasi APBD Jawa Timur 2013–2018 dan Sistem Rekomendasi Alokasi Anggaran Daerah",
    bold=True,
    align="center",
    size=13,
    after=16,
)
para("Dosen Pengampu :", align="center", after=0)
para("Isbat Uzzin Nadhori, S.Kom., M.T", bold=True, align="center", after=24)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run().add_picture(str(A / "logo_pens.png"), width=Cm(5))
para("", after=18)
para("Disusun oleh:", align="center", after=0)
para("Moch Toriq Hisam", bold=True, align="center", after=0)
para("3324600055", align="center", after=0)
para("Sains Data Terapan B", align="center", after=30)
para("POLITEKNIK ELEKTRONIKA NEGERI SURABAYA", bold=True, align="center", after=0)
para("DEPARTEMEN TEKNIK INFORMATIKA DAN KOMPUTER", bold=True, align="center", after=0)
para("PROGRAM STUDI SAINS DATA TERAPAN", bold=True, align="center", after=0)
para("2026", bold=True, align="center")
page_break()

h1("Daftar Isi")
for line in [
    "1. Pendahuluan",
    "2. Sumber Data dan Dataset",
    "3. Arsitektur Pipeline",
    "4. Implementasi Pipeline",
    "5. Analisis Sains Data",
    "6. Dashboard",
    "7. Pertanyaan dan Pembahasan",
    "8. Keterbatasan, Risiko, dan Pengembangan",
    "9. Kesimpulan",
    "Daftar Pustaka",
    "Lampiran A – Struktur Repository",
    "Lampiran B – Pemenuhan Deliverable dan Bukti yang Masih Harus Dilampirkan",
    "Lampiran C – Cara Mereproduksi",
    "Lampiran D – Tabel Rekomendasi 38 Kab/Kota",
]:
    para(line, align="left", after=2)
page_break()

# ================================================================== 1
h1("1. Pendahuluan")
h2("1.1 Latar Belakang dan Topik")
para(
    "Belanja daerah (APBD) sering dibahas dari sisi besar anggarannya, padahal komposisinya — berapa persen untuk pegawai, "
    "belanja modal, barang dan jasa, bantuan sosial, hibah, dan bantuan keuangan — yang menentukan ruang gerak daerah. "
    "Proyek ini membangun **pipeline data end-to-end** yang mengambil realisasi APBD 38 kabupaten/kota Jawa Timur dari DJPK Kemenkeu "
    "dan indikator sosial-ekonomi dari BPS Jawa Timur (2013–2018), membersihkan dan memvalidasinya, menyimpannya dalam data warehouse "
    "star schema, lalu menghasilkan satu keluaran analitik utama: **profil klaster daerah dan rekomendasi komposisi belanja** "
    "berdasarkan model Random Forest per klaster."
)
h2("1.2 Tujuan")
bullets(
    [
        "Membangun pipeline modular: ingestion → penyimpanan raw Parquet → validasi berbasis kontrak data → transformasi → warehouse DuckDB (star schema) → analitik.",
        "Mengorkestrasi pipeline dengan Apache Airflow (task terpisah, retry, idempotent) dan menyediakan monitoring serta notifikasi kegagalan.",
        "Menjamin kualitas data (kontrak, karantina, 16 aturan data-quality SQL) dan mendemonstrasikan satu skenario gagal beserta pemulihannya.",
        "Menyediakan CI (lint + tes) dan deployment Docker Compose yang dapat direproduksi tanpa menyimpan secret di repository.",
        "Menghasilkan EDA dan satu keluaran analitik yang dapat ditelusuri sampai ke dataset hasil pipeline, serta dashboard untuk menyajikannya.",
    ]
)
h2("1.3 Pertanyaan Analitik")
para(
    "Apakah komposisi belanja daerah membantu menjelaskan perubahan IPM tahun berikutnya, dan bila ya, komposisi seperti apa yang "
    "diasosiasikan dengan perbaikan IPM terbesar pada tiap kelompok daerah? Pertanyaan ini dijawab dengan jujur: bukti statistik yang "
    "diperoleh **lemah** (Bab 5), sehingga rekomendasi diposisikan sebagai alat eksplorasi, bukan dasar keputusan anggaran."
)
h2("1.4 Ruang Lingkup")
para(
    "38 kabupaten/kota Jawa Timur, tahun 2013–2018 (228 observasi pemda-tahun); data tahunan, nilai realisasi. Tidak mencakup data "
    "2019 ke atas (tidak tersedia pada berkas DJPK yang dipakai) dan tidak membuat klaim sebab-akibat."
)

# ================================================================== 2

h2("1.5 Alat dan Versi")
table(
    ["Komponen", "Teknologi", "Fungsi"],
    [
        ["Bahasa", "Python 3.13 lokal; 3.11 pada Docker/CI", "Seluruh pipeline, analitik, dashboard"],
        ["Pengolahan data", "pandas, NumPy, PyArrow (Parquet)", "Ingestion, transformasi, penyimpanan lake"],
        ["Warehouse", "DuckDB", "Star schema, query analitik, DQ SQL"],
        ["Machine learning", "scikit-learn (KMeans, RandomForestRegressor, RobustScaler)", "Klaster dan model ΔIPM"],
        ["Orkestrasi", "Apache Airflow 2.10.5 (LocalExecutor, Postgres)", "DAG, jadwal, retry, callback"],
        ["Dashboard", "Streamlit, Plotly, GSAP 3.12", "Visualisasi dan animasi"],
        ["Kualitas kode", "pytest, black, flake8", "Tes, format, lint"],
        ["Deployment / CI", "Docker, Docker Compose, GitHub Actions", "Lingkungan reproducible dan pipeline CI/CD"],
    ],
    widths=[3.2, 6.8, 6.2],
    title="Teknologi yang digunakan.",
)
para(
    "Versi pustaka pada mesin pengembangan (dari `reports/evidence/versi.txt`): "
    + (EV / "versi.txt").read_text(encoding="utf-8").replace("\n", "; ")
    + "."
)

h1("2. Sumber Data dan Dataset")
table(
    ["Aspek", "DJPK (APBD)", "BPS Jawa Timur"],
    [
        [
            "Berkas",
            "djpk_apbd_2010_2020.csv (5.680 baris × 157 kolom)",
            "bps_indikator_jatim_2013_2018.csv (228 baris)",
        ],
        ["Pemilik", "Direktorat Jenderal Perimbangan Keuangan, Kementerian Keuangan", "BPS Provinsi Jawa Timur"],
        [
            "Isi",
            "Realisasi pendapatan, belanja (tidak langsung, langsung, rinci per jenis), pembiayaan; kode `<kode>_r` = realisasi Rupiah",
            "IPM, TPT, persentase penduduk miskin, PDRB per kapita",
        ],
        [
            "Cakupan dipakai",
            "Provinsi kode 13 (Jawa Timur), 38 kab/kota, 2013–2018 (baris provinsi dan agregat dibuang)",
            "Sama; dikompilasi manual dari 7 berkas xlsx BPS Jatim",
        ],
        ["Satuan", "Rupiah → dikonversi ke miliar Rp", "IPM 0–100; TPT %; miskin %; PDRB ribu Rp"],
        [
            "Lisensi / akses",
            "Data publik pemerintah. **Lisensi eksplisit dan URL unduhan belum diverifikasi; tanggal akses ≈ Mei 2026 (dari tanggal berkas)**",
            "Data publik BPS; kompilasi manual oleh penulis",
        ],
        [
            "Keterbatasan",
            "Tahun 2019 tidak ada; sebagian nilai tersimpan notasi ilmiah 6 digit (presisi hilang); realisasi, bukan anggaran",
            "Kompilasi manual → risiko salah salin; hanya 6 tahun",
        ],
    ],
    widths=[2.6, 7.2, 6.4],
    title="Metadata sumber data.",
)
h2("2.1 Pemetaan Kode DJPK")
table(
    ["Kode", "Komponen", "Kolom hasil"],
    [
        ["400", "Pendapatan", "pendapatan_total"],
        [
            "500 / 510 / 520",
            "Belanja total / tidak langsung / langsung",
            "belanja_total, blj_tdk_langsung, blj_langsung",
        ],
        [
            "511, 514, 515, 517",
            "Pegawai, hibah, bansos, bantuan keuangan",
            "blj_pegawai, blj_hibah, blj_bansos, blj_bantuan_keu",
        ],
        ["516, 518", "Bagi hasil, belanja tak terduga", "blj_bagi_hasil, blj_tdk_terduga"],
        ["522, 523", "Barang & jasa, modal", "blj_barang_jasa, blj_modal"],
        ["600", "Pembiayaan", "pembiayaan"],
    ],
    widths=[3.6, 6.4, 6.2],
    title="Pemetaan kode DJPK ke kolom analitik.",
)
h2("2.2 Temuan Rekonsiliasi terhadap Dataset Lama")
para(
    "Sebelum proyek ini, penulis memiliki dataset hasil scraping (`dataset_final_jatim.csv`) yang mencatat anomali "
    "`pembiayaan` Kab. Banyuwangi 2018 = −17.890.035 miliar Rp. Pipeline ini membangun ulang dataset langsung dari CSV DJPK "
    "mentah, lalu merekonsiliasinya dengan dataset lama:"
)
bullets(
    [
        "Semua komponen belanja rinci (pegawai, modal, barang & jasa, dst.) **identik** (selisih ≤ 0,005 miliar) untuk 228 baris; IPM dan kemiskinan identik.",
        "Pada CSV DJPK mentah, pembiayaan Banyuwangi 2018 = **−178,9 miliar** (wajar). Nilai −17,89 juta miliar hanya ada pada dataset scraping lama — "
        "kemungkinan salah parse (faktor 10⁵), bukan kesalahan sumber resmi.",
        "Perbedaan lain seluruhnya di tahun 2018: pendapatan_total berbeda pada 7 baris (maks 265,6 miliar), belanja_total 11 baris (maks 111,1 miliar), pembiayaan 9 baris. "
        "Akibatnya rasio belanja pada baris tersebut berbeda hingga 3,9 poin persentase.",
        'Isu "jumlah tidak langsung + langsung ≠ total pada 3 kota (2018)" pada dataset lama **tidak muncul** pada data turunan CSV mentah; aturan tetap dipasang sebagai peringatan.',
    ]
)
para(
    "Detail angka rekonsiliasi disimpan di `reports/evidence/rekonsiliasi.txt` dan dapat diulang dengan skrip `scripts/make_report_assets.py`. "
    "Karena sumber mentah dipakai, nilai absurd tidak perlu diperbaiki manual; aturan kontrak `pembiayaan_wajar` tetap menjaga bila anomali serupa muncul lagi (Bab 4.9)."
)

# ================================================================== 3

h2("2.3 Profil Dataset Hasil Pipeline")
para(
    "Dataset analitik berisi 228 baris (38 pemda × 6 tahun) dan 34 kolom. Statistik deskriptif menunjukkan ketimpangan yang besar antar daerah: "
    "PDRB per kapita berkisar Rp10,3 juta sampai Rp378,8 juta (Kota Kediri) dengan simpangan baku lebih besar daripada rata-rata, sedangkan IPM berkisar 52,5–81,7."
)
evidence(
    "term_profil.png",
    [
        "Tidak ada nilai kosong pada kolom inti. NaN hanya muncul pada `ipm_lag1`, `kemiskinan_lag1`, `delta_ipm`, `delta_kemiskinan` sebanyak 38 baris (seluruhnya tahun 2013), sesuai desain karena data 2012 tidak ada.",
        "Rasio pegawai rata-rata 45,7 % dengan sebaran 22,7–66,6 %; rasio modal rata-rata 19,4 %. Sebaran lebar inilah yang memberi variasi bagi klasterisasi.",
    ],
)
h2("2.4 Kontrak Data (Data Contract)")
para(
    "Setiap sumber memiliki kontrak YAML yang menjadi satu-satunya definisi skema dan aturan validasi: nama kolom sumber, tipe, wajib/tidak, rentang nilai, jumlah entitas yang diharapkan, ambang karantina, dan aturan lintas kolom dengan aksi pelanggarannya."
)
code("contracts/djpk_apbd.yaml", max_lines=45)

h1("3. Arsitektur Pipeline")
figure("fig_arsitektur.png", "Arsitektur dan aliran data pipeline APBD Jawa Timur.")
para(
    "Pipeline berlapis (*medallion*) di folder `lake/`: **raw** (Parquet apa adanya, dipartisi per tahun, ditambah metadata sumber, hash berkas, waktu ingest) → "
    "**staging** (baris yang lolos kontrak) → **curated** (fitur dan hasil model) → **quarantine** (baris/nilai bermasalah beserta alasannya). "
    "Warehouse DuckDB (`warehouse/apbd.duckdb`) dimuat dari lapisan curated."
)
table(
    ["Keputusan", "Pilihan", "Alasan"],
    [
        ["Format raw", "Parquet partisi per tahun", "Kolumnar, tipe terjaga, overwrite per partisi = idempotent"],
        [
            "Warehouse",
            "DuckDB (star schema)",
            "Tanpa server, SQL penuh, cocok untuk 228 × 30 data; Postgres dipakai Airflow untuk metadata",
        ],
        [
            "Kontrak data",
            "YAML + validator sendiri",
            "Deklaratif, mudah ditinjau; aksi per aturan: quarantine / nullify / warn",
        ],
        ["Gagal cepat", "Schema drift, jumlah entitas ≠ 38, karantina > 5 %", "Cegah data buruk mengalir ke hilir"],
        ["Idempotensi", "Overwrite partisi + DROP/CREATE satu transaksi", "Run ulang tidak menggandakan baris (diuji)"],
        [
            "Orkestrasi",
            "Airflow 2.10 (LocalExecutor + Postgres)",
            "Syarat brief; DAG dibangun dari satu daftar dependensi (`src/pipeline.py`)",
        ],
        ["Dashboard", "Streamlit + Plotly + GSAP", "Cepat dibangun, membaca langsung dari DuckDB (read-only)"],
    ],
    widths=[3.0, 5.4, 7.8],
    title="Keputusan desain utama.",
)
h2("3.1 Star Schema")
figure("fig_star_schema.png", "Star schema pada DuckDB.", width=6.0)
para(
    "Grain `fact_apbd` = satu pemda × satu tahun (228 baris). `fact_belanja_komponen` memecah belanja menjadi enam komponen (1.368 baris = 228 × 6). "
    "Dimensi: `dim_pemda`, `dim_tahun`, `dim_cluster`, `dim_komponen`. Tabel `audit_quarantine` mencatat setiap nilai/baris yang dikarantina atau di-nullify. "
    "View `v_analitik_apbd` menggabungkan semuanya menjadi dataset analitik tunggal yang diekspor ke `data/sample/analytic_apbd_jatim.csv`."
)
h2("3.2 Lineage Keluaran Analitik")
para(
    "CSV DJPK + CSV BPS → `lake/raw/*` → `lake/staging/*_valid.parquet` → `lake/curated/apbd_jatim_clean.parquet` → `apbd_jatim_clustered.parquet` → "
    "tabel DuckDB (`fact_apbd`, `fact_belanja_komponen`, ...) → view `v_analitik_apbd` → model (`models/ml_models.pkl`) → `lake/curated/rekomendasi.parquet` / `fact_rekomendasi` → dashboard. "
    "Setiap hasil di Bab 5 dibaca dari lapisan-lapisan ini, bukan dari berkas terpisah."
)

# ================================================================== 4
h1("4. Implementasi Pipeline")
h2("4.1 Eksekusi Pipeline Penuh")
para(
    "Pipeline dijalankan dengan satu perintah. Setiap task mencatat durasi dan hasil ke `logs/pipeline_runs.jsonl`. Satu run penuh memakan ± 11 detik."
)
evidence(
    "term_pipeline.png",
    [
        "Sebelas task berjalan berurutan sesuai dependensi: dua ingestion → dua validasi → transformasi → klaster → muat warehouse → DQ gate → latih model → rekomendasi → ekspor. "
        "Dari 228 baris DJPK dan 228 baris BPS, semuanya lolos validasi (karantina 0), menghasilkan 228 × 32 kolom fitur, K = 2 klaster (silhouette 0,379), "
        "`fact_apbd` 228 baris dan `fact_belanja_komponen` 1.368 baris.",
        "Gerbang DQ lulus 16/16 sebelum model dilatih; bila ada aturan gagal, task `dq_checks` melempar `DataQualityError` dan task hilir tidak berjalan.",
    ],
)

h2("4.2 Ingestion")
para(
    "`src/ingestion/` membaca CSV sumber, memilih Jawa Timur (provinsi kode `13`, membuang pemda `0` dan `--`), mengubah kode `<kode>_r` menjadi kolom bernama, "
    "menambah metadata (`_source`, `_ingested_at`, `_sha256`, `_run_id`) dan menulis Parquet dipartisi per `tahun`. Ingestion bersifat **inkremental** "
    "memakai watermark tahun terakhir (`lake/state/watermark.json`); menimpa partisi yang sama menjamin idempotensi. "
    "Skema sumber BPS diperiksa: kolom hilang (schema drift) langsung menghentikan task."
)


code(
    "src/ingestion/common.py",
    func="write_partitions",
    note="Setiap partisi tahun ditimpa (overwrite), sehingga menjalankan ingestion dua kali menghasilkan data yang sama (idempotent).",
)
code("src/ingestion/djpk.py", func="extract", max_lines=30)
evidence(
    "term_lake.png",
    "Isi `lake/` setelah satu run penuh: `raw/` terpartisi per tahun (`tahun=2013` ... `tahun=2018`) untuk dua sumber, `staging/` berisi data lolos validasi, `curated/` berisi fitur, klaster, model, dan rekomendasi, `quarantine/` berisi baris bermasalah (kosong pada run normal), serta `state/watermark.json`.",
)
evidence(
    "term_raw.png",
    "Lapisan raw menyimpan nilai asli DJPK dalam Rupiah (notasi ilmiah) ditambah metadata lineage: `_source_file`, `_source_sha256`, dan `_ingested_at`. Hash SHA-256 memungkinkan memastikan data berasal dari berkas sumber yang sama, dan partisi tahun mendukung ingestion inkremental.",
)

h2("4.3 Kontrak Data dan Validasi")
para(
    "Kontrak data berada di `contracts/*.yaml`: tipe, wajib-isi, rentang min/maks per kolom, daftar entitas yang diharapkan (38 pemda), dan aturan lintas kolom dengan aksi pelanggaran."
)
table(
    ["Aturan", "Ekspresi (ringkas)", "Aksi"],
    [
        ["pembiayaan_wajar", "|pembiayaan| ≤ belanja_total (atau kosong)", "nullify → diimput median klaster-tahun"],
        [
            "komponen_tidak_melebihi_total",
            "pegawai + modal + barang_jasa ≤ belanja_total × 1,001",
            "quarantine (baris)",
        ],
        ["pendapatan_belanja_sebanding", "belanja dan pendapatan tidak berbeda > 3×", "quarantine (baris)"],
        ["tdk_langsung_plus_langsung_sama_total", "selisih ≤ 5 % dari belanja_total", "warn"],
        ["Rentang kolom (IPM 0–100, persen 0–100, uang ≥ 0)", "min/max per kolom", "quarantine"],
        ["Fatal: schema drift, entitas ≠ 38, karantina > 5 %", "—", "pipeline berhenti (DataContractError)"],
    ],
    widths=[5.0, 7.0, 4.2],
    title="Aturan kontrak data DJPK (ringkas).",
)


code(
    "src/validation/validator.py",
    func="validate",
    max_lines=70,
    note="Validator membaca kontrak, memaksa tipe, memeriksa rentang dan aturan lintas kolom, lalu memisahkan baris menjadi valid / dikarantina / di-nullify. Aturan memakai `eval` terbatas (tanpa builtins) hanya pada ekspresi dari berkas kontrak yang ditulis pengembang.",
)

h2("4.4 Transformasi")
para(
    "`src/transformation/transform.py` menggabungkan (inner join) data DJPK dan BPS pada `(nama_pemda, tahun)`, mengonversi Rupiah ke **miliar Rp**, menghitung enam rasio belanja "
    "(persen dari belanja total), `belanja_per_pdrb`, fitur lag (`ipm_lag1`, `kemiskinan_lag1`) dan delta (`delta_ipm`, `delta_kemiskinan`), serta jenis daerah (Kabupaten/Kota). "
    "Lag bernilai NaN pada 2013 *by design* (tidak ada data 2012) dan 2013 dikeluarkan dari pelatihan. Rasio dipakai sebagai fitur utama, bukan nominal."
)


code("src/transformation/transform.py", func="build_features", max_lines=40)

h2("4.5 Penyimpanan: DuckDB Star Schema")
evidence(
    "term_tables.png",
    "Warehouse berisi empat dimensi (`dim_pemda` 38, `dim_tahun` 6, `dim_cluster` 2, `dim_komponen` 6), dua tabel fakta utama, tabel hasil model "
    "(`fact_model_metrics`, `fact_model_importance`, `fact_rekomendasi`), dan `audit_quarantine`.",
)
evidence(
    "term_analitik.png",
    "View `v_analitik_apbd` menyatukan fakta dan dimensi sehingga satu `SELECT` cukup untuk analisis. Kota Surabaya dan Kota Malang memimpin IPM 2018, "
    "sedangkan klaster dan rasio belanja tersedia di baris yang sama — dasar dari seluruh analisis di Bab 5.",
)


code(
    "sql/01_schema.sql",
    lines=(1, 56),
    max_lines=56,
    note="Skema dibuat ulang (DROP lalu CREATE) pada setiap load dalam satu transaksi sehingga idempotent. Karena DuckDB membatasi FK saat rebuild, integritas referensial divalidasi oleh aturan `fk_*_valid` pada dq_checks.",
)
evidence(
    "term_desc.png",
    "`DESCRIBE fact_apbd` memperlihatkan kolom kunci (`pemda_key`, `tahun_key`), nilai uang (miliar Rp), dan rasio (%).",
)
evidence(
    "term_agregat.png",
    "Contoh query analitik pada view `v_analitik_apbd`: rata-rata IPM, kemiskinan, dan rasio belanja per klaster per tahun. Klaster Maju konsisten ±10 poin IPM di atas klaster Berkembang pada semua tahun, sedangkan porsi belanja pegawai klaster Berkembang lebih tinggi.",
)

h2("4.6 Data Quality: 16 Aturan SQL")
evidence(
    "term_dq.png",
    [
        "Pemeriksaan dijalankan **pada warehouse**: jumlah pemda = 38; grid lengkap pemda × tahun; PK unik; FK pemda/tahun/komponen/klaster valid; enam komponen per pemda-tahun; "
        "IPM 0–100; persen 0–100; nilai uang positif; rasio wajar (55–110 %); pembiayaan tidak null; lag null hanya di 2013; lompatan IPM wajar; pembiayaan tidak absurd.",
        'Hasil: 16/16 lulus dengan 0 pelanggaran, disimpan di `reports/dq_results.json` dan ditampilkan pada halaman "Kualitas & Pipeline" dashboard.',
    ],
)


code(
    "src/validation/dq_checks.py",
    lines=(11, 27),
    max_lines=20,
    note="Setiap aturan adalah satu SQL yang mengembalikan jumlah pelanggaran; seluruh aturan harus bernilai 0.",
)

h2("4.7 Orkestrasi dengan Airflow")
figure("fig_dag.png", "Graph view DAG `apbd_jatim_pipeline` (dihasilkan dari daftar dependensi yang sama dengan DAG).")
para(
    "DAG `apbd_jatim_pipeline` (`dags/data_pipeline_dag.py`): sebelas task terpisah (`PythonOperator`), jadwal mingguan `0 2 * * 1`, `catchup=False`, `max_active_runs=1`, "
    "retry 2× dengan exponential backoff, `on_failure_callback` ke modul alert, dan tanpa XCom besar (data lewat lake). Dependensi diambil dari `src/pipeline.py:EDGES`, "
    "sehingga CLI, DAG, dan tes memakai satu sumber kebenaran. DAG dapat dipicu manual (*Trigger DAG*) maupun terjadwal."
)
todo_box(
    "Tangkapan layar Airflow UI (Docker Compose berjalan): (1) daftar DAG apbd_jatim_pipeline, (2) Graph view, (3) Grid view satu run sukses, (4) log salah satu task. "
    "Jalankan: cp .env.example .env; docker compose up airflow-init; docker compose up -d; buka http://localhost:8080. "
    "Catatan: di mesin pengembang Docker daemon tidak aktif sehingga Airflow belum pernah dijalankan; yang tervalidasi baru struktur DAG (tes graf/AST) dan docker compose config."
)


code(
    "dags/data_pipeline_dag.py",
    max_lines=45,
    note="Task dan dependensi dibangkitkan dari `src/pipeline.py`, jadi graf DAG, CLI, dan tes tidak bisa berbeda.",
)

h2("4.8 Pengujian")
table(
    ["Kategori", "Berkas", "Jumlah", "Yang diuji"],
    [
        [
            "Unit",
            "tests/unit/*",
            "20",
            "validator kontrak (quarantine/nullify/warn/fatal), transformasi (konversi, rasio, lag), ingestion (watermark, partisi), imputasi klaster, alert",
        ],
        [
            "Data quality",
            "tests/data_quality/test_warehouse_dq.py",
            "20",
            "16 aturan SQL + ukuran tabel + konsistensi view pada warehouse hasil run penuh",
        ],
        [
            "Idempotensi",
            "tests/data_quality/test_idempotency.py",
            "1",
            "Run ulang pipeline → jumlah baris dan isi tidak berubah",
        ],
        [
            "Skenario gagal",
            "tests/data_quality/test_failure_scenarios.py",
            "3",
            "Nilai absurd, schema drift, IPM di luar rentang",
        ],
        [
            "DAG",
            "tests/dags/test_dag.py",
            "4",
            "Graf, jadwal, retry, callback (AST); DagBag penuh dilewati lokal karena Airflow tidak mendukung Windows",
        ],
    ],
    widths=[2.4, 5.6, 1.4, 6.8],
    title="Ringkasan pengujian (47 lulus, 1 dilewati).",
)
evidence(
    "term_pytest.png",
    "47 tes lulus dan 1 dilewati dalam ± 52 detik. Satu tes yang dilewati adalah DagBag penuh (butuh paket Airflow); tes itu dijalankan di dalam image Airflow pada job CI `docker`. "
    "Tes data-quality menjalankan pipeline penuh di folder sementara melalui variabel lingkungan, sehingga tidak mengotori data proyek.",
)


code(
    "tests/unit/test_validator.py",
    lines=(1, 40),
    max_lines=40,
    note="Contoh tes unit validator: nilai di luar rentang dikarantina, aturan nullify mengosongkan nilai tanpa membuang baris.",
)
code(
    "tests/data_quality/test_idempotency.py",
    max_lines=25,
    note="Tes idempotensi menjalankan pipeline dua kali dan memastikan isi warehouse tidak berubah.",
)

h2("4.9 Monitoring, Notifikasi, dan Demonstrasi Kegagalan")
para(
    "Kegagalan task memanggil `notify_failure`: menulis log `ERROR ALERT ...`, menambah baris JSON ke `logs/alerts.jsonl`, dan — bila `ALERT_WEBHOOK_URL` diisi di `.env` — "
    "mengirim POST ke webhook (Slack/Discord/dll.). Di Airflow, fungsi yang sama dipasang sebagai `on_failure_callback`. Skrip `scripts/demo_failure.py` mendemonstrasikan tiga skenario pada folder sementara:"
)
numbered(
    [
        "**Skenario lunak** — `pembiayaan` Banyuwangi 2018 disuntik −17.890.035 miliar. Pipeline tetap sukses; nilai di-nullify, dicatat di `audit_quarantine`, lalu diimput median klaster-tahun (179,9 miliar, `pembiayaan_imputed = True`).",
        "**Skenario keras** — kolom `ipm` pada sumber BPS diganti nama (schema drift). Task `ingest_bps` gagal, pipeline berhenti dengan exit code 1, alert terekam.",
        "**Pemulihan** — sumber diperbaiki, pipeline dijalankan ulang dengan `--from ingest_bps`; 228 baris, tanpa duplikasi, karantina 0, DQ 16/16.",
    ]
)
evidence(
    "term_demo.png",
    [
        "Alert berisi nama task, jenis error, dan pesan (`Kolom sumber BPS hilang: ['ipm']`), cukup bagi operator untuk menemukan sebab tanpa membuka log penuh. "
        "Pemulihan idempoten: `fact_apbd` tetap 228 baris setelah run ulang, bukti tidak ada penggandaan data.",
        "Yang belum didemonstrasikan: pengiriman alert ke endpoint webhook sungguhan (hanya log + JSONL yang diuji).",
    ],
)


code("src/monitoring/alerts.py", max_lines=46)
evidence(
    "term_runlog.png",
    'Setiap task menulis satu baris JSON (run id, nama task, status, durasi, hasil) ke `logs/pipeline_runs.jsonl`. Log ini dipakai halaman "Kualitas & Pipeline" pada dashboard dan memudahkan audit durasi per task: `train_models` adalah task terlama (± 6 detik), sisanya di bawah 1 detik.',
)

h2("4.10 CI/CD dan Deployment")
para(
    "`.github/workflows/ci.yml` memiliki tiga job: **lint-test** (`black --check`, `flake8`, `pytest` dengan laporan JUnit), **docker** (`docker compose config`, build image Airflow, "
    "menjalankan tes DAG/DagBag di dalam image), dan **publish-image** (hanya di `main`, ke GHCR memakai `GITHUB_TOKEN` bawaan). "
    "`docker-compose.yml` menjalankan Postgres, `airflow-init`, webserver, scheduler, dan dashboard. Semua kredensial berasal dari `.env` (tidak di-commit); "
    "`.env.example` hanya berisi placeholder."
)
evidence(
    "term_lint.png",
    "`black` menyatakan 42 berkas sudah terformat dan `flake8` tidak menemukan pelanggaran (maks. 120 karakter; E501 dikecualikan untuk berkas tes, dashboard, dan SQL DQ).",
)
evidence(
    "term_compose.png",
    "`docker compose --env-file .env.example config -q` tidak mengeluarkan error: berkas Compose valid secara sintaks dan interpolasi variabel. "
    "Ini **validasi statis**; image belum dibangun dan layanan belum dijalankan karena Docker daemon pada mesin pengembang tidak aktif.",
)
todo_box(
    "Tangkapan layar GitHub Actions (setelah git init, commit, dan push ke GitHub): ringkasan run hijau untuk job lint-test, docker, publish-image; tautan repository; "
    "serta pull request/commit history. Belum ada git history pada proyek ini."
)

# ================================================================== 5

code(".github/workflows/ci.yml", max_lines=62)
code("Dockerfile", max_lines=12)
code(
    "docker-compose.yml",
    lines=(1, 45),
    max_lines=45,
    note="Layanan: postgres (metadata Airflow), airflow-init, webserver, scheduler, dashboard. Kredensial dibaca dari `.env` melalui `${VAR}`.",
)
code(
    ".env.example",
    max_lines=12,
    note="Hanya placeholder; berkas `.env` asli tercantum di `.gitignore` sehingga tidak ada secret di repository.",
)

h1("5. Analisis Sains Data")
para("Seluruh analisis memakai dataset keluaran pipeline (`v_analitik_apbd` / `data/sample/analytic_apbd_jatim.csv`).")
h2("5.1 Analisis Data Eksploratif (EDA)")
figure("fig_eda_ipm.png", "Sebaran IPM per tahun dan rata-rata IPM per klaster.")
para(
    "IPM naik stabil sekitar 0,65 poin per tahun (rata-rata 67,6 pada 2013 menjadi 70,8 pada 2018). Kesenjangan antarklaster konsisten ±10 poin dan hampir tidak menyempit."
)
figure("fig_eda_mix.png", "Komposisi belanja rata-rata per klaster (2018).")
para(
    "Daerah klaster Berkembang menghabiskan porsi pegawai lebih besar (± 40,0 %) dibanding klaster Maju (± 37,4 %); klaster Maju lebih banyak pada barang & jasa, "
    "klaster Berkembang pada bantuan keuangan. Selisih ini kecil dibanding variasi antar daerah dalam satu klaster."
)
figure("fig_eda_corr.png", "Korelasi Spearman antar variabel utama (228 pemda-tahun).", width=5.2)
table(
    ["Rasio belanja", "Korelasi dengan IPM", "Korelasi dengan kemiskinan"],
    [
        ["Barang & jasa", "+0,58", "−0,57"],
        ["Bantuan keuangan", "−0,37", "+0,46"],
        ["Pegawai", "−0,31", "+0,24"],
        ["Modal", "+0,09", "−0,16"],
        ["Bansos", "−0,03", "−0,01"],
        ["Hibah", "0,00", "+0,01"],
    ],
    widths=[5, 5.5, 5.5],
    title="Korelasi Spearman rasio belanja (level, bukan perubahan).",
)
para(
    "Korelasi pada **level** IPM cukup kuat untuk barang & jasa dan bantuan keuangan, tetapi sebagian besar mencerminkan perbedaan struktural kota vs kabupaten "
    "(kota: IPM tinggi dan porsi barang & jasa tinggi), bukan efek belanja. Karena itu model diarahkan pada **perubahan** IPM (ΔIPM) yang mengendalikan karakteristik daerah."
)


_d18 = pd.read_csv(ROOT / "data" / "sample" / "analytic_apbd_jatim.csv")
_a = _d18[_d18["tahun"] == 2018].sort_values("ipm", ascending=False)
_b = _d18[_d18["tahun"] == 2013].set_index("nama_pemda")["ipm"]
_rk = pd.concat([_a.head(5), _a.tail(5)])
table(
    [
        "Peringkat",
        "Kab/Kota",
        "Klaster",
        "IPM 2018",
        "Kenaikan IPM 2013–2018",
        "Kemiskinan 2018 (%)",
        "Rasio pegawai (%)",
    ],
    [
        [
            i + 1 if i < 5 else 34 + (i - 5),
            r["nama_pemda"],
            r["cluster_label"].split(" - ")[1],
            f"{r['ipm']:.2f}",
            f"+{r['ipm'] - _b[r['nama_pemda']]:.2f}",
            f"{r['kemiskinan_pct']:.2f}",
            f"{r['rasio_pegawai_pct']:.1f}",
        ]
        for i, (_, r) in enumerate(_rk.iterrows())
    ],
    widths=[1.7, 3.6, 2.3, 1.8, 2.6, 2.2, 2.0],
    size=9,
    title="Lima daerah dengan IPM tertinggi dan terendah (2018).",
)
para(
    "Lima teratas seluruhnya daerah perkotaan/industri klaster Maju, sedangkan lima terbawah kabupaten dengan kemiskinan tertinggi. Kenaikan IPM 2013–2018 lebih besar pada daerah ber-IPM rendah (efek *catch-up*), yang menjelaskan mengapa `ipm_lag1` menjadi fitur terpenting pada model (Bab 5.3)."
)

h2("5.2 Klasterisasi K-Means")
para(
    "Fitur klaster: enam rasio belanja, IPM, kemiskinan, TPT, dan PDRB per kapita (rata-rata 2013–2018 per pemda). PDRB ditransformasi `log1p` lalu semua fitur di-*scale* dengan `RobustScaler`, "
    "karena Kota Kediri dan Kota Surabaya merupakan outlier alami. Tanpa `log1p`, K = 3 menghasilkan klaster tunggal Kota Kediri. K dipilih dari rentang 2–6 dengan silhouette tertinggi."
)
figure("fig_klaster.png", "Pemilihan K (kiri) dan pemetaan klaster pada IPM vs PDRB per kapita (kanan).")
table(
    ["Klaster", "Anggota", "Ciri"],
    [
        [
            "0 – Berkembang",
            "27 kabupaten",
            "IPM rata-rata 66,1; kemiskinan 13,8 %; PDRB/kapita ± Rp23 juta; bantuan keuangan menonjol",
        ],
        [
            "1 – Maju",
            "11 daerah (semua kota + Gresik, Sidoarjo)",
            "IPM rata-rata 76,9; kemiskinan 7,3 %; PDRB/kapita ± Rp82 juta; barang & jasa menonjol",
        ],
    ],
    widths=[3.2, 4.8, 8.2],
    title="Profil klaster (K = 2, silhouette 0,379).",
)
para(
    "Silhouette 0,379 menunjukkan struktur klaster sedang: pemisahan jelas antara kota/daerah industri dan kabupaten, tetapi bukan pemisahan tajam. Keluaran klaster juga dipakai untuk mengimputasi `pembiayaan` yang di-nullify."
)


code("src/modeling/clustering.py", func="choose_k", max_lines=12)

h2("5.3 Model Random Forest per Klaster")
para(
    "Target: `delta_ipm` (perubahan IPM tahun t terhadap t−1). Fitur: enam rasio belanja tahun t, `ipm_lag1`, `kemiskinan_lag1`, `tpt`, `log_pdrb`. "
    "`delta_ipm` dan `delta_kemiskinan` tidak dipakai sebagai fitur karena merupakan target/turunannya (kebocoran). Tahun 2013 dikeluarkan (lag NaN) sehingga 190 observasi. "
    "Satu Random Forest (300 pohon, `min_samples_leaf=3`, `max_features=0,6`) dilatih per klaster. Evaluasi memakai **leave-one-year-out** (melatih pada lima tahun, menguji pada tahun yang ditinggalkan) "
    "agar tidak ada bocoran antar-tahun, dibandingkan dengan baseline rata-rata dan model **ablasi** (tanpa rasio belanja)."
)
table(
    ["Model", "n", "MAE", "RMSE", "R²"],
    [
        [
            i.replace("_", " "),
            int(m_all.loc[i, "n"]),
            f"{m_all.loc[i, 'mae']:.3f}",
            f"{m_all.loc[i, 'rmse']:.3f}",
            f"{m_all.loc[i, 'r2']:.3f}",
        ]
        for i in ["rf_klaster", "rf_tanpa_belanja", "baseline_rata2"]
    ],
    widths=[5.5, 2, 2.6, 2.6, 2.6],
    title="Evaluasi leave-one-year-out (semua klaster).",
)
figure("fig_model.png", "Perbandingan R² model utama, ablasi, dan baseline (kiri); uji sensitivitas formulasi (kanan).")
figure("fig_importance.png", "Feature importance Random Forest tiap klaster.")
para(
    f"**Hasil inti (jujur):** R² model = **{m_all.loc['rf_klaster', 'r2']:.3f}**, MAE {m_all.loc['rf_klaster', 'mae']:.3f} vs baseline {m_all.loc['baseline_rata2', 'mae']:.3f}. "
    f"Model **tanpa** rasio belanja justru sedikit lebih baik (R² {m_all.loc['rf_tanpa_belanja', 'r2']:.3f}). Artinya komposisi belanja tidak menambah kemampuan menjelaskan perubahan IPM tahunan. "
    "Fitur terpenting adalah `kemiskinan_lag1` dan `ipm_lag1` (efek *catch-up*: daerah dengan IPM rendah naik lebih cepat), bukan rasio belanja."
)


code(
    "src/modeling/regression.py",
    func="evaluate_loyo",
    max_lines=24,
    note="Pada setiap putaran satu tahun disisihkan sebagai data uji dan model dilatih pada tahun lain, per klaster. Variasi `rf_tanpa_belanja` dan `baseline_rata2` dihitung pada loop yang sama.",
)

h2("5.4 Uji Sensitivitas")
table(
    ["Kode", "Formulasi", "n", "R²", "MAE", "R² baseline"],
    [
        [
            r["eksperimen"].split(" ", 1)[0],
            r["eksperimen"].split(" ", 1)[1].strip(),
            int(r["n"]),
            f"{r['r2']:.3f}",
            f"{r['mae']:.3f}",
            f"{r['r2_baseline_rata2']:.3f}",
        ]
        for _, r in sens.iterrows()
    ],
    widths=[1.2, 8.2, 1.2, 1.7, 1.7, 2.2],
    size=9,
    title="Sensitivitas formulasi model (leave-one-year-out).",
)
para(
    "Dugaan bahwa pengaruh belanja bersifat tertunda (B, C) hanya memberi R² 0,086–0,103 dan model tanpa rasio (B0, C0) hampir sama baiknya. "
    "Memprediksi perubahan kemiskinan (D, D0) bahkan lebih buruk dari rata-rata (R² negatif). Model global tanpa klaster (E) tidak lebih baik daripada model per klaster. "
    "Kesimpulan tidak berubah di semua variasi: **sinyal komposisi belanja terhadap perubahan tahunan sangat lemah pada data ini**."
)

h2("5.5 Rekomendasi Alokasi")
para(
    "Untuk tiap pemda, rekomendasi dicari dengan *constrained random search*: 3.000 komposisi kandidat (distribusi Dirichlet) dengan **total enam rasio tetap sama** dengan realisasi 2018, "
    "tiap rasio dibatasi pada rentang P10–P90 klaster dan maksimal ±8 poin persentase dari realisasi; dipilih kandidat dengan prediksi ΔIPM tertinggi. "
    "Pembatasan ini mencegah rekomendasi yang tidak realistis dan menghindari ekstrapolasi Random Forest."
)
figure(
    "fig_rekomendasi.png",
    "Contoh rekomendasi untuk daerah dengan estimasi kenaikan terbesar (kiri) dan sebaran estimasi gain 38 daerah (kanan).",
)
para(
    f"Estimasi kenaikan ΔIPM rata-rata **{GAIN_MEAN:.3f} poin** (maksimum {GAIN_MAX:.3f}). Angka ini **lebih kecil dari galat model (MAE 0,097)**, sehingga berada dalam rentang noise. "
    "Secara rata-rata rekomendasi menaikkan porsi belanja pegawai (+3,1 pp) dan modal (+2,0 pp) serta menurunkan barang & jasa (−2,1 pp) dan bantuan keuangan (−2,0 pp). "
    "Arah ini hanya sebagian sejalan dengan korelasi level (barang & jasa berkorelasi positif dengan IPM, tetapi rekomendasi menurunkannya), tanda bahwa pola tersebut berasal dari model yang lemah, bukan bukti sebab-akibat. "
    'Rekomendasi sebaiknya dibaca sebagai "arah yang konsisten dengan pola historis klaster", bukan target kebijakan.'
)


code("src/analytics/scoring.py", func="recommend_one", max_lines=26)

h2("5.6 Ketertelusuran")
para(
    "Hasil Bab 5 dapat direproduksi dengan `python -m src.pipeline run` → `scripts/sensitivity_analysis.py` → `scripts/make_report_assets.py`; setiap angka di tabel berasal dari "
    "`lake/curated/model_metrics.parquet`, `reports/sensitivity.csv`, dan `lake/curated/rekomendasi.parquet`, yang dibangun dari tabel warehouse."
)

# ================================================================== 6
h1("6. Dashboard")
para(
    "Dashboard Streamlit (`dashboard/app.py`) membaca langsung dari DuckDB (koneksi read-only singkat) dan model `.pkl`. Animasi bergaya GSAP (hitung naik KPI, reveal teks, bar yang tumbuh, "
    "alur pipeline SVG) dirender dalam komponen HTML dengan *progressive enhancement*: bila CDN GSAP tak terjangkau, konten tetap tampil tanpa animasi. "
    "Setiap halaman memuat peringatan keterbatasan model."
)
for img, cap, desc in [
    (
        "dash_beranda.jpg",
        "Halaman Beranda.",
        "Ringkasan: 38 kab/kota, 228 observasi, 16/16 DQ lulus, R² 0,06, tiga temuan, tren IPM dan komposisi belanja per klaster.",
    ),
    (
        "dash_klaster.jpg",
        "Halaman Klaster Daerah.",
        "Profil klaster, scatter IPM vs PDRB, treemap belanja, pemilihan K.",
    ),
    (
        "dash_detail.jpg",
        "Halaman Detail Daerah.",
        "Tren komposisi belanja, IPM dan kemiskinan, pendapatan vs belanja untuk satu daerah.",
    ),
    (
        "dash_rekomendasi.jpg",
        "Halaman Rekomendasi.",
        "Perbandingan realisasi vs rekomendasi per komponen, tabel nominal (belanja total tetap), ranking 12 daerah; peringatan R² rendah ditampilkan di atas.",
    ),
    (
        "dash_simulasi.jpg",
        "Halaman Simulasi What-If.",
        "Geser porsi belanja, lihat prediksi ΔIPM; peringatan otomatis bila nilai di luar rentang historis klaster (P10–P90).",
    ),
    (
        "dash_kualitas.jpg",
        "Halaman Kualitas & Pipeline.",
        "Alur pipeline animasi, hasil 16 aturan DQ, karantina, alert kegagalan, durasi task, evaluasi model.",
    ),
]:
    figure(img, cap, width=6.4)
    para(desc, size=11)

# ================================================================== 7
h1("7. Pertanyaan dan Pembahasan")
para("**1. Mengapa data mentah disimpan sebagai Parquet dan dipartisi per tahun?**", align="left", after=2)
para(
    "Parquet menyimpan tipe data secara kolumnar sehingga tidak ada kehilangan tipe seperti pada CSV, ukurannya kecil, dan cepat dibaca sebagian kolom. Partisi per tahun membuat ingestion inkremental (hanya tahun baru) dan idempotent (partisi yang sama cukup ditimpa), serta menjaga data mentah sebagai sumber kebenaran yang tidak diubah."
)
para("**2. Bagaimana pipeline menjamin idempotensi?**", align="left", after=2)
para(
    "Ingestion menimpa partisi per tahun; staging dan curated ditulis ulang utuh; warehouse dibangun dengan DROP lalu CREATE dalam satu transaksi; model dilatih dengan seed tetap. Tes `test_idempotency` menjalankan pipeline dua kali dan membandingkan hasilnya. Akibatnya menjalankan ulang task (retry Airflow, backfill, pemulihan manual) tidak menggandakan data."
)
para("**3. Apa beda karantina, nullify, dan warn pada kontrak data?**", align="left", after=2)
para(
    "Karantina memindahkan seluruh baris yang melanggar ke `lake/quarantine` beserta alasannya (data tidak dapat dipercaya); nullify hanya mengosongkan satu nilai yang jelas salah (mis. pembiayaan absurd) lalu mengimputasinya sambil menyimpan jejak di `audit_quarantine`; warn hanya mencatat peringatan karena penyimpangan diketahui dan tidak mengganggu analisis. Bila karantina melewati 5 %, pipeline berhenti karena itu menandakan masalah di sumber, bukan baris tunggal."
)
para("**4. Apa yang terjadi bila sebuah task gagal di tengah pipeline?**", align="left", after=2)
para(
    "Task hilir tidak dijalankan (dependensi tidak terpenuhi), `notify_failure` mencatat alert (log, JSONL, webhook opsional), dan Airflow mencoba ulang hingga dua kali dengan exponential backoff. Karena setiap task idempotent, operator cukup memperbaiki sumber lalu menjalankan ulang dari task yang gagal (`--from <task>` atau *Clear* di Airflow). Hal ini didemonstrasikan pada skenario schema drift di Bab 4.9."
)
para("**5. Mengapa DuckDB dan bukan PostgreSQL sebagai warehouse?**", align="left", after=2)
para(
    "Data hanya 228 baris pada 30 kolom dan dikonsumsi oleh proses batch serta dashboard tunggal; DuckDB tidak membutuhkan server, mendukung SQL analitik penuh, dan membaca Parquet langsung. Postgres tetap dipakai oleh Airflow untuk metadata. Bila pengguna bersamaan atau data bertambah besar, skema SQL yang sama dapat dipindahkan ke Postgres/warehouse server."
)
para("**6. Mengapa memakai RobustScaler dan log PDRB?**", align="left", after=2)
para(
    "PDRB per kapita Kota Kediri (Rp378,8 juta) dan Kota Surabaya jauh di atas rata-rata (Rp39,9 juta). Bila memakai StandardScaler, outlier menggeser mean dan simpangan baku sehingga fitur lain tertekan; RobustScaler memakai median dan IQR. Tanpa transformasi `log1p`, K = 3 menghasilkan klaster tunggal Kota Kediri yang tidak informatif."
)
para("**7. Mengapa evaluasi memakai leave-one-year-out, bukan pembagian acak?**", align="left", after=2)
para(
    "Observasi satu daerah antar tahun saling berkorelasi; pembagian acak akan memasukkan tahun tetangga ke data latih dan menggelembungkan skor. Menyisihkan satu tahun utuh meniru situasi nyata: memprediksi tahun yang belum pernah dilihat model. Hasilnya R² 0,064, jauh lebih rendah dari yang akan terlihat pada pembagian acak, tetapi lebih jujur."
)
para("**8. Mengapa hasil model lemah, dan apakah rekomendasi masih layak dipakai?**", align="left", after=2)
para(
    "Perubahan IPM tahunan kecil (±0,6 poin) dan dipengaruhi banyak faktor yang tidak ada pada data (kesehatan, pendidikan, kebijakan pusat, kondisi makro), sedangkan komposisi belanja berubah pelan dan hanya ada 6 tahun × 38 daerah. Ablasi menunjukkan model tanpa rasio belanja sama baiknya. Maka rekomendasi hanya layak sebagai eksplorasi dan bahan diskusi; keputusan anggaran memerlukan data per urusan/fungsi dan desain kausal."
)
para("**9. Bagaimana pipeline dapat diskalakan?**", align="left", after=2)
para(
    "Ingestion sudah inkremental dan terpartisi; untuk data jauh lebih besar perlu executor terdistribusi (Celery/Kubernetes), penyimpanan objek (S3/GCS) untuk lake, warehouse server (Postgres/BigQuery), dan model registry. Kode transformasi berbasis pandas dapat diganti DuckDB SQL atau Spark tanpa mengubah kontrak data maupun graf DAG."
)

h1("8. Keterbatasan, Risiko, dan Pengembangan")
bullets(
    [
        "**Daya prediksi model rendah** (R² 0,064). Rekomendasi dan simulasi tidak boleh dipakai sebagai dasar keputusan anggaran. Perbaikan nyata butuh data lebih panjang/granular (belanja per urusan/fungsi, data kuartalan) dan desain kausal (mis. panel dengan efek tetap, variabel instrumen).",
        "**Data kecil**: 190 observasi pelatihan, 6 tahun. Hasil leave-one-year-out rentan terhadap satu tahun anomali.",
        "**Sumber**: tahun 2019 tidak tersedia; sebagian nilai DJPK tersimpan notasi ilmiah 6 digit; BPS dikompilasi manual. Lisensi dan URL resmi sumber belum diverifikasi (TODO di README).",
        "**Rasio tidak berjumlah 100 %** (73–109 %) karena bagi hasil dan tak terduga tidak masuk enam rasio; rekomendasi menjaga total enam rasio tetap, bukan total belanja = 100 %.",
        "**Orkestrasi belum dijalankan penuh**: Airflow, image Docker, dan CI GitHub Actions belum dieksekusi karena Docker daemon tidak aktif / repository belum di-push. Tervalidasi: struktur DAG, `docker compose config`, lint, dan tes lokal.",
        "**Alert webhook** baru diuji sebatas log dan berkas JSONL.",
        "**Skala**: DuckDB dan LocalExecutor memadai untuk dataset ini; untuk ratusan juta baris perlu partisi lebih halus, executor terdistribusi, dan warehouse server.",
    ]
)

# ================================================================== 8
h1("9. Kesimpulan")
para(
    "Pipeline end-to-end berhasil dibangun dan teruji: dua sumber dimuat sebagai Parquet raw, divalidasi dengan kontrak data (karantina dan nullify dengan jejak audit), "
    "ditransformasi, dimuat ke star schema DuckDB, dijaga 16 aturan data-quality, diorkestrasi sebagai DAG Airflow dengan task terpisah, retry, dan notifikasi kegagalan, serta diuji "
    "(47 tes lulus) dan di-lint. Satu skenario kegagalan (schema drift) beserta pemulihan idempoten telah didemonstrasikan, termasuk penanganan nilai absurd pembiayaan."
)
para(
    "Secara analitik, daerah Jawa Timur terpisah menjadi dua klaster yang jelas (Berkembang 27, Maju 11), tetapi komposisi belanja tidak terbukti menjelaskan perubahan IPM tahunan "
    "(R² 0,064; ablasi 0,071). Rekomendasi alokasi (+0,045 poin IPM rata-rata) setara dengan galat model sehingga hanya layak sebagai bahan diskusi. "
    "Nilai utama proyek ada pada pipeline yang andal, dapat diulang, dan jujur melaporkan batas kemampuan datanya."
)

h1("Daftar Pustaka")
para(
    "Apache Software Foundation. Apache Airflow Documentation. https://airflow.apache.org/docs/", align="left", after=3
)
para("DuckDB Foundation. DuckDB Documentation. https://duckdb.org/docs/", align="left", after=3)
para(
    "Pedregosa, F. dkk. (2011). Scikit-learn: Machine Learning in Python. Journal of Machine Learning Research, 12, 2825–2830.",
    align="left",
    after=3,
)
para("Breiman, L. (2001). Random Forests. Machine Learning, 45(1), 5–32.", align="left", after=3)
para(
    "Rousseeuw, P. J. (1987). Silhouettes: a graphical aid to the interpretation and validation of cluster analysis. Journal of Computational and Applied Mathematics, 20, 53–65.",
    align="left",
    after=3,
)
para("Kimball, R., & Ross, M. (2013). The Data Warehouse Toolkit (3rd ed.). Wiley.", align="left", after=3)
para(
    "Direktorat Jenderal Perimbangan Keuangan, Kementerian Keuangan RI. Data Realisasi APBD. https://djpk.kemenkeu.go.id",
    align="left",
    after=3,
)
para(
    "Badan Pusat Statistik Provinsi Jawa Timur. Indikator IPM, TPT, Kemiskinan, dan PDRB. https://jatim.bps.go.id",
    align="left",
    after=3,
)
para("Streamlit Inc. Streamlit Documentation. https://docs.streamlit.io", align="left", after=3)
para("GreenSock. GSAP Documentation. https://gsap.com/docs/", align="left", after=3)
para(
    "Isbat Uzzin Nadhori. Final Project Praktikum Data Processing Workflow (brief). https://github.com/isbatuzzin/Pemrosesan-data",
    align="left",
    after=3,
)

# ================================================================== LAMPIRAN
page_break()
h1("Lampiran A – Struktur Repository")
para(
    "Struktur berkas sumber proyek (tanpa data hasil run, venv, dan cache). Kode terpisah per tahap pada `src/`, kontrak pada `contracts/`, DAG pada `dags/`, tes pada `tests/`, deployment pada `Dockerfile*`, `docker-compose.yml`, `.github/workflows/`."
)
_tree = (EV / "tree.txt").read_text(encoding="utf-8").splitlines()
_half = (len(_tree) + 1) // 2
_t = doc.add_table(rows=1, cols=2)
_t.style = "Table Grid"
for _i, _chunk in enumerate((_tree[:_half], _tree[_half:])):
    _p = _t.rows[0].cells[_i].paragraphs[0]
    _p.paragraph_format.space_after = Pt(0)
    _p.paragraph_format.line_spacing = 1.0
    for _k, _ln in enumerate(_chunk):
        _r = run(_p, _ln + ("\n" if _k < len(_chunk) - 1 else ""), size=7.5)
        _r.font.name = "Courier New"
doc.add_paragraph()

h1("Lampiran B – Pemenuhan Deliverable dan Bukti yang Masih Harus Dilampirkan")
table(
    ["Deliverable brief", "Status", "Lokasi / catatan"],
    [
        [
            "Repository dengan README",
            "Ada (belum git init/push)",
            "README.md; jalankan git init, commit, push ke GitHub",
        ],
        ["Diagram arsitektur, ERD, DAG", "Ada", "Gambar 1, 2, 3; docs/assets/"],
        ["Ingestion modular → Parquet raw", "Ada, teruji", "src/ingestion/, lake/raw/"],
        ["Kontrak data + validasi + karantina", "Ada, teruji", "contracts/, src/validation/"],
        ["Transformasi + warehouse star schema", "Ada, teruji", "src/transformation/, src/warehouse/, sql/"],
        [
            "DAG Airflow, task terpisah, idempotent",
            "Kode ada; **belum dijalankan**",
            "dags/; **lampirkan tangkapan layar Airflow UI**",
        ],
        ["Tes unit, DQ, DAG + hasil", "47 lulus, 1 dilewati", "reports/evidence/pytest.txt"],
        [
            "Notifikasi kegagalan + demo gagal/pulih",
            "Ada (log + JSONL; webhook opsional)",
            "scripts/demo_failure.py, reports/evidence/demo_failure.txt",
        ],
        [
            "Git + CI (lint + tes)",
            "Workflow ada; **belum berjalan di GitHub**",
            "**lampirkan tangkapan layar Actions hijau**",
        ],
        [
            "Docker Compose reproducible tanpa secret",
            "Config valid; **image belum dibangun**",
            "**jalankan docker compose up dan lampirkan bukti**",
        ],
        ["EDA + keluaran analitik utama", "Ada", "Bab 5; data/sample/analytic_apbd_jatim.csv"],
        ["Dashboard", "Ada (Streamlit)", "Bab 6; streamlit run dashboard/app.py"],
        ["Metadata & lisensi dataset", "Sebagian", "**Lengkapi URL sumber, lisensi, tanggal akses di README**"],
        [
            "Presentasi / demo video (kamera menyala)",
            "**Tugas mahasiswa**",
            "Rekam demo: run pipeline, Airflow UI, demo kegagalan, dashboard",
        ],
    ],
    widths=[5.4, 4.2, 6.6],
    size=10,
    title="Status deliverable.",
)

h1("Lampiran C – Cara Mereproduksi")
para(
    "Lokal: `pip install -r requirements.txt -r requirements-dev.txt -r requirements-dashboard.txt`, lalu `python -m src.pipeline run`, `pytest`, `streamlit run dashboard/app.py`. "
    "Docker: `cp .env.example .env`, `docker compose up airflow-init`, `docker compose up -d`; Airflow di http://localhost:8080 dan dashboard di http://localhost:8501. "
    "Pemulihan dari task gagal: `python -m src.pipeline run --from <task>`. Rincian lengkap pada README.md."
)


h1("Lampiran D – Tabel Rekomendasi 38 Kab/Kota")
para(
    "Tabel berikut menampilkan hasil `fact_rekomendasi` (tahun dasar 2018). Perubahan rasio dalam poin persentase; estimasi gain berada dalam rentang galat model (MAE 0,097) sehingga tidak boleh ditafsirkan sebagai target.",
    size=11,
)
_rr = rec.sort_values("estimasi_gain_ipm", ascending=False)
_names = {
    "pegawai": "Pegawai",
    "modal": "Modal",
    "barang_jasa": "Brg&jasa",
    "bansos": "Bansos",
    "hibah": "Hibah",
    "bantuan_keu": "Bantuan keu",
}
_rows = []
for _, r in _rr.iterrows():
    d = {k: r[f"rekom_rasio_{k}_pct"] - r[f"saat_ini_rasio_{k}_pct"] for k in _names}
    big = max(d, key=lambda k: abs(d[k]))
    _rows.append(
        [
            r["nama_pemda"],
            "Maju" if r["cluster"] == 1 else "Berkembang",
            f"{r['pred_delta_saat_ini']:.3f}",
            f"{r['pred_delta_rekomendasi']:.3f}",
            f"+{r['estimasi_gain_ipm']:.3f}",
            f"{_names[big]} {d[big]:+.1f}",
        ]
    )
table(
    ["Kab/Kota", "Klaster", "Pred. ΔIPM saat ini", "Pred. ΔIPM rekomendasi", "Gain", "Perubahan terbesar (pp)"],
    _rows,
    widths=[3.6, 2.4, 2.6, 2.9, 1.6, 3.6],
    size=8.5,
    title="Rekomendasi per daerah (urut estimasi gain).",
)

OUT.parent.mkdir(exist_ok=True)
try:
    doc.save(OUT)
except PermissionError:  # berkas lama sedang dibuka di Word
    OUT = OUT.with_name(OUT.stem + " (v2).docx")
    doc.save(OUT)
print("OK ->", OUT)
