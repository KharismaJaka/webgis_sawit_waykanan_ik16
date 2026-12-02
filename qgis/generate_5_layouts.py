"""Generate all 5 mandatory cartographic map layouts (P1-P5) AND save a complete,
self-contained Proyek_SIG_IK16_Way_Kanan.qgz with relative paths (./data/...)."""
import os
import sys

from PyQt5.QtGui import QColor, QFont
from qgis.core import (
    QgsApplication,
    QgsCategorizedSymbolRenderer,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsFeature,
    QgsField,
    QgsFields,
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
    QgsRasterLayer,
    QgsRendererCategory,
    QgsRendererRange,
    QgsSingleSymbolRenderer,
    QgsTextBufferSettings,
    QgsTextFormat,
    QgsUnitTypes,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsVectorLayerSimpleLabeling,
    QgsWkbTypes,
)
from PyQt5.QtCore import QVariant

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QGIS_DIR = os.path.join(ROOT, "qgis")
SRC_DATA = os.path.join(QGIS_DIR, "data")
EXPORTS_DIR = os.path.join(ROOT, "exports")
OUT_QGZ = os.path.join(QGIS_DIR, "Proyek_SIG_IK16_Way_Kanan.qgz")


def make_label_settings(field_name, size=8, bold=True, color="#0f172a", is_expr=False):
    s = QgsPalLayerSettings()
    s.fieldName = field_name
    s.isExpression = is_expr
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
    page.setPageSize("A4", 1)  # Landscape

    frame = QgsLayoutItemShape(layout)
    frame.setShapeType(QgsLayoutItemShape.Rectangle)
    frame.attemptMove(QgsLayoutPoint(6, 6, QgsUnitTypes.LayoutMillimeters))
    frame.attemptResize(QgsLayoutSize(285, 198, QgsUnitTypes.LayoutMillimeters))
    frame.setSymbol(QgsFillSymbol.createSimple({"color": "255,255,255,0", "outline_color": "15,23,42,255", "outline_width": "0.6"}))
    layout.addLayoutItem(frame)

    map_item = QgsLayoutItemMap(layout)
    map_item.attemptMove(QgsLayoutPoint(13, 12, QgsUnitTypes.LayoutMillimeters))
    map_item.attemptResize(QgsLayoutSize(193, 186, QgsUnitTypes.LayoutMillimeters))
    map_item.setCrs(QgsCoordinateReferenceSystem("EPSG:32748"))
    map_item.setLayers(layers)
    map_item.setKeepLayerSet(True)
    tr = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), QgsCoordinateReferenceSystem("EPSG:32748"), project)
    ext = tr.transformBoundingBox(extent_layer.extent())
    ext.scale(1.12)
    map_item.setExtent(ext)
    map_item.setFrameEnabled(True)
    map_item.setFrameStrokeWidth(QgsLayoutMeasurement(0.4, QgsUnitTypes.LayoutMillimeters))

    grid = map_item.grid()
    grid.setEnabled(True)
    grid.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    grid.setIntervalX(0.2)
    grid.setIntervalY(0.2)
    grid.setAnnotationEnabled(True)
    grid.setAnnotationPrecision(1)
    grid.setStyle(3)
    grid.setCrossLength(2.0)
    grid.setAnnotationFrameDistance(1.2)
    grid_tf = QgsTextFormat()
    grid_tf.setFont(QFont("Segoe UI", 7))
    grid_tf.setColor(QColor("#334155"))
    grid.setAnnotationTextFormat(grid_tf)
    layout.addLayoutItem(map_item)

    panel_x = 216
    panel_w = 72

    title_lbl = QgsLayoutItemLabel(layout)
    title_lbl.setText(title_text)
    title_lbl.setFont(QFont("Segoe UI", 11, QFont.Bold))
    title_lbl.setFontColor(QColor("#14532d"))
    title_lbl.setHAlign(4)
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

    north_svg = os.path.join(QgsApplication.pkgDataPath(), "svg", "arrows", "NorthArrow_04.svg")
    if os.path.exists(north_svg):
        pic = QgsLayoutItemPicture(layout)
        pic.setPicturePath(north_svg)
        pic.attemptMove(QgsLayoutPoint(panel_x + 29, 44, QgsUnitTypes.LayoutMillimeters))
        pic.attemptResize(QgsLayoutSize(14, 16, QgsUnitTypes.LayoutMillimeters))
        layout.addLayoutItem(pic)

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

    legend = QgsLayoutItemLegend(layout)
    legend.setTitle("LEGENDA")
    legend.setLinkedMap(map_item)
    legend.setLegendFilterByMapEnabled(True)
    legend.setAutoUpdateModel(True)
    legend.attemptMove(QgsLayoutPoint(panel_x + 2, 77, QgsUnitTypes.LayoutMillimeters))
    legend.attemptResize(QgsLayoutSize(panel_w - 4, 82, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(legend)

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


def create_sawit_centroid_gpkg(crs):
    """Persist proportional-symbol centroid points to qgis/data/Luas_Sawit_Centroid_Simulasi.gpkg."""
    out_gpkg = os.path.join(SRC_DATA, "Luas_Sawit_Centroid_Simulasi.gpkg")
    if os.path.exists(out_gpkg):
        os.remove(out_gpkg)
    zona_src = QgsVectorLayer(os.path.join(SRC_DATA, "Zona_Waktu_Tempuh_Way_Kanan.gpkg"), "Zona", "ogr")
    fields = QgsFields()
    fields.append(QgsField("WADMKC", QVariant.String))
    fields.append(QgsField("sawit_ha", QVariant.Double))

    writer = QgsVectorFileWriter(
        out_gpkg,
        "UTF-8",
        fields,
        QgsWkbTypes.Point,
        crs,
        "GPKG",
    )
    for f in zona_src.getFeatures():
        nf = QgsFeature(fields)
        nf.setGeometry(f.geometry().pointOnSurface())
        nf.setAttributes([f["WADMKC"], float(f["sawit_rakyat_ha"] or 0)])
        writer.addFeature(nf)
    del writer
    return out_gpkg


def main():
    os.makedirs(EXPORTS_DIR, exist_ok=True)
    qgs = QgsApplication([], False)
    qgs.initQgis()

    crs = QgsCoordinateReferenceSystem("EPSG:4326")
    sawit_pt_gpkg = create_sawit_centroid_gpkg(crs)

    # Create ONE unified project saved inside qgis/Proyek_SIG_IK16_Way_Kanan.qgz
    proj = QgsProject.instance()
    proj.clear()
    proj.setCrs(crs)
    proj.setFileName(OUT_QGZ)
    # Use relative paths so ./data/... works from anywhere
    proj.writeEntry("Paths", "/Absolute", False)

    root = proj.layerTreeRoot()

    def load_vec(filename, name, group_node, visible=True):
        path = os.path.join(SRC_DATA, filename)
        lyr = QgsVectorLayer(path, name, "ogr")
        if not lyr.isValid():
            raise RuntimeError(f"Invalid layer: {path}")
        lyr.setCrs(crs)
        proj.addMapLayer(lyr, False)
        node = group_node.addLayer(lyr)
        node.setItemVisibilityChecked(visible)
        return lyr

    g4 = root.addGroup("P4 - Zona Waktu Tempuh TBS (Utama)")
    g2 = root.addGroup("P2 - Klasifikasi Jalan & PKS")
    g3 = root.addGroup("P3 - Luas Sawit Rakyat [SIMULASI]")
    g5 = root.addGroup("P5 - Curah Hujan CHIRPS (Mei 2026)")
    g1 = root.addGroup("P1 - Lokasi Studi Way Kanan")
    g_base = root.addGroup("Basemap")

    # Basemap OSM
    osm = QgsRasterLayer(
        "crs=EPSG:3857&format&type=xyz&url=https://tile.openstreetmap.org/%7Bz%7D/%7Bx%7D/%7By%7D.png&zmax=19&zmin=0",
        "OpenStreetMap Basemap",
        "wms",
    )
    proj.addMapLayer(osm, False)
    g_base.addLayer(osm).setItemVisibilityChecked(False)

    # ---- P1 Layers ----
    kab1 = load_vec("Batas_Kabupaten_Way_Kanan.shp", "Batas Kabupaten Way Kanan", g1, visible=False)
    kab1.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "255,255,255,0", "outline_color": "15,23,42,255", "outline_width": "0.9"})))
    kec1 = load_vec("Batas_Kecamatan_Way_Kanan.gpkg", "Batas Kecamatan (15 Kec.)", g1, visible=False)
    kec1.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "187,247,208,180", "outline_color": "20,83,45,255", "outline_width": "0.5"})))
    kec1.setLabelsEnabled(True)
    kec1.setLabeling(make_label_settings("WADMKC", size=8))

    # ---- P2 Layers ----
    pks2 = load_vec("Titik_PKS_Way_Kanan.geojson", "Titik Lokasi PKS (10 Pabrik)", g2, visible=False)
    pks2.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "diamond", "color": "#7e22ce", "outline_color": "#ffffff", "size": "3.8"})))
    pks2.setLabelsEnabled(True)
    pks2.setLabeling(make_label_settings("nama_pks", size=7, bold=True, color="#581c87"))

    roads2 = load_vec("Jaringan_Jalan_Analisis_Way_Kanan.gpkg", "Kelas Jalan Pengangkutan (OSM)", g2, visible=False)
    cats = [
        QgsRendererCategory(val, QgsLineSymbol.createSimple({"color": col, "width": w}), val)
        for val, col, w in [
            ("Jalan Arteri (Nasional)", "#dc2626", "0.85"),
            ("Jalan Kolektor (Provinsi/Kab)", "#ea580c", "0.60"),
            ("Jalan Lokal / Desa", "#6366f1", "0.30"),
            ("Jalan Kebun / Perkebunan", "#16a34a", "0.25"),
        ]
    ]
    roads2.setRenderer(QgsCategorizedSymbolRenderer("kelas_jln", cats))

    kec2 = load_vec("Batas_Kecamatan_Way_Kanan.gpkg", "Batas Kecamatan (P2)", g2, visible=False)
    kec2.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "248,250,252,255", "outline_color": "148,163,184,255", "outline_width": "0.35"})))
    kec2.setLabelsEnabled(True)
    kec2.setLabeling(make_label_settings("WADMKC", size=7, bold=False, color="#475569"))

    # ---- P3 Layers ----
    pt_layer = load_vec(os.path.basename(sawit_pt_gpkg), "Luas Sawit Rakyat (Ha) [SIMULASI]", g3, visible=False)
    sym3 = QgsMarkerSymbol.createSimple({"name": "circle", "color": "22,163,74,195", "outline_color": "#14532d", "outline_width": "0.4"})
    sym3.setDataDefinedSize(QgsProperty.fromExpression("3.5 + 11.0 * sqrt(\"sawit_ha\" / 6400.0)"))
    pt_layer.setRenderer(QgsSingleSymbolRenderer(sym3))
    pt_layer.setLabelsEnabled(True)
    pt_layer.setLabeling(make_label_settings("concat(format_number(\"sawit_ha\", 0), ' Ha')", size=7, bold=False, color="#14532d", is_expr=True))

    kec3 = load_vec("Zona_Waktu_Tempuh_Way_Kanan.gpkg", "Batas Kecamatan (P3)", g3, visible=False)
    kec3.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "241,245,249,255", "outline_color": "100,116,139,255", "outline_width": "0.4"})))
    kec3.setLabelsEnabled(True)
    kec3.setLabeling(make_label_settings("WADMKC", size=7.5, bold=True, color="#334155"))

    # ---- P4 Layers (Default Visible in QGIS Canvas!) ----
    pks4 = load_vec("Titik_PKS_Way_Kanan.geojson", "Titik Lokasi PKS", g4, visible=True)
    pks4.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "diamond", "color": "#7e22ce", "outline_color": "#ffffff", "size": "3.5"})))
    pks4.setLabelsEnabled(True)
    pks4.setLabeling(make_label_settings("nama_pks", size=7, bold=True, color="#581c87"))

    rusak4 = load_vec("Titik_Jalan_Rusak_Way_Kanan.gpkg", "Titik Jalan Rusak (2026)", g4, visible=True)
    rusak4.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "triangle", "color": "#dc2626", "outline_color": "#ffffff", "size": "2.8"})))

    rute4 = load_vec("Rute_Pengangkutan_TBS.gpkg", "Rute Tercepat Kebun ke PKS", g4, visible=True)
    rute4.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({"color": "#0284c7", "width": "0.35"})))

    sampel4 = load_vec("Titik_Kebun_Sawit_Rakyat_2024.geojson", "Titik Sampel Kebun Rakyat (2024)", g4, visible=False)
    sampel4.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({"name": "circle", "color": "#15803d", "outline_color": "#ffffff", "size": "2.0"})))

    kebun4 = load_vec("Lokasi_Kebun_Sawit_Rakyat_2024.gpkg", "Lokasi Kebun Sawit Rakyat (2024)", g4, visible=False)
    kebun4.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({"color": "34,197,94,110", "outline_color": "22,101,52,160", "outline_width": "0.2"})))

    zona4 = load_vec("Zona_Waktu_Tempuh_Way_Kanan.gpkg", "Zona Waktu Tempuh (Menit)", g4, visible=True)
    ranges4 = [
        QgsRendererRange(0, 30.0, QgsFillSymbol.createSimple({"color": "#fde68a", "outline_color": "#1e293b", "outline_width": "0.4"}), "Cepat (<= 30 menit)"),
        QgsRendererRange(30.01, 60.0, QgsFillSymbol.createSimple({"color": "#f97316", "outline_color": "#1e293b", "outline_width": "0.4"}), "Sedang (30 - 60 menit)"),
        QgsRendererRange(60.01, 200.0, QgsFillSymbol.createSimple({"color": "#991b1b", "outline_color": "#1e293b", "outline_width": "0.4"}), "Lambat (> 60 menit)"),
    ]
    zona4.setRenderer(QgsGraduatedSymbolRenderer("wt_rata_5bln", ranges4))
    zona4.setLabelsEnabled(True)
    zona4.setLabeling(make_label_settings("WADMKC", size=7.5))

    # ---- P5 Layers ----
    zona5 = load_vec("Zona_Waktu_Tempuh_Way_Kanan.gpkg", "Curah Hujan Mei 2026 (mm/bln)", g5, visible=False)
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

    # ---- Build & Register All 5 Print Layouts inside Project ----
    lm = proj.layoutManager()

    ly1 = build_layout(
        proj, "P1_Lokasi_Studi_Way_Kanan",
        "P1: PETA LOKASI STUDI\nKABUPATEN WAY KANAN",
        "Unit Analisis: 15 Kecamatan",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nKharisma Jaka H., Elsy Aliffia S. P., M. Zhafiq A. S.\nSatuan: Nama Kecamatan (Nominal)\nKlasifikasi: Simbol Tunggal\nTahun: 2026 | CRS: WGS 84\nSumber: BIG Ina-Geoportal (2026)",
        [kab1, kec1], kec1
    )
    lm.addLayout(ly1)
    export_layout(ly1, "P1_Peta_Lokasi_Studi_Way_Kanan")

    ly2 = build_layout(
        proj, "P2_Klasifikasi_Jalan_PKS",
        "P2: PETA KLASIFIKASI JALAN\n& LOKASI PKS WAY KANAN",
        "4 Kelas Jalan OSM + 10 Titik PKS",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: Kelas Jalan & Lokasi PKS\nKlasifikasi: Unique Values (Korokromatik)\nTahun: 2026 | CRS: WGS 84\nSumber: OSM Geofabrik (2026),\nPZ Cussons Mill List & Citra Satelit",
        [pks2, roads2, kec2], kec2
    )
    lm.addLayout(ly2)
    export_layout(ly2, "P2_Peta_Klasifikasi_Jalan_dan_PKS_Way_Kanan")

    ly3 = build_layout(
        proj, "P3_Luas_Sawit_SIMULASI",
        "P3: PETA LUAS AREAL SAWIT\nPER KECAMATAN (SIMULASI)",
        "Rasio Absolut — Simbol Proporsional",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: Hektar (Ha) [SIMULASI]\nKlasifikasi: Proporsional Tanpa Kelas\nTahun: 2026 | CRS: WGS 84\nSumber: BPS Way Kanan [SIMULASI]\n& Olahan Tutupan Kebun Rakyat",
        [pt_layer, kec3], kec3,
        sim_badge="DATA SIMULASI (Tahun 2026)"
    )
    lm.addLayout(ly3)
    export_layout(ly3, "P3_Peta_Luas_Areal_Sawit_Way_Kanan_SIMULASI")

    ly4 = build_layout(
        proj, "P4_Zona_Waktu_Tempuh_TBS",
        "P4: ZONA WAKTU TEMPUH TBS\nKEBUN RAKYAT KE PKS",
        "Hasil Network Analysis (Service Area)",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: Menit (Kelas Waktu Tempuh)\nKlasifikasi: Manual 3 Kelas (Sequential)\nPeriode: Jan–Mei 2026 | CRS: WGS 84\nSumber: Network Analysis OSM,\nCHIRPS v3.0 & Rekap Berita Jalan",
        [pks4, rusak4, rute4, zona4], zona4
    )
    lm.addLayout(ly4)
    export_layout(ly4, "P4_Peta_Zona_Waktu_Tempuh_TBS_Way_Kanan")

    ly5 = build_layout(
        proj, "P5_Curah_Hujan_CHIRPS",
        "P5: PETA CURAH HUJAN CHIRPS\nBULAN MEI 2026 (WEBGIS)",
        "Runtun Waktu Jan–Mei 2026 (5 Periode)",
        "Kelompok IK-16 (S1 Ilmu Komputer)\nSatuan: mm/bulan (Zonal Mean)\nKlasifikasi: Quantile 5 Kelas (Sequential)\nPeriode: 2026-05 (Runtun Jan–Mei 2026)\nSumber: UCSB Climate Hazards Center\n(CHIRPS v3.0) | CRS: WGS 84",
        [zona5], zona5
    )
    lm.addLayout(ly5)
    export_layout(ly5, "P5_Peta_Curah_Hujan_Bulanan_Way_Kanan")

    saved = proj.write(OUT_QGZ)
    print(f"Saved complete QGIS project: {OUT_QGZ} (ok={saved})")

    # Verify reload from scratch
    proj.clear()
    ok_reload = proj.read(OUT_QGZ)
    invalid = [l.name() for l in proj.mapLayers().values() if not l.isValid()]
    print(f"Reload check: ok={ok_reload}, total_layers={len(proj.mapLayers())}, invalid_layers={invalid}, layouts={[l.name() for l in proj.layoutManager().layouts()]}")
    sys.stdout.flush()
    proj.clear()
    os._exit(0)


if __name__ == "__main__":
    main()
