"""Batch sparkline fetch (yfinance 1y daily closes)."""

from __future__ import annotations

from intelligence.symbols import tv_symbol_to_yf as _tv_symbol_to_yf


def sparklines_for_symbols(symbols: list[str]) -> dict[str, list[float]]:
    try:
        import yfinance as yf
    except ImportError:
        return {}

    out: dict[str, list[float]] = {}
    for raw in symbols[:32]:
        sym = _tv_symbol_to_yf(raw)
        if not sym:
            continue
        try:
            hist = yf.Ticker(sym).history(period="6mo", interval="1d")
            if hist.empty:
                continue
            closes = [round(float(x), 2) for x in hist["Close"].tolist()[-40:]]
            if closes:
                out[sym.upper()] = closes
        except Exception:
            continue
    return out