"""Historical trends from yfinance financial statements."""

from __future__ import annotations

import math
from typing import Any

from intelligence.symbols import tv_symbol_to_yf as _tv_symbol_to_yf


def _cagr(series: list[float]) -> float | None:
    if len(series) < 2:
        return None
    clean = [x for x in series if x is not None and not math.isnan(x)]
    if len(clean) < 2 or clean[0] <= 0 or clean[-1] <= 0:
        return None
    years = len(clean) - 1
    return round(((clean[-1] / clean[0]) ** (1 / years) - 1) * 100, 2)


def _trend_dir(values: list[float]) -> str:
    clean = [v for v in values if v is not None]
    if len(clean) < 2:
        return "unknown"
    if clean[-1] > clean[0] * 1.03:
        return "improving"
    if clean[-1] < clean[0] * 0.97:
        return "deteriorating"
    return "stable"


def yfinance_trends(symbol: str) -> dict[str, Any]:
    sym = _tv_symbol_to_yf(symbol)
    try:
        from intelligence.market_db import financial_series
        from intelligence.market_ingest import ensure_symbol_data

        ensure_symbol_data(sym, force=False)
        charts: dict[str, list[float]] = {}
        labels: dict[str, list[str]] = {}
        for metric in ("revenue", "net_income", "operating_income", "gross_margin_pct", "free_cash_flow"):
            pts = financial_series(sym.upper(), metric)
            if pts:
                labels[metric] = [p["period_end"][:10] for p in pts]
                charts[metric] = [p["value"] for p in pts]
        if charts:
            revenue = charts.get("revenue", [])
            gross_margins = charts.get("gross_margin_pct", [])
            fcf_series = charts.get("free_cash_flow", [])
            return {
                "available": True,
                "symbol": sym,
                "revenue_cagr_3y": _cagr(revenue[-4:]) if len(revenue) >= 4 else _cagr(revenue),
                "revenue_cagr_5y": _cagr(revenue),
                "revenue_trend": _trend_dir(revenue),
                "margin_trend": _trend_dir(gross_margins),
                "fcf_trend": _trend_dir(fcf_series),
                "charts": charts,
                "chart_labels": labels,
                "source": "sqlite",
            }
    except Exception:
        pass
    try:
        import yfinance as yf
    except ImportError:
        return {"available": False}
    try:
        t = yf.Ticker(sym)
        fin = t.financials
        bs = t.balance_sheet
        cf = t.cashflow
        info = t.info or {}
    except Exception as exc:
        return {"available": False, "error": str(exc)}

    def row_years(df, row_name: str) -> list[float]:
        if df is None or df.empty or row_name not in df.index:
            return []
        cols = sorted(df.columns, reverse=True)[:5]
        out: list[float] = []
        for c in cols:
            try:
                v = float(df.loc[row_name, c])
                out.append(v)
            except Exception:
                continue
        return list(reversed(out))

    revenue = row_years(fin, "Total Revenue")
    if not revenue:
        revenue = row_years(fin, "Operating Revenue")
    net_income = row_years(fin, "Net Income")
    op_income = row_years(fin, "Operating Income")
    gross = row_years(fin, "Gross Profit")
    ocf = row_years(cf, "Operating Cash Flow") if cf is not None else []
    capex = row_years(cf, "Capital Expenditure") if cf is not None else []
    fcf_series = []
    if ocf and capex and len(ocf) == len(capex):
        fcf_series = [o - abs(c) for o, c in zip(ocf, capex)]

    gross_margins = []
    if gross and revenue and len(gross) == len(revenue):
        gross_margins = [g / r * 100 if r else None for g, r in zip(gross, revenue)]

    employees = info.get("fullTimeEmployees")
    rev_cagr_3 = _cagr(revenue[-4:]) if len(revenue) >= 4 else _cagr(revenue)
    rev_cagr_5 = _cagr(revenue)

    charts = {
        "revenue": revenue,
        "net_income": net_income,
        "operating_income": op_income,
        "gross_margin_pct": gross_margins,
        "free_cash_flow": fcf_series,
    }

    return {
        "available": True,
        "symbol": sym,
        "revenue_cagr_3y": rev_cagr_3,
        "revenue_cagr_5y": rev_cagr_5,
        "revenue_trend": _trend_dir(revenue),
        "margin_trend": _trend_dir(gross_margins),
        "fcf_trend": _trend_dir(fcf_series),
        "charts": charts,
        "employees": employees,
        "fiscal_year_end": info.get("lastFiscalYearEnd"),
    }