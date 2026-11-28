"""Ingest yfinance into SQLite with TTL."""

from __future__ import annotations

import time
from typing import Any

import pandas as pd

from intelligence.market_db import (
    financial_series,
    ingest_meta,
    price_bars,
    set_ingest_meta,
    upsert_financial_points,
    upsert_price_bars,
)
from intelligence.symbols import tv_symbol_to_yf

INTRADAY_TTL_SEC = 5 * 60
INTRADAY_1H_TTL_SEC = 15 * 60
ANNUAL_TTL_SEC = 24 * 60 * 60

FIN_METRICS = {
    "revenue": ("financials", "Total Revenue", "Operating Revenue"),
    "net_income": ("financials", "Net Income"),
    "operating_income": ("financials", "Operating Income"),
    "gross_profit": ("financials", "Gross Profit"),
    "operating_cash_flow": ("cashflow", "Operating Cash Flow"),
    "capital_expenditure": ("cashflow", "Capital Expenditure"),
}


def _needs_refresh(symbol: str, dataset: str, ttl: int) -> bool:
    last = ingest_meta(symbol, dataset)
    if last is None:
        return True
    return (time.time() - last) > ttl


def _df_row_series(df: pd.DataFrame | None, *row_names: str) -> list[tuple[str, float]]:
    if df is None or df.empty:
        return []
    row = None
    for name in row_names:
        if name in df.index:
            row = name
            break
    if not row:
        return []
    cols = sorted(df.columns, key=lambda c: pd.Timestamp(c))
    out: list[tuple[str, float]] = []
    for c in cols:
        try:
            v = float(df.loc[row, c])
        except (TypeError, ValueError):
            continue
        if pd.isna(v):
            continue
        pe = pd.Timestamp(c).strftime("%Y-%m-%d")
        out.append((pe, v))
    return out


def ingest_intraday(symbol: str, *, force: bool = False) -> dict[str, Any]:
    sym = tv_symbol_to_yf(symbol).upper()
    datasets = [
        ("intraday_5m", "5m", "5d", INTRADAY_TTL_SEC),
        ("intraday_1h", "1h", "60d", INTRADAY_1H_TTL_SEC),
        ("daily_1d", "1d", "5y", ANNUAL_TTL_SEC),
    ]
    try:
        import yfinance as yf
    except ImportError:
        return {"ok": False, "error": "yfinance not installed"}

    counts: dict[str, int] = {}
    for dataset, interval, period, ttl in datasets:
        if not force and not _needs_refresh(sym, dataset, ttl):
            counts[dataset] = len(price_bars(sym, interval))
            continue
        hist = yf.Ticker(sym).history(period=period, interval=interval, auto_adjust=True)
        if hist.empty:
            counts[dataset] = 0
            continue
        rows: list[dict] = []
        for ts, row in hist.iterrows():
            rows.append(
                {
                    "ts": int(pd.Timestamp(ts).timestamp() * 1000),
                    "open": float(row["Open"]),
                    "high": float(row["High"]),
                    "low": float(row["Low"]),
                    "close": float(row["Close"]),
                    "volume": float(row.get("Volume", 0) or 0),
                }
            )
        upsert_price_bars(sym, interval, rows, "yfinance")
        set_ingest_meta(sym, dataset, len(rows))
        counts[dataset] = len(rows)

    return {"ok": True, "symbol": sym, "counts": counts}


def ingest_financials(symbol: str, *, force: bool = False) -> dict[str, Any]:
    sym = tv_symbol_to_yf(symbol).upper()
    if not force and not _needs_refresh(sym, "financial_annual", ANNUAL_TTL_SEC):
        return {"ok": True, "symbol": sym, "cached": True}

    try:
        import yfinance as yf
    except ImportError:
        return {"ok": False, "error": "yfinance not installed"}

    t = yf.Ticker(sym)
    fin, cf = t.financials, t.cashflow
    ingested = 0
    for metric, spec in FIN_METRICS.items():
        sheet_name = spec[0]
        df = fin if sheet_name == "financials" else cf
        rows = spec[1:]
        points = _df_row_series(df, *rows)
        if points:
            ingested += upsert_financial_points(sym, metric, points)
    # Derived: gross margin %, FCF
    gp = {p["period_end"]: p["value"] for p in financial_series(sym, "gross_profit")}
    margin_pts: list[tuple[str, float]] = []
    for p in financial_series(sym, "revenue"):
        pe, rv = p["period_end"], p["value"]
        g = gp.get(pe)
        if g is not None and rv:
            margin_pts.append((pe, round(g / rv * 100, 3)))
    if margin_pts:
        upsert_financial_points(sym, "gross_margin_pct", margin_pts, unit="percent")

    ocf = {p["period_end"]: p["value"] for p in financial_series(sym, "operating_cash_flow")}
    capex = {p["period_end"]: p["value"] for p in financial_series(sym, "capital_expenditure")}
    fcf_pts: list[tuple[str, float]] = []
    for pe in sorted(set(ocf) & set(capex)):
        fcf_pts.append((pe, ocf[pe] - abs(capex[pe])))
    if fcf_pts:
        upsert_financial_points(sym, "free_cash_flow", fcf_pts)

    set_ingest_meta(sym, "financial_annual", ingested)
    return {"ok": True, "symbol": sym, "points": ingested}


def ensure_symbol_data(symbol: str, *, force: bool = False) -> None:
    ingest_intraday(symbol, force=force)
    ingest_financials(symbol, force=force)