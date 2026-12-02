/* Chart.js Multi-Period Trend Chart & Decision Support System (DSS) Panel */
let trendChartInstance = null;

window.refreshTrendsChart = async function () {
  const kec = document.getElementById('trend-kec-select')?.value || '';
  const data = await apiJSON(`/api/trends${kec ? `?kecamatan=${encodeURIComponent(kec)}` : ''}`);
  const series = data.series || [];

  const labels = series.map((s) => s.periode);
  const wtVals = series.map((s) => s.waktu_tempuh_menit);
  const chVals = series.map((s) => s.curah_hujan_mm);

  const ctx = document.getElementById('trendChart').getContext('2d');
  if (trendChartInstance) trendChartInstance.destroy();

  trendChartInstance = new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'Waktu Tempuh (menit)',
          data: wtVals,
          borderColor: '#dc2626',
          backgroundColor: 'rgba(220, 38, 38, 0.14)',
          yAxisID: 'y',
          tension: 0.25,
          fill: true,
        },
        {
          label: 'Curah Hujan (mm/bln)',
          data: chVals,
          borderColor: '#0284c7',
          backgroundColor: 'rgba(2, 132, 199, 0.12)',
          yAxisID: 'y1',
          tension: 0.25,
        },
      ],
    },
    options: {
      responsive: true,
      interaction: { mode: 'index', intersect: false },
      plugins: { legend: { labels: { font: { size: 10 } } } },
      scales: {
        y: { type: 'linear', position: 'left', title: { display: true, text: 'Menit', font: { size: 10 } } },
        y1: { type: 'linear', position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'mm/bln', font: { size: 10 } } },
      },
    },
  });
};

window.refreshDSS = async function (periode) {
  const data = await apiJSON(`/api/dss?periode=${encodeURIComponent(periode)}`);
  const recBox = document.getElementById('dss-recommendations');
  const tblBox = document.getElementById('dss-ranking-table');

  recBox.innerHTML = (data.rekomendasi_instansi || []).map((r) => `
    <div class="dss-card">
      <strong>${r.instansi}</strong>
      <div style="color:#475569;margin-bottom:3px;"><b>Fokus:</b> ${r.fokus}</div>
      <div>${r.aksi}</div>
    </div>
  `).join('');

  const rows = (data.ranking_hambatan || []).slice(0, 15);
  tblBox.innerHTML = `
    <table class="rank-table">
      <thead>
        <tr>
          <th>#</th>
          <th>Kecamatan</th>
          <th>Tempuh</th>
          <th>Rusak</th>
          <th>Hujan</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map((r, i) => {
          const cls = r.waktu_tempuh_menit > 60 ? 'badge-red' : r.waktu_tempuh_menit > 30 ? 'badge-amber' : 'badge-green';
          return `
            <tr>
              <td>${i + 1}</td>
              <td><b>${r.kecamatan}</b></td>
              <td><span class="badge ${cls}">${r.waktu_tempuh_menit} m</span></td>
              <td>${r.jumlah_jalan_rusak}</td>
              <td>${Math.round(r.curah_hujan_mm)}</td>
            </tr>
          `;
        }).join('')}
      </tbody>
    </table>
  `;
};

document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('trend-kec-select').addEventListener('change', () => {
    window.refreshTrendsChart();
  });
});
