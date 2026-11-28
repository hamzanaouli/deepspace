#!/usr/bin/env python3
"""
Screen all US stocks matching your criteria in one TradingView scanner query.

SETUP
    pip install tradingview-screener pandas

RUN
    python screener_all_stocks.py
"""

import sys
import pandas as pd
from tradingview_screener import Query, col

# =============================================================================
# CONFIG - edit this section
# =============================================================================

# Market / country screener ("america" = US exchanges: NYSE, NASDAQ, AMEX)
MARKET = "america"

# Max rows to pull in one scan (increase if your filters match > 5000 stocks)
MAX_RESULTS = 5000

# Filter thresholds (TradingView scanner fields)
# Note: TradingView percent fields use whole numbers (e.g., 5.0 = 5%, 10.0 = 10%)
MIN_PE = 0.0             # > 0 (positive earnings)
MAX_PE = 15.0            # <= 15 (low P/E)
MIN_NET_MARGIN = 5.0     # > 5% net profit margin
MAX_DEBT_TO_EQUITY = 30.0  # <= 30% (0.30x) debt-to-equity
MIN_CURRENT_RATIO = 1.5  # >= 1.5 current ratio
MIN_ROE = 10.0           # > 10% return on equity
MIN_MARKET_CAP = 2e9     # >= $2B market cap

# Optional: restrict to specific sectors, e.g. ["Technology", "Health Technology"]
SECTORS = None

SORT_BY = "price_earnings_ttm"
SORT_ASCENDING = True
OUTPUT_CSV = "screener_results.csv"

# =============================================================================
# END CONFIG
# =============================================================================

COLUMNS = [
    "name",
    "description",
    "sector",
    "close",
    "market_cap_basic",
    "price_earnings_ttm",
    "price_book_fq",
    "net_margin",
    "return_on_equity",
    "debt_to_equity",
    "current_ratio",
    "total_revenue_yoy_growth_ttm",
    "free_cash_flow_ttm",
]


def build_query() -> Query:
    conditions = [
        col("price_earnings_ttm") > MIN_PE,
        col("price_earnings_ttm") <= MAX_PE,
        col("net_margin") > MIN_NET_MARGIN,
        col("debt_to_equity") <= MAX_DEBT_TO_EQUITY,
        col("current_ratio") >= MIN_CURRENT_RATIO,
        col("return_on_equity") > MIN_ROE,
        col("market_cap_basic") >= MIN_MARKET_CAP,
    ]

    if SECTORS:
        conditions.append(col("sector").isin(SECTORS))

    return (
        Query()
        .set_markets(MARKET)
        .select(*COLUMNS)
        .where(*conditions)
        .order_by(SORT_BY, ascending=SORT_ASCENDING)
        .limit(MAX_RESULTS)
    )


def main():
    total_matched, df = build_query().get_scanner_data()

    if df.empty:
        print("No stocks matched all filters across the market.")
        return

    print(f"Found {total_matched} matching stocks (showing {len(df)}):\n")

    show = df.copy()
    if "market_cap_basic" in show:
        show["market_cap_basic"] = show["market_cap_basic"].apply(
            lambda v: f"{v / 1e9:.2f}B" if pd.notna(v) else "n/a"
        )
    if "free_cash_flow_ttm" in show:
        show["free_cash_flow_ttm"] = show["free_cash_flow_ttm"].apply(
            lambda v: f"{v / 1e9:.2f}B" if pd.notna(v) else "n/a"
        )
    for pct_col in ("net_margin", "return_on_equity", "total_revenue_yoy_growth_ttm"):
        if pct_col in show:
            show[pct_col] = show[pct_col].apply(
                lambda v: f"{v:.1f}%" if pd.notna(v) else "n/a"
            )

    pd.set_option("display.width", 260)
    pd.set_option("display.max_columns", None)
    pd.set_option("display.max_rows", 300)

    print(show.round(2).to_string(index=False))

    df.to_csv(OUTPUT_CSV, index=False)
    print(f"\nSaved {len(df)} rows to {OUTPUT_CSV}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped.")