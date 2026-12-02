/* Interactive Spatial Analysis Tools: Dijkstra Routing, Buffer/Radius, Point-in-Polygon */
document.addEventListener('DOMContentLoaded', () => {
  const anaGrp = () => window.SIG.layers.analysis;

  // 1. Live Dijkstra Route to Nearest PKS
  document.getElementById('btn-tool-route').addEventListener('click', () => {
    setPickMode(
      'route',
      'Klik lokasi kebun di peta untuk mencari rute jaringan tercepat ke PKS terdekat...',
      async (latlng) => {
        clearPickMode();
        const box = document.getElementById('route-result');
        box.classList.remove('hidden');
        box.innerHTML = 'Menghitung rute jaringan jalan (Dijkstra)...';
        try {
          const per = window.SIG.currentPeriode;
          const res = await apiJSON(`/api/spatial/route?lon=${latlng.lng}&lat=${latlng.lat}&periode=${encodeURIComponent(per)}`);
          anaGrp().clearLayers();

          // Origin marker
          L.marker([latlng.lat, latlng.lng]).bindPopup(`<b>Titik Asal Kebun</b><br/>Kecamatan: ${res.asal.kecamatan}`).addTo(anaGrp());

          // Route GeoJSON line
          if (res.route_geojson) {
            const line = L.geoJSON(res.route_geojson, {
              style: { color: '#0284c7', weight: 5, opacity: 0.92 },
            }).addTo(anaGrp());
            window.SIG.map.fitBounds(line.getBounds(), { padding: [50, 50] });
          }

          const hambatanHtml = res.hambatan_jalan_rusak.length
            ? `<b>Peringatan (${res.hambatan_jalan_rusak.length} titik jalan rusak di sekitar rute):</b><ul style="margin:4px 0 0 16px;padding:0;">` +
              res.hambatan_jalan_rusak.map((h) => `<li>${h.lokasi} (${h.jarak_ke_rute_km} km dari rute)</li>`).join('') +
              `</ul>`
            : `<span style="color:#15803d;">Tidak ada laporan jalan rusak dalam radius 2,5 km dari rute.</span>`;

          const altHtml = (res.alternatif_pks || [])
            .map((a, idx) => `${idx + 1}. ${a.nama_pks} — <b>${a.waktu_tempuh_menit} mnt</b>`)
            .join('<br/>');

          box.innerHTML = `
            <strong>Hasil Network Analysis (${res.periode})</strong><br/>
            Kecamatan Asal: <b>${res.asal.kecamatan}</b><br/>
            PKS Terdekat: <b>${res.pks_terdekat.nama_pks}</b> (${res.pks_terdekat.kecamatan})<br/>
            Jarak Jaringan: <b>${res.jarak_km} km</b><br/>
            Estimasi Waktu Tempuh: <b>${res.waktu_tempuh_menit} menit</b> (${res.kelas_waktu_tempuh})<br/>
            <hr style="border:0;border-top:1px solid #bbf7d0;margin:6px 0;"/>
            ${hambatanHtml}
            <hr style="border:0;border-top:1px solid #bbf7d0;margin:6px 0;"/>
            <b>3 PKS Terdekat:</b><br/>${altHtml}
          `;
          showToast(`Rute ditemukan ke ${res.pks_terdekat.nama_pks} (${res.waktu_tempuh_menit} menit)`);
        } catch (err) {
          box.innerHTML = `<span style="color:#dc2626;">Error: ${err.message}</span>`;
        }
      }
    );
  });

  // 2. Buffer / Radius Spatial Query
  document.getElementById('btn-tool-buffer').addEventListener('click', () => {
    const rad = parseFloat(document.getElementById('buffer-radius-km').value || '10');
    setPickMode(
      'buffer',
      `Klik peta untuk membuat Buffer Radius ${rad} km...`,
      async (latlng) => {
        clearPickMode();
        const box = document.getElementById('buffer-result');
        box.classList.remove('hidden');
        try {
          const per = window.SIG.currentPeriode;
          const res = await apiJSON(`/api/spatial/buffer?lon=${latlng.lng}&lat=${latlng.lat}&radius_km=${rad}&periode=${encodeURIComponent(per)}`);
          anaGrp().clearLayers();

          const circle = L.circle([latlng.lat, latlng.lng], {
            radius: rad * 1000,
            color: '#0369a1',
            weight: 2,
            fillColor: '#38bdf8',
            fillOpacity: 0.2,
          }).addTo(anaGrp());
          L.circleMarker([latlng.lat, latlng.lng], { radius: 5, color: '#0369a1', fillColor: '#fff', fillOpacity: 1 }).addTo(anaGrp());
          window.SIG.map.fitBounds(circle.getBounds(), { padding: [30, 30] });

          const pksList = res.pks_dalam_radius.map((p) => `<li>${p.nama_pks} (${p.jarak_km} km)</li>`).join('') || '<li>Tidak ada PKS dalam radius ini</li>';
          const rusakList = res.jalan_rusak_dalam_radius.map((r) => `<li>${r.lokasi} [${r.periode}] (${r.jarak_km} km)</li>`).join('') || '<li>Tidak ada laporan jalan rusak</li>';

          box.innerHTML = `
            <strong>Hasil Query Buffer (${res.radius_km} km)</strong><br/>
            Kecamatan Pusat: <b>${res.pusat.kecamatan}</b><br/>
            Luas Area Buffer: <b>${res.luas_buffer_km2} km&sup2;</b><br/>
            PKS Terjangkau: <b>${res.jumlah_pks}</b> | Sentra Kebun: <b>${res.jumlah_sentra_kebun}</b> | Jalan Rusak: <b>${res.jumlah_jalan_rusak}</b>
            <hr style="border:0;border-top:1px solid #bbf7d0;margin:6px 0;"/>
            <b>Daftar PKS:</b><ul style="margin:3px 0 6px 16px;padding:0;">${pksList}</ul>
            <b>Titik Jalan Rusak:</b><ul style="margin:3px 0 0 16px;padding:0;">${rusakList}</ul>
          `;
          showToast(`Query buffer ${rad} km selesai: ${res.jumlah_pks} PKS, ${res.jumlah_jalan_rusak} jalan rusak.`);
        } catch (err) {
          box.innerHTML = `<span style="color:#dc2626;">Error: ${err.message}</span>`;
        }
      }
    );
  });

  // 3. Point-in-Polygon Check
  document.getElementById('btn-tool-pip').addEventListener('click', () => {
    setPickMode(
      'pip',
      'Klik titik mana saja di peta untuk cek Point-in-Polygon Kecamatan...',
      async (latlng) => {
        clearPickMode();
        const box = document.getElementById('pip-result');
        box.classList.remove('hidden');
        try {
          const res = await apiJSON(`/api/spatial/point-in-polygon?lon=${latlng.lng}&lat=${latlng.lat}`);
          anaGrp().clearLayers();
          L.marker([latlng.lat, latlng.lng])
            .bindPopup(`<b>Hasil Point-in-Polygon</b><br/>Kecamatan: <b>${res.kecamatan || 'Di luar Way Kanan'}</b>`)
            .addTo(anaGrp())
            .openPopup();
          box.innerHTML = `
            <strong>Hasil Point-in-Polygon</strong><br/>
            Koordinat: ${latlng.lat.toFixed(5)}, ${latlng.lng.toFixed(5)}<br/>
            Berada di Wilayah: <b>Kecamatan ${res.kecamatan || 'Di luar batas studi'}</b>
          `;
        } catch (err) {
          box.innerHTML = `<span style="color:#dc2626;">Error: ${err.message}</span>`;
        }
      }
    );
  });

  document.getElementById('btn-clear-analysis').addEventListener('click', () => {
    anaGrp().clearLayers();
    document.getElementById('route-result').classList.add('hidden');
    document.getElementById('buffer-result').classList.add('hidden');
    document.getElementById('pip-result').classList.add('hidden');
  });
});
