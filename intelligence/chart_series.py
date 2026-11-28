"""Chart payloads from SQLite for Chart.js."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from intelligence.market_db import financial_series, ingest_meta, price_bars
from intelligence.market_ingest import ensure_symbol_data
from intelligence.symbols import tv_symbol_to_yf


def _ts_label(ms: int, intraday: bool) -> str:
    dt = datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
    if intraday:
        return dt.strftime("%m-%d %H:%M")
    return dt.strftime("%Y-%m-%d")


def _line_chart(labels: list[str], values: list[float], label: str, *, y_axis: str = "value") -> dict:
    return {
        "type": "line",
        "label": label,
        "labels": labels,
        "datasets": [
            {
                "label": label,
                "data": values,
                "tension": 0.15,
                "fill": False,
                "pointRadius": 2,
            }
        ],
        "y_axis": y_axis,
    }


def build_chart_bundle(symbol: str, *, force: bool = False) -> dict[str, Any]:
    sym = tv_symbol_to_yf(symbol).upper()
    try:
        ensure_symbol_data(sym, force=force)
    except Exception as exc:
        return {
            "ok": True,
            "symbol": sym,
            "has_intraday": False,
            "has_daily": False,
            "intraday_5m": None,
            "daily_5y": None,
            "annual": {},
            "messages": {"intraday": f"No session data ({exc}).", "daily": "No daily history."},
        }

    bars_5m = price_bars(sym, "5m")
    bars_1d = price_bars(sym, "1d")

    intraday = None
    if bars_5m:
        intraday = _line_chart(
            [_ts_label(b["ts"], True) for b in bars_5m],
            [b["close"] for b in bars_5m],
            f"{sym} · intraday (5m)",
            y_axis="price",
        )
    daily = None
    if bars_1d:
        daily = _line_chart(
            [_ts_label(b["ts"], False) for b in bars_1d],
            [b["close"] for b in bars_1d],
            f"{sym} · daily (5y)",
            y_axis="price",
        )

    annual_charts: dict[str, Any] = {}
    for metric, title in (
        ("revenue", "Revenue (annual)"),
        ("net_income", "Net income (annual)"),
        ("operating_income", "Operating income (annual)"),
        ("gross_margin_pct", "Gross margin % (annual)"),
        ("free_cash_flow", "Free cash flow (annual)"),
    ):
        pts = financial_series(sym, metric)
        if not pts:
            continue
        labels = [p["period_end"][:10] for p in pts]
        values = [p["value"] for p in pts]
        unit = pts[0].get("unit") or "usd"
        annual_charts[metric] = _line_chart(labels, values, title, y_axis=unit)

    messages: dict[str, str | None] = {}
    if not bars_5m:
        messages["intraday"] = "No intraday session bars for this symbol (market closed or unavailable)."
    if not bars_1d:
        messages["daily"] = "No daily price history stored."

    return {
        "ok": True,
        "symbol": sym,
        "has_intraday": bool(bars_5m),
        "has_daily": bool(bars_1d),
        "ingest": {
            "intraday_5m": ingest_meta(sym, "intraday_5m"),
            "financial_annual": ingest_meta(sym, "financial_annual"),
        },
        "intraday_5m": intraday,
        "daily_5y": daily,
        "annual": annual_charts,
        "messages": messages,
    }