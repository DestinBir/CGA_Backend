/* Draws every <canvas data-chart="id"> from its json_script. Colours are the
   validated categorical order (same hues, own steps in dark mode). */
(function () {
  'use strict';
  const HUES = {
    light: ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'],
    dark: ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'],
  };
  const number = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 2 });
  const compact = new Intl.NumberFormat('fr-FR', { notation: 'compact', maximumFractionDigits: 1 });
  const drawn = [];

  function draw(canvas) {
    const data = JSON.parse(document.getElementById(canvas.dataset.chart).textContent);
    const dark = document.documentElement.classList.contains('dark');
    const hues = HUES[dark ? 'dark' : 'light'];
    const ink = dark ? '#cbd5e1' : '#475569';
    const grid = dark ? 'rgba(148,163,184,.14)' : '#eef2f6';
    const line = data.kind === 'line';
    const horizontal = data.kind === 'hbar';
    const unit = data.unit ? ' ' + data.unit : '';
    const values = { beginAtZero: true, border: { display: false }, grid: { color: grid }, ticks: { color: ink, maxTicksLimit: 6, callback: (v) => compact.format(v) } };
    const names = { border: { color: grid }, grid: { display: false }, ticks: { color: ink, autoSkip: !horizontal, maxRotation: 0 } };
    return new Chart(canvas, {
      type: line ? 'line' : 'bar',
      data: {
        labels: data.labels,
        datasets: data.series.map((s, i) => ({
          label: s.name, data: s.values, borderColor: hues[i], backgroundColor: hues[i],
          ...(line ? { borderWidth: 2, pointRadius: data.labels.length > 24 ? 0 : 4, pointHoverRadius: 6, tension: 0 }
            : { borderRadius: 4, borderSkipped: 'start', maxBarThickness: 26, categoryPercentage: 0.7, barPercentage: 0.92 }),
        })),
      },
      options: {
        indexAxis: horizontal ? 'y' : 'x', responsive: true, maintainAspectRatio: false,
        animation: matchMedia('(prefers-reduced-motion: reduce)').matches ? false : { duration: 500 },
        interaction: { mode: 'index', intersect: false, axis: horizontal ? 'y' : 'x' },
        scales: horizontal ? { x: values, y: names } : { x: names, y: values },
        plugins: {
          legend: { display: data.series.length > 1, position: 'top', align: 'start', labels: { color: ink, usePointStyle: true, boxWidth: 8, boxHeight: 8 } },
          tooltip: { callbacks: { label: (c) => ` ${c.dataset.label} : ${number.format(horizontal ? c.parsed.x : c.parsed.y)}${unit}` } },
        },
      },
    });
  }

  function drawAll() {
    drawn.splice(0).forEach((chart) => chart.destroy());
    document.querySelectorAll('canvas[data-chart]').forEach((canvas) => drawn.push(draw(canvas)));
  }
  document.addEventListener('DOMContentLoaded', () => {
    if (typeof Chart === 'undefined') return;
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    drawAll();
    new MutationObserver(drawAll).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  });
})();
