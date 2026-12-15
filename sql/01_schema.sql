-- Star schema APBD Jawa Timur (DuckDB). Dijalankan ulang tiap load => idempotent.
-- Integritas referensial (FK) divalidasi oleh dq_checks karena DuckDB membatasi FK pada rebuild.

DROP VIEW  IF EXISTS v_analitik_apbd;
DROP TABLE IF EXISTS fact_belanja_komponen;
DROP TABLE IF EXISTS fact_apbd;
DROP TABLE IF EXISTS dim_komponen;
DROP TABLE IF EXISTS dim_tahun;
DROP TABLE IF EXISTS dim_pemda;
DROP TABLE IF EXISTS dim_cluster;
DROP TABLE IF EXISTS audit_quarantine;

CREATE TABLE dim_cluster (
    cluster_id      INTEGER PRIMARY KEY,
    cluster_label   VARCHAR NOT NULL,
    ciri            VARCHAR,
    n_pemda         INTEGER,
    ipm_rata2       DOUBLE,
    kemiskinan_rata2 DOUBLE,
    pdrb_rata2      DOUBLE
);

CREATE TABLE dim_pemda (
    pemda_key   INTEGER PRIMARY KEY,
    nama_pemda  VARCHAR NOT NULL UNIQUE,
    jenis       VARCHAR NOT NULL,            -- Kabupaten | Kota
    cluster_id  INTEGER NOT NULL
);

CREATE TABLE dim_tahun (
    tahun_key   INTEGER PRIMARY KEY,         -- = tahun
    tahun       INTEGER NOT NULL UNIQUE,
    is_training BOOLEAN NOT NULL             -- 2013 tidak punya fitur lag
);

CREATE TABLE dim_komponen (
    komponen_key  INTEGER PRIMARY KEY,
    kode_djpk     VARCHAR NOT NULL,
    nama_komponen VARCHAR NOT NULL UNIQUE,
    kelompok      VARCHAR NOT NULL           -- Belanja Tidak Langsung | Belanja Langsung
);

CREATE TABLE fact_apbd (                     -- grain: 1 pemda x 1 tahun
    pemda_key          INTEGER NOT NULL,
    tahun_key          INTEGER NOT NULL,
    pendapatan_total   DOUBLE NOT NULL,      -- miliar Rp
    belanja_total      DOUBLE NOT NULL,
    blj_tdk_langsung   DOUBLE NOT NULL,
    blj_langsung       DOUBLE NOT NULL,
    blj_bagi_hasil     DOUBLE NOT NULL,
    blj_tdk_terduga    DOUBLE NOT NULL,
    pembiayaan         DOUBLE NOT NULL,
    pembiayaan_imputed BOOLEAN NOT NULL,
    ipm                DOUBLE NOT NULL,
    tpt                DOUBLE NOT NULL,      -- %
    kemiskinan_pct     DOUBLE NOT NULL,      -- %
    pdrb_per_kapita    DOUBLE NOT NULL,      -- ribu Rp
    ipm_lag1           DOUBLE,
    kemiskinan_lag1    DOUBLE,
    delta_ipm          DOUBLE,
    delta_kemiskinan   DOUBLE,
    belanja_per_pdrb   DOUBLE NOT NULL,
    PRIMARY KEY (pemda_key, tahun_key)
);

CREATE TABLE fact_belanja_komponen (         -- grain: pemda x tahun x komponen
    pemda_key     INTEGER NOT NULL,
    tahun_key     INTEGER NOT NULL,
    komponen_key  INTEGER NOT NULL,
    nilai_miliar  DOUBLE NOT NULL,
    rasio_pct     DOUBLE NOT NULL,           -- % dari belanja_total
    PRIMARY KEY (pemda_key, tahun_key, komponen_key)
);

CREATE TABLE audit_quarantine (
    source      VARCHAR,
    nama_pemda  VARCHAR,
    tahun       INTEGER,
    action      VARCHAR,                     -- rejected | nullified
    reason      VARCHAR
);
