# WebGIS Kelompok IK-16 — Analisis Waktu Tempuh Pengangkutan TBS Kelapa Sawit Kabupaten Way Kanan

> **Project Akhir Sistem Informasi Geografis (SIG) — S1 Ilmu Komputer**  
> **Kelompok:** IK-16  
> **Anggota:** Kharisma Jaka Harum, Elsy Aliffia Sirony Putri, & M. Zhafiq Aindillah Sani  
> **Wilayah Studi:** Kabupaten Way Kanan, Provinsi Lampung (15 Kecamatan)  
> **Unit Analisis:** Kecamatan  

**Link Hosting Publik:** https://webgis-sawit-waykanan-ik16.vercel.app  
**Link Repository GitHub:** https://github.com/KharismaJaka/webgis_sawit_waykanan_ik16

---

## 1. Tema, Masalah Nyata & Decision Support System (DSS)

### Masalah Nyata
Tandan Buah Segar (TBS) kelapa sawit dari kebun rakyat harus diangkut ke Pabrik Kelapa Sawit (PKS) dalam waktu cepat sebelum kadar Asam Lemak Bebas (ALB) meningkat dan menurunkan mutu maupun harga jual petani. Di Kabupaten Way Kanan, keterlambatan pengangkutan dipicu oleh kombinasi **kelas dan kondisi jalan**, **kerusakan jalan bulanan**, serta **variasi curah hujan bulanan** (CHIRPS v3.0).

### Analisis Spasial yang Dilakukan
1. **Network Analysis (Closest Facility & Service Area / Dijkstra)** pada jaringan jalan OpenStreetMap Kabupaten Way Kanan yang dibobot berdasarkan kelas jalan (`spd_base`), faktor reduksi curah hujan bulanan CHIRPS, dan penalti segmen di sekitar titik laporan jalan rusak.
2. **Point-in-Polygon (Titik dalam Wilayah)** otomatis saat menambah/mengubah titik PKS atau laporan jalan rusak maupun saat query peta.
3. **Buffer / Radius Spasial** untuk menghitung keterjangkauan PKS, sentra kebun sawit, dan sebaran titik jalan rusak dalam radius $R$ km.
4. **Agregasi Zonal per Kecamatan** untuk memetakan rata-rata waktu tempuh (`Cepat <= 30 mnt`, `Sedang 30-60 mnt`, `Lambat > 60 mnt`) dan rekomendasi kebijakan.

### Pengguna Keputusan (DSS Untuk Siapa)
- **Dinas PUPR Kabupaten Way Kanan:** Menentukan prioritas perbaikan ruas jalan yang paling menghambat distribusi TBS.
- **Dinas Perkebunan Kabupaten Way Kanan:** Mengidentifikasi kecamatan sentra sawit dengan waktu tempuh tinggi untuk dukungan Tempat Pengumpulan Hasil (TPH) dan jadwal panen.
- **Koperasi / Kelompok Tani Sawit Rakyat:** Memilih rute tercepat ke PKS terdekat sesuai kondisi hujan dan laporan jalan rusak periode berjalan.
- **Pengelola PKS:** Mengevaluasi cakupan layanan dan potensi penambahan titik sortasi / pabrik di wilayah selatan (seperti Banjit dan Gunung Labuhan).

---

## 2. Fitur Utama Aplikasi WebGIS

- **5 Peta Wajib Terpadu (P1–P5)** langsung di antarmuka WebGIS lengkap dengan basemap (OSM, CartoDB, Satelit Esri), kontrol layer, legenda dinamis, satuan, sumber data, tahun/periode, metode klasifikasi, skala metrik, dan arah utara:
  - **P1:** Peta Lokasi Studi Kabupaten Way Kanan (15 Kecamatan, Simbol Tunggal)
  - **P2:** Peta Klasifikasi Jalan & Lokasi PKS (4 Kelas Jalan + 10 PKS, Unique Values)
  - **P3:** Peta Luas Areal Kelapa Sawit per Kecamatan 2026 **`[SIMULASI]`** (Simbol Proporsional Tanpa Kelas)
  - **P4:** Peta Zona Waktu Tempuh Pengangkutan TBS ke PKS (Koroplet Manual 3 Kelas + Rute Tercepat)
  - **P5:** Peta Dinamis Curah Hujan Bulanan CHIRPS v3.0 (Koroplet Quantile 5 Kelas)
- **Data Dinamis & CRUD Berbasis Database SQLite (`database/sig_waykanan.db`):**
  - **Tambah / Ubah / Hapus Laporan Jalan Rusak** via form WebGIS + klik peta (*auto-detect* kecamatan).
  - **Tambah / Ubah / Hapus Titik PKS** via form WebGIS -> otomatis menghitung ulang waktu tempuh seluruh 15 kecamatan.
  - **Input Periode Dinamis Baru (Demo Live WebGIS):** Input data periode baru (misalnya `2026-06` melalui form per kecamatan, unggah CSV, atau template data uji) -> slider waktu, grafik tren, dan peta langsung ter-update dari database!
- **Slider Waktu & Grafik Tren Multi-Periode (Chart.js):** Minimal 5 periode awal (`2026-01` s.d. `2026-05`) dan bertambah dinamis saat periode baru dimasukkan.
- **Galeri Peta Layout QGIS (P1–P5):** Pratinjau & unduh PNG/PDF hasil export PyQGIS.

---

## 3. Sumber Data

| Jenis | Nama Data | Sumber | Keterangan |
| :--- | :--- | :--- | :--- |
| Terbuka 1 | Batas Administrasi Kecamatan Kab. Way Kanan | BIG / Ina-Geoportal | 15 Kecamatan (`EPSG:4326`) |
| Terbuka 2 | Jaringan dan Klasifikasi Jalan Kab. Way Kanan | OpenStreetMap / Geofabrik | 6.137 segmen jalan (4 kelas) |
| Terbuka 3 | Luas Areal & Produksi Sawit per Kecamatan **`[SIMULASI]`** | BPS Kab. Way Kanan (Simulasi) | Diberi label `[SIMULASI]` di WebGIS & layout |
| Digitasi 1 | Titik Lokasi Pabrik Kelapa Sawit (PKS) | PZ Cussons Mill List & Citra Satelit | 10 titik PKS di Way Kanan |
| Dinamis 1 | Curah Hujan Bulanan CHIRPS v3.0 | UCSB Climate Hazards Center | Zonal mean mm/bln (`2026-01` s.d. `2026-05` + demo `2026-06`) |
| Dinamis 2 | Laporan Kerusakan Jalan Bulanan | RRI, Liputan6, IDN Times, Lampost, Pemda | Titik koordinat, status jalan, berita sumber |

---

## 4. Struktur Folder

```text
IK16-WebGIS-Sawit-WayKanan/
├── backend/
│   ├── __init__.py
│   ├── db.py                  # Koneksi SQLite & inisialisasi otomatis dari schema.sql + seed.sql
│   ├── main.py                # REST API FastAPI (CRUD, Spatial Queries, DSS, Static WebGIS)
│   └── spatial.py             # Point-in-Polygon, Buffer/Radius, Network Dijkstra (NetworkX)
├── database/
│   ├── schema.sql             # Skema tabel SQL lengkap
│   ├── seed.sql               # Data awal SQL lengkap (15 kec, 10 PKS, 5 periode, 147 rute)
│   ├── demo_2026_06.json      # Template data uji periode 2026-06 untuk demo live
│   ├── build_seed.py          # Generator seed.sql & inisialisasi sig_waykanan.db
│   └── sig_waykanan.db        # Database SQLite siap pakai
├── data/                      # Dataset GeoJSON & CSV terproses (EPSG:4326)
├── frontend/
│   ├── index.html             # Antarmuka WebGIS lengkap
│   ├── css/style.css          # Styling responsif
│   └── js/
│       ├── app.js             # Peta Leaflet, P1-P5, legenda, slider waktu
│       ├── analysis.js        # Rute Dijkstra, Query Buffer, Point-in-Polygon
│       ├── crud.js            # CRUD Jalan Rusak, CRUD PKS, Modal Input Periode Baru
│       └── charts_dss.js      # Grafik tren Chart.js & panel DSS
├── qgis/
│   ├── generate_5_layouts.py  # Script PyQGIS pembuat 5 peta layout wajib (P1-P5)
│   └── Proyek_SIG_IK16_Way_Kanan.qgz
├── exports/                   # Output 5 peta layout wajib PNG & PDF (P1-P5)
├── docs/screenshots/          # Tangkapan layar aplikasi WebGIS
├── tests/test_api.py          # Pengujian otomatis API, CRUD, & analisis spasial
├── requirements.txt
├── Procfile
└── render.yaml
```

---

## 5. Cara Instalasi & Menjalankan Secara Lokal

### Prasyarat
- Python 3.10+ (`pip`)

### Langkah Instalasi
1. **Clone repository:**
   ```bash
   git clone <URL_REPO_GITHUB_ANDA>
   cd IK16-WebGIS-Sawit-WayKanan
   ```
2. **Install dependensi:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Inisialisasi database SQL (opsional karena aplikasi otomatis membuat `database/sig_waykanan.db` dari `schema.sql` dan `seed.sql` saat pertama dijalankan):**
   ```bash
   sqlite3 database/sig_waykanan.db < database/schema.sql
   sqlite3 database/sig_waykanan.db < database/seed.sql
   ```
   *(Atau cukup jalankan aplikasi; `backend/db.py` otomatis mengeksekusi `schema.sql` dan `seed.sql` jika file DB belum ada.)*
4. **Jalankan server WebGIS:**
   ```bash
   uvicorn backend.main:app --host 0.0.0.0 --port 8000
   ```
5. **Buka di browser:** `http://127.0.0.1:8000`
6. **Jalankan pengujian otomatis (opsional):**
   ```bash
   python tests/test_api.py
   ```

---

## 6. Panduan Demo Live Saat Presentasi

1. Buka WebGIS (`http://127.0.0.1:8000` atau link hosting publik). Tunjukkan slider waktu sudah memiliki **5 periode (`2026-01` s.d. `2026-05`)**.
2. Klik tombol **`+ Input Periode Baru`** di kanan atas.
3. Klik **`Isi Template Data Uji 2026-06 (CHIRPS + 5 Jalan Rusak)`** (atau masukkan nilai curah hujan & titik jalan rusak secara manual).
4. Klik **`Simpan Periode Baru & Perbarui Peta`**.
5. Tunjukkan kepada dosen:
   - Slider waktu bertambah menjadi **6 periode** (`2026-06` aktif).
   - Warna peta zona waktu tempuh (**P4**) dan curah hujan (**P5**) langsung berubah.
   - Grafik tren (**Tab Tren & DSS**) bertambah ke `2026-06` dan peringkat hambatan kecamatan ter-update.
6. Sebelum presentasi berikutnya, klik **`Reset 5 Periode`** untuk mengembalikan database ke kondisi awal 5 periode.

---

## 7. Tangkapan Layar (Screenshots)

### Tampilan Utama WebGIS (P4 Zona Waktu Tempuh & Slider Waktu)
![WebGIS Utama P4](docs/screenshots/webgis_p4_utama.png)

### Peta Dinamis CHIRPS (P5) & Grafik Tren + DSS
![WebGIS P5 & DSS](docs/screenshots/webgis_p5_dss.png)

### Demo Input Periode Baru (2026-06) & CRUD Database
![WebGIS Demo Input Periode](docs/screenshots/webgis_demo_input.png)

### Kelengkapan 5 Peta Wajib (P1–P5)
![P4 Layout](exports/P4_Peta_Zona_Waktu_Tempuh_TBS_Way_Kanan.png)
