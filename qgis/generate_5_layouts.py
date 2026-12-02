"""Generate all 5 mandatory cartographic map layouts (P1-P5) in PNG & PDF using PyQGIS."""
import os
import shutil
import sys

from PyQt5.QtCore import QSizeF
from PyQt5.QtGui import QColor, QFont
from qgis.core import (
    QgsApplication,
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsFillSymbol,
    QgsGraduatedSymbolRenderer,
    QgsLayoutExporter,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemPicture,
    QgsLayoutItemScaleBar,
    QgsLayoutItemShape,
    QgsLayoutMeasurement,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsLineSymbol,
    QgsMarkerSymbol,
    QgsPalLayerSettings,
    QgsPrintLayout,
    QgsProject,
    QgsProperty,
    QgsRendererCategory,
    QgsRendererRange,
    QgsRuleBasedRenderer,
    QgsSimpleFillSymbolLayer,
    QgsSimpleLineSymbolLayer,
    QgsSimpleMarkerSymbolLayer,
    QgsSingleSymbolRenderer,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsUnitTypes,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DATA = r"C:\Users\Owner\.gemini\antigravity\scratch\IK16_WayKanan_SIG_2026\data"
SRC_QGZ = r"C:\Users\Owner\.gemini\antigravity\scratch\IK16_WayKanan_SIG_2026\Proyek_SIG_IK16_Way_Kanan.qgz"
EXPORTS_DIR = os.path.join(ROOT, "exports")
QGIS_DIR = os.path.join(ROOT, "qgis")


def make_label_settings(field_name, size=8, bold=True, color="#0f172a"):
    s = QgsPalLayerSettings()
    s.fieldName = field_name
    s.isExpression = False
    tf = QgsTextFormat()
    tf.setFont(QFont("Segoe UI", int(round(size)), QFont.Bold if bold else QFont.Normal))
    tf.setColor(QColor(color))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(1.2)
    buf.setColor(QColor("#ffffff"))
    tf.setBuffer(buf)
    s.setFormat(tf)
    return QgsVectorLayerSimpleLabeling(s)


def build_layout(project, name, title_text, subtitle_text, meta_text, layers, extent_layer, sim_badge=None):
    layout = QgsPrintLayout(project)
    layout.initializeDefaults()
    layout.setName(name)
    page = layout.pageCollection().page(0)
    page.setPageSize("A4", 1)  # Landscape (297 x 210 mm)

    # Outer border
    frame = QgsLayoutItemShape(layout)
    frame.setShapeType(QgsLayoutItemShape.Rectangle)
    frame.attemptMove(QgsLayoutPoint(6, 6, QgsUnitTypes.LayoutMillimeters))
    frame.attemptResize(QgsLayoutSize(285, 198, QgsUnitTypes.LayoutMillimeters))
    frame_sym = QgsFillSymbol.createSimple({"color": "255,255,255,0", "outline_color": "15,23,42,255", "outline_width": "0.6"})
    frame.setSymbol(frame_sym)
    layout.addLayoutItem(frame)

    # Map Item (Left 195 mm with breathing room for grid annotations)
    map_item = QgsLayoutItemMap(layout)
    map_item.attemptMove(QgsLayoutPoint(13, 12, QgsUnitTypes.LayoutMillimeters))
    map_item.attemptResize(QgsLayoutSize(193, 186, QgsUnitTypes.LayoutMillimeters))
    map_item.setCrs(QgsCoordinateReferenceSystem("EPSG:32748"))
    map_item.setLayers(layers)
    from qgis.core import QgsCoordinateTransform
    tr = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), QgsCoordinateReferenceSystem("EPSG:32748"), project)
    ext = tr.transformBoundingBox(extent_layer.extent())
    ext.scale(1.12)
    map_item.setExtent(ext)
    map_item.setFrameEnabled(True)
    map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.4, QgsUnitTypes.LayoutMillimeters))

    # Coordinate Grid in WGS 84 degrees
    grid = map_item.grid()
    grid.setEnabled(True)
    grid.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    grid.setIntervalX(0.2)
    grid.setIntervalY(0.2)
    grid.setAnnotationEnabled(True)
    grid.setAnnotationPrecision(1)
    grid.setStyle(3)  # Crosses
    grid.setCrossLength(2.0)
    grid.setAnnotationFrameDistance(1.2)
    grid_tf = QgsTextFormat()
    grid_tf.setFont(QFont("Segoe UI", 7))
    grid_tf.setColor(QColor("#334155"))
    grid.setAnnotationTextFormat(grid_tf)
    layout.addLayoutItem(map_item)

    # Right Sidebar Panel Divider
    panel_x = 216
    panel_w = 72

    # Title Box
    title_lbl = QgsLayoutItemLabel(layout)
    title_lbl.setText(title_text)
    title_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
    title_lbl.setFontColor(QColor("#14532d"))
    title_lbl.setHAlign(4)  # Qt.AlignHCenter
    title_lbl.attemptMove(QgsLayoutPoint(panel_x, 11, QgsUnitTypes.LayoutMillimeters))
    title_lbl.attemptResize(QgsLayoutSize(panel_w, 22, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(title_lbl)

    sub_lbl = QgsLayoutItemLabel(layout)
    sub_lbl.setText(subtitle_text)
    sub_lbl.setFont(QFont("Segoe UI", 8))
    sub_lbl.setFontColor(QColor("#475569"))
    sub_lbl.setHAlign(4)
    sub_lbl.attemptMove(QgsLayoutPoint(panel_x, 33, QgsUnitTypes.LayoutMillimeters))
    sub_lbl.attemptResize(QgsLayoutSize(panel_w, 10, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(sub_lbl)

    # North Arrow (SVG or custom shape + U label)
    north_svg = os.path.join(QgsApplication.pkgDataPath(), "svg", "arrows", "NorthArrow_04.svg")
    if os.path.exists(north_svg):
        pic = QgsLayoutItemPicture(layout)
        pic.setPicturePath(north_svg)
        pic.attemptMove(QgsLayoutPoint(panel_x + 30, 44, QgsUnitTypes.LayoutMillimeters))
        pic.attemptResize(QgsLayoutSize(14, 16, QgsUnitTypes.LayoutMillimeters))
        layout.addLayoutItem(pic)
    else:
        n_lbl = QgsLayoutItemLabel(layout)
        n_lbl.setText("▲ U (Utara)")
        n_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
        n_lbl.setHAlign(4)
        n_lbl.attemptMove(QgsLayoutPoint(panel_x, 45, QgsUnitTypes.LayoutMillimeters))
        n_lbl.attemptResize(QgsLayoutSize(panel_w, 10, QgsUnitTypes.LayoutMillimeters))
        layout.addLayoutItem(n_lbl)

    # Scale Bar (Fit width cleanly inside sidebar)
    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setLinkedMap(map_item)
    scalebar.setStyle("Single Box")
    scalebar.setUnits(QgsUnitTypes.DistanceKilometers)
    scalebar.setUnitLabel("km")
    scalebar.setNumberOfSegments(3)
    scalebar.setNumberOfSegmentsLeft(0)
    scalebar.setUnitsPerSegment(10)
    scalebar.setHeight(2.5)
    scalebar.setFont(QFont("Segoe UI", 8))
    scalebar.attemptMove(QgsLayoutPoint(panel_x + 4, 62, QgsUnitTypes.LayoutMillimeters))
    scalebar.attemptResize(QgsLayoutSize(panel_w - 8, 12, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(scalebar)

    # Legend
    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("LEGENDA")
    legend.setLinkedMap(map_item)
    legend.setLegendFilterByMapEnabled(True)
    legend.setAutoUpdateModel(True)
    legend.attemptMove(QgsLayoutPoint(panel_x + 2, 77, QgsUnitTypes.LayoutMillimeters))
    legend.attemptResize(QgsLayoutSize(panel_w - 4, 82, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(legend)

    # Simulation badge if applicable
    if sim_badge:
        sim_lbl = QgsLayoutItemLabel(layout)
        sim_lbl.setText(sim_badge)
        sim_lbl.setFont(QFont("Segoe UI", 8, QFont.Bold))
        sim_lbl.setFontColor(QColor("#92400e"))
        sim_lbl.setBackgroundEnabled(True)
        sim_lbl.setBackgroundColor(QColor("#fef3c7"))
        sim_lbl.setHAlign(4)
        sim_lbl.attemptMove(QgsLayoutPoint(panel_x + 2, 160, QgsUnitTypes.LayoutMillimeters))
        sim_lbl.attemptResize(QgsLayoutSize(panel_w - 4, 8, QgsUnitTypes.LayoutMillimeters))
        layout.addLayoutItem(sim_lbl)

    # Metadata Box (Satuan, Sumber, Tahun/Periode, Metode Klasifikasi, Kelompok)
    meta_lbl = QgsLayoutItemLabel(layout)
    meta_lbl.setText(meta_text)
    meta_lbl.setFont(QFont("Segoe UI", 7))
    meta_lbl.setFontColor(QColor("#1e293b"))
    meta_lbl.setBackgroundEnabled(True)
    meta_lbl.setBackgroundColor(QColor("#f8fafc"))
    meta_lbl.setFrameEnabled(True)
    meta_lbl.setFrameStrokeWidth(QgsLayoutMeasurement(0.25, QgsUnitTypes.LayoutMillimeters))
    meta_lbl.setMarginX(2.0)
    meta_lbl.setMarginY(2.0)
    meta_lbl.attemptMove(QgsLayoutPoint(panel_x + 2, 169, QgsUnitTypes.LayoutMillimeters))
    meta_lbl.attemptResize(QgsLayoutSize(panel_w - 4, 32, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(meta_lbl)

    return layout


def export_layout(layout, file_stem):
    exporter = QgsLayoutExporter(layout)
    png_path = os.path.join(EXPORTS_DIR, f"{file_stem}.png")
    pdf_path = os.path.join(EXPORTS_DIR, f"{file_stem}.pdf")

    img_settings = QgsLayoutExporter.ImageExportSettings()
    img_settings.dpi = 220
    res_png = exporter.exportToImage(png_path, img_settings)

    pdf_settings = QgsLayoutExporter.PdfExportSettings()
    res_pdf = exporter.exportToPdf(pdf_path, pdf_settings)
    print(f"Exported {file_stem}: PNG={res_png==QgsLayoutExporter.Success}, PDF={res_pdf==QgsLayoutExporter.Success}")


def main():
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    if os.path.exists(SRC_QGZ):
        shutil.copy2(SRC_QGZ, os.path.join(QGIS_DIR, "Proyek_SIG_IK16_Way_Kanan.qgz"))

    qgs = QgsApplication([], False)
    qgs.initQgis()

    crs = QgsCoordinateReferenceSystem("EPSG:4326")

    def load_vec(path, name):
        lyr = QgsVectorLayer(path, name, "ogr")
        if not lyr.isValid():
            raise RuntimeError(f"Invalid layer: {path}")
        lyr.setCrs(crs)
        return lyr

    # ---------------- P1: Peta Lokasi Studi ----------------
    proj1 = QgsProject()
    kec1 = load_vec(os.path.join(SRC_DATA, "Batas_Kecamatan_Way_Kanan.gpkg"), "Batas Kecamatan (15 Kec.)")
    kec1.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "187,247,208,180", "outline_color": "20,83,45,255", "outline_width": "0.5"})))
    kec1.setLabelsEnabled(True)
    kec1.setLabeling(make_label_settings("WADMKC", size=8))
    kab1 = load_vec(os.path.join(SRC_DATA, "Batas_Kabupaten_Way_Kanan.shp"), "Batas Kabupaten Way Kanan")
    kab1.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "255,255,255,0", "outline_color": "15,23,42,255", "outline_width": "0.9"})))
    proj1.addMapLayer(kec1)
    proj1.addMapLayer(kab1)
    ly1 = build_layout(
        proj1, "P1",
        "P1: PETA LOKASI STUDI\nKABUPATEN WAY KANAN",
        "Unit Analisis: 15 Kecamatan",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nKharisma Jaka H., Elsy Aliffia S. P., M. Zhafiq A. S.\nSatuan: Nama Kecamatan (Nominal)\nKlasifikasi: Simbol Tunggal\nTahun: 2026 | CRS: WGS 84\nSumber: BIG Ina-Geoportal (2026)",
        [kab1, kec1], kec1
    )
    export_layout(ly1, "P1_Peta_Lokasi_Studi_Way_Kanan")

    # ---------------- P2: Peta Tematik Kualitatif (Kelas Jalan & PKS) ----------------
    proj2 = QgsProject()
    kec2 = load_vec(os.path.join(SRC_DATA, "Batas_Kecamatan_Way_Kanan.gpkg"), "Batas Kecamatan")
    kec2.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "248,250,252,255", "outline_color": "148,163,184,255", "outline_width": "0.35"})))
    kec2.setLabelsEnabled(True)
    kec2.setLabeling(make_label_settings("WADMKC", size=7, bold=False, color="#475569"))

    roads2 = load_vec(os.path.join(SRC_DATA, "Jaringan_Jalan_Analisis_Way_Kanan.gpkg"), "Kelas Jalan Pengangkutan")
    road_cats = [
        ("Jalan Arteri (Nasional)", "#dc2626", "0.85"),
        ("Jalan Kolektor (Provinsi/Kab)", "#ea580c", "0.60"),
        ("Jalan Lokal / Desa", "#6366f1", "0.30"),
        ("Jalan Kebun / Perkebunan", "#16a34a", "0.25"),
    ]
    cats = []
    for val, col, w in road_cats:
        sym = QgsLineSymbol.createSimple({"color": col, "width": w})
        cats.append(QgsRendererCategory(val, sym, val))
    roads2.setRenderer(QgsCategorizedSymbolRenderer("kelas_jln", cats))

    pks2 = load_vec(os.path.join(SRC_DATA, "Titik_PKS_Way_Kanan.gpkg"), "Titik Lokasi PKS (10 Pabrik)")
    pks2.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "diamond", "color": "#7e22ce", "outline_color": "#ffffff", "size": "3.8"})))
    pks2.setLabelsEnabled(True)
    pks2.setLabeling(make_label_settings("nama_pks", size=7, bold=True, color="#581c87"))

    proj2.addMapLayer(kec2)
    proj2.addMapLayer(roads2)
    proj2.addMapLayer(pks2)
    ly2 = build_layout(
        proj2, "P2",
        "P2: PETA KLASIFIKASI JALAN\n& LOKASI PKS WAY KANAN",
        "4 Kelas Jalan OSM + 10 Titik PKS",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: Kelas Jalan & Lokasi PKS\nKlasifikasi: Unique Values (Korokromatik)\nTahun: 2026 | CRS: WGS 84\nSumber: OSM Geofabrik (2026),\nPZ Cussons Mill List & Citra Satelit",
        [pks2, roads2, kec2], kec2
    )
    export_layout(ly2, "P2_Peta_Klasifikasi_Jalan_dan_PKS_Way_Kanan")

    # ---------------- P3: Peta Tematik Kuantitatif (Simbol Proporsional [SIMULASI]) ----------------
    proj3 = QgsProject()
    kec3 = load_vec(os.path.join(SRC_DATA, "Zona_Waktu_Tempuh_Way_Kanan.gpkg"), "Batas Kecamatan")
    kec3.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "241,245,249,255", "outline_color": "100,116,139,255", "outline_width": "0.4"})))
    kec3.setLabelsEnabled(True)
    kec3.setLabeling(make_label_settings("WADMKC", size=7.5, bold=True, color="#334155"))

    cent3 = load_vec(os.path.join(SRC_DATA, "Centroid_Luas_Sawit_Way_Kanan_2017.gpkg"), "Luas Sawit Rakyat (Ha) [SIMULASI]")
    # Join/map sawit_rakyat_ha from Zona_Waktu_Tempuh_Way_Kanan.gpkg using centroid layer + rule-based proportional sizes
    # Or use Zona_Waktu_Tempuh centroids directly via memory/point layer! Let's build a clean point layer from Zona_Waktu_Tempuh_Way_Kanan
    zona_src = load_vec(os.path.join(SRC_DATA, "Zona_Waktu_Tempuh_Way_Kanan.gpkg"), "Zona")
    pt_layer = QgsVectorLayer("Point?crs=EPSG:4326&field=WADMKC:string&field=sawit_ha:double", "Luas Sawit Rakyat (Ha) [SIMULASI]", "memory")
    prov = pt_layer.dataProvider()
    from qgis.core import QgsFeature
    new_feats = []
    for f in zona_src.getFeatures():
        nf = QgsFeature()
        nf.setGeometry(f.geometry().pointOnSurface())
        nf.setAttributes([f["WADMKC"], float(f["sawit_rakyat_ha"] or 0)])
        new_feats.append(nf)
    prov.addFeatures(new_feats)
    pt_layer.updateExtents()

    sym3 = QgsMarkerSymbol.createSimple({"name": "circle", "color": "22,163,74,195", "outline_color": "#14532d", "outline_width": "0.4"})
    sym3.setDataDefinedSize(QgsProperty.fromExpression("3.5 + 11.0 * sqrt(\"sawit_ha\" / 6400.0)"))
    pt_layer.setRenderer(QgsSingleSymbolRenderer(sym3))
    pt_layer.setLabelsEnabled(True)
    pt_layer.setLabeling(make_label_settings("round(\"sawit_ha\", 0)", size=7, bold=False, color="#14532d"))
    # Set expression flag for numeric label
    lbl3 = pt_layer.labeling().settings()
    lbl3.isExpression = True
    lbl3.fieldName = "concat(format_number(\"sawit_ha\", 0), ' Ha')"
    pt_layer.setLabeling(QgsVectorLayerSimpleLabeling(lbl3))

    proj3.addMapLayer(kec3)
    proj3.addMapLayer(pt_layer)
    ly3 = build_layout(
        proj3, "P3",
        "P3: PETA LUAS AREAL SAWIT\nPER KECAMATAN (SIMULASI)",
        "Rasio Absolut — Simbol Proporsional",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: Hektar (Ha) [SIMULASI]\nKlasifikasi: Proporsional Tanpa Kelas\nTahun: 2026 | CRS: WGS 84\nSumber: BPS Way Kanan [SIMULASI]\n& Olahan Tutupan Kebun Rakyat",
        [pt_layer, kec3], kec3,
        sim_badge="DATA SIMULASI (Tahun 2026)"
    )
    export_layout(ly3, "P3_Peta_Luas_Areal_Sawit_Way_Kanan_SIMULASI")

    # ---------------- P4: Peta Hasil Analisis (Zona Waktu Tempuh TBS) ----------------
    proj4 = QgsProject()
    zona4 = load_vec(os.path.join(SRC_DATA, "Zona_Waktu_Tempuh_Way_Kanan.gpkg"), "Zona Waktu Tempuh (Menit)")
    ranges4 = [
        QgsRendererRange(0, 30.0, QgsFillSymbol.createSimple({"color": "#fde68a", "outline_color": "#1e293b", "outline_width": "0.4"}), "Cepat (<= 30 menit)"),
        QgsRendererRange(30.01, 60.0, QgsFillSymbol.createSimple({"color": "#f97316", "outline_color": "#1e293b", "outline_width": "0.4"}), "Sedang (30 - 60 menit)"),
        QgsRendererRange(60.01, 200.0, QgsFillSymbol.createSimple({"color": "#991b1b", "outline_color": "#1e293b", "outline_width": "0.4"}), "Lambat (> 60 menit)"),
    ]
    zona4.setRenderer(QgsGraduatedSymbolRenderer("wt_rata_5bln", ranges4))
    zona4.setLabelsEnabled(True)
    zona4.setLabeling(make_label_settings("WADMKC", size=7.5))

    rute4 = load_vec(os.path.join(SRC_DATA, "Rute_Pengangkutan_TBS.gpkg"), "Rute Tercepat Kebun ke PKS")
    rute4.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#0284c7", "width": "0.35"})))

    pks4 = load_vec(os.path.join(SRC_DATA, "Titik_PKS_Way_Kanan.gpkg"), "Titik Lokasi PKS")
    pks4.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "diamond", "color": "#7e22ce", "outline_color": "#ffffff", "size": "3.5"})))

    rusak4 = load_vec(os.path.join(SRC_DATA, "Titik_Jalan_Rusak_Way_Kanan.gpkg"), "Titik Jalan Rusak (2026)")
    rusak4.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "triangle", "color": "#dc2626", "outline_color": "#ffffff", "size": "2.8"})))

    proj4.addMapLayer(zona4)
    proj4.addMapLayer(rute4)
    proj4.addMapLayer(rusak4)
    proj4.addMapLayer(pks4)
    ly4 = build_layout(
        proj4, "P4",
        "P4: ZONA WAKTU TEMPUH TBS\nKEBUN RAKYAT KE PKS",
        "Hasil Network Analysis (Service Area)",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: Menit (Kelas Waktu Tempuh)\nKlasifikasi: Manual 3 Kelas (Sequential)\nPeriode: Jan–Mei 2026 | CRS: WGS 84\nSumber: Network Analysis OSM,\nCHIRPS v3.0 & Rekap Berita Jalan",
        [pks4, rusak4, rute4, zona4], zona4
    )
    export_layout(ly4, "P4_Peta_Zona_Waktu_Tempuh_TBS_Way_Kanan")

    # ---------------- P5: Peta Dinamis CHIRPS Bulanan ----------------
    proj5 = QgsProject()
    zona5 = load_vec(os.path.join(SRC_DATA, "Zona_Waktu_Tempuh_Way_Kanan.gpkg"), "Curah Hujan Mei 2026 (mm/bln)")
    ranges5 = [
        QgsRendererRange(0, 190.0, QgsFillSymbol.createSimple({"color": "#e0f2fe", "outline_color": "#0f172a", "outline_width": "0.4"}), "< 190 mm/bln"),
        QgsRendererRange(190.01, 208.0, QgsFillSymbol.createSimple({"color": "#7dd3fc", "outline_color": "#0f172a", "outline_width": "0.4"}), "190 - 208 mm/bln"),
        QgsRendererRange(208.01, 215.0, QgsFillSymbol.createSimple({"color": "#0ea5e9", "outline_color": "#0f172a", "outline_width": "0.4"}), "208 - 215 mm/bln"),
        QgsRendererRange(215.01, 223.0, QgsFillSymbol.createSimple({"color": "#0369a1", "outline_color": "#0f172a", "outline_width": "0.4"}), "215 - 223 mm/bln"),
        QgsRendererRange(223.01, 600.0, QgsFillSymbol.createSimple({"color": "#1e3a8a", "outline_color": "#0f172a", "outline_width": "0.4"}), "> 223 mm/bln"),
    ]
    zona5.setRenderer(QgsGraduatedSymbolRenderer("ch_2026_05_mean", ranges5))
    zona5.setLabelsEnabled(True)
    zona5.setLabeling(make_label_settings("WADMKC", size=7.5))

    proj5.addMapLayer(zona5)
    ly5 = build_layout(
        proj5, "P5",
        "P5: PETA CURAH HUJAN CHIRPS\nBULAN MEI 2026 (WEBGIS)",
        "Runtun Waktu Jan–Mei 2026 (5 Periode)",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: mm/bulan (Zonal Mean)\nKlasifikasi: Quantile 5 Kelas (Sequential)\nPeriode: 2026-05 (Runtun Jan–Mei 2026)\nSumber: UCSB Climate Hazards Center\n(CHIRPS v3.0) | CRS: WGS 84",
        [zona5], zona5
    )
    export_layout(ly5, "P5_Peta_Curah_Hujan_Bulanan_Way_Kanan")

    for p in (proj1, proj2, proj3, proj4, proj5):
        p.clear()
    print("All 5 mandatory layouts (P1-P5) exported successfully!")
    os._exit(0)


if __name__ == "__main__":
    main()
