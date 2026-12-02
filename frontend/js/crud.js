/* CRUD Management & Live Demo Period Input */
const KECAMATAN_LIST = [
  'Bahuga', 'Banjit', 'Baradatu', 'Blambangan Umpu', 'Buay Bahuga',
  'Bumi Agung', 'Gunung Labuhan', 'Kasui', 'Negara Batin', 'Negeri Agung',
  'Negeri Besar', 'Pakuan Ratu', 'Rebang Tangkas', 'Umpu Semenguk', 'Way Tuba',
];

window.refreshCRUDLists = async function () {
  await Promise.all([loadRusakList(), loadPKSList(), window.refreshPeriodList()]);
};

async function loadRusakList() {
  const res = await apiJSON('/api/jalan-rusak');
  const items = res.items || [];
  document.getElementById('count-rusak-list').textContent = items.length;
  const container = document.getElementById('list-rusak');
  container.innerHTML = items.map((r) => `
    <div class="crud-item">
      <div class="crud-item-head">
        <span>${r.lokasi}</span>
        <span class="badge badge-amber">${r.periode}</span>
      </div>
      <div class="crud-item-meta">
        Kec. <b>${r.kecamatan}</b> &bull; ${r.status_jalan} (${r.tingkat_keparahan})<br/>
        ${r.kondisi}
      </div>
      <div class="crud-item-actions">
        <button class="btn btn-sm btn-outline" onclick="zoomToPoint(${r.latitude}, ${r.longitude})">Lokasi</button>
        <button class="btn btn-sm btn-secondary" onclick='editRusak(${JSON.stringify(r).replace(/'/g, "&#39;")})'>Ubah</button>
        <button class="btn btn-sm btn-danger" onclick="deleteRusak(${r.id})">Hapus</button>
      </div>
    </div>
  `).join('');
}

async function loadPKSList() {
  const res = await apiJSON('/api/pks');
  const items = res.items || [];
  document.getElementById('count-pks-list').textContent = items.length;
  const container = document.getElementById('list-pks');
  container.innerHTML = items.map((p) => `
    <div class="crud-item">
      <div class="crud-item-head">
        <span>${p.nama_pks}</span>
        <span class="badge badge-green">${p.id_pks}</span>
      </div>
      <div class="crud-item-meta">
        Kec. <b>${p.kecamatan}</b> &bull; Kapasitas: ${p.kap_ton_j} ton/jam<br/>
        ${p.sumber}
      </div>
      <div class="crud-item-actions">
        <button class="btn btn-sm btn-outline" onclick="zoomToPoint(${p.latitude}, ${p.longitude})">Lokasi</button>
        <button class="btn btn-sm btn-secondary" onclick='editPKS(${JSON.stringify(p).replace(/'/g, "&#39;")})'>Ubah</button>
        <button class="btn btn-sm btn-danger" onclick="deletePKS(${p.id})">Hapus</button>
      </div>
    </div>
  `).join('');
}

window.refreshPeriodList = async function () {
  const res = await apiJSON('/api/periods');
  const periods = res.periods || [];
  const el = document.getElementById('list-periods');
  if (!el) return;
  el.innerHTML = periods.map((p) => `
    <div class="crud-item">
      <div class="crud-item-head">
        <span>Periode ${p.periode}</span>
        <span class="badge badge-green">${p.avg_waktu_tempuh_menit} mnt</span>
      </div>
      <div class="crud-item-meta">
        Rata-rata Hujan: <b>${p.avg_curah_hujan_mm} mm/bln</b> &bull; Jalan Rusak Aktif: <b>${p.total_jalan_rusak_aktif}</b><br/>
        Sumber: ${p.sumber}
      </div>
      ${periods.length > 5 ? `<div class="crud-item-actions"><button class="btn btn-sm btn-danger" onclick="deletePeriode('${p.periode}')">Hapus Periode</button></div>` : ''}
    </div>
  `).join('');
};

window.zoomToPoint = function (lat, lon) {
  window.SIG.map.setView([lat, lon], 13);
};

window.editRusak = function (r) {
  document.getElementById('rusak-id').value = r.id;
  document.getElementById('rusak-periode').value = r.periode;
  document.getElementById('rusak-status').value = r.status_jalan;
  document.getElementById('rusak-lokasi').value = r.lokasi;
  document.getElementById('rusak-kondisi').value = r.kondisi;
  document.getElementById('rusak-keparahan').value = r.tingkat_keparahan || 'Berat';
  document.getElementById('rusak-media').value = r.media;
  document.getElementById('rusak-lon').value = r.longitude;
  document.getElementById('rusak-lat').value = r.latitude;
  document.getElementById('rusak-form-title').textContent = `Ubah Laporan #${r.id}`;
  document.getElementById('btn-cancel-rusak').classList.remove('hidden');
};

window.deleteRusak = async function (id) {
  if (!confirm('Hapus laporan jalan rusak ini dari database?')) return;
  try {
    const res = await apiJSON(`/api/jalan-rusak/${id}`, { method: 'DELETE' });
    showToast(res.message);
    await loadDynamicPeriodData(window.SIG.currentPeriode);
    await window.refreshCRUDLists();
    await window.refreshTrendsChart();
  } catch (err) {
    showToast(err.message, 'error');
  }
};

window.editPKS = function (p) {
  document.getElementById('pks-id').value = p.id;
  document.getElementById('pks-nama').value = p.nama_pks;
  document.getElementById('pks-kap').value = p.kap_ton_j;
  document.getElementById('pks-sumber').value = p.sumber;
  document.getElementById('pks-lon').value = p.longitude;
  document.getElementById('pks-lat').value = p.latitude;
  document.getElementById('pks-form-title').textContent = `Ubah ${p.id_pks}`;
  document.getElementById('btn-cancel-pks').classList.remove('hidden');
};

window.deletePKS = async function (id) {
  if (!confirm('Hapus titik PKS ini? Waktu tempuh seluruh kecamatan akan dihitung ulang.')) return;
  try {
    const res = await apiJSON(`/api/pks/${id}`, { method: 'DELETE' });
    showToast(res.message);
    await loadDynamicPeriodData(window.SIG.currentPeriode);
    await window.refreshCRUDLists();
    await window.refreshTrendsChart();
  } catch (err) {
    showToast(err.message, 'error');
  }
};

window.deletePeriode = async function (per) {
  if (!confirm(`Hapus data periode ${per}?`)) return;
  try {
    const res = await apiJSON(`/api/periode-dinamis/${encodeURIComponent(per)}`, { method: 'DELETE' });
    showToast(res.message);
    await refreshPeriodsAndSlider();
    await window.refreshCRUDLists();
  } catch (err) {
    showToast(err.message, 'error');
  }
};

/* Demo Modal Helpers */
window.initDemoModalGrid = function () {
  const grid = document.getElementById('demo-chirps-grid');
  grid.innerHTML = KECAMATAN_LIST.map((kec) => `
    <div class="chirps-cell">
      <label>${kec}</label>
      <input type="number" step="any" min="0" class="input demo-ch-input" data-kec="${kec}" value="150.0" required />
    </div>
  `).join('');
};

function addDemoRusakRow(item = null) {
  const list = document.getElementById('demo-rusak-list');
  const row = document.createElement('div');
  row.className = 'demo-rusak-row';
  row.innerHTML = `
    <div>
      <label>Lokasi</label>
      <input type="text" class="input dr-lokasi" value="${item ? item.lokasi : ''}" placeholder="Ruas jalan..." required />
    </div>
    <div>
      <label>Status Jalan</label>
      <select class="input dr-status">
        <option ${item?.status_jalan === 'Jalan Kabupaten' ? 'selected' : ''}>Jalan Kabupaten</option>
        <option ${item?.status_jalan === 'Jalan Provinsi' ? 'selected' : ''}>Jalan Provinsi</option>
        <option ${item?.status_jalan === 'Jalan Nasional' ? 'selected' : ''}>Jalan Nasional</option>
        <option ${item?.status_jalan === 'Jalan Poros Desa' ? 'selected' : ''}>Jalan Poros Desa</option>
      </select>
    </div>
    <div>
      <label>Kondisi</label>
      <input type="text" class="input dr-kondisi" value="${item ? item.kondisi : 'Berlubang parah menghambat truk TBS'}" required />
    </div>
    <div>
      <label>Lon</label>
      <input type="number" step="any" class="input dr-lon" value="${item ? item.longitude : 104.48}" required />
    </div>
    <div>
      <label>Lat</label>
      <input type="number" step="any" class="input dr-lat" value="${item ? item.latitude : -4.75}" required />
    </div>
    <button type="button" class="btn btn-sm btn-danger dr-del">&times;</button>
  `;
  row.dataset.kec = item?.kecamatan || '';
  row.dataset.media = item?.media || 'Laporan Live Demo WebGIS';
  row.dataset.tanggal = item?.tanggal_berita || '2026-06-15';
  row.dataset.judul = item?.judul_berita || 'Laporan Jalan Rusak Periode Baru';
  row.dataset.link = item?.link_berita || '';
  row.dataset.keparahan = item?.tingkat_keparahan || 'Berat';

  row.querySelector('.dr-del').addEventListener('click', () => {
    row.remove();
    document.getElementById('demo-rusak-count').textContent = document.querySelectorAll('.demo-rusak-row').length;
  });
  list.appendChild(row);
  document.getElementById('demo-rusak-count').textContent = document.querySelectorAll('.demo-rusak-row').length;
}

document.addEventListener('DOMContentLoaded', () => {
  // Reset Rusak Form
  const resetRusakForm = () => {
    document.getElementById('form-rusak').reset();
    document.getElementById('rusak-id').value = '';
    document.getElementById('rusak-periode').value = window.SIG.currentPeriode;
    document.getElementById('rusak-form-title').textContent = 'Tambah Laporan Jalan Rusak';
    document.getElementById('btn-cancel-rusak').classList.add('hidden');
  };
  document.getElementById('btn-cancel-rusak').addEventListener('click', resetRusakForm);

  document.getElementById('btn-pick-rusak').addEventListener('click', () => {
    setPickMode('pick-rusak', 'Klik titik jalan rusak pada peta...', (latlng) => {
      clearPickMode();
      document.getElementById('rusak-lon').value = latlng.lng.toFixed(6);
      document.getElementById('rusak-lat').value = latlng.lat.toFixed(6);
      showToast('Koordinat titik jalan rusak diisi dari peta.');
    });
  });

  document.getElementById('form-rusak').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('rusak-id').value;
    const payload = {
      periode: document.getElementById('rusak-periode').value.trim(),
      status_jalan: document.getElementById('rusak-status').value,
      lokasi: document.getElementById('rusak-lokasi').value.trim(),
      kondisi: document.getElementById('rusak-kondisi').value.trim(),
      tingkat_keparahan: document.getElementById('rusak-keparahan').value,
      media: document.getElementById('rusak-media').value.trim(),
      tanggal_berita: new Date().toISOString().slice(0, 10),
      judul_berita: document.getElementById('rusak-lokasi').value.trim(),
      longitude: parseFloat(document.getElementById('rusak-lon').value),
      latitude: parseFloat(document.getElementById('rusak-lat').value),
    };
    try {
      const res = id
        ? await apiJSON(`/api/jalan-rusak/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
        : await apiJSON('/api/jalan-rusak', { method: 'POST', body: JSON.stringify(payload) });
      showToast(res.message);
      resetRusakForm();
      await loadDynamicPeriodData(window.SIG.currentPeriode);
      await window.refreshCRUDLists();
      await window.refreshTrendsChart();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  // Reset PKS Form
  const resetPKSForm = () => {
    document.getElementById('form-pks').reset();
    document.getElementById('pks-id').value = '';
    document.getElementById('pks-form-title').textContent = 'Tambah Titik PKS Baru';
    document.getElementById('btn-cancel-pks').classList.add('hidden');
  };
  document.getElementById('btn-cancel-pks').addEventListener('click', resetPKSForm);

  document.getElementById('btn-pick-pks').addEventListener('click', () => {
    setPickMode('pick-pks', 'Klik lokasi PKS baru pada peta...', (latlng) => {
      clearPickMode();
      document.getElementById('pks-lon').value = latlng.lng.toFixed(6);
      document.getElementById('pks-lat').value = latlng.lat.toFixed(6);
      showToast('Koordinat PKS diisi dari peta.');
    });
  });

  document.getElementById('form-pks').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('pks-id').value;
    const payload = {
      nama_pks: document.getElementById('pks-nama').value.trim(),
      kap_ton_j: parseFloat(document.getElementById('pks-kap').value),
      sumber: document.getElementById('pks-sumber').value.trim(),
      longitude: parseFloat(document.getElementById('pks-lon').value),
      latitude: parseFloat(document.getElementById('pks-lat').value),
      aktif: 1,
    };
    try {
      const res = id
        ? await apiJSON(`/api/pks/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
        : await apiJSON('/api/pks', { method: 'POST', body: JSON.stringify(payload) });
      showToast(res.message);
      resetPKSForm();
      await loadDynamicPeriodData(window.SIG.currentPeriode);
      await window.refreshCRUDLists();
      await window.refreshTrendsChart();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  // Open Demo Modal
  const openDemoModal = () => document.getElementById('modal-demo').classList.remove('hidden');
  document.getElementById('btn-open-demo').addEventListener('click', openDemoModal);
  document.getElementById('btn-open-demo-2').addEventListener('click', openDemoModal);

  document.getElementById('btn-add-demo-rusak-row').addEventListener('click', () => addDemoRusakRow());

  // Prefill Demo 2026-06 Template
  document.getElementById('btn-fill-demo-2026-06').addEventListener('click', async () => {
    try {
      const tpl = await apiJSON('/api/periode-dinamis/demo-template');
      document.getElementById('demo-periode').value = tpl.periode;
      document.getElementById('demo-sumber').value = tpl.sumber;
      document.getElementById('demo-is-simulasi').checked = Boolean(tpl.is_simulasi);

      const chMap = {};
      (tpl.curah_hujan || []).forEach((c) => { chMap[c.kecamatan] = c.curah_hujan_mm; });
      document.querySelectorAll('.demo-ch-input').forEach((inp) => {
        if (chMap[inp.dataset.kec] !== undefined) inp.value = chMap[inp.dataset.kec];
      });

      document.getElementById('demo-rusak-list').innerHTML = '';
      (tpl.laporan_jalan_rusak || []).forEach((item) => addDemoRusakRow(item));
      showToast('Template data uji 2026-06 (CHIRPS + 5 Jalan Rusak) dimuat ke form!');
    } catch (err) {
      showToast(err.message, 'error');
    }
  });

  // CSV Upload for CHIRPS
  document.getElementById('csv-chirps-upload').addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      const lines = ev.target.result.split(/\r?\n/).filter(Boolean);
      const map = {};
      lines.slice(1).forEach((ln) => {
        const parts = ln.split(',');
        if (parts.length >= 2) map[parts[0].trim()] = parseFloat(parts[1].trim());
      });
      let matched = 0;
      document.querySelectorAll('.demo-ch-input').forEach((inp) => {
        if (!Number.isNaN(map[inp.dataset.kec])) {
          inp.value = map[inp.dataset.kec];
          matched++;
        }
      });
      showToast(`CSV dibaca: ${matched} kecamatan diperbarui.`);
    };
    reader.readAsText(file);
  });

  // Submit New Dynamic Period
  document.getElementById('form-periode-dinamis').addEventListener('submit', async (e) => {
    e.preventDefault();
    const periode = document.getElementById('demo-periode').value.trim();
    const curah_hujan = [];
    document.querySelectorAll('.demo-ch-input').forEach((inp) => {
      curah_hujan.push({ kecamatan: inp.dataset.kec, curah_hujan_mm: parseFloat(inp.value) });
    });

    const laporan_jalan_rusak = [];
    document.querySelectorAll('.demo-rusak-row').forEach((row) => {
      laporan_jalan_rusak.push({
        periode,
        lokasi: row.querySelector('.dr-lokasi').value.trim(),
        kecamatan: row.dataset.kec || null,
        status_jalan: row.querySelector('.dr-status').value,
        kondisi: row.querySelector('.dr-kondisi').value.trim(),
        tingkat_keparahan: row.dataset.keparahan || 'Berat',
        tanggal_berita: row.dataset.tanggal || `${periode}-15`,
        media: row.dataset.media || 'Laporan Live Demo WebGIS',
        judul_berita: row.dataset.judul || row.querySelector('.dr-lokasi').value.trim(),
        link_berita: row.dataset.link || '',
        longitude: parseFloat(row.querySelector('.dr-lon').value),
        latitude: parseFloat(row.querySelector('.dr-lat').value),
      });
    });

    const payload = {
      periode,
      sumber: document.getElementById('demo-sumber').value.trim(),
      is_simulasi: document.getElementById('demo-is-simulasi').checked,
      curah_hujan,
      laporan_jalan_rusak,
    };

    try {
      const res = await apiJSON('/api/periode-dinamis', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      document.getElementById('modal-demo').classList.add('hidden');
      showToast(res.message);
      await refreshPeriodsAndSlider(periode);
      await window.refreshCRUDLists();
    } catch (err) {
      showToast(err.message, 'error');
    }
  });
});
