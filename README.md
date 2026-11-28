# DEEPSPACE TERMINAL

Local fundamental screener + intelligence desk at **http://127.0.0.1:8765** (companion to [deep.space](https://deep.space)).

**Repository:** [github.com/hamzanaouli/deepspace](https://github.com/hamzanaouli/deepspace)

## Start

```powershell
.\start.ps1
```

## Flow

1. **Screener** — auto-loads **top 500** US names by market cap (day % change, scores). Sector heatmap at top.
2. **Click a row** — opens **Intel** (framework categories, structured metrics, trends, Hyperliquid L2 for crypto).
3. **Research** — ChatGPT-style chat grounded on `company_intel` JSON (see `prompts/research_agent_system.md`).
4. **Desk** — Bloomberg-style 2×2 panels + TradingView chart.

Classic card UI removed — terminal only.

## Honesty
