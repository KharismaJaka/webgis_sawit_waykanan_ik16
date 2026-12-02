/* Core WebGIS Map Controller: Basemap, P1-P5 Cartographic Symbology, Legend, Time Slider */
window.SIG = {
  map: null,
  periods: [],
  currentPeriode: '2026-05',
  mapMode: 'P4',
  kecamatanGeoJSON: null,
  roadsGeoJSON: null,
  pksGeoJSON: null,
  rusakGeoJSON: null,
  ruteGeoJSON: null,
  sentraGeoJSON: null,
  layers: {},
  basemaps: {},
  activeBasemap: null,
  pickMode: null, // { type: 'route' | 'buffer' | 'pip' | 'pick-rusak' | 'pick-pks', callback }
  playTimer: null,
};

function showToast(msg, type = 'success') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = `toast ${type}`;
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => el.classList.add('hidden'), 3800);
}

async function apiJSON(url, opts = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

function initMap() {
  const map = L.map('map', { zoomControl: true }).setView([-4.54, 104.58], 10);
  window.SIG.map = map;

  // Metric Scale Bar (Skala Peta)
  L.control.scale({ position: 'bottomleft', imperial: false, metric: true }).addTo(map);

  window.SIG.basemaps = {
    osm: L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }),
    carto: L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
      maxZoom: 19,
      attribution: '&copy; CartoDB',
    }),
    esri: L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 19,
      attribution: 'Tiles &copy; Esri',
    }),
  };
  window.SIG.activeBasemap = window.SIG.basemaps.osm.addTo(map);

  // Layer Groups
  window.SIG.layers.kecamatan = L.layerGroup().addTo(map);
  window.SIG.layers.roads = L.layerGroup().addTo(map);
  window.SIG.layers.rute = L.layerGroup();
  window.SIG.layers.sentra = L.layerGroup();
  window.SIG.layers.proportional = L.layerGroup();
  window.SIG.layers.pks = L.layerGroup().addTo(map);
  window.SIG.layers.rusak = L.layerGroup().addTo(map);
  window.SIG.layers.analysis = L.layerGroup().addTo(map);

  map.on('click', (e) => {
    if (window.SIG.pickMode && typeof window.SIG.pickMode.callback === 'function') {
      window.SIG.pickMode.callback(e.latlng);
    }
  });
}

function setPickMode(type, bannerText, callback) {
  window.SIG.pickMode = { type, callback };
  document.getElementById('pick-banner-text').textContent = bannerText;
  document.getElementById('pick-banner').classList.remove('hidden');
  document.body.classList.add('pick-active');
  document.getElementById('map').style.cursor = 'crosshair';
  if (window.SIG.map) window.SIG.map.closePopup();
}

function clearPickMode() {
  window.SIG.pickMode = null;
  document.getElementById('pick-banner').classList.add('hidden');
  document.body.classList.remove('pick-active');
  document.getElementById('map').style.cursor = '';
}

/* Color Helpers */
function getTravelTimeColor(wt) {
  if (wt <= 30) return '#fde68a'; // Cepat (<=30 min) - light warm gold
  if (wt <= 60) return '#f97316'; // Sedang (30-60 min) - orange
  return '#991b1b';               // Lambat (>60 min) - deep crimson
}

function getRainfallColor(ch) {
  if (ch < 120) return '#e0f2fe';
  if (ch < 200) return '#7dd3fc';
  if (ch < 270) return '#0ea5e9';
  if (ch < 340) return '#0369a1';
  return '#1e3a8a';
}

function getRoadStyle(kelas) {
  if (!kelas) return { color: '#64748b', weight: 1.2 };
  const k = kelas.toLowerCase();
  if (k.includes('arteri') || k.includes('nasional')) return { color: '#dc2626', weight: 3.0, opacity: 0.9 };
  if (k.includes('kolektor') || k.includes('provinsi')) return { color: '#ea580c', weight: 2.2, opacity: 0.85 };
  if (k.includes('kebun') || k.includes('perkebunan')) return { color: '#16a34a', weight: 1.1, dashArray: '4,3', opacity: 0.75 };
  return { color: '#6366f1', weight: 1.2, opacity: 0.65 };
}

/* Renderers */
function renderKecamatanLayer() {
  const grp = window.SIG.layers.kecamatan;
  const propGrp = window.SIG.layers.proportional;
  grp.clearLayers();
  propGrp.clearLayers();

  const gj = window.SIG.kecamatanGeoJSON;
  if (!gj || !gj.features) return;

  const mode = window.SIG.mapMode;
  const geoLayer = L.geoJSON(gj, {
    style: (feat) => {
      const p = feat.properties;
      if (mode === 'P1') {
        return { color: '#14532d', weight: 1.8, fillColor: '#bbf7d0', fillOpacity: 0.55 };
      }
      if (mode === 'P2') {
        return { color: '#334155', weight: 1.4, fillColor: '#f8fafc', fillOpacity: 0.35 };
      }
      if (mode === 'P3') {
        return { color: '#475569', weight: 1.4, fillColor: '#f1f5f9', fillOpacity: 0.65 };
      }
      if (mode === 'P4') {
        return { color: '#1e293b', weight: 1.5, fillColor: getTravelTimeColor(p.waktu_tempuh_menit), fillOpacity: 0.68 };
      }
      // P5: Curah Hujan Dinamis
      return { color: '#0f172a', weight: 1.4, fillColor: getRainfallColor(p.curah_hujan_mm), fillOpacity: 0.72 };
    },
    onEachFeature: (feat, layer) => {
      const p = feat.properties;
      layer.bindTooltip(p.WADMKC, { permanent: mode === 'P1', direction: 'center', className: 'kec-label' });
      layer.bindPopup(`
        <div style="min-width:230px;font-size:12px;">
          <strong style="font-size:13px;color:#14532d;">Kecamatan ${p.WADMKC}</strong><br/>
          <span style="color:#64748b;">Periode Aktif: <b>${p.periode}</b></span>
          <hr style="border:0;border-top:1px solid #e2e8f0;margin:6px 0;"/>
          <div><b>Waktu Tempuh TBS:</b> ${p.waktu_tempuh_menit} menit (${p.kelas_waktu_tempuh})</div>
          <div><b>Curah Hujan CHIRPS:</b> ${p.curah_hujan_mm} mm/bulan</div>
          <div><b>Jalan Rusak Aktif:</b> ${p.jumlah_jalan_rusak_aktif} titik</div>
          <div><b>Jumlah PKS:</b> ${p.jumlah_pks} pabrik</div>
          <div><b>Luas Wilayah:</b> ${Number(p.luas_ha).toLocaleString('id-ID')} Ha</div>
          <div><b>Luas Sawit Rakyat [SIMULASI]:</b> ${Number(p.sawit_rakyat_ha).toLocaleString('id-ID')} Ha</div>
          <div><b>Est. Produksi TBS [SIMULASI]:</b> ${Number(p.produksi_sawit_ton).toLocaleString('id-ID')} ton/thn</div>
        </div>
      `);
    },
  });
  geoLayer.addTo(grp);

  // P3 Proportional Circles at Kecamatan Centroids
  if (mode === 'P3') {
    const maxSawit = Math.max(...gj.features.map((f) => f.properties.sawit_rakyat_ha || 1));
    gj.features.forEach((f) => {
      const p = f.properties;
      const r = 7 + 22 * Math.sqrt((p.sawit_rakyat_ha || 0) / maxSawit);
      const circle = L.circleMarker([p.centroid_lat, p.centroid_lon], {
        radius: r,
        color: '#14532d',
        weight: 1.8,
        fillColor: '#16a34a',
        fillOpacity: 0.72,
      });
      circle.bindPopup(`
        <div style="font-size:12px;">
          <strong>Kec. ${p.WADMKC}</strong><br/>
          <span style="color:#b45309;font-weight:700;">[SIMULASI]</span><br/>
          Luas Sawit Rakyat: <b>${Number(p.sawit_rakyat_ha).toLocaleString('id-ID')} Ha</b><br/>
          Est. Produksi: <b>${Number(p.produksi_sawit_ton).toLocaleString('id-ID')} ton/thn</b>
        </div>
      `);
      circle.addTo(propGrp);
    });
    propGrp.addTo(window.SIG.map);
  } else {
    window.SIG.map.removeLayer(propGrp);
  }
}

function renderRoadsLayer() {
  const grp = window.SIG.layers.roads;
  grp.clearLayers();
  if (!window.SIG.roadsGeoJSON) return;
  L.geoJSON(window.SIG.roadsGeoJSON, {
    style: (ft) => getRoadStyle(ft.properties.kelas_jln),
    onEachFeature: (ft, layer) => {
      const p = ft.properties;
      layer.bindPopup(`
        <div style="font-size:12px;">
          <strong>${p.name || 'Ruas Jalan Tanpa Nama'}</strong><br/>
          Kelas: <b>${p.kelas_jln}</b><br/>
          Kecamatan: ${p.kecamatan || '-'}<br/>
          Kecepatan Dasar: ${p.spd_base} km/jam
        </div>
      `);
    },
  }).addTo(grp);
}

function renderPKSLayer() {
  const grp = window.SIG.layers.pks;
  grp.clearLayers();
  if (!window.SIG.pksGeoJSON) return;
  L.geoJSON(window.SIG.pksGeoJSON, {
    pointToLayer: (ft, latlng) => {
      return L.marker(latlng, {
        icon: L.divIcon({
          className: 'pks-div-icon',
          html: `<div style="width:16px;height:16px;background:#7e22ce;border:2px solid #fff;transform:rotate(45deg);box-shadow:0 1px 4px rgba(0,0,0,0.45);"></div>`,
          iconSize: [16, 16],
          iconAnchor: [8, 8],
        }),
      });
    },
    onEachFeature: (ft, layer) => {
      const p = ft.properties;
      layer.bindTooltip(p.nama_pks, { direction: 'top', offset: [0, -8] });
      layer.bindPopup(`
        <div style="font-size:12px;min-width:200px;">
          <strong style="color:#6b21a8;">${p.nama_pks}</strong> (${p.id_pks})<br/>
          Kecamatan: <b>${p.kecamatan}</b><br/>
          Kapasitas Olah: <b>${p.kap_ton_j} ton TBS/jam</b><br/>
          Koordinat: ${Number(p.latitude).toFixed(5)}, ${Number(p.longitude).toFixed(5)}<br/>
          Sumber: <span style="color:#64748b;">${p.sumber}</span>
        </div>
      `);
    },
  }).addTo(grp);
}

function renderRusakLayer() {
  const grp = window.SIG.layers.rusak;
  grp.clearLayers();
  if (!window.SIG.rusakGeoJSON) return;
  L.geoJSON(window.SIG.rusakGeoJSON, {
    pointToLayer: (ft, latlng) => {
      return L.circleMarker(latlng, {
        radius: 6.5,
        color: '#ffffff',
        weight: 1.5,
        fillColor: '#dc2626',
        fillOpacity: 0.92,
      });
    },
    onEachFeature: (ft, layer) => {
      const p = ft.properties;
      const linkHtml = p.link_berita
        ? `<a href="${p.link_berita}" target="_blank" rel="noopener" style="color:#0369a1;">Buka Sumber Berita</a>`
        : '';
      layer.bindPopup(`
        <div style="font-size:12px;max-width:260px;">
          <strong style="color:#b91c1c;">Jalan Rusak (${p.periode})</strong><br/>
          <b>${p.lokasi}</b><br/>
          Kecamatan: ${p.kecamatan} | ${p.status_jalan}<br/>
          Keparahan: <b>${p.tingkat_keparahan}</b><br/>
          <p style="margin:5px 0;color:#334155;">${p.kondisi}</p>
          <span style="color:#64748b;">${p.media} (${p.tanggal_berita})</span><br/>
          ${linkHtml}
        </div>
      `);
    },
  }).addTo(grp);
}

function renderRuteLayer() {
  const grp = window.SIG.layers.rute;
  grp.clearLayers();
  if (!window.SIG.ruteGeoJSON) return;
  L.geoJSON(window.SIG.ruteGeoJSON, {
    style: () => ({ color: '#0284c7', weight: 2.3, dashArray: '5,4', opacity: 0.8 }),
    onEachFeature: (ft, layer) => {
      const p = ft.properties;
      layer.bindPopup(`
        <div style="font-size:12px;">
          <strong>Rute TBS: ${p.id_kebun}</strong><br/>
          Asal: Kec. ${p.kecamatan}<br/>
          Tujuan: <b>${p.pks_tujuan}</b><br/>
          Waktu Tempuh: <b>${p.wt_menit} menit</b> (${p.kelas_wt})
        </div>
      `);
    },
  }).addTo(grp);
}

function renderSentraLayer() {
  const grp = window.SIG.layers.sentra;
  grp.clearLayers();
  if (!window.SIG.sentraGeoJSON) return;
  L.geoJSON(window.SIG.sentraGeoJSON, {
    pointToLayer: (ft, latlng) => L.circleMarker(latlng, {
      radius: 4,
      color: '#064e3b',
      weight: 1,
      fillColor: '#22c55e',
      fillOpacity: 0.85,
    }),
    onEachFeature: (ft, layer) => {
      const p = ft.properties;
      layer.bindPopup(`<b>Sentra Kebun ${p.id_sentra}</b><br/>Kecamatan: ${p.kecamatan}`);
    },
  }).addTo(grp);
}

function updateLegend() {
  const mode = window.SIG.mapMode;
  const per = window.SIG.currentPeriode;
  const badge = document.getElementById('legend-mode-badge');
  const title = document.getElementById('legend-title');
  const items = document.getElementById('legend-items');
  const meta = document.getElementById('legend-meta');
  const simBanner = document.getElementById('simulasi-banner');

  badge.textContent = mode;
  simBanner.classList.toggle('hidden', mode !== 'P3');

  if (mode === 'P1') {
    title.textContent = 'Peta Lokasi Studi Kab. Way Kanan';
    items.innerHTML = `
      <div class="legend-row"><span class="legend-swatch" style="background:#bbf7d0;border-color:#14532d"></span><span>Batas Administrasi Kecamatan (15 Kec.)</span></div>
      <div class="legend-row"><span class="legend-circle" style="width:11px;height:11px;background:#7e22ce"></span><span>Titik Lokasi PKS</span></div>
    `;
    meta.innerHTML = `
      <b>Satuan:</b> Nama Wilayah Kecamatan<br/>
      <b>Klasifikasi:</b> Simbol Tunggal (Nominal)<br/>
      <b>Periode:</b> 2026 &bull; <b>CRS:</b> WGS 84<br/>
      <b>Sumber:</b> BIG Ina-Geoportal (2026)
    `;
  } else if (mode === 'P2') {
    title.textContent = 'Klasifikasi Jalan & Lokasi PKS';
    items.innerHTML = `
      <div class="legend-row"><span class="legend-line" style="background:#dc2626"></span><span>Jalan Arteri / Nasional</span></div>
      <div class="legend-row"><span class="legend-line" style="background:#ea580c"></span><span>Jalan Kolektor / Provinsi</span></div>
      <div class="legend-row"><span class="legend-line" style="background:#6366f1"></span><span>Jalan Lokal / Kabupaten</span></div>
      <div class="legend-row"><span class="legend-line" style="background:#16a34a"></span><span>Jalan Kebun / Perkebunan</span></div>
      <div class="legend-row"><span class="legend-circle" style="width:11px;height:11px;background:#7e22ce"></span><span>Lokasi PKS (Tujuan TBS)</span></div>
    `;
    meta.innerHTML = `
      <b>Satuan:</b> Kelas Jalan &amp; Titik Pabrik<br/>
      <b>Klasifikasi:</b> Unique Values - Korokromatik<br/>
      <b>Periode:</b> 2026<br/>
      <b>Sumber:</b> OSM Geofabrik &amp; PZ Cussons
    `;
  } else if (mode === 'P3') {
    title.textContent = 'Luas Areal Kelapa Sawit [SIMULASI]';
    items.innerHTML = `
      <div class="legend-row"><span class="legend-circle" style="width:10px;height:10px;background:#16a34a"></span><span>Kecil (&lt; 1.000 Ha)</span></div>
      <div class="legend-row"><span class="legend-circle" style="width:16px;height:16px;background:#16a34a"></span><span>Menengah (1.000 – 3.500 Ha)</span></div>
      <div class="legend-row"><span class="legend-circle" style="width:22px;height:22px;background:#16a34a"></span><span>Luas (&gt; 3.500 Ha)</span></div>
    `;
    meta.innerHTML = `
      <b>Satuan:</b> Hektar (Ha) — <b>[SIMULASI]</b><br/>
      <b>Klasifikasi:</b> Simbol Proporsional Tanpa Kelas<br/>
      <b>Periode:</b> 2026<br/>
      <b>Sumber:</b> BPS Way Kanan [SIMULASI]
    `;
  } else if (mode === 'P4') {
    title.textContent = 'Zona Waktu Tempuh TBS ke PKS';
    items.innerHTML = `
      <div class="legend-row"><span class="legend-swatch" style="background:#fde68a"></span><span>Cepat (&le; 30 menit)</span></div>
      <div class="legend-row"><span class="legend-swatch" style="background:#f97316"></span><span>Sedang (30 – 60 menit)</span></div>
      <div class="legend-row"><span class="legend-swatch" style="background:#991b1b"></span><span>Lambat (&gt; 60 menit)</span></div>
      <div class="legend-row"><span class="legend-circle" style="width:11px;height:11px;background:#dc2626"></span><span>Titik Jalan Rusak Aktif</span></div>
    `;
    meta.innerHTML = `
      <b>Satuan:</b> Menit (Kelas Waktu Tempuh)<br/>
      <b>Klasifikasi:</b> Manual (3 Kelas, Sequential)<br/>
      <b>Periode Aktif:</b> ${per}<br/>
      <b>Sumber:</b> Network Analysis OSM + CHIRPS + Berita
    `;
  } else {
    title.textContent = 'Curah Hujan Bulanan CHIRPS';
    items.innerHTML = `
      <div class="legend-row"><span class="legend-swatch" style="background:#e0f2fe"></span><span>&lt; 120 mm/bln (Kering)</span></div>
      <div class="legend-row"><span class="legend-swatch" style="background:#7dd3fc"></span><span>120 – 200 mm/bln</span></div>
      <div class="legend-row"><span class="legend-swatch" style="background:#0ea5e9"></span><span>200 – 270 mm/bln</span></div>
      <div class="legend-row"><span class="legend-swatch" style="background:#0369a1"></span><span>270 – 340 mm/bln</span></div>
      <div class="legend-row"><span class="legend-swatch" style="background:#1e3a8a"></span><span>&gt; 340 mm/bln (Sangat Lebat)</span></div>
    `;
    meta.innerHTML = `
      <b>Satuan:</b> mm/bulan (Rata-rata Zonal)<br/>
      <b>Klasifikasi:</b> Quantile (5 Kelas, Sequential)<br/>
      <b>Periode Aktif:</b> ${per}<br/>
      <b>Sumber:</b> UCSB Climate Hazards Center (CHIRPS v3.0)
    `;
  }
}

function setMapMode(mode) {
  window.SIG.mapMode = mode;
  document.querySelectorAll('.mode-btn').forEach((b) => b.classList.toggle('active', b.dataset.mode === mode));

  // Automatically emphasize relevant layers per map mode
  if (mode === 'P2') {
    document.getElementById('chk-roads').checked = true;
    if (!window.SIG.map.hasLayer(window.SIG.layers.roads)) window.SIG.map.addLayer(window.SIG.layers.roads);
  }
  renderKecamatanLayer();
  updateLegend();
}

async function loadDynamicPeriodData(periode) {
  window.SIG.currentPeriode = periode;
  document.getElementById('stat-periode-badge').textContent = periode;
  document.getElementById('slider-current-label').textContent = periode;
  document.getElementById('ana-periode-label').textContent = periode;

  const cum = document.getElementById('chk-rusak-cumulative').checked;
  const [kecGJ, rusakRes, pksRes] = await Promise.all([
    apiJSON(`/api/kecamatan?periode=${encodeURIComponent(periode)}`),
    apiJSON(`/api/jalan-rusak?periode=${encodeURIComponent(periode)}&cumulative=${cum}`),
    apiJSON('/api/pks'),
  ]);

  window.SIG.kecamatanGeoJSON = kecGJ;
  window.SIG.rusakGeoJSON = rusakRes;
  window.SIG.pksGeoJSON = pksRes;

  renderKecamatanLayer();
  renderRusakLayer();
  renderPKSLayer();
  updateLegend();

  // Update KPI boxes
  const feats = kecGJ.features || [];
  if (feats.length) {
    const avgWt = feats.reduce((a, f) => a + f.properties.waktu_tempuh_menit, 0) / feats.length;
    const avgCh = feats.reduce((a, f) => a + f.properties.curah_hujan_mm, 0) / feats.length;
    document.getElementById('kpi-wt').textContent = avgWt.toFixed(1);
    document.getElementById('kpi-ch').textContent = avgCh.toFixed(0);
  }
  document.getElementById('kpi-rusak').textContent = (rusakRes.items || []).length;
  document.getElementById('kpi-pks').textContent = (pksRes.items || []).length;

  if (typeof window.refreshDSS === 'function') {
    window.refreshDSS(periode);
  }
}

async function refreshPeriodsAndSlider(selectPeriode = null) {
  const res = await apiJSON('/api/periods');
  const periods = res.periods || [];
  window.SIG.periods = periods;

  const slider = document.getElementById('time-slider');
  const ticks = document.getElementById('slider-ticks');
  document.getElementById('slider-total-periods').textContent = periods.length;

  slider.min = 0;
  slider.max = Math.max(0, periods.length - 1);

  let targetIdx = periods.length - 1;
  if (selectPeriode) {
    const found = periods.findIndex((p) => p.periode === selectPeriode);
    if (found >= 0) targetIdx = found;
  }
  slider.value = targetIdx;

  ticks.innerHTML = periods.map((p) => `<span>${p.periode}</span>`).join('');
  if (periods[targetIdx]) {
    await loadDynamicPeriodData(periods[targetIdx].periode);
  }

  if (typeof window.refreshPeriodList === 'function') window.refreshPeriodList();
  if (typeof window.refreshTrendsChart === 'function') window.refreshTrendsChart();
}

function loadGallery() {
  const layouts = [
    { code: 'P1', title: 'P1 — Peta Lokasi Studi Kab. Way Kanan', png: '/exports/P1_Peta_Lokasi_Studi_Way_Kanan.png', pdf: '/exports/P1_Peta_Lokasi_Studi_Way_Kanan.pdf' },
    { code: 'P2', title: 'P2 — Peta Klasifikasi Jalan & Lokasi PKS', png: '/exports/P2_Peta_Klasifikasi_Jalan_dan_PKS_Way_Kanan.png', pdf: '/exports/P2_Peta_Klasifikasi_Jalan_dan_PKS_Way_Kanan.pdf' },
    { code: 'P3', title: 'P3 — Peta Luas Areal Sawit 2026 [SIMULASI]', png: '/exports/P3_Peta_Luas_Areal_Sawit_Way_Kanan_SIMULASI.png', pdf: '/exports/P3_Peta_Luas_Areal_Sawit_Way_Kanan_SIMULASI.pdf' },
    { code: 'P4', title: 'P4 — Peta Zona Waktu Tempuh TBS ke PKS', png: '/exports/P4_Peta_Zona_Waktu_Tempuh_TBS_Way_Kanan.png', pdf: '/exports/P4_Peta_Zona_Waktu_Tempuh_TBS_Way_Kanan.pdf' },
    { code: 'P5', title: 'P5 — Peta Curah Hujan Bulanan CHIRPS', png: '/exports/P5_Peta_Curah_Hujan_Bulanan_Way_Kanan.png', pdf: '/exports/P5_Peta_Curah_Hujan_Bulanan_Way_Kanan.pdf' },
  ];
  const grid = document.getElementById('gallery-grid');
  grid.innerHTML = layouts.map((l) => `
    <div class="gallery-item">
      <img src="${l.png}" alt="${l.title}" onerror="this.alt='Layout belum digenerate. Jalankan qgis/generate_5_layouts.py'" />
      <div class="gallery-item-body">
        <h4>${l.title}</h4>
        <div class="gallery-links">
          <a href="${l.png}" target="_blank" class="btn btn-sm btn-outline">Buka PNG</a>
          <a href="${l.pdf}" target="_blank" class="btn btn-sm btn-primary">Unduh PDF</a>
        </div>
      </div>
    </div>
  `).join('');
}

/* Bootstrap */
document.addEventListener('DOMContentLoaded', async () => {
  initMap();

  // Sidebar Tabs
  document.querySelectorAll('.tab-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
      document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById(btn.dataset.tab).classList.add('active');
    });
  });

  // Subtabs
  document.querySelectorAll('.subtab-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.subtab-btn').forEach((b) => b.classList.remove('active'));
      document.querySelectorAll('.subtab-panel').forEach((p) => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById(btn.dataset.subtab).classList.add('active');
    });
  });

  // Mode buttons P1-P5
  document.querySelectorAll('.mode-btn').forEach((btn) => {
    btn.addEventListener('click', () => setMapMode(btn.dataset.mode));
  });

  // Sidebar collapse
  document.getElementById('btn-toggle-sidebar').addEventListener('click', () => {
    document.getElementById('sidebar').classList.toggle('collapsed');
    setTimeout(() => window.SIG.map.invalidateSize(), 220);
  });

  // Basemap switch
  document.getElementById('basemap-select').addEventListener('change', (e) => {
    if (window.SIG.activeBasemap) window.SIG.map.removeLayer(window.SIG.activeBasemap);
    window.SIG.activeBasemap = window.SIG.basemaps[e.target.value].addTo(window.SIG.map);
  });

  // Layer toggles
  const bindToggle = (chkId, layerKey) => {
    document.getElementById(chkId).addEventListener('change', (e) => {
      const lyr = window.SIG.layers[layerKey];
      if (e.target.checked) window.SIG.map.addLayer(lyr);
      else window.SIG.map.removeLayer(lyr);
    });
  };
  bindToggle('chk-kecamatan', 'kecamatan');
  bindToggle('chk-roads', 'roads');
  bindToggle('chk-pks', 'pks');
  bindToggle('chk-rusak', 'rusak');
  bindToggle('chk-rute', 'rute');
  bindToggle('chk-sentra', 'sentra');

  document.getElementById('chk-rusak-cumulative').addEventListener('change', () => {
    loadDynamicPeriodData(window.SIG.currentPeriode);
  });

  // Time Slider
  document.getElementById('time-slider').addEventListener('input', (e) => {
    const idx = parseInt(e.target.value, 10);
    const p = window.SIG.periods[idx];
    if (p) loadDynamicPeriodData(p.periode);
  });

  // Play/Pause Slider Animation
  document.getElementById('btn-play-slider').addEventListener('click', () => {
    const btn = document.getElementById('btn-play-slider');
    if (window.SIG.playTimer) {
      clearInterval(window.SIG.playTimer);
      window.SIG.playTimer = null;
      btn.innerHTML = '&#9654;';
      return;
    }
    btn.innerHTML = '&#9646;&#9646;';
    window.SIG.playTimer = setInterval(() => {
      const slider = document.getElementById('time-slider');
      let next = parseInt(slider.value, 10) + 1;
      if (next > parseInt(slider.max, 10)) next = 0;
      slider.value = next;
      const p = window.SIG.periods[next];
      if (p) loadDynamicPeriodData(p.periode);
    }, 1700);
  });

  document.getElementById('btn-cancel-pick').addEventListener('click', clearPickMode);

  // Modals
  document.querySelectorAll('[data-close]').forEach((el) => {
    el.addEventListener('click', () => document.getElementById(el.dataset.close).classList.add('hidden'));
  });
  document.getElementById('btn-open-gallery').addEventListener('click', () => {
    loadGallery();
    document.getElementById('modal-gallery').classList.remove('hidden');
  });

  // Reset Baseline
  document.getElementById('btn-reset-baseline').addEventListener('click', async () => {
    if (!confirm('Kembalikan database ke 5 periode awal (2026-01 s.d. 2026-05) untuk persiapan demo?')) return;
    await apiJSON('/api/admin/reset-baseline', { method: 'POST' });
    showToast('Database dikembalikan ke baseline 5 periode!');
    await refreshPeriodsAndSlider('2026-05');
    if (typeof window.refreshCRUDLists === 'function') window.refreshCRUDLists();
  });

  // Load initial static & dynamic layers
  try {
    await refreshPeriodsAndSlider();
    const [roads, rutes, sentra] = await Promise.all([
      apiJSON('/api/roads'),
      apiJSON('/api/rute-tbs'),
      apiJSON('/api/sentra-kebun'),
    ]);
    window.SIG.roadsGeoJSON = roads;
    window.SIG.ruteGeoJSON = rutes;
    window.SIG.sentraGeoJSON = sentra;
    renderRoadsLayer();
    renderRuteLayer();
    renderSentraLayer();

    // Populate kecamatan dropdown in Trends tab
    const sel = document.getElementById('trend-kec-select');
    (window.SIG.kecamatanGeoJSON.features || []).forEach((f) => {
      const opt = document.createElement('option');
      opt.value = f.properties.WADMKC;
      opt.textContent = `Kec. ${f.properties.WADMKC}`;
      sel.appendChild(opt);
    });

    if (typeof window.refreshCRUDLists === 'function') window.refreshCRUDLists();
    if (typeof window.initDemoModalGrid === 'function') window.initDemoModalGrid();
  } catch (err) {
    showToast(`Gagal memuat data: ${err.message}`, 'error');
  }
});
