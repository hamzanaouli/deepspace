#!/usr/bin/env python3
"""Regression tests for balanced value/quality scoring."""

import sys

from tradingview_screener import Query, col

from screener_logic import (
    SCAN_COLUMNS,
    NUMERIC_CLEAN,
    compute_sector_benchmarks,
    fetch_universe,
    score_row,
    ScreenParams,
)
import pandas as pd


def _row_for_symbol(symbol: str) -> pd.Series:
    _, df = (
        Query()
        .set_markets("america")
        .select(*SCAN_COLUMNS)
        .where(col("name") == symbol)
        .limit(1)
        .get_scanner_data()
    )
    if df.empty:
        raise RuntimeError(f"No row for {symbol}")
    seen: dict[str, int] = {}
    renamed: list[str] = []
    for c in df.columns:
        if c in seen:
            seen[c] += 1
            renamed.append(f"{c}__{seen[c]}")
        else:
            seen[c] = 0
            renamed.append(str(c))
    df.columns = renamed
    if "ticker__1" in df.columns:
        df["ticker_symbol"] = df["ticker"].fillna(df["ticker__1"])
    else:
        df["ticker_symbol"] = df.get("ticker")
    for c in NUMERIC_CLEAN:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "free_cash_flow_ttm" in df.columns and "market_cap_basic" in df.columns:
        df["fcf_yield_pct"] = (
            df["free_cash_flow_ttm"].clip(lower=0) / df["market_cap_basic"] * 100.0
        )
    return df.iloc[0]


def score_symbol(symbol: str) -> tuple[float, float, float]:
    universe, _ = fetch_universe(ScreenParams(min_market_cap=1e9, strict=False))
    row = _row_for_symbol(symbol)
    sector = str(row.get("sector"))
    bench = compute_sector_benchmarks(universe).get(sector, {})
    headline, value_s, quality_s, *_ = score_row(row, bench)
    return headline, value_s, quality_s


def main() -> int:
    errors: list[str] = []

    eqh_h, eqh_v, eqh_q = score_symbol("EQH")
    if eqh_h >= 90:
        errors.append(f"EQH headline {eqh_h} should be < 90")
    if eqh_q >= 94:
        errors.append(f"EQH quality {eqh_q} should be capped below 94")

    for sym in ("NVDA", "MU"):
        h, v, q = score_symbol(sym)
        if h < 35:
            errors.append(f"{sym} headline {h} should be >= 35")
        if q < 60:
            errors.append(f"{sym} quality {q} should be >= 60")
        print(f"{sym}: balanced={h} value={v} quality={q}")

    print(f"EQH: balanced={eqh_h} value={eqh_v} quality={eqh_q}")

    if errors:
        for e in errors:
            print("FAIL:", e)
        return 1
    print("OK: all score regression checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())