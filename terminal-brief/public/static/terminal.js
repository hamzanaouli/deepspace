const SCAN_KEY = "deepspace_scan_v1";
const FOCUS_KEY = "deepspace_focus_symbol";
const OPENAI_KEY = "deepspace_openai_key";
const OPENAI_MODEL_KEY = "deepspace_openai_model";
const LLM_STORE_KEY = "deepspace_llm_v1";
const AGENT_LOGO_URL = "/static/agent-logo.png";

const LLM_ACTIVE_KEY = "deepspace_llm_active_v2";

const LLM_PROVIDER_META = {
  openai: {
    label: "OpenAI",
    baseUrl: "",
    models: [
      { id: "gpt-4o-mini", label: "GPT-4o mini · default" },
      { id: "gpt-4o", label: "GPT-4o" },
      { id: "gpt-4.1-mini", label: "GPT-4.1 mini" },
      { id: "gpt-4.1", label: "GPT-4.1" },
      { id: "o3-mini", label: "o3 mini" },
    ],
  },
  anthropic: {
    label: "Claude",
    baseUrl: "",
    models: [
      { id: "claude-sonnet-4-20250514", label: "Claude Sonnet 4" },
      { id: "claude-3-5-haiku-latest", label: "Claude 3.5 Haiku" },
      { id: "claude-3-opus-latest", label: "Claude 3 Opus" },
    ],
  },
  deepseek: {
    label: "DeepSeek",
    baseUrl: "https://api.deepseek.com",
    models: [
      { id: "deepseek-chat", label: "DeepSeek Chat" },
      { id: "deepseek-reasoner", label: "DeepSeek Reasoner" },
    ],
  },
  local: {
    label: "Local (Ollama)",
    baseUrl: "http://127.0.0.1:11434",
    models: [],
  },
};

function loadLlmStore() {
  try {
    const raw = sessionStorage.getItem(LLM_STORE_KEY);
    if (raw) return JSON.parse(raw);
  } catch (_) {}
  const legacyKey = sessionStorage.getItem(OPENAI_KEY);
  const legacyModel = sessionStorage.getItem(OPENAI_MODEL_KEY) || "gpt-4o-mini";
  const store = {
    providers: {},
    active: legacyKey ? `openai|${legacyModel}` : "",
  };
  if (legacyKey) {
    store.providers.openai = { api_key: legacyKey, base_url: "", models: [legacyModel] };
  }
  return store;
}

function saveLlmStore(store) {
  try {
    sessionStorage.setItem(LLM_STORE_KEY, JSON.stringify(store));
  } catch (_) {}
}
const _DBG =
  "http://127.0.0.1:7838/ingest/d2e6d496-640f-4e97-bd8c-9da23eee7f54";

function agentDbg(location, message, data, hypothesisId) {
  // #region agent log
  fetch(_DBG, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Debug-Session-Id": "598508" },
    body: JSON.stringify({
      sessionId: "598508",
      location,
      message,
      data,
      hypothesisId,
      timestamp: Date.now(),
    }),
  }).catch(() => {});
  // #endregion
}

function fmtNum(n, digits = 1) {
  if (n == null || Number.isNaN(n)) return "—";
  return Number(n).toLocaleString(undefined, { maximumFractionDigits: digits });
}

function fmtCap(n) {
  if (n == null) return "—";
  const b = n / 1e9;
  if (b >= 1) return `$${b.toFixed(1)}B`;
  return `$${(n / 1e6).toFixed(0)}M`;
}

function fmtMetricValue(m) {
  if (m.value == null) return "—";
  const u = (m.unit || "").toLowerCase();
  if (u === "currency") return fmtCap(m.value);
  if (u === "count") return Math.round(m.value).toLocaleString();
  if (u === "percent") return `${fmtNum(m.value, 2)}%`;
  return fmtNum(m.value, 2);
}

function fmtMetricValueCell(m) {
  const text = fmtMetricValue(m);
  if (m.value == null) return text;
  const u = (m.unit || "").toLowerCase();
  if (u === "percent") {
    const v = Number(m.value);
    if (v > 0) return `<span class="pct-up">${text}</span>`;
    if (v < 0) return `<span class="pct-down">${text}</span>`;
    return `<span class="pct-flat">${text}</span>`;
  }
  return text;
}

function fmtTrend(t) {
  const raw = String(t || "unknown").toLowerCase();
  let cls = "trend-flat";
  if (raw === "improving") cls = "trend-up";
  else if (raw === "deteriorating") cls = "trend-down";
  else if (raw === "unknown") cls = "trend-unknown";
  const label = t || "—";
  return `<span class="${cls}">${label}</span>`;
}

function tvExchangeSymbol(row) {
  const t = row.ticker || "";
  if (t.includes(":")) return t;
  return `NASDAQ:${t}`;
}

function saveScan(payload) {
  try {
    sessionStorage.setItem(SCAN_KEY, JSON.stringify(payload));
  } catch (_) {}
}

function loadScan() {
  try {
    const raw = sessionStorage.getItem(SCAN_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (_) {
    return null;
  }
}

function setFocusSymbol(sym) {
  sessionStorage.setItem(FOCUS_KEY, sym);
}

function getFocusSymbol() {
  return sessionStorage.getItem(FOCUS_KEY) || "";
}

function findStock(scan, symbol) {
  if (!scan?.stocks) return null;
  const s = symbol.toUpperCase();
  return scan.stocks.find((r) => {
    const t = String(r.ticker || "");
    return t.toUpperCase() === s || t.split(":").pop().toUpperCase() === s;
  });
}

function signalClass(sig) {
  const m = {
    STRONG_BUY: "signal-strong",
    BUY: "signal-buy",
    WATCH: "signal-watch",
    AVOID: "signal-avoid",
    PASS: "signal-pass",
  };
  return m[sig] || "";
}

function drawSparkline(svg, values, w = 72, h = 22) {
  if (!svg || !values?.length) return;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const pts = values.map((v, i) => {
    const x = (i / (values.length - 1 || 1)) * w;
    const y = h - ((v - min) / range) * (h - 2) - 1;
    return `${x},${y}`;
  });
  svg.innerHTML = `<polyline fill="none" stroke="#6c9eff" stroke-width="1.5" points="${pts.join(" ")}" />`;
}

async function runScreen(params = {}) {
  const body = {
    mode: params.mode || "",
    limit: params.limit ?? 500,
    min_market_cap_b: params.min_market_cap_b ?? 2,
    min_score: params.min_score ?? 72,
    strict: params.strict ?? 1,
    sector: params.sector ?? "",
    refresh: params.refresh ? 1 : 0,
  };
  const res = await fetch("/api/screen", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

function mountTradingView(containerId, symbol) {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = "";
  const sym = symbol.includes(":") ? symbol : `NASDAQ:${symbol}`;
  const script = document.createElement("script");
  script.src = "https://s3.tradingview.com/external-embedding/embed-widget-advanced-chart.js";
  script.async = true;
  const deepBg = "#0a0e1a";
  const grid = "rgba(42, 53, 88, 0.55)";
  const up = "#089981";
  const down = "#F23645";
  script.innerHTML = JSON.stringify({
    autosize: true,
    symbol: sym,
    interval: "D",
    timezone: "America/New_York",
    theme: "dark",
    style: "1",
    locale: "en",
    allow_symbol_change: true,
    support_host: "https://www.tradingview.com",
    backgroundColor: deepBg,
    gridColor: grid,
    overrides: {
      "paneProperties.background": deepBg,
      "paneProperties.backgroundType": "solid",
      "paneProperties.vertGridProperties.color": grid,
      "paneProperties.horzGridProperties.color": grid,
      "scalesProperties.textColor": "#9aa8c7",
      "scalesProperties.lineColor": grid,
      "mainSeriesProperties.candleStyle.upColor": up,
      "mainSeriesProperties.candleStyle.downColor": down,
      "mainSeriesProperties.candleStyle.borderUpColor": up,
      "mainSeriesProperties.candleStyle.borderDownColor": down,
      "mainSeriesProperties.candleStyle.wickUpColor": up,
      "mainSeriesProperties.candleStyle.wickDownColor": down,
      "mainSeriesProperties.volCandlesStyle.upColor": up,
      "mainSeriesProperties.volCandlesStyle.downColor": down,
    },
  });
  const wrap = document.createElement("div");
  wrap.className = "tradingview-widget-container";
  wrap.style.height = "100%";
  wrap.style.width = "100%";
  const inner = document.createElement("div");
  inner.className = "tradingview-widget-container__widget";
  inner.style.height = "100%";
  wrap.appendChild(inner);
  wrap.appendChild(script);
  el.appendChild(wrap);
}

const SYMBOL_ALIASES = {
  TSMC: "TSM",
  GOOGLE: "GOOGL",
  FACEBOOK: "META",
  FB: "META",
  BERKSHIRE: "BRK.B",
  BRK: "BRK.B",
};

function normalizeCommandSymbol(raw) {
  let s = String(raw || "").trim().toUpperCase();
  if (!s) return "";
  if (s.includes(":")) s = s.split(":").pop();
  return SYMBOL_ALIASES[s] || s;
}

function syncCommandBarValue(sym) {
  const input = document.getElementById("cmd-symbol");
  if (input && sym) input.value = normalizeCommandSymbol(sym);
}

function resolveTvChartSymbol(intel, row, sym) {
  const tv = intel?.ticker_tv || row?.ticker;
  if (tv && String(tv).includes(":")) return String(tv);
  if (tv) return String(tv);
  return tvExchangeSymbol({ ticker: sym });
}

async function refreshDeskForSymbol(sym) {
  sym = normalizeCommandSymbol(sym);
  if (!sym) return;
  setFocusSymbol(sym);
  syncCommandBarValue(sym);
  const url = new URL(window.location.href);
  url.searchParams.set("symbol", sym);
  window.history.replaceState({}, "", url);
  agentDbg("terminal.js:refreshDesk", "load", { sym }, "H5");

  const brief = document.getElementById("desk-brief");
  if (brief) brief.textContent = `Loading ${sym}…`;

  let intel;
  try {
    const res = await fetch(`/api/company/${encodeURIComponent(sym)}/intel`);
    intel = await res.json();
  } catch (err) {
    if (brief) brief.textContent = `Could not load ${sym}.`;
    agentDbg("terminal.js:refreshDesk", "fail", { sym, err: String(err) }, "H5");
    return;
  }

  const row = intel.scan || {};
  const resolved = normalizeCommandSymbol(intel.symbol || sym);
  const o = intel.deterministic_outlook || {};
  const bp = row.buy_potential || intel.buy_potential || o.signal || {};

  document.getElementById("desk-symbol")?.replaceChildren(document.createTextNode(row.name || resolved));
  document.getElementById("kpi-score")?.replaceChildren(
    document.createTextNode(fmtNum(row.score ?? o.headline, 0))
  );
  document.getElementById("kpi-value")?.replaceChildren(
    document.createTextNode(fmtNum(row.value_score ?? o.value_score, 0))
  );
  document.getElementById("kpi-quality")?.replaceChildren(
    document.createTextNode(fmtNum(row.quality_score ?? o.quality_score, 0))
  );
  const sigEl = document.getElementById("kpi-signal");
  if (sigEl) {
    sigEl.textContent = bp.label || o.signal?.label || "—";
    sigEl.className = "value " + signalClass(bp.signal || o.signal?.signal);
  }
  if (brief) {
    brief.innerHTML =
      `<strong>${row.name || resolved}</strong> — ${bp.thesis || o.signal?.thesis || ""} ` +
      `Headline ${fmtNum(row.score ?? o.headline)} (value ${fmtNum(row.value_score ?? o.value_score)}, quality ${fmtNum(row.quality_score ?? o.quality_score)}).`;
  }
  const el = document.getElementById("intel-brief-desk");
  if (el) el.textContent = intel.executive_brief || "";
  renderOutlook(document.getElementById("desk-outlook"), intel.deterministic_outlook);
  mountTradingView("tv-chart", resolveTvChartSymbol(intel, row, resolved));
  agentDbg("terminal.js:refreshDesk", "ok", { sym: resolved, tv: resolveTvChartSymbol(intel, row, resolved) }, "H5");
}

function applyFocusSymbol(raw) {
  const sym = normalizeCommandSymbol(raw);
  if (!sym) return;
  const page = document.body.dataset.page;
  if (page === "desk") {
    refreshDeskForSymbol(sym);
    return;
  }
  if (page === "screener") {
    setFocusSymbol(sym);
    syncCommandBarValue(sym);
    window.location.href = `/intel?symbol=${encodeURIComponent(sym)}`;
    return;
  }
  setFocusSymbol(sym);
  const dest = page && page !== "screener" ? `/${page}` : "/intel";
  window.location.href = `${dest}?symbol=${encodeURIComponent(sym)}`;
}

function initGlobalCommandBar() {
  const input = document.getElementById("cmd-symbol");
  const go = document.getElementById("cmd-go");
  const fromUrl = new URLSearchParams(window.location.search).get("symbol");
  syncCommandBarValue(fromUrl || getFocusSymbol());

  const run = () => {
    const v = input?.value;
    if (v?.trim()) applyFocusSymbol(v);
  };

  input?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      run();
    }
  });
  go?.addEventListener("click", run);
}

function initDesk() {
  const scan = loadScan();
  const focus = getFocusSymbol() || scan?.stocks?.[0]?.ticker?.split(":").pop() || "AAPL";
  const setSymbol = (sym) => refreshDeskForSymbol(sym);

  const urlSym = new URLSearchParams(window.location.search).get("symbol");
  const activeSym = normalizeCommandSymbol(urlSym || focus);

  if (!scan?.stocks?.length) {
    const brief = document.getElementById("desk-brief");
    if (brief) {
      brief.innerHTML =
        "<strong>No scan loaded.</strong> Open <a href='/screener'>Screener</a> for peer heatmap. " +
        "Command bar still loads any ticker.";
    }
  }

  refreshDeskForSymbol(activeSym);

  const list = document.getElementById("watchlist");
  if (list && scan?.stocks) {
    list.innerHTML = "";
    scan.stocks.slice(0, 24).forEach((s, i) => {
      const sym = String(s.ticker || "").split(":").pop();
      const li = document.createElement("li");
      li.innerHTML = `<span class="sym">${sym}</span><svg class="sparkline" id="sp-${i}"></svg>` +
        `<span>${fmtNum(s.score, 0)}</span>`;
      li.onclick = () => setSymbol(sym);
      list.appendChild(li);
    });
    const syms = scan.stocks.slice(0, 24).map((s) => String(s.ticker || "").split(":").pop());
    fetch(`/api/sparklines?symbols=${encodeURIComponent(syms.join(","))}`)
      .then((r) => r.json())
      .then((payload) => {
        const map = payload.sparklines || {};
        syms.forEach((sym, i) => {
          const series = map[sym.toUpperCase()];
          if (series?.length) drawSparkline(document.getElementById(`sp-${i}`), series);
        });
      })
      .catch(() => {});
  }

  const heat = document.getElementById("heat-body");
  if (heat && scan?.stocks) {
    heat.innerHTML = "";
    scan.stocks.slice(0, 12).forEach((s) => {
      const sym = String(s.ticker || "").split(":").pop();
      const m = s.metrics || {};
      const vs = s.vs_sector || {};
      const tr = document.createElement("tr");
      tr.innerHTML = `<th>${sym}</th>` +
        `<td class="${m.pe < 20 ? "cell-good" : m.pe > 35 ? "cell-bad" : "cell-neutral"}">${fmtNum(m.pe)}</td>` +
        `<td class="${m.peg < 1.2 ? "cell-good" : "cell-neutral"}">${fmtNum(m.peg)}</td>` +
        `<td class="${m.roe > 15 ? "cell-good" : "cell-neutral"}">${fmtNum(m.roe)}</td>` +
        `<td class="${vs.pe_discount_pct > 0 ? "cell-good" : "cell-bad"}">${fmtNum(vs.pe_discount_pct)}%</td>`;
      tr.onclick = () => setSymbol(sym);
      tr.style.cursor = "pointer";
      heat.appendChild(tr);
    });
  }

}

function escHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderOutlook(container, outlook) {
  if (!container || !outlook) return;
  const sig = outlook.signal?.signal || outlook.signal?.label || "WATCH";
  const label = outlook.signal?.label || sig;
  const thesis = outlook.signal?.thesis || "";
  const bad = ["AVOID", "PASS"].includes(String(sig).toUpperCase());
  container.classList.toggle("outlook-bad", bad);

  const hs = outlook.headline_scores || {};
  const scoreLine =
    `Headline ${fmtNum(outlook.headline, 0)} · Value ${fmtNum(outlook.value_score, 0)} · Quality ${fmtNum(outlook.quality_score, 0)}`;
  const lensLine =
    `Business ${fmtNum(hs.business_quality, 0)} · Growth ${fmtNum(hs.growth_sustainability, 0)} · Valuation ${fmtNum(hs.valuation, 0)}`;

  const negatives = outlook.negative_drivers || [];
  const positives = outlook.positive_drivers || [];
  const rules = [...new Set((outlook.rule_trace || []).filter(Boolean))];
  const ruleLine = rules.length ? rules[rules.length - 1] : "";

  let html =
    `<header class="outlook-head">` +
    `<span class="outlook-badge ${bad ? "is-bad" : "is-ok"}">${escHtml(sig)}</span>` +
    `<span class="outlook-title">${escHtml(label)}${thesis ? ` — ${escHtml(thesis)}` : ""}</span>` +
    `</header>` +
    `<p class="outlook-scores">${escHtml(scoreLine)}</p>` +
    `<p class="outlook-scores muted">${escHtml(lensLine)}</p>`;

  if (negatives.length) {
    html += `<p class="outlook-section">What lowered the rating</p><ul class="outlook-list">`;
    negatives.slice(0, 8).forEach((n) => {
      html += `<li>${escHtml(n.text)}</li>`;
    });
    html += `</ul>`;
  }
  if (positives.length && !bad) {
    html += `<p class="outlook-section">Strengths</p><ul class="outlook-list strengths">`;
    positives.slice(0, 5).forEach((p) => {
      html += `<li>${escHtml(p.text)}</li>`;
    });
    html += `</ul>`;
  }
  if (ruleLine) {
    html += `<p class="outlook-rule">${escHtml(ruleLine)}</p>`;
  }
  container.innerHTML = html;
}

function fmtPct(n) {
  if (n == null || Number.isNaN(n)) return "—";
  const v = Number(n);
  let cls = "pct-flat";
  if (v > 0) cls = "pct-up";
  else if (v < 0) cls = "pct-down";
  const sign = v > 0 ? "+" : "";
  return `<span class="${cls}">${sign}${v.toFixed(2)}%</span>`;
}

function renderScreenerTable(stocks, tbody) {
  tbody.innerHTML = "";
  (stocks || []).forEach((s, idx) => {
    const sym = String(s.ticker || "").split(":").pop();
    const bp = s.buy_potential || {};
    const ch = s.change_pct != null ? s.change_pct : s.metrics?.change_pct;
    const tr = document.createElement("tr");
    tr.className = "row-link";
    tr.innerHTML =
      `<td>${idx + 1}</td>` +
      `<td class="sym">${sym}</td>` +
      `<td>${fmtPct(ch)}</td>` +
      `<td>${fmtNum(s.close, 2)}</td>` +
      `<td>${fmtNum(s.score, 0)}</td>` +
      `<td>${fmtNum(s.value_score, 0)}</td>` +
      `<td>${fmtNum(s.quality_score, 0)}</td>` +
      `<td class="${signalClass(bp.signal)}">${bp.label || ""}</td>` +
      `<td>${s.sector || ""}</td>` +
      `<td>${fmtCap(s.market_cap_basic)}</td>`;
    tr.onclick = () => {
      setFocusSymbol(sym);
      window.location.href = `/intel?symbol=${encodeURIComponent(sym)}`;
    };
    tbody.appendChild(tr);
  });
}

function renderSectorHeatmap(stocks) {
  const el = document.getElementById("sector-heatmap");
  if (!el || !stocks?.length) return;
  const buckets = {};
  stocks.forEach((s) => {
    const sec = s.sector || "Other";
    if (!buckets[sec]) buckets[sec] = { sum: 0, n: 0 };
    const ch = s.change_pct != null ? s.change_pct : 0;
    buckets[sec].sum += ch;
    buckets[sec].n += 1;
  });
  el.innerHTML = "";
  Object.entries(buckets)
    .sort((a, b) => b[1].n - a[1].n)
    .slice(0, 16)
    .forEach(([sec, b]) => {
      const avg = b.n ? b.sum / b.n : 0;
      const cell = document.createElement("div");
      cell.className = "heat-cell " + (avg >= 0.3 ? "cell-good" : avg <= -0.3 ? "cell-bad" : "cell-neutral");
      cell.title = `${sec}: avg day ${avg.toFixed(2)}% (${b.n} names)`;
      cell.textContent = `${sec.slice(0, 12)} ${avg >= 0 ? "+" : ""}${avg.toFixed(1)}%`;
      el.appendChild(cell);
    });
}

function initScreener() {
  const sectorEl = document.getElementById("filter-sector");
  const runBtn = document.getElementById("run-scan");
  const lbBtn = document.getElementById("run-leaderboard");
  const statusEl = document.getElementById("scan-status");
  const tbody = document.getElementById("results-body");

  fetch("/api/sectors")
    .then((r) => r.json())
    .then((data) => {
      (data.sectors || []).forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s;
        opt.textContent = s;
        sectorEl?.appendChild(opt);
      });
    })
    .catch(() => {});

  async function doScan() {
    runBtn.disabled = true;
    statusEl.textContent = "Scanning universe…";
    const payload = await runScreen({
      min_market_cap_b: parseFloat(document.getElementById("filter-cap").value),
      min_score: parseFloat(document.getElementById("filter-score").value),
      strict: document.getElementById("filter-strict").checked ? 1 : 0,
      sector: sectorEl?.value || "",
      refresh: true,
    });
  if (!payload?.ok) {
      statusEl.textContent = payload?.error || "Value scan failed.";
      runBtn.disabled = false;
      return;
    }
    saveScan(payload);
    const edgeNote = payload.meta?.edge ? " (cached universe)" : "";
    statusEl.textContent = `Value scan: ${payload.meta?.matched ?? 0} names in ${payload.meta?.elapsed_sec ?? "?"}s${edgeNote}`;
    renderScreenerTable(payload.stocks, tbody);
    renderSectorHeatmap(payload.stocks);
    runBtn.disabled = false;
  }

  async function doLeaderboard(refresh = false) {
    if (lbBtn) lbBtn.disabled = true;
    statusEl.textContent = "Loading top 500 by market cap (scoring each)…";
    const payload = await runScreen({ mode: "leaderboard", limit: 500, refresh: refresh || true });
    saveScan(payload);
    statusEl.textContent = `Top ${payload.stocks?.length ?? 0} loaded in ${payload.meta?.elapsed_sec ?? "?"}s`;
    renderScreenerTable(payload.stocks, tbody);
    renderSectorHeatmap(payload.stocks);
    if (lbBtn) lbBtn.disabled = false;
  }

  runBtn?.addEventListener("click", doScan);
  lbBtn?.addEventListener("click", () => doLeaderboard(true));
  const cached = loadScan();
  if (cached?.stocks?.length && cached?.meta?.mode === "leaderboard") {
    statusEl.textContent = `Showing cached top ${cached.stocks.length}`;
    renderScreenerTable(cached.stocks, tbody);
    renderSectorHeatmap(cached.stocks);
  } else {
    doLeaderboard(true);
  }
}

function initIntelPage() {
  const sym = normalizeCommandSymbol(
    new URLSearchParams(window.location.search).get("symbol") || getFocusSymbol() || "AAPL"
  );
  const grid = document.getElementById("cat-grid");
  const brief = document.getElementById("intel-brief");
  const metricsBody = document.getElementById("metrics-body");
  const flagsPanel = document.getElementById("flags-panel");
  const trendCharts = document.getElementById("trend-charts");

  fetch(`/api/company/${encodeURIComponent(sym)}/intel`)
    .then(async (r) => {
      const data = await r.json().catch(() => ({}));
      if (!r.ok || data.ok === false) {
        const msg = data.error || `Intel unavailable (HTTP ${r.status}).`;
        if (brief) brief.textContent = msg;
        if (grid) grid.innerHTML = "";
        if (metricsBody) metricsBody.innerHTML = "";
        if (flagsPanel) flagsPanel.textContent = msg;
        return null;
      }
      return data;
    })
    .then((data) => {
      if (!data) return;
      if (brief) brief.textContent = data.executive_brief || "";
      renderOutlook(document.getElementById("outlook-panel"), data.deterministic_outlook);
      grid.innerHTML = "";
      (data.categories || []).forEach((c) => {
        const div = document.createElement("div");
        div.className = "cat-card";
        div.innerHTML = `<h4>${c.title}</h4>` +
          `<div class="cat-score">${fmtNum(c.score, 0)}</div>` +
          `<p class="brief-box">${c.band} — ${c.brief}</p>`;
        grid.appendChild(div);
      });
      const hs = data.headline_scores || {};
      document.getElementById("hs-bq")?.replaceChildren(document.createTextNode(fmtNum(hs.business_quality, 0)));
      document.getElementById("hs-gr")?.replaceChildren(document.createTextNode(fmtNum(hs.growth_sustainability, 0)));
      document.getElementById("hs-val")?.replaceChildren(document.createTextNode(fmtNum(hs.valuation, 0)));

      if (metricsBody) {
        metricsBody.innerHTML = "";
        (data.structured_metrics || [])
          .filter((m) => m.value != null || m.status === "unavailable")
          .slice(0, 40)
          .forEach((m) => {
            const tr = document.createElement("tr");
            tr.innerHTML =
              `<th>${m.metric}</th>` +
              `<td>${fmtMetricValueCell(m)}</td>` +
              `<td>${fmtTrend(m.trend)}</td>` +
              `<td>${m.status || ""}</td>`;
            metricsBody.appendChild(tr);
          });
      }
      if (flagsPanel) {
        const red = (data.red_flags_panel || []).map((x) => `⚠ ${x}`).join("\n");
        const opp = (data.opportunities_panel || []).map((x) => `▲ ${x}`).join("\n");
        flagsPanel.textContent = [red, opp].filter(Boolean).join("\n\n");
      }
      if (trendCharts) {
        trendCharts.innerHTML = "<p class=\"brief-box\">Loading charts…</p>";
        fetch(`/api/company/${encodeURIComponent(sym)}/charts`)
          .then(async (r) => {
            const bundle = await r.json().catch(() => ({}));
            agentDbg("terminal.js:charts", "charts_fetch", { sym, status: r.status, ok: bundle?.ok }, "H1");
            if (!r.ok || !bundle?.ok) {
              const msg = bundle?.error || `Charts unavailable (HTTP ${r.status}). Restart DEEPSPACE: python app.py`;
              trendCharts.innerHTML = `<p class="brief-box">${msg}</p>`;
              return;
            }
            if (typeof mountIntelCharts === "function") mountIntelCharts(bundle);
            else trendCharts.textContent = "Chart library failed to load.";
          })
          .catch((err) => {
            agentDbg("terminal.js:charts", "charts_fetch_fail", { sym, err: String(err) }, "H1");
            trendCharts.textContent = "Could not load chart data.";
          });
      }
    });

  const hlCoinInput = document.getElementById("hl-coin");
  if (hlCoinInput && !hlCoinInput.value) hlCoinInput.value = sym;

  let hlTimer = null;

  function renderObRow(side, r) {
    const row = document.createElement("div");
    row.className = "ob-row";
    row.innerHTML =
      `<span class="ob-depth" style="width:${r.depth_pct || 0}%"></span>` +
      `<span>${fmtNum(r.px, 2)}</span>` +
      `<span>${fmtNum(r.sz, 3)}</span>` +
      `<span>${fmtNum(r.total_notional, 0)}</span>`;
    side.appendChild(row);
  }

  function renderHlBook(data) {
    const asksEl = document.getElementById("hl-asks");
    const bidsEl = document.getElementById("hl-bids");
    const spreadEl = document.getElementById("hl-spread");
    const labelEl = document.getElementById("hl-coin-label");
    const midEl = document.getElementById("hl-mid");
    if (!data?.ok) {
      const msg =
        data?.supported === false
          ? data?.error || "Not on trade.xyz perpetuals."
          : data?.error || "No book";
      if (spreadEl) spreadEl.textContent = msg;
      const imbEl = document.getElementById("hl-imbalance");
      if (imbEl) imbEl.innerHTML = "";
      if (asksEl) asksEl.innerHTML = "";
      if (bidsEl) bidsEl.innerHTML = "";
      return;
    }
    if (labelEl) labelEl.textContent = data.coin;
    if (midEl) {
      midEl.textContent =
        data.best_bid != null && data.best_ask != null
          ? `${fmtNum(data.best_bid, 2)} / ${fmtNum(data.best_ask, 2)}`
          : "—";
    }
    if (asksEl) {
      asksEl.innerHTML = "";
      (data.asks || []).forEach((r) => renderObRow(asksEl, r));
    }
    if (bidsEl) {
      bidsEl.innerHTML = "";
      (data.bids || []).forEach((r) => renderObRow(bidsEl, r));
    }
    if (spreadEl) {
      spreadEl.textContent =
        data.spread != null
          ? `Spread ${fmtNum(data.spread, 4)} (${fmtNum(data.spread_pct, 3)}%)`
          : "Spread —";
    }
    const imbEl = document.getElementById("hl-imbalance");
    const imb = data.book_imbalance;
    if (imbEl) {
      if (!imb) {
        imbEl.innerHTML = "";
        return;
      }
      const leanClass = imb.lean === "long" ? "lean-long" : imb.lean === "short" ? "lean-short" : "lean-flat";
      imbEl.innerHTML =
        `<p class="ob-imbalance-title">Book lean</p>` +
        `<p class="ob-imbalance-label ${leanClass}">${imb.lean_label || "—"}</p>` +
        `<div class="ob-imbalance-bar" role="img" aria-label="Bid vs ask depth">` +
        `<span class="ob-bid-share" style="width:${imb.bid_pct || 50}%"></span>` +
        `<span class="ob-ask-share" style="width:${imb.ask_pct || 50}%"></span>` +
        `</div>` +
        `<p class="brief-box brief-tight">Bid depth ${fmtNum(imb.bid_depth, 0)} USDC (${fmtNum(imb.bid_pct, 1)}%) · ` +
        `Ask depth ${fmtNum(imb.ask_depth, 0)} USDC (${fmtNum(imb.ask_pct, 1)}%)</p>`;
    }
  }

  async function fetchHlBook() {
    const coin = hlCoinInput?.value.trim() || sym;
    const res = await fetch(`/api/hyperliquid/${encodeURIComponent(coin)}`);
    const data = await res.json();
    renderHlBook(data);
  }

  function syncHlLive() {
    if (hlTimer) clearInterval(hlTimer);
    hlTimer = null;
    const live = document.getElementById("hl-live")?.checked;
    if (live) {
      hlTimer = setInterval(fetchHlBook, 2500);
    }
  }

  hlCoinInput?.addEventListener("change", () => {
    fetchHlBook();
  });
  document.getElementById("hl-live")?.addEventListener("change", syncHlLive);
  fetchHlBook();
  syncHlLive();
}

function initResearch() {
  let sym = new URLSearchParams(window.location.search).get("symbol") || getFocusSymbol() || "AAPL";
  const symInput = document.getElementById("research-symbol");
  if (symInput) symInput.value = sym;
  const log = document.getElementById("chat-log");
  const input = document.getElementById("chat-input");
  const send = document.getElementById("chat-send");
  const providerSel = document.getElementById("llm-provider");
  const modelSel = document.getElementById("llm-model");
  const modelCustom = document.getElementById("llm-model-custom");
  const baseInput = document.getElementById("llm-base-url");
  const llmStatus = document.getElementById("llm-status");
  const modelNeedsKey = document.getElementById("model-needs-key");
  const preloadStatus = document.getElementById("agent-preload-status");
  const webResearch = document.getElementById("web-research");
  const envSaveBtn = document.getElementById("env-save-btn");
  let envStatusPayload = {};
  let context = null;
  const history = [];

  function syncBaseUrlVisibility(prov) {
    const baseWrap = document.getElementById("llm-base-wrap");
    const explainer = document.getElementById("ollama-explainer");
    const ollamaRefresh = document.getElementById("ollama-refresh");
    const ollamaStatus = document.getElementById("ollama-model-status");
    const isLocal = prov === "local";
    if (baseWrap) baseWrap.style.display = isLocal ? "block" : "none";
    if (explainer) explainer.hidden = !isLocal;
    if (ollamaRefresh) ollamaRefresh.style.display = isLocal ? "block" : "none";
    if (ollamaStatus) ollamaStatus.style.display = isLocal ? "block" : "none";
  }

  async function refreshOllamaModels(selectedId) {
    const statusEl = document.getElementById("ollama-model-status");
    const base = (baseInput?.value || "").trim();
    const qs = base ? `?base_url=${encodeURIComponent(base)}` : "";
    if (statusEl) statusEl.textContent = "Reading installed models from Ollama…";
    try {
      const res = await fetch(`/api/ollama/models${qs}`);
      const data = await res.json();
      agentDbg(
        "terminal.js:initResearch",
        "ollama_models",
        { ok: data.ok, count: data.count, root: data.root_url, err: data.error || null },
        "H5"
      );
      if (!modelSel) return;
      modelSel.innerHTML = "";
      if (!data.ok) {
        if (statusEl) statusEl.textContent = data.error || "Could not reach Ollama.";
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "(connect Ollama first)";
        modelSel.appendChild(opt);
        return;
      }
      const list = data.models || [];
      if (!list.length) {
        const opt = document.createElement("option");
        opt.value = "";
        opt.textContent = "(none installed — run ollama pull …)";
        modelSel.appendChild(opt);
      } else {
        list.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m.id;
          opt.textContent = m.label;
          modelSel.appendChild(opt);
        });
      }
      const pick =
        (selectedId && list.some((m) => m.id === selectedId) && selectedId) ||
        list[0]?.id ||
        "";
      if (pick) modelSel.value = pick;
      if (statusEl) {
        statusEl.textContent = list.length
          ? `${list.length} installed at ${data.root_url}`
          : `Ollama at ${data.root_url} — no models yet. Run ollama pull <name>.`;
      }
      persistModelSelection();
    } catch (err) {
      if (statusEl) statusEl.textContent = `Ollama list failed: ${err}`;
    }
  }

  function fillModelDropdown(prov, selected) {
    if (!modelSel) return;
    const meta = LLM_PROVIDER_META[prov] || LLM_PROVIDER_META.openai;
    modelSel.innerHTML = "";
    meta.models.forEach((m) => {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = m.label;
      modelSel.appendChild(opt);
    });
    const pick = selected || meta.models[0]?.id;
    if (pick && [...modelSel.options].some((o) => o.value === pick)) modelSel.value = pick;
  }

  function readActiveModel() {
    const prov = providerSel?.value || "openai";
    const model =
      (modelCustom?.value || "").trim() || modelSel?.value || LLM_PROVIDER_META[prov]?.models[0]?.id || "gpt-4o-mini";
    let base_url;
    if (prov === "local") {
      base_url = (baseInput?.value || "").trim() || LLM_PROVIDER_META.local.baseUrl;
    } else if (prov === "deepseek") {
      base_url = LLM_PROVIDER_META.deepseek.baseUrl;
    }
    return { provider: prov, model, base_url: base_url || undefined };
  }

  function updateModelBanner(m) {
    const prov = m.provider;
    const meta = LLM_PROVIDER_META[prov] || LLM_PROVIDER_META.openai;
    const needsKey = prov !== "local";
    const configured = !needsKey || !!envStatusPayload.providers?.[prov]?.configured;
    if (modelNeedsKey) {
      if (!needsKey) {
        modelNeedsKey.textContent =
          "Local Ollama — server URL is only host/port; pick an installed model name below.";
        modelNeedsKey.className = "settings-hint model-needs-key ok";
      } else if (configured) {
        modelNeedsKey.textContent = `${meta.label} — API key found in .env.`;
        modelNeedsKey.className = "settings-hint model-needs-key ok";
      } else {
        modelNeedsKey.textContent = `${meta.label} needs DEEPSPACE_* key in API Keys below.`;
        modelNeedsKey.className = "settings-hint model-needs-key warn";
      }
    }
    if (llmStatus) llmStatus.textContent = `Chatting with ${meta.label} · ${m.model}`;
  }

  function persistModelSelection() {
    const m = readActiveModel();
    sessionStorage.setItem(LLM_ACTIVE_KEY, JSON.stringify(m));
    updateModelBanner(m);
    agentDbg(
      "terminal.js:initResearch",
      "model_selection",
      { provider: m.provider, model: m.model, needs_key: m.provider !== "local" },
      "H4"
    );
  }

  async function refreshEnvStatus() {
    try {
      const res = await fetch("/api/settings/env");
      envStatusPayload = await res.json();
    } catch (_) {
      envStatusPayload = {};
    }
    const pathEl = document.getElementById("env-path-label");
    if (pathEl && envStatusPayload.env_path) pathEl.textContent = envStatusPayload.env_path;
    const statusIds = {
      openai: "env-openai-status",
      anthropic: "env-anthropic-status",
      deepseek: "env-deepseek-status",
    };
    Object.entries(statusIds).forEach(([prov, id]) => {
      const el = document.getElementById(id);
      const st = envStatusPayload.providers?.[prov];
      if (el) el.textContent = st?.configured ? `In .env: ${st.hint}` : "In .env: none";
    });
    persistModelSelection();
  }

  function loadActiveFromStorage() {
    let saved = { provider: "local", model: "" };
    try {
      const raw = sessionStorage.getItem(LLM_ACTIVE_KEY);
      if (raw) saved = { ...saved, ...JSON.parse(raw) };
    } catch (_) {}
    if (providerSel) providerSel.value = saved.provider || "local";
    syncBaseUrlVisibility(providerSel.value);
    if (baseInput && saved.base_url) baseInput.value = saved.base_url;
    if ((saved.provider || providerSel?.value) === "local") {
      refreshOllamaModels(saved.model);
    } else {
      fillModelDropdown(saved.provider || "openai", saved.model);
      persistModelSelection();
    }
  }

  providerSel?.addEventListener("change", () => {
    const prov = providerSel.value;
    syncBaseUrlVisibility(prov);
    if (prov === "local") refreshOllamaModels();
    else {
      fillModelDropdown(prov);
      persistModelSelection();
    }
  });
  modelSel?.addEventListener("change", persistModelSelection);
  modelCustom?.addEventListener("change", persistModelSelection);
  baseInput?.addEventListener("change", () => {
    if (providerSel?.value === "local") refreshOllamaModels(readActiveModel().model);
    else persistModelSelection();
  });
  document.getElementById("ollama-refresh")?.addEventListener("click", () => {
    refreshOllamaModels(readActiveModel().model || modelSel?.value);
  });

  envSaveBtn?.addEventListener("click", async () => {
    const keys = {};
    ["env-openai", "env-anthropic", "env-deepseek", "env-ollama-url"].forEach((id) => {
      const inp = document.getElementById(id);
      const v = inp?.value?.trim();
      const k = inp?.dataset?.envKey;
      if (v && k) keys[k] = v;
    });
    const saveStatus = document.getElementById("env-save-status");
    if (!Object.keys(keys).length) {
      if (saveStatus) saveStatus.textContent = "Paste at least one key or URL first.";
      return;
    }
    try {
      const res = await fetch("/api/settings/env", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ keys }),
      });
      const data = await res.json();
      if (data.ok) {
        ["env-openai", "env-anthropic", "env-deepseek"].forEach((id) => {
          const inp = document.getElementById(id);
          if (inp) inp.value = "";
        });
        if (saveStatus) saveStatus.textContent = `Saved to .env (${(data.written || []).join(", ")}).`;
        await refreshEnvStatus();
      } else if (saveStatus) saveStatus.textContent = data.error || "Save failed.";
    } catch (err) {
      if (saveStatus) saveStatus.textContent = `Save failed: ${err}`;
    }
  });

  refreshEnvStatus().then(loadActiveFromStorage);

  function appendMsg(role, text) {
    const turn = document.createElement("div");
    turn.className = `agent-turn ${role}`;
    if (role === "assistant") {
      const av = document.createElement("div");
      av.className = "turn-avatar";
      av.setAttribute("aria-hidden", "true");
      const img = document.createElement("img");
      img.src = AGENT_LOGO_URL;
      img.alt = "";
      img.width = 28;
      img.height = 28;
      av.appendChild(img);
      turn.appendChild(av);
    }
    const bubble = document.createElement("div");
    bubble.className = `bubble ${role}`;
    bubble.textContent = text;
    turn.appendChild(bubble);
    log?.appendChild(turn);
    log.scrollTop = log.scrollHeight;
    history.push({ role, content: text });
  }

  function agentWelcome() {
    const hs = context?.headline_scores || {};
    const out = context?.deterministic_outlook || {};
    const signal = out.signal || out.headline || "Watch";
    const lines = [
      `I've preloaded the full intelligence bundle for ${sym}: framework categories, structured metrics, red flags, opportunities, and our desk assessment.`,
      `Desk scores — quality ${fmtNum(hs.business_quality, 0)}, growth ${fmtNum(hs.growth_sustainability, 0)}, valuation ${fmtNum(hs.valuation, 0)}. Signal: ${signal}.`,
      "Ask e.g. “Do research — is this a good buy?” and I'll pull desk JSON plus a web consensus pass (analyst tone, tier-1 headlines, earnings/risk narrative) before answering.",
      context?.executive_brief || "",
    ].filter(Boolean);
    appendMsg("assistant", lines.join("\n\n"));
  }

  async function loadIntel(symbol) {
    sym = symbol;
    setFocusSymbol(symbol);
    if (log) log.innerHTML = "";
    history.length = 0;
    if (preloadStatus) preloadStatus.textContent = "Loading intel…";
    const res = await fetch(`/api/company/${encodeURIComponent(sym)}/intel`);
    context = await res.json();
    const nCat = (context.categories || []).length;
    const nMet = (context.structured_metrics || []).length;
    if (preloadStatus) {
      preloadStatus.textContent = `Intel ready · ${nCat} categories · ${nMet} metrics · assessment loaded`;
    }
    agentWelcome();
  }

  document.getElementById("research-load")?.addEventListener("click", () => {
    const s = (symInput?.value || sym).trim().toUpperCase();
    if (s) loadIntel(s);
  });

  loadIntel(sym);

  function logResearchScrollState(runId) {
    const side = document.querySelector(".research-side-scroll");
    const chatLog = document.getElementById("chat-log");
    const layout = document.querySelector(".research-layout");
    const measure = (el, name) => {
      if (!el) return { name, missing: true };
      const cs = getComputedStyle(el);
      return {
        name,
        overflowY: cs.overflowY,
        scrollH: el.scrollHeight,
        clientH: el.clientHeight,
        scrollable: el.scrollHeight > el.clientHeight + 1,
        scrollbarGutter: cs.scrollbarGutter || "",
        gutterPx: el.offsetWidth - el.clientWidth,
      };
    };
    const docEl = document.documentElement;
    agentDbg(
      "terminal.js:initResearch",
      "scroll-audit",
      {
        runId: runId || "pre-fix",
        docScrollable: docEl.scrollHeight > docEl.clientHeight + 1,
        docH: { scroll: docEl.scrollHeight, client: docEl.clientHeight },
        bodyOverflowY: getComputedStyle(document.body).overflowY,
        winInnerH: window.innerHeight,
        layout: measure(layout, "research-layout"),
        side: {
          ...measure(side, "research-side-scroll"),
          scrollW: side?.scrollWidth,
          clientW: side?.clientWidth,
          overflowX: side ? side.scrollWidth > side.clientWidth + 1 : null,
        },
        chatLog: measure(chatLog, "chat-log"),
      },
      "H1"
    );
  }
  requestAnimationFrame(() => requestAnimationFrame(() => logResearchScrollState("post-fix")));

  function showThinking() {
    const turn = document.createElement("div");
    turn.className = "agent-turn assistant thinking";
    turn.id = "agent-thinking";
    const av = document.createElement("div");
    av.className = "turn-avatar";
    av.setAttribute("aria-hidden", "true");
    const img = document.createElement("img");
    img.src = AGENT_LOGO_URL;
    img.alt = "";
    img.width = 28;
    img.height = 28;
    av.appendChild(img);
    turn.appendChild(av);
    const bubble = document.createElement("div");
    bubble.className = "bubble assistant thinking";
    bubble.setAttribute("aria-label", "Agent is thinking");
    const dots = document.createElement("span");
    dots.className = "thinking-dots";
    dots.innerHTML = "<span></span><span></span><span></span>";
    bubble.appendChild(dots);
    turn.appendChild(bubble);
    log?.appendChild(turn);
    log.scrollTop = log.scrollHeight;
    return turn;
  }

  function hideThinking() {
    document.getElementById("agent-thinking")?.remove();
  }

  function userWantsWebConsensus(text) {
    return /do\s+research(?:\s+and|\s+on)?|research\s+(?:on|into|whether|and)|good\s+buy|worth\s+buying|should\s+i\s+buy|consensus|analyst|buy\s+or\s+sell|investment\s+thesis/i.test(
      text || ""
    );
  }

  async function sendChat() {
    const content = input?.value.trim();
    if (!content || !send) return;
    if (userWantsWebConsensus(content) && webResearch && !webResearch.checked) {
      webResearch.checked = true;
    }
    send.disabled = true;
    appendMsg("user", content);
    input.value = "";
    const llm = readActiveModel();
    const body = {
      symbol: sym,
      messages: history,
      context,
      web_research: webResearch?.checked,
      llm,
    };
    agentDbg(
      "terminal.js:research",
      "chat_send",
      {
        sym,
        provider: llm.provider,
        model: llm.model,
        web: Boolean(body.web_research),
        web_intent: userWantsWebConsensus(content),
      },
      "H4"
    );
    showThinking();
    try {
      const res = await fetch("/api/research/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      hideThinking();
      let reply = data.reply || data.error || "No response.";
      const meta = data.meta || {};
      if (meta.web_pass_used && meta.headline_count) {
        const trig = meta.web_pass_trigger === "intent" ? "research phrasing" : "consensus toggle";
        reply = `Sources: desk JSON + ${meta.headline_count} live headlines (${trig}).\n\n${reply}`;
      }
      appendMsg("assistant", reply);
    } catch (err) {
      hideThinking();
      appendMsg("assistant", `Chat failed: ${err}`);
    } finally {
      send.disabled = false;
      input?.focus();
    }
  }

  send?.addEventListener("click", sendChat);
  input?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChat();
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  initGlobalCommandBar();
  const page = document.body.dataset.page;
  if (page === "desk") initDesk();
  if (page === "screener") initScreener();
  if (page === "intel") initIntelPage();
  if (page === "research") initResearch();
});