"""Generate database/seed.sql, database/demo_2026_06.json, and initialize sig_waykanan.db."""
import csv
import json
import os
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
DB_DIR = os.path.join(ROOT, "database")
SRC_GPKG = r"C:\Users\Owner\.gemini\antigravity\scratch\IK16_WayKanan_SIG_2026\data\Zona_Waktu_Tempuh_Way_Kanan.gpkg"

BASELINE_PERIODS = ["2026-01", "2026-02", "2026-03", "2026-04", "2026-05"]


def sql_str(val):
    if val is None:
        return "NULL"
    s = str(val).replace("'", "''")
    return f"'{s}'"


def polygon_centroid(geom):
    """Compute approximate visual centroid of a GeoJSON Polygon/MultiPolygon."""
    rings = []
    if geom["type"] == "Polygon":
        rings = [geom["coordinates"][0]]
    elif geom["type"] == "MultiPolygon":
        # Pick largest ring by vertex count as representative visual center
        best = max(geom["coordinates"], key=lambda p: len(p[0]))
        rings = [best[0]]
    pts = rings[0] if rings else [[104.5, -4.5]]
    # Shoelace centroid
    area = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(len(pts) - 1):
        x0, y0 = pts[i][0], pts[i][1]
        x1, y1 = pts[i + 1][0], pts[i + 1][1]
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(area) < 1e-9:
        return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    area *= 0.5
    return round(cx / (6.0 * area), 6), round(cy / (6.0 * area), 6)


def classify_wt(wt):
    if wt <= 30.0:
        return "Cepat (<= 30 menit)"
    if wt <= 60.0:
        return "Sedang (30 - 60 menit)"
    return "Lambat (> 60 menit)"


def main():
    # Read Zona_Waktu_Tempuh_Way_Kanan.gpkg for authoritative baseline travel times
    gpkg_conn = sqlite3.connect(SRC_GPKG)
    gpkg_cur = gpkg_conn.cursor()
    gpkg_cur.execute("""
        SELECT KDCPUM, WADMKC, WADMKK, WADMPR, LUAS_HA, sawit_rakyat_ha,
               ch_2026_01_mean, ch_2026_02_mean, ch_2026_03_mean, ch_2026_04_mean, ch_2026_05_mean, ch_2026_06_mean,
               rusak_01, rusak_02, rusak_03, rusak_04, rusak_05, rusak_06,
               wt_2026_01, wt_2026_02, wt_2026_03, wt_2026_04, wt_2026_05, wt_2026_06
        FROM Zona_Waktu_Tempuh_Way_Kanan
    """)
    zona_by_name = {}
    for row in gpkg_cur.fetchall():
        zona_by_name[row[1]] = row
    gpkg_conn.close()

    with open(os.path.join(DATA_DIR, "batas_kecamatan_waykanan.geojson"), encoding="utf-8") as f:
        kec_gj = json.load(f)
    with open(os.path.join(DATA_DIR, "titik_pks_waykanan.geojson"), encoding="utf-8") as f:
        pks_gj = json.load(f)
    with open(os.path.join(DATA_DIR, "titik_sentra_kebun.geojson"), encoding="utf-8") as f:
        sentra_gj = json.load(f)
    with open(os.path.join(DATA_DIR, "rute_pengangkutan_tbs.geojson"), encoding="utf-8") as f:
        rute_gj = json.load(f)
    with open(os.path.join(DATA_DIR, "laporan_jalan_rusak_referensi.csv"), encoding="utf-8") as f:
        rusak_rows = list(csv.DictReader(f))

    lines = [
        "-- ============================================================================",
        "-- Data Awal (Seed SQL) SIG Kelompok IK-16 Kabupaten Way Kanan",
        "-- Berisi: 15 Kecamatan, 10 Titik PKS, 101 Sentra Kebun, 5 Periode Dinamis (2026-01 s.d. 2026-05),",
        "-- 15 Laporan Jalan Rusak (2026-01 s.d. 2026-05), 147 Rute TBS, dan Analisis Waktu Tempuh.",
        "-- Catatan: Periode 2026-06 disiapkan pada database/demo_2026_06.json untuk demo input langsung.",
        "-- ============================================================================",
        "BEGIN TRANSACTION;",
        "",
    ]

    # 1. Kecamatan
    for ft in kec_gj["features"]:
        p = ft["properties"]
        nama = p["WADMKC"]
        cx, cy = polygon_centroid(ft["geometry"])
        sawit_ha = float(p.get("sawit_rakyat_ha") or 0)
        prod_ton = round(sawit_ha * 16.5, 2)  # Estimasi simulasi produksi TBS (16.5 ton/ha/tahun)
        geom_str = json.dumps(ft["geometry"], ensure_ascii=False, separators=(",", ":"))
        lines.append(
            f"INSERT INTO kecamatan (kdcpum, nama, kabupaten, provinsi, luas_ha, sawit_rakyat_ha, produksi_sawit_ton, centroid_lon, centroid_lat, geom_geojson) "
            f"VALUES ({sql_str(p['KDCPUM'])}, {sql_str(nama)}, {sql_str(p.get('WADMKK', 'Way Kanan'))}, "
            f"{sql_str(p.get('WADMPR', 'Lampung'))}, {float(p['LUAS_HA'])}, {sawit_ha}, {prod_ton}, {cx}, {cy}, {sql_str(geom_str)});"
        )
    lines.append("")

    # 2. PKS
    for ft in pks_gj["features"]:
        p = ft["properties"]
        lon, lat = ft["geometry"]["coordinates"][:2]
        lines.append(
            f"INSERT INTO pks (id_pks, nama_pks, kecamatan, kap_ton_j, sumber, longitude, latitude, aktif) "
            f"VALUES ({sql_str(p['id_pks'])}, {sql_str(p['nama_pks'])}, {sql_str(p['kecamatan'])}, "
            f"{float(p.get('kap_ton_j', 30))}, {sql_str(p.get('sumber', ''))}, {lon}, {lat}, 1);"
        )
    lines.append("")

    # 3. Sentra Kebun
    for ft in sentra_gj["features"]:
        p = ft["properties"]
        lon, lat = ft["geometry"]["coordinates"][:2]
        lines.append(
            f"INSERT INTO kebun_sentra (id_sentra, kecamatan, longitude, latitude) "
            f"VALUES ({sql_str(p['id_sentra'])}, {sql_str(p['kecamatan'])}, {lon}, {lat});"
        )
    lines.append("")

    # 4. Iklim bulanan & 6. Analisis waktu tempuh (5 periode awal: 2026-01..2026-05)
    demo_chirps_2026_06 = []
    for nama, row in sorted(zona_by_name.items()):
        ch_vals = [row[6], row[7], row[8], row[9], row[10], row[11]]
        rusak_vals = [row[12], row[13], row[14], row[15], row[16], row[17]]
        wt_vals = [row[18], row[19], row[20], row[21], row[22], row[23]]

        for idx, per in enumerate(BASELINE_PERIODS):
            ch = round(float(ch_vals[idx]), 2)
            rk = int(rusak_vals[idx])
            wt = round(float(wt_vals[idx]), 1)
            kls = classify_wt(wt)
            # Effective speed factor derived from rainfall & damaged roads
            rain_factor = 0.85 if ch >= 350 else (0.92 if ch >= 250 else 1.0)
            road_factor = max(0.65, 1.0 - 0.08 * rk)
            eff = round(rain_factor * road_factor, 3)

            lines.append(
                f"INSERT INTO iklim_bulanan (periode, kecamatan, curah_hujan_mm, sumber, is_simulasi) "
                f"VALUES ({sql_str(per)}, {sql_str(nama)}, {ch}, 'CHIRPS v3.0 (UCSB)', 0);"
            )
            lines.append(
                f"INSERT INTO analisis_waktu_tempuh (periode, kecamatan, curah_hujan_mm, jumlah_jalan_rusak, waktu_tempuh_menit, kelas_waktu_tempuh, kecepatan_efektif_factor) "
                f"VALUES ({sql_str(per)}, {sql_str(nama)}, {ch}, {rk}, {wt}, {sql_str(kls)}, {eff});"
            )

        demo_chirps_2026_06.append({
            "kecamatan": nama,
            "curah_hujan_mm": round(float(ch_vals[5]), 2),
        })
    lines.append("")

    # 5. Laporan jalan rusak (2026-01..2026-05 in seed; 2026-06 in demo_2026_06.json)
    demo_rusak_2026_06 = []
    for r in rusak_rows:
        per = r["periode"].strip()
        sev = "Berat" if ("parah" in r["kondisi"].lower() or "ambruk" in r["kondisi"].lower() or "putus" in r["kondisi"].lower()) else "Sedang"
        if per == "2026-06":
            demo_rusak_2026_06.append({
                "periode": per,
                "lokasi": r["lokasi"],
                "kecamatan": r["kecamatan"],
                "status_jalan": r["status_jalan"],
                "kondisi": r["kondisi"],
                "tingkat_keparahan": sev,
                "tanggal_berita": r["tanggal_berita"],
                "media": r["media"],
                "judul_berita": r["judul_berita"],
                "link_berita": r["link_berita"],
                "longitude": float(r["longitude"]),
                "latitude": float(r["latitude"]),
            })
        else:
            lines.append(
                f"INSERT INTO laporan_jalan_rusak (periode, lokasi, kecamatan, status_jalan, kondisi, tingkat_keparahan, tanggal_berita, media, judul_berita, link_berita, longitude, latitude) "
                f"VALUES ({sql_str(per)}, {sql_str(r['lokasi'])}, {sql_str(r['kecamatan'])}, {sql_str(r['status_jalan'])}, "
                f"{sql_str(r['kondisi'])}, {sql_str(sev)}, {sql_str(r['tanggal_berita'])}, {sql_str(r['media'])}, "
                f"{sql_str(r['judul_berita'])}, {sql_str(r['link_berita'])}, {float(r['longitude'])}, {float(r['latitude'])});"
            )
    lines.append("")

    # 7. Rute TBS
    for ft in rute_gj["features"]:
        p = ft["properties"]
        geom_str = json.dumps(ft["geometry"], ensure_ascii=False, separators=(",", ":"))
        lines.append(
            f"INSERT INTO rute_tbs (id_kebun, kecamatan, pks_tujuan, wt_menit, kelas_wt, geom_geojson) "
            f"VALUES ({sql_str(p['id_kebun'])}, {sql_str(p['kecamatan'])}, {sql_str(p['pks_tujuan'])}, "
            f"{float(p['wt_menit'])}, {sql_str(p['kelas_wt'])}, {sql_str(geom_str)});"
        )

    lines.append("")
    lines.append("COMMIT;")

    seed_path = os.path.join(DB_DIR, "seed.sql")
    with open(seed_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Wrote {seed_path} ({os.path.getsize(seed_path)/1024:.1f} KB)")

    demo_path = os.path.join(DB_DIR, "demo_2026_06.json")
    with open(demo_path, "w", encoding="utf-8") as f:
        json.dump({
            "periode": "2026-06",
            "sumber": "CHIRPS v3.0 (UCSB) & Rekap Berita Lokal Juni 2026",
            "is_simulasi": False,
            "curah_hujan": demo_chirps_2026_06,
            "laporan_jalan_rusak": demo_rusak_2026_06,
        }, f, ensure_ascii=False, indent=2)
    print(f"Wrote {demo_path}")

    # Initialize SQLite database
    db_path = os.path.join(DB_DIR, "sig_waykanan.db")
    if os.path.exists(db_path):
        os.remove(db_path)
    conn = sqlite3.connect(db_path)
    with open(os.path.join(DB_DIR, "schema.sql"), encoding="utf-8") as f:
        conn.executescript(f.read())
    with open(seed_path, encoding="utf-8") as f:
        conn.executescript(f.read())
    cur = conn.cursor()
    for tbl in ["kecamatan", "pks", "kebun_sentra", "iklim_bulanan", "laporan_jalan_rusak", "analisis_waktu_tempuh", "rute_tbs"]:
        cur.execute(f"SELECT COUNT(*) FROM {tbl}")
        print(f"  table {tbl}: {cur.fetchone()[0]} rows")
    conn.close()


if __name__ == "__main__":
    main()
