/* Chart.js rendering — DEEPSPACE TERMINAL */

const _chartInstances = [];

function destroyCharts() {
  while (_chartInstances.length) {
    const c = _chartInstances.pop();
    try {
      c.destroy();
    } catch (_) {}
  }
}

function fmtMillions(v) {
  if (v == null) return "";
  const n = Number(v);
  if (Math.abs(n) >= 1e9) return (n / 1e9).toFixed(2) + "B";
  if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(1) + "M";
  if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(1) + "K";
  return n.toFixed(2);
}

function renderChartCanvas(canvasId, spec) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || !window.Chart || !spec?.datasets) return;
  const isPct = spec.y_axis === "percent";
  const isPrice = spec.y_axis === "price";
  const up = "#089981";
  const accent = "#6c9eff";
  const chart = new Chart(canvas, {
    type: spec.type || "line",
    data: {
      labels: spec.labels,
      datasets: spec.datasets.map((d) => ({
        ...d,
        borderColor: isPrice ? up : accent,
        backgroundColor: isPrice ? "rgba(8,153,129,0.12)" : "rgba(108,158,255,0.08)",
      })),
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: true, labels: { color: "#9aa8c7", boxWidth: 12 } },
        title: { display: false },
      },
      scales: {
        x: {
          ticks: { color: "#9aa8c7", maxTicksLimit: 8, font: { size: 10 } },
          grid: { color: "rgba(42,53,88,0.5)" },
        },
        y: {
          ticks: {
            color: "#9aa8c7",
            callback: (v) => (isPct ? `${v}%` : isPrice ? fmtMillions(v) : fmtMillions(v)),
          },
          grid: { color: "rgba(42,53,88,0.5)" },
        },
      },
    },
  });
  _chartInstances.push(chart);
}

function mountIntelCharts(bundle) {
  const root = document.getElementById("trend-charts");
  if (!root) return;
  if (!bundle?.ok) {
    root.innerHTML = `<p class="brief-box">${bundle?.error || "Chart bundle not available."}</p>`;
    return;
  }
  destroyCharts();
  root.innerHTML = "";
  const blocks = [
    { id: "chart-intraday", spec: bundle.intraday_5m, h: 220 },
    { id: "chart-daily", spec: bundle.daily_5y, h: 180 },
  ];
  Object.entries(bundle.annual || {}).forEach(([key, spec]) => {
    blocks.push({ id: `chart-${key}`, spec, h: 160 });
  });
  const msgs = bundle.messages || {};
  if (!bundle.has_intraday && msgs.intraday) {
    const p = document.createElement("p");
    p.className = "brief-box";
    p.textContent = msgs.intraday;
    root.appendChild(p);
  }
  let rendered = 0;
  blocks.forEach(({ id, spec, h }) => {
    if (!spec?.labels?.length) return;
    rendered += 1;
    const wrap = document.createElement("div");
    wrap.className = "chart-card";
    wrap.innerHTML = `<h4 class="chart-title">${spec.label || id}</h4><div class="chart-canvas-wrap" style="height:${h}px"><canvas id="${id}"></canvas></div>`;
    root.appendChild(wrap);
    renderChartCanvas(id, spec);
  });
  if (rendered === 0 && !msgs.intraday) {
    root.innerHTML = `<p class="brief-box">No chart series available for this symbol yet.</p>`;
  }
}