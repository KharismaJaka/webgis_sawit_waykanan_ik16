"""Automated verification tests for WebGIS IK-16 API, CRUD persistence, and Spatial Analysis."""
import os
import sys

from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.main import app


def run_all_tests():
    with TestClient(app) as client:
        # 1. Health & Baseline 5 periods
        r = client.get("/api/health")
        assert r.status_code == 200
        h = r.json()
        assert h["kelompok"] == "IK-16"
        assert h["periods_count"] >= 5, f"Expected >=5 periods, got {h}"
        assert h["pks_count"] >= 10
        assert h["road_network_nodes"] > 1000
        print("[PASS] /api/health:", h)

        # 2. Kecamatan GeoJSON & 5 periods
        r = client.get("/api/kecamatan?periode=2026-05")
        assert r.status_code == 200
        gj = r.json()
        assert len(gj["features"]) == 15
        print("[PASS] /api/kecamatan: 15 kecamatan loaded")

        # 3. Spatial Point-in-Polygon
        r = client.get("/api/spatial/point-in-polygon?lon=104.474&lat=-4.502")
        assert r.status_code == 200
        assert r.json()["kecamatan"] == "Blambangan Umpu"
        print("[PASS] /api/spatial/point-in-polygon:", r.json())

        # 4. Spatial Buffer / Radius Query
        r = client.get("/api/spatial/buffer?lon=104.474&lat=-4.502&radius_km=15&periode=2026-05")
        assert r.status_code == 200
        buf = r.json()
        assert buf["jumlah_pks"] >= 1
        print("[PASS] /api/spatial/buffer:", buf["jumlah_pks"], "PKS in 15km")

        # 5. Spatial Network Dijkstra Routing
        r = client.get("/api/spatial/route?lon=104.55&lat=-4.78&periode=2026-05")
        assert r.status_code == 200
        rt = r.json()
        assert rt["waktu_tempuh_menit"] > 0
        assert rt["route_geojson"]["geometry"]["type"] == "LineString"
        print("[PASS] /api/spatial/route:", rt["pks_terdekat"]["nama_pks"], rt["waktu_tempuh_menit"], "min")

        # 6. CRUD Jalan Rusak (Create -> Read -> Update -> Delete)
        new_rep = {
            "periode": "2026-05",
            "lokasi": "Ruas Uji Otomatis Way Kanan",
            "status_jalan": "Jalan Kabupaten",
            "kondisi": "Lubang uji verifikasi API",
            "tingkat_keparahan": "Berat",
            "tanggal_berita": "2026-05-20",
            "media": "Test Suite",
            "judul_berita": "Test",
            "longitude": 104.49,
            "latitude": -4.65,
        }
        r = client.post("/api/jalan-rusak", json=new_rep)
        assert r.status_code == 200
        rep_id = r.json()["data"]["id"]
        assert r.json()["data"]["kecamatan"] is not None

        new_rep["kondisi"] = "Lubang diperbarui"
        r = client.put(f"/api/jalan-rusak/{rep_id}", json=new_rep)
        assert r.status_code == 200
        assert r.json()["data"]["kondisi"] == "Lubang diperbarui"

        r = client.delete(f"/api/jalan-rusak/{rep_id}")
        assert r.status_code == 200
        print("[PASS] CRUD Jalan Rusak (POST/PUT/DELETE)")

        # 7. CRUD PKS (Create -> Delete)
        new_pks = {
            "nama_pks": "PKS Uji Banjit",
            "kap_ton_j": 35,
            "sumber": "Test Suite",
            "longitude": 104.51,
            "latitude": -4.79,
        }
        r = client.post("/api/pks", json=new_pks)
        assert r.status_code == 200
        pks_id = r.json()["data"]["id"]
        assert r.json()["data"]["kecamatan"] == "Banjit"
        r = client.delete(f"/api/pks/{pks_id}")
        assert r.status_code == 200
        print("[PASS] CRUD PKS (POST/DELETE + PiP + Recalc)")

        # 8. Live Demo Input Periode Baru (2026-06) -> Verify 6 periods -> Reset Baseline
        tpl = client.get("/api/periode-dinamis/demo-template").json()
        r = client.post("/api/periode-dinamis", json=tpl)
        assert r.status_code == 200
        periods = client.get("/api/periods").json()["periods"]
        assert any(p["periode"] == "2026-06" for p in periods)
        print("[PASS] Live Demo Input Periode 2026-06:", len(periods), "periods now active")

        # Reset back to clean 5-period baseline so user is ready for live presentation
        r = client.post("/api/admin/reset-baseline")
        assert r.status_code == 200
        periods_after = client.get("/api/periods").json()["periods"]
        assert len(periods_after) == 5
        print("[PASS] Reset Baseline back to 5 periods (2026-01..2026-05)")

        # 9. DSS & Trends
        assert client.get("/api/dss?periode=2026-05").status_code == 200
        assert client.get("/api/trends").status_code == 200
        assert client.get("/").status_code == 200
        print("[PASS] DSS, Trends, and Frontend root /")


if __name__ == "__main__":
    run_all_tests()
