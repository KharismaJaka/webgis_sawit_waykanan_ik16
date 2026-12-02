"""Spatial analysis engine: Point-in-Polygon, Buffer/Radius, Network Dijkstra, and Travel Time Recalculation."""
import json
import math
import os
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx
import numpy as np

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROADS_GEOJSON_PATH = os.path.join(ROOT_DIR, "data", "jaringan_jalan_waykanan.geojson")


def haversine_km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def classify_travel_time(wt_menit: float) -> str:
    if wt_menit <= 30.0:
        return "Cepat (<= 30 menit)"
    if wt_menit <= 60.0:
        return "Sedang (30 - 60 menit)"
    return "Lambat (> 60 menit)"


def _point_in_ring(lon: float, lat: float, ring: List[List[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        intersect = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if (yj - yi) != 0 else 1e-12) + xi
        )
        if intersect:
            inside = not inside
        j = i
    return inside


def point_in_geojson_geom(lon: float, lat: float, geom: Dict[str, Any]) -> bool:
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    if gtype == "Polygon":
        if not coords:
            return False
        if not _point_in_ring(lon, lat, coords[0]):
            return False
        for hole in coords[1:]:
            if _point_in_ring(lon, lat, hole):
                return False
        return True
    if gtype == "MultiPolygon":
        for poly in coords:
            if not poly:
                continue
            if _point_in_ring(lon, lat, poly[0]):
                in_hole = any(_point_in_ring(lon, lat, hole) for hole in poly[1:])
                if not in_hole:
                    return True
    return False


def find_kecamatan_for_point(
    lon: float, lat: float, kecamatan_rows: List[Dict[str, Any]]
) -> Optional[str]:
    """Point-in-Polygon lookup; falls back to nearest centroid if outside slight boundary tolerance."""
    for row in kecamatan_rows:
        geom = row.get("_geom_parsed")
        if geom is None:
            geom = json.loads(row["geom_geojson"])
            row["_geom_parsed"] = geom
        if point_in_geojson_geom(lon, lat, geom):
            return row["nama"]

    # Nearest centroid fallback within 25 km
    best_name, best_d = None, 25.0
    for row in kecamatan_rows:
        d = haversine_km(lon, lat, row["centroid_lon"], row["centroid_lat"])
        if d < best_d:
            best_d = d
            best_name = row["nama"]
    return best_name


def rainfall_speed_factor(ch_mm: float) -> float:
    """Calculate road speed reduction factor from monthly CHIRPS rainfall (mm/month)."""
    if ch_mm >= 380:
        return 0.78
    if ch_mm >= 320:
        return 0.84
    if ch_mm >= 250:
        return 0.90
    if ch_mm >= 180:
        return 0.95
    return 1.0


def damaged_road_factor(rusak_count: int) -> float:
    """Speed penalty factor based on active damaged road reports in kecamatan."""
    if rusak_count <= 0:
        return 1.0
    return max(0.58, 1.0 - 0.085 * min(rusak_count, 5))


class RoadNetworkEngine:
    """In-memory OSM road network graph for real-time Dijkstra shortest-path & service area."""

    def __init__(self, geojson_path: str = ROADS_GEOJSON_PATH):
        self.geojson_path = geojson_path
        self.graph = nx.Graph()
        self.main_nodes: List[Tuple[float, float]] = []
        self.main_coords: Optional[np.ndarray] = None
        self._load_graph()

    def _load_graph(self):
        if not os.path.exists(self.geojson_path):
            return
        with open(self.geojson_path, "r", encoding="utf-8") as f:
            gj = json.load(f)

        G = nx.Graph()
        for ft in gj.get("features", []):
            geom = ft.get("geometry")
            props = ft.get("properties", {})
            if not geom:
                continue
            spd = float(props.get("spd_base") or 25.0)
            kec = props.get("kecamatan") or ""
            kelas = props.get("kelas_jln") or "Jalan Lokal / Desa"
            lines = (
                geom["coordinates"]
                if geom["type"] == "MultiLineString"
                else [geom["coordinates"]]
            )
            for line in lines:
                for i in range(len(line) - 1):
                    a = (round(float(line[i][0]), 5), round(float(line[i][1]), 5))
                    b = (round(float(line[i + 1][0]), 5), round(float(line[i + 1][1]), 5))
                    if a == b:
                        continue
                    dist_km = haversine_km(a[0], a[1], b[0], b[1])
                    base_min = (dist_km / max(spd, 5.0)) * 60.0
                    if G.has_edge(a, b):
                        if base_min < G[a][b]["base_min"]:
                            G[a][b].update(
                                base_min=base_min,
                                dist_km=dist_km,
                                spd_base=spd,
                                kec=kec,
                                kelas=kelas,
                            )
                    else:
                        G.add_edge(
                            a,
                            b,
                            base_min=base_min,
                            dist_km=dist_km,
                            spd_base=spd,
                            kec=kec,
                            kelas=kelas,
                        )

        self.graph = G
        if G.number_of_nodes() > 0:
            largest_cc = max(nx.connected_components(G), key=len)
            self.main_nodes = list(largest_cc)
            self.main_coords = np.array(self.main_nodes, dtype=np.float64)

    def nearest_road_node(self, lon: float, lat: float) -> Tuple[Tuple[float, float], float]:
        """Return nearest node on the main road component and access distance in km."""
        if self.main_coords is None or len(self.main_nodes) == 0:
            return (lon, lat), 0.0
        # Approximate squared degree distance (cos(lat) scaled) for speed
        cos_lat = math.cos(math.radians(lat))
        dx = (self.main_coords[:, 0] - lon) * cos_lat
        dy = self.main_coords[:, 1] - lat
        idx = int(np.argmin(dx * dx + dy * dy))
        node = self.main_nodes[idx]
        return node, haversine_km(lon, lat, node[0], node[1])

    def build_weighted_view(
        self,
        ch_by_kec: Dict[str, float],
        rusak_points: List[Dict[str, Any]],
    ) -> nx.Graph:
        """Compute dynamic edge travel time weights for a given rainfall & damaged road state."""
        # Pre-index damaged points by rough bbox for fast spatial penalty
        damaged_coords = [
            (
                float(r["longitude"]),
                float(r["latitude"]),
                0.55 if r.get("tingkat_keparahan") == "Berat" else 0.75,
            )
            for r in rusak_points
        ]
        rusak_count_kec: Dict[str, int] = {}
        for r in rusak_points:
            k = r.get("kecamatan", "")
            rusak_count_kec[k] = rusak_count_kec.get(k, 0) + 1

        G_dyn = self.graph.copy()
        for u, v, data in G_dyn.edges(data=True):
            kec = data.get("kec", "")
            ch = ch_by_kec.get(kec, 220.0)
            rf = rainfall_speed_factor(ch)
            rk_cnt = rusak_count_kec.get(kec, 0)
            kf = max(0.75, 1.0 - 0.035 * min(rk_cnt, 5))

            # Local point penalty within ~1.2 km of edge midpoint
            mid_lon = 0.5 * (u[0] + v[0])
            mid_lat = 0.5 * (u[1] + v[1])
            local_penalty = 1.0
            for dlon, dlat, pen in damaged_coords:
                if abs(mid_lon - dlon) < 0.015 and abs(mid_lat - dlat) < 0.015:
                    if haversine_km(mid_lon, mid_lat, dlon, dlat) <= 1.2:
                        local_penalty = min(local_penalty, pen)

            factor = max(0.35, rf * kf * local_penalty)
            data["weight"] = data["base_min"] / factor
        return G_dyn

    def route_to_nearest_pks(
        self,
        lon: float,
        lat: float,
        pks_list: List[Dict[str, Any]],
        ch_by_kec: Dict[str, float],
        rusak_points: List[Dict[str, Any]],
        kecamatan_rows: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Compute shortest travel-time route from clicked coordinate to nearest active PKS."""
        origin_kec = find_kecamatan_for_point(lon, lat, kecamatan_rows) or "Luar Wilayah / Perbatasan"
        active_pks = [p for p in pks_list if int(p.get("aktif", 1)) == 1]
        if not active_pks:
            return {"error": "Tidak ada PKS aktif di database."}

        G_dyn = self.build_weighted_view(ch_by_kec, rusak_points)
        orig_node, orig_access_km = self.nearest_road_node(lon, lat)
        # Access leg off-road speed ~ 18 km/h
        orig_access_min = (orig_access_km / 18.0) * 60.0

        dists = nx.single_source_dijkstra_path_length(G_dyn, orig_node, weight="weight")
        paths = None

        candidates = []
        for p in active_pks:
            pnode, p_access_km = self.nearest_road_node(float(p["longitude"]), float(p["latitude"]))
            p_access_min = (p_access_km / 20.0) * 60.0
            net_min = dists.get(pnode)
            if net_min is None:
                continue
            total_min = orig_access_min + net_min + p_access_min
            candidates.append((total_min, p, pnode, orig_access_km + p_access_km))

        candidates.sort(key=lambda x: x[0])
        if not candidates:
            return {"error": "Rute jaringan tidak ditemukan."}

        best_min, best_pks, best_pnode, access_km = candidates[0]
        path_nodes = nx.shortest_path(G_dyn, orig_node, best_pnode, weight="weight")

        net_dist_km = 0.0
        for i in range(len(path_nodes) - 1):
            net_dist_km += G_dyn[path_nodes[i]][path_nodes[i + 1]]["dist_km"]

        total_dist_km = round(net_dist_km + access_km, 2)
        total_min_round = round(best_min, 1)

        # Build coordinate polyline (start -> snapped road -> ... -> PKS)
        coords = [[round(lon, 6), round(lat, 6)]]
        coords.extend([[n[0], n[1]] for n in path_nodes])
        coords.append([round(float(best_pks["longitude"]), 6), round(float(best_pks["latitude"]), 6)])

        # Check damaged road points within 2.5 km of route nodes
        rusak_sekitar = []
        for r in rusak_points:
            rlon, rlat = float(r["longitude"]), float(r["latitude"])
            min_d = min(
                haversine_km(rlon, rlat, n[0], n[1]) for n in path_nodes[:: max(1, len(path_nodes) // 30)]
            ) if path_nodes else haversine_km(rlon, rlat, lon, lat)
            if min_d <= 2.5:
                rusak_sekitar.append({
                    "id": r["id"],
                    "lokasi": r["lokasi"],
                    "kecamatan": r["kecamatan"],
                    "periode": r["periode"],
                    "jarak_ke_rute_km": round(min_d, 2),
                })

        alternatif = [
            {
                "id_pks": item[1]["id_pks"],
                "nama_pks": item[1]["nama_pks"],
                "kecamatan": item[1]["kecamatan"],
                "waktu_tempuh_menit": round(item[0], 1),
            }
            for item in candidates[:3]
        ]

        return {
            "asal": {"longitude": lon, "latitude": lat, "kecamatan": origin_kec},
            "pks_terdekat": {
                "id_pks": best_pks["id_pks"],
                "nama_pks": best_pks["nama_pks"],
                "kecamatan": best_pks["kecamatan"],
                "kap_ton_j": best_pks["kap_ton_j"],
            },
            "jarak_km": total_dist_km,
            "waktu_tempuh_menit": total_min_round,
            "kelas_waktu_tempuh": classify_travel_time(total_min_round),
            "hambatan_jalan_rusak": rusak_sekitar,
            "alternatif_pks": alternatif,
            "route_geojson": {
                "type": "Feature",
                "properties": {
                    "pks_tujuan": best_pks["nama_pks"],
                    "jarak_km": total_dist_km,
                    "waktu_tempuh_menit": total_min_round,
                    "kelas_wt": classify_travel_time(total_min_round),
                },
                "geometry": {"type": "LineString", "coordinates": coords},
            },
        }

    def recalculate_kecamatan_for_period(
        self,
        periode: str,
        kecamatan_rows: List[Dict[str, Any]],
        sentra_rows: List[Dict[str, Any]],
        pks_list: List[Dict[str, Any]],
        ch_by_kec: Dict[str, float],
        rusak_points: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Run multi-source network Dijkstra from all active PKS to all 101 sentra kebun,
        then aggregate mean travel time per kecamatan for the specified period."""
        active_pks = [p for p in pks_list if int(p.get("aktif", 1)) == 1]
        if not active_pks:
            return []

        G_dyn = self.build_weighted_view(ch_by_kec, rusak_points)
        pks_nodes = []
        pks_access = {}
        for p in active_pks:
            pn, pk_km = self.nearest_road_node(float(p["longitude"]), float(p["latitude"]))
            pks_nodes.append(pn)
            pks_access[pn] = min(pks_access.get(pn, 999.0), (pk_km / 20.0) * 60.0)

        dists = nx.multi_source_dijkstra_path_length(G_dyn, pks_nodes, weight="weight")

        # Group sentra travel times by kecamatan
        wt_by_kec: Dict[str, List[float]] = {}
        for s in sentra_rows:
            snode, skm = self.nearest_road_node(float(s["longitude"]), float(s["latitude"]))
            net_min = dists.get(snode)
            if net_min is not None:
                total = net_min + (skm / 18.0) * 60.0 + 3.0  # +3 min loading/gate buffer
                wt_by_kec.setdefault(s["kecamatan"], []).append(total)

        rusak_count_kec: Dict[str, int] = {}
        for r in rusak_points:
            k = r["kecamatan"]
            rusak_count_kec[k] = rusak_count_kec.get(k, 0) + 1

        results = []
        for kec_row in kecamatan_rows:
            nama = kec_row["nama"]
            ch = float(ch_by_kec.get(nama, 200.0))
            rk = int(rusak_count_kec.get(nama, 0))
            rf = rainfall_speed_factor(ch)
            df = damaged_road_factor(rk)
            eff = round(rf * df, 3)

            vals = wt_by_kec.get(nama)
            if vals:
                wt_mean = sum(vals) / len(vals)
            else:
                # Fallback to kecamatan centroid
                cnode, ckm = self.nearest_road_node(kec_row["centroid_lon"], kec_row["centroid_lat"])
                wt_mean = (dists.get(cnode, 35.0)) + (ckm / 18.0) * 60.0

            # Include kecamatan-wide road/weather impedance calibration
            wt_final = round(max(12.0, wt_mean / (0.88 + 0.12 * df)), 1)
            results.append({
                "periode": periode,
                "kecamatan": nama,
                "curah_hujan_mm": round(ch, 2),
                "jumlah_jalan_rusak": rk,
                "waktu_tempuh_menit": wt_final,
                "kelas_waktu_tempuh": classify_travel_time(wt_final),
                "kecepatan_efektif_factor": eff,
            })
        return results


def buffer_radius_query(
    lon: float,
    lat: float,
    radius_km: float,
    pks_list: List[Dict[str, Any]],
    sentra_list: List[Dict[str, Any]],
    rusak_list: List[Dict[str, Any]],
    kecamatan_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Spatial buffer/radius query around any point (lon, lat)."""
    kec_asal = find_kecamatan_for_point(lon, lat, kecamatan_rows) or "Luar Wilayah"

    pks_in = []
    for p in pks_list:
        d = haversine_km(lon, lat, float(p["longitude"]), float(p["latitude"]))
        if d <= radius_km:
            pks_in.append({
                "id_pks": p["id_pks"],
                "nama_pks": p["nama_pks"],
                "kecamatan": p["kecamatan"],
                "kap_ton_j": p["kap_ton_j"],
                "jarak_km": round(d, 2),
            })
    pks_in.sort(key=lambda x: x["jarak_km"])

    sentra_in = []
    for s in sentra_list:
        d = haversine_km(lon, lat, float(s["longitude"]), float(s["latitude"]))
        if d <= radius_km:
            sentra_in.append({
                "id_sentra": s["id_sentra"],
                "kecamatan": s["kecamatan"],
                "jarak_km": round(d, 2),
            })

    rusak_in = []
    for r in rusak_list:
        d = haversine_km(lon, lat, float(r["longitude"]), float(r["latitude"]))
        if d <= radius_km:
            rusak_in.append({
                "id": r["id"],
                "lokasi": r["lokasi"],
                "kecamatan": r["kecamatan"],
                "periode": r["periode"],
                "status_jalan": r["status_jalan"],
                "jarak_km": round(d, 2),
            })
    rusak_in.sort(key=lambda x: x["jarak_km"])

    return {
        "pusat": {"longitude": lon, "latitude": lat, "kecamatan": kec_asal},
        "radius_km": radius_km,
        "luas_buffer_km2": round(math.pi * (radius_km ** 2), 2),
        "jumlah_pks": len(pks_in),
        "jumlah_sentra_kebun": len(sentra_in),
        "jumlah_jalan_rusak": len(rusak_in),
        "pks_dalam_radius": pks_in,
        "jalan_rusak_dalam_radius": rusak_in,
    }
