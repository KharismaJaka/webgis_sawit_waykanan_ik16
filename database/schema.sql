-- ============================================================================
-- Skema Database SIG Kelompok IK-16 (S1 Ilmu Komputer)
-- Judul: Analisis Waktu Tempuh Pengangkutan TBS dari Kebun Rakyat ke PKS
--        Berbasis Kelas Jalan di Kabupaten Way Kanan
-- CRS Penyimpanan Spasial: WGS 84 (EPSG:4326)
-- Kompatibel dengan SQLite 3 (dan dapat dimigrasikan ke PostgreSQL/PostGIS)
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS analisis_waktu_tempuh;
DROP TABLE IF EXISTS rute_tbs;
DROP TABLE IF EXISTS laporan_jalan_rusak;
DROP TABLE IF EXISTS iklim_bulanan;
DROP TABLE IF EXISTS kebun_sentra;
DROP TABLE IF EXISTS pks;
DROP TABLE IF EXISTS kecamatan;

-- 1. Tabel Batas Administrasi Kecamatan (15 Kecamatan Kabupaten Way Kanan)
CREATE TABLE kecamatan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kdcpum TEXT UNIQUE NOT NULL,
    nama TEXT UNIQUE NOT NULL,
    kabupaten TEXT NOT NULL DEFAULT 'Way Kanan',
    provinsi TEXT NOT NULL DEFAULT 'Lampung',
    luas_ha REAL NOT NULL,
    sawit_rakyat_ha REAL NOT NULL DEFAULT 0,
    produksi_sawit_ton REAL NOT NULL DEFAULT 0, -- Estimasi simulasi (luas_ha * 16.5 ton/ha/thn)
    centroid_lon REAL NOT NULL,
    centroid_lat REAL NOT NULL,
    geom_geojson TEXT NOT NULL
);

-- 2. Tabel Titik Lokasi Pabrik Kelapa Sawit (PKS) - Mendukung CRUD via WebGIS
CREATE TABLE pks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_pks TEXT UNIQUE NOT NULL,
    nama_pks TEXT NOT NULL,
    kecamatan TEXT NOT NULL,
    kap_ton_j REAL NOT NULL DEFAULT 30,
    sumber TEXT NOT NULL DEFAULT 'Digitasi Mandiri via WebGIS',
    longitude REAL NOT NULL,
    latitude REAL NOT NULL,
    aktif INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 3. Tabel Titik Sentra Kebun Sawit Rakyat (101 titik representatif)
CREATE TABLE kebun_sentra (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_sentra TEXT UNIQUE NOT NULL,
    kecamatan TEXT NOT NULL,
    longitude REAL NOT NULL,
    latitude REAL NOT NULL
);

-- 4. Tabel Data Dinamis Curah Hujan Bulanan CHIRPS per Kecamatan
CREATE TABLE iklim_bulanan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    periode TEXT NOT NULL,          -- Format YYYY-MM (contoh: 2026-01)
    kecamatan TEXT NOT NULL,
    curah_hujan_mm REAL NOT NULL,
    sumber TEXT NOT NULL DEFAULT 'CHIRPS v3.0 (UCSB)',
    is_simulasi INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(periode, kecamatan)
);

-- 5. Tabel Data Dinamis Laporan Jalan Rusak Bulanan - Mendukung CRUD via WebGIS
CREATE TABLE laporan_jalan_rusak (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    periode TEXT NOT NULL,          -- Format YYYY-MM
    lokasi TEXT NOT NULL,
    kecamatan TEXT NOT NULL,
    status_jalan TEXT NOT NULL,     -- Jalan Nasional / Provinsi / Kabupaten / Poros Desa
    kondisi TEXT NOT NULL,
    tingkat_keparahan TEXT NOT NULL DEFAULT 'Berat',
    tanggal_berita TEXT NOT NULL,
    media TEXT NOT NULL DEFAULT 'Laporan WebGIS',
    judul_berita TEXT NOT NULL,
    link_berita TEXT NOT NULL DEFAULT '',
    longitude REAL NOT NULL,
    latitude REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- 6. Tabel Hasil Analisis Waktu Tempuh per Kecamatan per Periode (Dinamis)
CREATE TABLE analisis_waktu_tempuh (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    periode TEXT NOT NULL,
    kecamatan TEXT NOT NULL,
    curah_hujan_mm REAL NOT NULL,
    jumlah_jalan_rusak INTEGER NOT NULL DEFAULT 0,
    waktu_tempuh_menit REAL NOT NULL,
    kelas_waktu_tempuh TEXT NOT NULL, -- Cepat (<= 30 menit) / Sedang (30 - 60 menit) / Lambat (> 60 menit)
    kecepatan_efektif_factor REAL NOT NULL DEFAULT 1.0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE(periode, kecamatan)
);

-- 7. Tabel Rute Pengangkutan TBS Tercepat (Kebun Rakyat -> PKS Terdekat)
CREATE TABLE rute_tbs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_kebun TEXT NOT NULL,
    kecamatan TEXT NOT NULL,
    pks_tujuan TEXT NOT NULL,
    wt_menit REAL NOT NULL,
    kelas_wt TEXT NOT NULL,
    geom_geojson TEXT NOT NULL
);

-- Indeks untuk mempercepat query spasial & temporal
CREATE INDEX idx_iklim_periode ON iklim_bulanan(periode);
CREATE INDEX idx_iklim_kec ON iklim_bulanan(kecamatan);
CREATE INDEX idx_rusak_periode ON laporan_jalan_rusak(periode);
CREATE INDEX idx_rusak_kec ON laporan_jalan_rusak(kecamatan);
CREATE INDEX idx_analisis_periode ON analisis_waktu_tempuh(periode);
