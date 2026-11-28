# DeepSpace local terminal — what is real (v1)

This repo is the **local equity screener + Bloomberg-style desk** companion to [deep.space](https://deep.space) (DeepSpace SDK). It is **not** the Cloudflare Workers SDK app; it runs as **Python/Flask on port 8765**.

## Working today

- Full-universe scan via **TradingView scanner** (same as classic screener)
- Balanced **value + quality** scoring, sector filter, JSON-safe API
- **TradingView Advanced Chart** embed on Desk (live price charts when symbol resolves)
- **yfinance** supplement for company summary, employees, 1y sparkline on intel API
- Category **briefs** derived from scanner metrics (rule-based, not full 15-category XBRL pipeline)
- Research chat with **OpenAI when configured**; otherwise offline executive brief

## Not finished (honest)

- **15-category framework** with per-metric provenance objects — partial (12 sections, heuristic scores)
- **All stocks** in desk widgets until you **Run scan** on Screener (watchlist/heatmap use cached scan)
- Desk watchlist sparklines now use **yfinance** when available (not synthetic curves)
- **deep.space** SDK deploy (`.app.space`) — future; this folder is the research/screener backend + UI shell

## Run

```powershell
.\start.ps1
```

Then open **http://127.0.0.1:8765** — run **Screener → Run scan** before expecting a full desk.