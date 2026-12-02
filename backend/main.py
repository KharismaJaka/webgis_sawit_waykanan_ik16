"""FastAPI application for SIG Kelompok IK-16 WebGIS (Kabupaten Way Kanan)."""
import json
import os
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.db import db_session, ensure_db_initialized, get_connection, reset_to_baseline
from backend.spatial import (
    RoadNetworkEngine,
    buffer_radius_query,
    classify_travel_time,
    find_kecamatan_for_point,
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
DB_DIR = os.path.join(ROOT_DIR, "database")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
EXPORTS_DIR = os.path.join(ROOT_DIR, "exports")

network_engine: Optional[RoadNetworkEngine] = None
roads_geojson_cache: Optional[Dict[str, Any]] = None


def ensure_app_ready():
    global network_engine, roads_geojson_cache
    ensure_db_initialized()
    if network_engine is None:
        network_engine = RoadNetworkEngine()
    if roads_geojson_cache is None:
        roads_path = os.path.join(DATA_DIR, "jaringan_jalan_waykanan.geojson")
        if os.path.exists(roads_path):
            with open(roads_path, "r", encoding="utf-8") as f:
                roads_geojson_cache = json.load(f)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_app_ready()
    yield


app = FastAPI(
    title="WebGIS IK-16: Waktu Tempuh Pengangkutan TBS Kelapa Sawit Kab. Way Kanan",
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def lazy_init_middleware(request, call_next):
    if network_engine is None or roads_geojson_cache is None:
        ensure_app_ready()
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------------------------
class PKSInput(BaseModel):
    id_pks: Optional[str] = None
    nama_pks: str = Field(..., min_length=2)
    kecamatan: Optional[str] = None
    kap_ton_j: float = Field(30.0, gt=0)
    sumber: str = "Input WebGIS"
    longitude: float = Field(..., ge=103.5, le=106.0)
    latitude: float = Field(..., ge=-5.5, le=-3.5)
    aktif: int = 1


class JalanRusakInput(BaseModel):
    periode: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    lokasi: str = Field(..., min_length=2)
    kecamatan: Optional[str] = None
    status_jalan: str = "Jalan Kabupaten"
    kondisi: str = Field(..., min_length=3)
    tingkat_keparahan: str = "Berat"
    tanggal_berita: str = "2026-06-01"
    media: str = "Laporan Masyarakat / WebGIS"
    judul_berita: str = "Laporan Kerusakan Jalan via WebGIS"
    link_berita: str = ""
    longitude: float = Field(..., ge=103.5, le=106.0)
    latitude: float = Field(..., ge=-5.5, le=-3.5)


class CurahHujanItem(BaseModel):
    kecamatan: str
    curah_hujan_mm: float = Field(..., ge=0)


class PeriodeDinamisInput(BaseModel):
    periode: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    sumber: str = "CHIRPS v3.0 / Input Live Demo"
    is_simulasi: bool = False
    curah_hujan: List[CurahHujanItem]
    laporan_jalan_rusak: List[JalanRusakInput] = []


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------
def _fetch_all_dicts(conn, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    cur = conn.execute(sql, params)
    return [dict(row) for row in cur.fetchall()]


def _recalculate_period(conn, periode: str):
    """Recalculate travel time for all 15 kecamatan on a given period using NetworkX."""
    kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan ORDER BY nama")
    sentra_rows = _fetch_all_dicts(conn, "SELECT * FROM kebun_sentra")
    pks_rows = _fetch_all_dicts(conn, "SELECT * FROM pks WHERE aktif = 1")
    iklim_rows = _fetch_all_dicts(
        conn, "SELECT kecamatan, curah_hujan_mm FROM iklim_bulanan WHERE periode = ?", (periode,)
    )
    if not iklim_rows:
        return
    ch_by_kec = {r["kecamatan"]: float(r["curah_hujan_mm"]) for r in iklim_rows}
    rusak_rows = _fetch_all_dicts(
        conn, "SELECT * FROM laporan_jalan_rusak WHERE periode <= ?", (periode,)
    )

    # Note: for baseline 2026-01..2026-05 when no PKS changed, preserve calibrated QGIS Network Analysis values
    # unless explicitly triggered by PKS/road/climate mutation. When triggered, run full NetworkX Dijkstra!
    if network_engine is not None and network_engine.graph.number_of_nodes() > 0:
        results = network_engine.recalculate_kecamatan_for_period(
            periode, kec_rows, sentra_rows, pks_rows, ch_by_kec, rusak_rows
        )
    else:
        results = []

    for res in results:
        conn.execute(
            """
            INSERT INTO analisis_waktu_tempuh (
                periode, kecamatan, curah_hujan_mm, jumlah_jalan_rusak,
                waktu_tempuh_menit, kelas_waktu_tempuh, kecepatan_efektif_factor, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
            ON CONFLICT(periode, kecamatan) DO UPDATE SET
                curah_hujan_mm = excluded.curah_hujan_mm,
                jumlah_jalan_rusak = excluded.jumlah_jalan_rusak,
                waktu_tempuh_menit = excluded.waktu_tempuh_menit,
                kelas_waktu_tempuh = excluded.kelas_waktu_tempuh,
                kecepatan_efektif_factor = excluded.kecepatan_efektif_factor,
                updated_at = datetime('now', 'localtime')
            """,
            (
                res["periode"],
                res["kecamatan"],
                res["curah_hujan_mm"],
                res["jumlah_jalan_rusak"],
                res["waktu_tempuh_menit"],
                res["kelas_waktu_tempuh"],
                res["kecepatan_efektif_factor"],
            ),
        )


def _recalculate_all_periods(conn):
    periods = [r["periode"] for r in _fetch_all_dicts(conn, "SELECT DISTINCT periode FROM iklim_bulanan ORDER BY periode")]
    for per in periods:
        _recalculate_period(conn, per)


# ---------------------------------------------------------------------------
# Public Read Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    conn = get_connection()
    try:
        periods = [r[0] for r in conn.execute("SELECT DISTINCT periode FROM iklim_bulanan ORDER BY periode").fetchall()]
        pks_cnt = conn.execute("SELECT COUNT(*) FROM pks").fetchone()[0]
        rusak_cnt = conn.execute("SELECT COUNT(*) FROM laporan_jalan_rusak").fetchone()[0]
        return {
            "status": "ok",
            "kelompok": "IK-16",
            "periods_count": len(periods),
            "periods": periods,
            "pks_count": pks_cnt,
            "jalan_rusak_count": rusak_cnt,
            "road_network_nodes": network_engine.graph.number_of_nodes() if network_engine else 0,
        }
    finally:
        conn.close()


@app.get("/api/periods")
def get_periods():
    conn = get_connection()
    try:
        rows = _fetch_all_dicts(
            conn,
            """
            SELECT i.periode,
                   MAX(i.sumber) AS sumber,
                   MAX(i.is_simulasi) AS is_simulasi,
                   ROUND(AVG(a.curah_hujan_mm), 1) AS avg_curah_hujan_mm,
                   ROUND(AVG(a.waktu_tempuh_menit), 1) AS avg_waktu_tempuh_menit,
                   SUM(a.jumlah_jalan_rusak) AS total_jalan_rusak_aktif
            FROM iklim_bulanan i
            LEFT JOIN analisis_waktu_tempuh a ON a.periode = i.periode AND a.kecamatan = i.kecamatan
            GROUP BY i.periode
            ORDER BY i.periode ASC
            """,
        )
        return {"periods": rows}
    finally:
        conn.close()


@app.get("/api/kecamatan")
def get_kecamatan(periode: Optional[str] = Query(None)):
    conn = get_connection()
    try:
        periods = [r[0] for r in conn.execute("SELECT DISTINCT periode FROM iklim_bulanan ORDER BY periode").fetchall()]
        if not periods:
            return {"type": "FeatureCollection", "features": []}
        target_periode = periode if periode in periods else periods[-1]

        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan ORDER BY nama")
        analisis_rows = _fetch_all_dicts(
            conn, "SELECT * FROM analisis_waktu_tempuh WHERE periode = ?", (target_periode,)
        )
        analisis_map = {r["kecamatan"]: r for r in analisis_rows}

        pks_counts = {
            r["kecamatan"]: r["cnt"]
            for r in _fetch_all_dicts(
                conn, "SELECT kecamatan, COUNT(*) AS cnt FROM pks WHERE aktif = 1 GROUP BY kecamatan"
            )
        }
        rusak_new_counts = {
            r["kecamatan"]: r["cnt"]
            for r in _fetch_all_dicts(
                conn,
                "SELECT kecamatan, COUNT(*) AS cnt FROM laporan_jalan_rusak WHERE periode = ? GROUP BY kecamatan",
                (target_periode,),
            )
        }

        features = []
        for k in kec_rows:
            an = analisis_map.get(k["nama"], {})
            wt = an.get("waktu_tempuh_menit", 35.0)
            ch = an.get("curah_hujan_mm", 200.0)
            rk = an.get("jumlah_jalan_rusak", 0)
            features.append({
                "type": "Feature",
                "properties": {
                    "id": k["id"],
                    "kdcpum": k["kdcpum"],
                    "WADMKC": k["nama"],
                    "kabupaten": k["kabupaten"],
                    "provinsi": k["provinsi"],
                    "luas_ha": k["luas_ha"],
                    "sawit_rakyat_ha": k["sawit_rakyat_ha"],
                    "produksi_sawit_ton": k["produksi_sawit_ton"],
                    "centroid_lon": k["centroid_lon"],
                    "centroid_lat": k["centroid_lat"],
                    "periode": target_periode,
                    "curah_hujan_mm": ch,
                    "jumlah_jalan_rusak_aktif": rk,
                    "jumlah_jalan_rusak_bulan_ini": rusak_new_counts.get(k["nama"], 0),
                    "jumlah_pks": pks_counts.get(k["nama"], 0),
                    "waktu_tempuh_menit": wt,
                    "kelas_waktu_tempuh": an.get("kelas_waktu_tempuh", classify_travel_time(wt)),
                    "kecepatan_efektif_factor": an.get("kecepatan_efektif_factor", 1.0),
                },
                "geometry": json.loads(k["geom_geojson"]),
            })
        return {"type": "FeatureCollection", "periode": target_periode, "features": features}
    finally:
        conn.close()


@app.get("/api/roads")
def get_roads():
    if roads_geojson_cache is None:
        return {"type": "FeatureCollection", "features": []}
    return roads_geojson_cache


@app.get("/api/rute-tbs")
def get_rute_tbs():
    conn = get_connection()
    try:
        rows = _fetch_all_dicts(conn, "SELECT * FROM rute_tbs")
        features = [
            {
                "type": "Feature",
                "properties": {
                    "id": r["id"],
                    "id_kebun": r["id_kebun"],
                    "kecamatan": r["kecamatan"],
                    "pks_tujuan": r["pks_tujuan"],
                    "wt_menit": r["wt_menit"],
                    "kelas_wt": r["kelas_wt"],
                },
                "geometry": json.loads(r["geom_geojson"]),
            }
            for r in rows
        ]
        return {"type": "FeatureCollection", "features": features}
    finally:
        conn.close()


@app.get("/api/sentra-kebun")
def get_sentra_kebun():
    conn = get_connection()
    try:
        rows = _fetch_all_dicts(conn, "SELECT * FROM kebun_sentra")
        features = [
            {
                "type": "Feature",
                "properties": {"id_sentra": r["id_sentra"], "kecamatan": r["kecamatan"]},
                "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
            }
            for r in rows
        ]
        return {"type": "FeatureCollection", "features": features}
    finally:
        conn.close()


@app.get("/api/trends")
def get_trends(kecamatan: Optional[str] = Query(None)):
    conn = get_connection()
    try:
        if kecamatan:
            rows = _fetch_all_dicts(
                conn,
                """
                SELECT periode, kecamatan, curah_hujan_mm, jumlah_jalan_rusak,
                       waktu_tempuh_menit, kelas_waktu_tempuh
                FROM analisis_waktu_tempuh
                WHERE kecamatan = ?
                ORDER BY periode ASC
                """,
                (kecamatan,),
            )
        else:
            rows = _fetch_all_dicts(
                conn,
                """
                SELECT periode,
                       'Kabupaten Way Kanan (Rata-rata)' AS kecamatan,
                       ROUND(AVG(curah_hujan_mm), 1) AS curah_hujan_mm,
                       SUM(jumlah_jalan_rusak) AS jumlah_jalan_rusak,
                       ROUND(AVG(waktu_tempuh_menit), 1) AS waktu_tempuh_menit
                FROM analisis_waktu_tempuh
                GROUP BY periode
                ORDER BY periode ASC
                """,
            )
        return {"kecamatan": kecamatan or "Semua Kecamatan", "series": rows}
    finally:
        conn.close()


@app.get("/api/dss")
def get_dss_summary(periode: Optional[str] = Query(None)):
    """Decision Support System (DSS) recommendations tailored for stakeholders."""
    conn = get_connection()
    try:
        periods = [r[0] for r in conn.execute("SELECT DISTINCT periode FROM iklim_bulanan ORDER BY periode").fetchall()]
        target_periode = periode if periode in periods else (periods[-1] if periods else "2026-05")

        rows = _fetch_all_dicts(
            conn,
            """
            SELECT a.*, k.sawit_rakyat_ha, k.luas_ha,
                   (SELECT COUNT(*) FROM pks p WHERE p.kecamatan = a.kecamatan AND p.aktif = 1) AS jumlah_pks
            FROM analisis_waktu_tempuh a
            JOIN kecamatan k ON k.nama = a.kecamatan
            WHERE a.periode = ?
            ORDER BY a.waktu_tempuh_menit DESC
            """,
            (target_periode,),
        )
        lambat = [r for r in rows if r["waktu_tempuh_menit"] > 60]
        sedang = [r for r in rows if 30 < r["waktu_tempuh_menit"] <= 60]
        cepat = [r for r in rows if r["waktu_tempuh_menit"] <= 30]

        # Prioritize by composite bottleneck score (travel time + damaged roads + sawit area)
        prioritas_pupr = sorted(
            rows,
            key=lambda r: (r["jumlah_jalan_rusak"] * 18 + r["waktu_tempuh_menit"] * 0.7),
            reverse=True,
        )[:5]
        prioritas_disbun = sorted(
            [r for r in rows if r["waktu_tempuh_menit"] > 30],
            key=lambda r: (r["sawit_rakyat_ha"] * (r["waktu_tempuh_menit"] / 30.0)),
            reverse=True,
        )[:5]

        return {
            "periode": target_periode,
            "ringkasan": {
                "total_kecamatan": len(rows),
                "cepat_count": len(cepat),
                "sedang_count": len(sedang),
                "lambat_count": len(lambat),
                "rata_rata_wt_menit": round(sum(r["waktu_tempuh_menit"] for r in rows) / max(1, len(rows)), 1),
                "rata_rata_ch_mm": round(sum(r["curah_hujan_mm"] for r in rows) / max(1, len(rows)), 1),
                "total_rusak_aktif": sum(r["jumlah_jalan_rusak"] for r in rows),
            },
            "ranking_hambatan": rows,
            "rekomendasi_instansi": [
                {
                    "instansi": "Dinas PUPR Kabupaten Way Kanan",
                    "fokus": "Prioritas Perbaikan & Pemeliharaan Ruas Jalan Pengangkutan TBS",
                    "kecamatan_prioritas": [r["kecamatan"] for r in prioritas_pupr[:3]],
                    "aksi": (
                        f"Fokuskan perbaikan jalan pada {', '.join(r['kecamatan'] for r in prioritas_pupr[:3])} "
                        f"yang memiliki kombinasi waktu tempuh tinggi dan akumulasi laporan jalan rusak aktif."
                    ),
                },
                {
                    "instansi": "Dinas Perkebunan Kabupaten Way Kanan",
                    "fokus": "Mitigasi Penurunan Mutu TBS (ALB) & Pengembangan Infrastruktur Pascapanen",
                    "kecamatan_prioritas": [r["kecamatan"] for r in prioritas_disbun[:3]],
                    "aksi": (
                        f"Kecamatan sentra sawit dengan waktu tempuh >30 menit ({', '.join(r['kecamatan'] for r in prioritas_disbun[:3])}) "
                        "perlu penguatan tempat pengumpulan hasil (TPH) dan kemitraan angkut terjadwal saat puncak musim hujan."
                    ),
                },
                {
                    "instansi": "Koperasi / Kelompok Tani Sawit Rakyat",
                    "fokus": "Optimasi Rute & Jadwal Panen Berdasarkan Kondisi Cuaca",
                    "kecamatan_prioritas": [r["kecamatan"] for r in lambat] or [rows[0]["kecamatan"]] if rows else [],
                    "aksi": (
                        "Gunakan fitur Pencari Rute PKS Terdekat pada WebGIS untuk menghindari segmen jalan rusak dan "
                        "menjadwalkan panen sebelum curah hujan bulanan mencapai puncak (>300 mm/bulan)."
                    ),
                },
                {
                    "instansi": "Pengelola PKS (Pabrik Kelapa Sawit)",
                    "fokus": "Evaluasi Zona Layanan (Service Area) & Penambahan Titik Sortasi / PKS Baru",
                    "kecamatan_prioritas": [r["kecamatan"] for r in lambat] or ["Banjit", "Gunung Labuhan"],
                    "aksi": (
                        f"Wilayah selatan ({', '.join(r['kecamatan'] for r in lambat) or 'Banjit & Gunung Labuhan'}) "
                        "berada pada zona waktu tempuh Lambat (>60 menit), potensial untuk penempatan ramp/loading point atau PKS baru."
                    ),
                },
            ],
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CRUD: Titik PKS
# ---------------------------------------------------------------------------
@app.get("/api/pks")
def list_pks():
    conn = get_connection()
    try:
        rows = _fetch_all_dicts(conn, "SELECT * FROM pks ORDER BY id ASC")
        features = [
            {
                "type": "Feature",
                "properties": {
                    "id": r["id"],
                    "id_pks": r["id_pks"],
                    "nama_pks": r["nama_pks"],
                    "kecamatan": r["kecamatan"],
                    "kap_ton_j": r["kap_ton_j"],
                    "sumber": r["sumber"],
                    "aktif": r["aktif"],
                    "longitude": r["longitude"],
                    "latitude": r["latitude"],
                },
                "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
            }
            for r in rows
        ]
        return {"type": "FeatureCollection", "items": rows, "features": features}
    finally:
        conn.close()


@app.post("/api/pks")
def create_pks(payload: PKSInput):
    with db_session() as conn:
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        kec = payload.kecamatan or find_kecamatan_for_point(payload.longitude, payload.latitude, kec_rows) or "Way Kanan"
        cnt = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM pks").fetchone()[0]
        id_pks = payload.id_pks or f"PKS-{cnt:02d}"
        cur = conn.execute(
            """
            INSERT INTO pks (id_pks, nama_pks, kecamatan, kap_ton_j, sumber, longitude, latitude, aktif)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (id_pks, payload.nama_pks, kec, payload.kap_ton_j, payload.sumber, payload.longitude, payload.latitude, payload.aktif),
        )
        new_id = cur.lastrowid
        _recalculate_all_periods(conn)
        created = dict(conn.execute("SELECT * FROM pks WHERE id = ?", (new_id,)).fetchone())
        return {"message": "Titik PKS berhasil ditambahkan & waktu tempuh dihitung ulang.", "data": created}


@app.put("/api/pks/{pks_id}")
def update_pks(pks_id: int, payload: PKSInput):
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM pks WHERE id = ?", (pks_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="PKS tidak ditemukan.")
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        kec = payload.kecamatan or find_kecamatan_for_point(payload.longitude, payload.latitude, kec_rows) or existing["kecamatan"]
        conn.execute(
            """
            UPDATE pks
            SET nama_pks = ?, kecamatan = ?, kap_ton_j = ?, sumber = ?, longitude = ?, latitude = ?, aktif = ?
            WHERE id = ?
            """,
            (payload.nama_pks, kec, payload.kap_ton_j, payload.sumber, payload.longitude, payload.latitude, payload.aktif, pks_id),
        )
        _recalculate_all_periods(conn)
        updated = dict(conn.execute("SELECT * FROM pks WHERE id = ?", (pks_id,)).fetchone())
        return {"message": "Data PKS berhasil diperbarui & waktu tempuh dihitung ulang.", "data": updated}


@app.delete("/api/pks/{pks_id}")
def delete_pks(pks_id: int):
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM pks WHERE id = ?", (pks_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="PKS tidak ditemukan.")
        total_active = conn.execute("SELECT COUNT(*) FROM pks WHERE aktif = 1 AND id != ?", (pks_id,)).fetchone()[0]
        if total_active < 1:
            raise HTTPException(status_code=400, detail="Minimal 1 PKS aktif harus tersisa untuk analisis rute.")
        conn.execute("DELETE FROM pks WHERE id = ?", (pks_id,))
        _recalculate_all_periods(conn)
        return {"message": "Titik PKS berhasil dihapus & waktu tempuh dihitung ulang."}


# ---------------------------------------------------------------------------
# CRUD: Laporan Jalan Rusak
# ---------------------------------------------------------------------------
@app.get("/api/jalan-rusak")
def list_jalan_rusak(periode: Optional[str] = Query(None), cumulative: bool = Query(True)):
    conn = get_connection()
    try:
        if periode:
            op = "<=" if cumulative else "="
            rows = _fetch_all_dicts(
                conn,
                f"SELECT * FROM laporan_jalan_rusak WHERE periode {op} ? ORDER BY periode DESC, id DESC",
                (periode,),
            )
        else:
            rows = _fetch_all_dicts(conn, "SELECT * FROM laporan_jalan_rusak ORDER BY periode DESC, id DESC")

        features = [
            {
                "type": "Feature",
                "properties": dict(r),
                "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
            }
            for r in rows
        ]
        return {"type": "FeatureCollection", "items": rows, "features": features}
    finally:
        conn.close()


@app.post("/api/jalan-rusak")
def create_jalan_rusak(payload: JalanRusakInput):
    with db_session() as conn:
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        kec = payload.kecamatan or find_kecamatan_for_point(payload.longitude, payload.latitude, kec_rows) or "Way Kanan"
        cur = conn.execute(
            """
            INSERT INTO laporan_jalan_rusak (
                periode, lokasi, kecamatan, status_jalan, kondisi, tingkat_keparahan,
                tanggal_berita, media, judul_berita, link_berita, longitude, latitude
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.periode, payload.lokasi, kec, payload.status_jalan, payload.kondisi,
                payload.tingkat_keparahan, payload.tanggal_berita, payload.media,
                payload.judul_berita, payload.link_berita, payload.longitude, payload.latitude,
            ),
        )
        new_id = cur.lastrowid
        # Recalculate affected periods (>= payload.periode)
        periods = [
            r["periode"]
            for r in _fetch_all_dicts(
                conn, "SELECT DISTINCT periode FROM iklim_bulanan WHERE periode >= ? ORDER BY periode", (payload.periode,)
            )
        ]
        for per in periods:
            _recalculate_period(conn, per)
        created = dict(conn.execute("SELECT * FROM laporan_jalan_rusak WHERE id = ?", (new_id,)).fetchone())
        return {"message": "Laporan jalan rusak berhasil ditambahkan & waktu tempuh diperbarui.", "data": created}


@app.put("/api/jalan-rusak/{report_id}")
def update_jalan_rusak(report_id: int, payload: JalanRusakInput):
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM laporan_jalan_rusak WHERE id = ?", (report_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Laporan jalan rusak tidak ditemukan.")
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        kec = payload.kecamatan or find_kecamatan_for_point(payload.longitude, payload.latitude, kec_rows) or existing["kecamatan"]
        conn.execute(
            """
            UPDATE laporan_jalan_rusak
            SET periode = ?, lokasi = ?, kecamatan = ?, status_jalan = ?, kondisi = ?,
                tingkat_keparahan = ?, tanggal_berita = ?, media = ?, judul_berita = ?,
                link_berita = ?, longitude = ?, latitude = ?
            WHERE id = ?
            """,
            (
                payload.periode, payload.lokasi, kec, payload.status_jalan, payload.kondisi,
                payload.tingkat_keparahan, payload.tanggal_berita, payload.media,
                payload.judul_berita, payload.link_berita, payload.longitude, payload.latitude,
                report_id,
            ),
        )
        _recalculate_all_periods(conn)
        updated = dict(conn.execute("SELECT * FROM laporan_jalan_rusak WHERE id = ?", (report_id,)).fetchone())
        return {"message": "Laporan jalan rusak berhasil diperbarui.", "data": updated}


@app.delete("/api/jalan-rusak/{report_id}")
def delete_jalan_rusak(report_id: int):
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM laporan_jalan_rusak WHERE id = ?", (report_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Laporan jalan rusak tidak ditemukan.")
        conn.execute("DELETE FROM laporan_jalan_rusak WHERE id = ?", (report_id,))
        _recalculate_all_periods(conn)
        return {"message": "Laporan jalan rusak berhasil dihapus & waktu tempuh diperbarui."}


# ---------------------------------------------------------------------------
# CRUD: Periode Dinamis (Untuk Demo Live Input Periode Baru!)
# ---------------------------------------------------------------------------
@app.get("/api/periode-dinamis/demo-template")
def get_demo_template():
    demo_path = os.path.join(DB_DIR, "demo_2026_06.json")
    if not os.path.exists(demo_path):
        raise HTTPException(status_code=404, detail="Template demo tidak ditemukan.")
    with open(demo_path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.post("/api/periode-dinamis")
def upsert_periode_dinamis(payload: PeriodeDinamisInput):
    """Tambah/perbarui 1 periode data dinamis (CHIRPS per kecamatan + laporan jalan rusak baru),
    lalu hitung ulang waktu tempuh secara otomatis di database."""
    with db_session() as conn:
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        valid_kec = {r["nama"] for r in kec_rows}

        for item in payload.curah_hujan:
            if item.kecamatan not in valid_kec:
                raise HTTPException(status_code=400, detail=f"Kecamatan tidak dikenali: {item.kecamatan}")
            conn.execute(
                """
                INSERT INTO iklim_bulanan (periode, kecamatan, curah_hujan_mm, sumber, is_simulasi)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(periode, kecamatan) DO UPDATE SET
                    curah_hujan_mm = excluded.curah_hujan_mm,
                    sumber = excluded.sumber,
                    is_simulasi = excluded.is_simulasi
                """,
                (payload.periode, item.kecamatan, item.curah_hujan_mm, payload.sumber, 1 if payload.is_simulasi else 0),
            )

        added_reports = 0
        for rep in payload.laporan_jalan_rusak:
            kec = rep.kecamatan or find_kecamatan_for_point(rep.longitude, rep.latitude, kec_rows) or "Way Kanan"
            conn.execute(
                """
                INSERT INTO laporan_jalan_rusak (
                    periode, lokasi, kecamatan, status_jalan, kondisi, tingkat_keparahan,
                    tanggal_berita, media, judul_berita, link_berita, longitude, latitude
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.periode, rep.lokasi, kec, rep.status_jalan, rep.kondisi,
                    rep.tingkat_keparahan, rep.tanggal_berita, rep.media,
                    rep.judul_berita, rep.link_berita, rep.longitude, rep.latitude,
                ),
            )
            added_reports += 1

        # Recalculate travel time for this period and any later periods
        periods = [
            r["periode"]
            for r in _fetch_all_dicts(
                conn, "SELECT DISTINCT periode FROM iklim_bulanan WHERE periode >= ? ORDER BY periode", (payload.periode,)
            )
        ]
        for per in periods:
            _recalculate_period(conn, per)

        return {
            "message": f"Periode {payload.periode} berhasil disimpan ({len(payload.curah_hujan)} data curah hujan, {added_reports} laporan jalan rusak). Peta dan waktu tempuh telah diperbarui!",
            "periode": payload.periode,
        }


@app.delete("/api/periode-dinamis/{periode}")
def delete_periode_dinamis(periode: str):
    with db_session() as conn:
        cnt = conn.execute("SELECT COUNT(DISTINCT periode) FROM iklim_bulanan").fetchone()[0]
        if cnt <= 5:
            raise HTTPException(
                status_code=400,
                detail="Minimal 5 periode harus dipertahankan sesuai syarat proyek. Gunakan Reset Baseline jika ingin mengembalikan ke Jan–Mei 2026.",
            )
        conn.execute("DELETE FROM iklim_bulanan WHERE periode = ?", (periode,))
        conn.execute("DELETE FROM analisis_waktu_tempuh WHERE periode = ?", (periode,))
        conn.execute("DELETE FROM laporan_jalan_rusak WHERE periode = ?", (periode,))
        _recalculate_all_periods(conn)
        return {"message": f"Periode {periode} berhasil dihapus."}


@app.post("/api/admin/reset-baseline")
def api_reset_baseline():
    reset_to_baseline()
    return {"message": "Database berhasil dikembalikan ke baseline 5 periode (2026-01 s.d. 2026-05)."}


# ---------------------------------------------------------------------------
# Spatial Analysis & Query Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/spatial/point-in-polygon")
def spatial_pip(lon: float = Query(...), lat: float = Query(...)):
    conn = get_connection()
    try:
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        kec = find_kecamatan_for_point(lon, lat, kec_rows)
        return {"longitude": lon, "latitude": lat, "kecamatan": kec}
    finally:
        conn.close()


@app.get("/api/spatial/buffer")
def spatial_buffer(
    lon: float = Query(...),
    lat: float = Query(...),
    radius_km: float = Query(5.0, gt=0.1, le=50.0),
    periode: Optional[str] = Query(None),
):
    conn = get_connection()
    try:
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        pks_rows = _fetch_all_dicts(conn, "SELECT * FROM pks WHERE aktif = 1")
        sentra_rows = _fetch_all_dicts(conn, "SELECT * FROM kebun_sentra")
        if periode:
            rusak_rows = _fetch_all_dicts(
                conn, "SELECT * FROM laporan_jalan_rusak WHERE periode <= ?", (periode,)
            )
        else:
            rusak_rows = _fetch_all_dicts(conn, "SELECT * FROM laporan_jalan_rusak")

        return buffer_radius_query(lon, lat, radius_km, pks_rows, sentra_rows, rusak_rows, kec_rows)
    finally:
        conn.close()


@app.get("/api/spatial/route")
def spatial_route(
    lon: float = Query(...),
    lat: float = Query(...),
    periode: Optional[str] = Query(None),
):
    if network_engine is None:
        raise HTTPException(status_code=503, detail="Mesin jaringan jalan belum siap.")
    conn = get_connection()
    try:
        periods = [r[0] for r in conn.execute("SELECT DISTINCT periode FROM iklim_bulanan ORDER BY periode").fetchall()]
        target_periode = periode if periode in periods else (periods[-1] if periods else "2026-05")
        kec_rows = _fetch_all_dicts(conn, "SELECT * FROM kecamatan")
        pks_rows = _fetch_all_dicts(conn, "SELECT * FROM pks WHERE aktif = 1")
        iklim_rows = _fetch_all_dicts(
            conn, "SELECT kecamatan, curah_hujan_mm FROM iklim_bulanan WHERE periode = ?", (target_periode,)
        )
        ch_by_kec = {r["kecamatan"]: float(r["curah_hujan_mm"]) for r in iklim_rows}
        rusak_rows = _fetch_all_dicts(
            conn, "SELECT * FROM laporan_jalan_rusak WHERE periode <= ?", (target_periode,)
        )
        res = network_engine.route_to_nearest_pks(lon, lat, pks_rows, ch_by_kec, rusak_rows, kec_rows)
        res["periode"] = target_periode
        return res
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Static Mounts (Exports & Frontend SPA)
# ---------------------------------------------------------------------------
if os.path.exists(EXPORTS_DIR):
    app.mount("/exports", StaticFiles(directory=EXPORTS_DIR), name="exports")

if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def serve_index():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
