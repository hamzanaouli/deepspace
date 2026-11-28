"""Value investing screener: TradingView data, sector benchmarks, checklist scoring."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from tradingview_screener import Query, col

from buy_signal import buy_potential

MARKET = "america"

FINANCIAL_SECTORS = frozenset({"Finance", "Health Services"})
TECH_GROWTH_SECTORS = frozenset({"Technology Services", "Electronic Technology"})

VALUE_CHECK_IDS = frozenset(
    {
        "pe_vs_sector",
        "pe_trap",
        "fwd_pe",
        "peg",
        "ev_ebitda_sector",
        "ev_ebitda_abs",
        "pb",
        "fcf_yield",
        "p_fcf",
    }
)

QUALITY_CHECK_IDS = frozenset(
    {
        "de",
        "nd_ebitda",
        "current_ratio",
        "quick_ratio",
        "payout",
        "roe",
        "roic",
        "gross_margin",
        "op_margin",
        "rev_growth",
        "short_interest",
        "altman_z",
        "piotroski",
        "cash_earnings",
        "share_dilution",
    }
)

# Distress-only subset — used for score caps and strict quality fails
QUALITY_GATE_IDS = frozenset({"altman_z", "piotroski", "cash_earnings", "share_dilution"})

SCAN_COLUMNS = [
    "ticker",
    "name",
    "description",
    "sector",
    "industry",
    "close",
    "change",
    "change_abs",
    "market_cap_basic",
    "price_earnings_ttm",
    "price_earnings_fwd",
    "price_earnings_to_growth_ratio",
    "price_earnings_growth_ttm",
    "price_book_fq",
    "enterprise_value_ebitda_ttm",
    "debt_to_equity",
    "current_ratio",
    "quick_ratio",
    "return_on_equity",
    "return_on_invested_capital_fq",
    "free_cash_flow_ttm",
    "price_free_cash_flow_ttm",
    "total_debt_to_ebitda_fq",
    "net_margin",
    "gross_margin",
    "operating_margin",
    "total_revenue_yoy_growth_ttm",
    "earnings_per_share_diluted_yoy_growth_ttm",
    "dividends_yield_current",
    "payout_ratio",
    "earnings_yield",
    "short_percent_of_shares_outstanding",
    "altman_z_score_ttm",
    "piotroski_f_score_ttm",
    "net_income_ttm",
    "operating_cash_flow_ttm",
    "earnings_per_share_diluted_yoy_growth_fy",
    "share_buyback_ratio",
]

NUMERIC_CLEAN = [
    "close",
    "change",
    "change_abs",
    "market_cap_basic",
    "price_earnings_ttm",
    "price_earnings_fwd",
    "price_earnings_to_growth_ratio",
    "price_book_fq",
    "enterprise_value_ebitda_ttm",
    "debt_to_equity",
    "current_ratio",
    "quick_ratio",
    "return_on_equity",
    "return_on_invested_capital_fq",
    "free_cash_flow_ttm",
    "price_free_cash_flow_ttm",
    "total_debt_to_ebitda_fq",
    "net_margin",
    "gross_margin",
    "operating_margin",
    "total_revenue_yoy_growth_ttm",
    "earnings_per_share_diluted_yoy_growth_ttm",
    "dividends_yield_current",
    "payout_ratio",
    "earnings_yield",
    "short_percent_of_shares_outstanding",
    "altman_z_score_ttm",
    "piotroski_f_score_ttm",
    "net_income_ttm",
    "operating_cash_flow_ttm",
    "earnings_per_share_diluted_yoy_growth_fy",
    "share_buyback_ratio",
    "price_earnings_growth_ttm",
]


def _effective_peg(row: pd.Series, pe: float | None) -> float | None:
    """TradingView PEG when available; else PE / EPS YoY % (not price_earnings_growth_ttm)."""
    peg = _safe_float(row.get("price_earnings_to_growth_ratio"))
    if peg is not None and peg > 0:
        return peg
    eps_growth = _safe_float(row.get("earnings_per_share_diluted_yoy_growth_ttm"))
    if pe is not None and eps_growth is not None and eps_growth > 3:
        return pe / eps_growth
    return None


def _weighted_subscore(checks: list[CheckResult], check_ids: frozenset[str]) -> float:
    scorable = [c for c in checks if c.id in check_ids and c.status != "na"]
    if not scorable:
        return 0.0
    weights = {"pass": 1.0, "warn": 0.55, "fail": 0.0}
    return sum(weights[c.status] for c in scorable) / len(scorable) * 100.0


def _adjust_value_check_status(
    check_id: str,
    status: str,
    sector: str,
    rev_g: float | None,
    peg: float | None,
) -> str:
    """Growth sectors: expensive vs peers is warn unless growth story breaks."""
    if status != "fail" or sector not in TECH_GROWTH_SECTORS:
        return status
    if check_id not in ("pe_vs_sector", "ev_ebitda_sector", "ev_ebitda_abs"):
        return status
    if rev_g is not None and rev_g <= 0:
        return "fail"
    if peg is not None and peg > 2.0:
        return "fail"
    return "warn"


def _finalize_quality_score(raw: float, checks: list[CheckResult]) -> float:
    """Cap quality score when distress data is weak or missing (insurers, etc.)."""
    quality = [c for c in checks if c.id in QUALITY_GATE_IDS]
    if not quality:
        return round(raw, 1)

    fails = sum(1 for c in quality if c.status == "fail")
    warns = sum(1 for c in quality if c.status == "warn")
    missing = sum(1 for c in quality if c.status == "na")
    cap = 100.0

    if fails:
        cap = min(cap, 72.0)
    if fails >= 2:
        cap = min(cap, 65.0)
    if warns >= 2:
        cap = min(cap, 85.0)
    if missing >= 2:
        cap = min(cap, 88.0)
    if missing >= 4:
        cap = min(cap, 82.0)

    all_pass = all(c.status == "pass" for c in quality)
    if not all_pass:
        cap = min(cap, 94.0)

    return round(min(raw, cap), 1)


@dataclass
class ScreenParams:
    min_market_cap: float = 2e9
    min_score: float = 72.0
    strict: bool = True
    max_results: int = 5000
    sector: str | None = None


@dataclass
class CheckResult:
    id: str
    category: str
    label: str
    status: str  # pass | warn | fail | na
    detail: str
    benchmark: str = ""


def _safe_float(v: Any) -> float | None:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return x


def _discount_vs_median(value: Any, median: Any) -> float | None:
    v, m = _safe_float(value), _safe_float(median)
    if v is None or m is None or m == 0:
        return None
    return round((1 - v / m) * 100, 1)


def sanitize_for_json(obj: Any) -> Any:
    """Replace NaN/Inf so responses are valid JSON for browsers (JSON.parse)."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, (np.floating, np.integer, np.bool_)):
        if isinstance(obj, np.floating):
            obj = float(obj)
        elif isinstance(obj, np.integer):
            obj = int(obj)
        else:
            obj = bool(obj)
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, (str, int, bool)):
        return obj
    try:
        if pd.isna(obj):
            return None
    except (TypeError, ValueError):
        pass
    try:
        f = float(obj)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return str(obj)


def _median(series: pd.Series) -> float | None:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return None
    return float(s.median())


def list_sectors(min_market_cap: float = 1e9, max_results: int = 5000) -> list[str]:
    _, df = (
        Query()
        .set_markets(MARKET)
        .select("sector")
        .where(
            col("typespecs").has("common"),
            col("market_cap_basic") >= min_market_cap,
            col("price_earnings_ttm") > 0,
        )
        .limit(max_results)
        .get_scanner_data()
    )
    if df.empty:
        return []
    sector_idx = next((i for i, c in enumerate(df.columns) if c == "sector"), None)
    if sector_idx is None:
        return []
    series = df.iloc[:, sector_idx]
    return sorted(series.dropna().astype(str).str.strip().unique().tolist())


def fetch_universe(params: ScreenParams) -> tuple[pd.DataFrame, int]:
    conditions = [
        col("typespecs").has("common"),
        col("market_cap_basic") >= params.min_market_cap,
        col("price_earnings_ttm") > 0,
    ]
    if params.sector:
        conditions.append(col("sector") == params.sector)
    total, df = (
        Query()
        .set_markets(MARKET)
        .select(*SCAN_COLUMNS)
        .where(*conditions)
        .order_by("market_cap_basic", ascending=False)
        .limit(params.max_results)
        .get_scanner_data()
    )
    if df.empty:
        return df, total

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
    elif "ticker" in df.columns:
        df["ticker_symbol"] = df["ticker"]
    else:
        df["ticker_symbol"] = df.get("name", pd.Series(dtype=str))

    for c in NUMERIC_CLEAN:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    df["fcf_yield_pct"] = np.where(
        (df["free_cash_flow_ttm"] > 0) & (df["market_cap_basic"] > 0),
        df["free_cash_flow_ttm"] / df["market_cap_basic"] * 100.0,
        np.nan,
    )

    df = df[~df["sector"].isna() & (df["sector"].astype(str).str.len() > 0)]
    df = df[~df["description"].fillna("").str.contains("Preferred Stock", case=False, na=False)]
    df = df[~df["description"].fillna("").str.contains("Depositary Shares", case=False, na=False)]

    return df, total


def compute_sector_benchmarks(df: pd.DataFrame) -> dict[str, dict[str, float | None]]:
    metrics = [
        "price_earnings_ttm",
        "price_earnings_fwd",
        "price_earnings_to_growth_ratio",
        "price_book_fq",
        "enterprise_value_ebitda_ttm",
        "debt_to_equity",
        "current_ratio",
        "quick_ratio",
        "return_on_equity",
        "return_on_invested_capital_fq",
        "fcf_yield_pct",
        "price_free_cash_flow_ttm",
        "total_debt_to_ebitda_fq",
        "gross_margin",
        "operating_margin",
        "total_revenue_yoy_growth_ttm",
    ]
    out: dict[str, dict[str, float | None]] = {}
    for sector, grp in df.groupby("sector"):
        out[str(sector)] = {m: _median(grp[m]) for m in metrics if m in grp.columns}
    return out


def sector_leaders(df: pd.DataFrame, n: int = 3) -> dict[str, list[dict[str, Any]]]:
    leaders: dict[str, list[dict[str, Any]]] = {}
    for sector, grp in df.groupby("sector"):
        top = grp.nlargest(n, "market_cap_basic")
        rows = []
        for _, r in top.iterrows():
            rows.append(
                {
                    "name": r.get("name"),
                    "ticker": r.get("ticker_symbol") or r.get("ticker"),
                    "market_cap_basic": _safe_float(r.get("market_cap_basic")),
                    "price_earnings_ttm": _safe_float(r.get("price_earnings_ttm")),
                    "enterprise_value_ebitda_ttm": _safe_float(
                        r.get("enterprise_value_ebitda_ttm")
                    ),
                    "return_on_equity": _safe_float(r.get("return_on_equity")),
                }
            )
        leaders[str(sector)] = rows
    return leaders


def _vs_sector(
    value: float | None, sector_med: float | None, lower_is_better: bool
) -> tuple[str, str]:
    if value is None or sector_med is None or sector_med <= 0:
        return "na", "sector median unavailable"
    ratio = value / sector_med
    if lower_is_better:
        if ratio <= 0.85:
            return "pass", f"{ratio:.2f}x sector median ({sector_med:.2g})"
        if ratio <= 1.05:
            return "warn", f"{ratio:.2f}x sector median ({sector_med:.2g})"
        return "fail", f"{ratio:.2f}x sector median ({sector_med:.2g})"
    if ratio >= 1.15:
        return "pass", f"{ratio:.2f}x sector median ({sector_med:.2g})"
    if ratio >= 0.95:
        return "warn", f"{ratio:.2f}x sector median ({sector_med:.2g})"
    return "fail", f"{ratio:.2f}x sector median ({sector_med:.2g})"


def score_row(
    row: pd.Series, bench: dict[str, float | None]
) -> tuple[float, float, float, list[CheckResult], list[str], list[str]]:
    checks: list[CheckResult] = []
    value_red_flags: list[str] = []
    quality_red_flags: list[str] = []

    pe = _safe_float(row.get("price_earnings_ttm"))
    fwd_pe = _safe_float(row.get("price_earnings_fwd"))
    peg = _effective_peg(row, pe)
    pb = _safe_float(row.get("price_book_fq"))
    ev_ebitda = _safe_float(row.get("enterprise_value_ebitda_ttm"))
    de = _safe_float(row.get("debt_to_equity"))
    cr = _safe_float(row.get("current_ratio"))
    qr = _safe_float(row.get("quick_ratio"))
    roe = _safe_float(row.get("return_on_equity"))
    roic = _safe_float(row.get("return_on_invested_capital_fq"))
    fcf_y = _safe_float(row.get("fcf_yield_pct"))
    p_fcf = _safe_float(row.get("price_free_cash_flow_ttm"))
    nd_ebitda = _safe_float(row.get("total_debt_to_ebitda_fq"))
    rev_g = _safe_float(row.get("total_revenue_yoy_growth_ttm"))
    eps_g = _safe_float(row.get("earnings_per_share_diluted_yoy_growth_ttm"))
    gm = _safe_float(row.get("gross_margin"))
    om = _safe_float(row.get("operating_margin"))
    payout = _safe_float(row.get("payout_ratio"))
    short_pct = _safe_float(row.get("short_percent_of_shares_outstanding"))
    sector = str(row.get("sector", ""))

    # --- Valuation (value score) ---
    st, detail = _vs_sector(pe, bench.get("price_earnings_ttm"), lower_is_better=True)
    st = _adjust_value_check_status("pe_vs_sector", st, sector, rev_g, peg)
    checks.append(
        CheckResult(
            "pe_vs_sector",
            "Valuation",
            "Share price vs earnings (compared to sector)",
            st,
            detail.replace("P/E", "earnings multiple").replace("sector median", "typical company in sector"),
        )
    )

    if pe is not None and pe < 5:
        value_red_flags.append("P/E below 5 — possible earnings collapse / value trap")
        quality_red_flags.append("P/E below 5 — possible earnings collapse / value trap")
        checks.append(
            CheckResult("pe_trap", "Valuation", "P/E not artificially low", "fail", f"P/E = {pe:.1f}")
        )
    else:
        checks.append(
            CheckResult(
                "pe_trap",
                "Valuation",
                "P/E not artificially low",
                "pass" if pe and pe >= 5 else "na",
                f"P/E = {pe:.1f}" if pe else "n/a",
            )
        )

    if fwd_pe and pe:
        st = "pass" if fwd_pe < pe else "warn" if fwd_pe <= pe * 1.05 else "fail"
        checks.append(
            CheckResult(
                "fwd_pe",
                "Valuation",
                "Forward earnings multiple below trailing (growth expected)",
                st,
                f"Forward {fwd_pe:.1f}× vs trailing {pe:.1f}× earnings",
            )
        )
    else:
        checks.append(
            CheckResult(
                "fwd_pe",
                "Valuation",
                "Forward earnings multiple below trailing (growth expected)",
                "warn",
                "Forward earnings forecast missing — cannot confirm growth",
            )
        )

    if peg is not None and peg > 0:
        st = "pass" if peg <= 1.0 else "warn" if peg <= 1.5 else "fail"
        if sector in TECH_GROWTH_SECTORS and peg <= 2.0 and st == "fail":
            st = "warn"
        checks.append(
            CheckResult(
                "peg",
                "Valuation",
                "Low price supported by earnings growth (PEG ≤ 1.5)",
                st,
                f"PEG = {peg:.2f}",
            )
        )
    else:
        checks.append(
            CheckResult(
                "peg",
                "Valuation",
                "Low price supported by earnings growth (PEG ≤ 1.5)",
                "warn",
                "PEG not reported — cannot verify growth justifies valuation",
            )
        )

    st, detail = _vs_sector(ev_ebitda, bench.get("enterprise_value_ebitda_ttm"), lower_is_better=True)
    st = _adjust_value_check_status("ev_ebitda_sector", st, sector, rev_g, peg)
    if st == "na":
        if ev_ebitda is None and sector in FINANCIAL_SECTORS:
            st, detail = (
                "warn",
                "EV/EBITDA not reported (common for insurers/banks) — debt may not show in P/E alone",
            )
        elif ev_ebitda is None:
            st, detail = (
                "warn",
                "EV/EBITDA not reported — cannot confirm cheapness after debt",
            )
    checks.append(
        CheckResult(
            "ev_ebitda_sector",
            "Valuation",
            "Enterprise value vs cash earnings vs sector",
            st,
            detail,
        )
    )
    if ev_ebitda is not None:
        st2 = "pass" if ev_ebitda <= 8 else "warn" if ev_ebitda <= 12 else "fail"
        st2 = _adjust_value_check_status("ev_ebitda_abs", st2, sector, rev_g, peg)
        checks.append(
            CheckResult("ev_ebitda_abs", "Valuation", "EV/EBITDA ≤ 8x", st2, f"EV/EBITDA = {ev_ebitda:.1f}x")
        )

    if pb is not None and sector not in ("Technology Services", "Electronic Technology"):
        st = "pass" if pb < 1.0 else "warn" if pb < 2.0 else "fail"
        checks.append(CheckResult("pb", "Valuation", "P/B < 1.0 (sector-relevant)", st, f"P/B = {pb:.2f}"))
    elif pb is not None:
        st = "warn" if pb < 5 else "fail"
        checks.append(
            CheckResult(
                "pb",
                "Valuation",
                "P/B (tech: informational)",
                st,
                f"P/B = {pb:.2f} — high P/B normal for software/tech",
            )
        )

    # --- Balance sheet ---
    if de is not None:
        st = "pass" if de <= 1.0 else "warn" if de <= 1.5 else "fail"
        checks.append(CheckResult("de", "Balance Sheet", "Debt/Equity ≤ 1.0", st, f"D/E = {de:.2f}"))
        if de > 2.5:
            quality_red_flags.append("Debt/Equity above 2.5 — leverage risk")
    else:
        checks.append(CheckResult("de", "Balance Sheet", "Debt/Equity ≤ 1.0", "na", "n/a"))

    if nd_ebitda is not None:
        st = "pass" if nd_ebitda < 2.0 else "warn" if nd_ebitda < 3.0 else "fail"
        checks.append(
            CheckResult(
                "nd_ebitda",
                "Balance Sheet",
                "Net debt / EBITDA < 2.0x",
                st,
                f"Ratio = {nd_ebitda:.2f}x",
            )
        )

    if cr is not None:
        st = "pass" if cr >= 1.5 else "warn" if cr >= 1.0 else "fail"
        checks.append(CheckResult("current_ratio", "Balance Sheet", "Current ratio ≥ 1.5", st, f"CR = {cr:.2f}"))
    if qr is not None:
        st = "pass" if qr >= 1.0 else "warn" if qr >= 0.8 else "fail"
        checks.append(CheckResult("quick_ratio", "Balance Sheet", "Quick ratio ≥ 1.0", st, f"QR = {qr:.2f}"))

    # --- Cash flow ---
    if fcf_y is not None:
        st = "pass" if fcf_y >= 8 else "warn" if fcf_y >= 5 else "fail"
        checks.append(
            CheckResult("fcf_yield", "Cash Flow", "FCF yield ≥ 8%", st, f"FCF yield = {fcf_y:.1f}%")
        )
    else:
        checks.append(CheckResult("fcf_yield", "Cash Flow", "FCF yield ≥ 8%", "fail", "Negative or missing FCF"))

    if p_fcf is not None and p_fcf > 0:
        st = "pass" if p_fcf <= 12 else "warn" if p_fcf <= 18 else "fail"
        checks.append(CheckResult("p_fcf", "Cash Flow", "P/FCF ≤ 12x", st, f"P/FCF = {p_fcf:.1f}x"))
    else:
        checks.append(CheckResult("p_fcf", "Cash Flow", "P/FCF ≤ 12x", "na", "n/a"))

    fcf_amt = _safe_float(row.get("free_cash_flow_ttm"))
    if fcf_amt is not None and fcf_amt < 0:
        quality_red_flags.append("Negative free cash flow")

    if payout is not None:
        st = "pass" if payout < 60 else "warn" if payout < 80 else "fail"
        checks.append(
            CheckResult("payout", "Cash Flow", "Dividend payout < 60%", st, f"Payout = {payout:.0f}%")
        )

    # --- Profitability ---
    if roe is not None:
        st = "pass" if roe >= 15 else "warn" if roe >= 10 else "fail"
        checks.append(CheckResult("roe", "Efficiency", "ROE ≥ 15%", st, f"ROE = {roe:.1f}%"))
    if roic is not None:
        st = "pass" if roic >= 10 else "warn" if roic >= 7 else "fail"
        checks.append(CheckResult("roic", "Efficiency", "ROIC ≥ 10%", st, f"ROIC = {roic:.1f}%"))

    if gm is not None:
        st = "pass" if gm >= 40 else "warn" if gm >= 25 else "fail"
        checks.append(CheckResult("gross_margin", "Efficiency", "Gross margin ≥ 40%", st, f"GM = {gm:.1f}%"))

    if om is not None and om > 0:
        st = "pass" if om >= 15 else "warn" if om >= 8 else "fail"
        checks.append(
            CheckResult("op_margin", "Efficiency", "Operating margin healthy", st, f"Op margin = {om:.1f}%")
        )

    # --- Growth ---
    if rev_g is not None:
        st = "pass" if rev_g > 0 else "fail"
        checks.append(
            CheckResult("rev_growth", "Growth", "Revenue YoY growth > 0%", st, f"Revenue YoY = {rev_g:.1f}%")
        )
    if eps_g is not None and eps_g < -25 and pe is not None and pe < 8:
        value_red_flags.append("EPS collapsing while P/E looks cheap")
        quality_red_flags.append("EPS collapsing while P/E looks cheap")

    # --- Sentiment ---
    if short_pct is not None:
        st = "pass" if short_pct < 8 else "warn" if short_pct < 15 else "fail"
        checks.append(
            CheckResult("short_interest", "Sentiment", "Short interest < 8% of float", st, f"Short = {short_pct:.1f}%")
        )
    else:
        checks.append(
            CheckResult("short_interest", "Sentiment", "Short interest < 8% of float", "na", "Not reported on scan")
        )

    # --- Business quality (distress, cash quality, dilution) ---
    altman = _safe_float(row.get("altman_z_score_ttm"))
    piotroski = _safe_float(row.get("piotroski_f_score_ttm"))
    net_income = _safe_float(row.get("net_income_ttm"))
    ocf = _safe_float(row.get("operating_cash_flow_ttm"))
    fcf = _safe_float(row.get("free_cash_flow_ttm"))
    buyback = _safe_float(row.get("share_buyback_ratio"))
    eps_g_yoy_fy = _safe_float(row.get("earnings_per_share_diluted_yoy_growth_fy"))

    if altman is not None:
        if altman >= 2.99:
            st = "pass"
        elif altman >= 1.81:
            st = "warn"
        else:
            st = "fail"
            quality_red_flags.append(f"Altman Z-Score {altman:.2f} — elevated bankruptcy risk")
        checks.append(
            CheckResult(
                "altman_z",
                "Quality",
                "Altman Z-Score (financial distress)",
                st,
                f"Z = {altman:.2f} (above 2.99 is safe; below 1.81 is distress)",
            )
        )
    elif sector in FINANCIAL_SECTORS:
        checks.append(
            CheckResult(
                "altman_z",
                "Quality",
                "Altman Z-Score (financial distress)",
                "warn",
                "Not reported for this financial/insurance company type",
            )
        )
    else:
        checks.append(
            CheckResult(
                "altman_z",
                "Quality",
                "Altman Z-Score (financial distress)",
                "warn",
                "Distress score not reported",
            )
        )

    if piotroski is not None:
        p = int(round(piotroski))
        if p >= 7:
            st = "pass"
        elif p >= 6:
            st = "warn"
        else:
            st = "fail"
            quality_red_flags.append(f"Piotroski F-Score {p} — fundamentals deteriorating")
        checks.append(
            CheckResult(
                "piotroski",
                "Quality",
                "Piotroski F-Score ≥ 6 (balance sheet trends)",
                st,
                f"F-Score = {p} of 9",
            )
        )
    elif sector in FINANCIAL_SECTORS:
        checks.append(
            CheckResult(
                "piotroski",
                "Quality",
                "Piotroski F-Score ≥ 6 (balance sheet trends)",
                "warn",
                "F-Score not meaningful for many banks/insurers",
            )
        )
    else:
        checks.append(
            CheckResult(
                "piotroski",
                "Quality",
                "Piotroski F-Score ≥ 6 (balance sheet trends)",
                "warn",
                "F-Score not reported",
            )
        )

    cash_metric = None
    cash_label = ""
    if net_income is not None and net_income > 0:
        if ocf is not None:
            cash_metric = ocf / net_income
            cash_label = f"Operating cash ÷ net income = {cash_metric:.2f}×"
        elif fcf is not None:
            cash_metric = fcf / net_income
            cash_label = f"Free cash ÷ net income = {cash_metric:.2f}× (operating cash not reported)"

    if cash_metric is not None:
        if cash_metric >= 1.0 and ocf is not None:
            st = "pass"
        elif cash_metric >= 1.0:
            st = "warn"
        elif cash_metric >= 0.85:
            st = "warn"
        else:
            st = "fail"
            quality_red_flags.append("Cash earnings below reported profit — possible aggressive accounting")
        checks.append(
            CheckResult(
                "cash_earnings",
                "Quality",
                "Real cash earnings vs reported profit (ratio ≥ 1.0)",
                st,
                cash_label,
            )
        )
    else:
        checks.append(
            CheckResult(
                "cash_earnings",
                "Quality",
                "Real cash earnings vs reported profit (ratio ≥ 1.0)",
                "warn",
                "Cannot compare cash flow to net income",
            )
        )

    if buyback is not None and buyback != 0:
        st = "pass" if buyback > 0 else "fail"
        if buyback < 0:
            quality_red_flags.append("Share count increasing — diluting shareholders")
        checks.append(
            CheckResult(
                "share_dilution",
                "Quality",
                "No shareholder dilution (buybacks or flat share count)",
                st,
                f"Share buyback ratio = {buyback:.2f}%",
            )
        )
    elif eps_g_yoy_fy is not None:
        if abs(eps_g_yoy_fy) > 120:
            st = "warn"
            detail = f"EPS YoY = {eps_g_yoy_fy:.1f}% (distorted year — verify share count manually)"
        elif eps_g_yoy_fy >= 0:
            st = "pass"
            detail = f"Earnings per share change (YoY) = {eps_g_yoy_fy:.1f}%"
        elif eps_g_yoy_fy >= -5:
            st = "warn"
            detail = f"Earnings per share change (YoY) = {eps_g_yoy_fy:.1f}%"
        else:
            st = "fail"
            quality_red_flags.append("Earnings per share fell sharply — possible dilution or profit drop")
            detail = f"Earnings per share change (YoY) = {eps_g_yoy_fy:.1f}%"
        checks.append(
            CheckResult(
                "share_dilution",
                "Quality",
                "No shareholder dilution (buybacks or flat share count)",
                st,
                detail,
            )
        )
    else:
        checks.append(
            CheckResult(
                "share_dilution",
                "Quality",
                "No shareholder dilution (buybacks or flat share count)",
                "warn",
                "Share-count trend not reported",
            )
        )

    value_raw = _weighted_subscore(checks, VALUE_CHECK_IDS)
    quality_raw = _weighted_subscore(checks, QUALITY_CHECK_IDS)
    value_score = round(value_raw, 1)
    quality_score = _finalize_quality_score(quality_raw, checks)
    headline = round(0.5 * value_score + 0.5 * quality_score, 1)
    return headline, value_score, quality_score, checks, value_red_flags, quality_red_flags


def _stock_record(row: pd.Series, bench: dict[str, float | None]) -> dict[str, Any]:
    sector = str(row.get("sector"))
    headline, value_score, quality_score, checks, value_red_flags, quality_red_flags = (
        score_row(row, bench)
    )
    sector_pe = _safe_float(bench.get("price_earnings_ttm"))
    sector_ev = _safe_float(bench.get("enterprise_value_ebitda_ttm"))
    desc = str(row.get("description") or "").strip()
    bp = buy_potential(headline, value_score, quality_score, quality_red_flags)
    return {
        "ticker": row.get("ticker_symbol") or row.get("ticker"),
        "name": row.get("name"),
        "description": desc,
        "sector": sector,
        "industry": row.get("industry"),
        "close": _safe_float(row.get("close")),
        "change_pct": _safe_float(row.get("change")),
        "change_abs": _safe_float(row.get("change_abs")),
        "market_cap_basic": _safe_float(row.get("market_cap_basic")),
        "score": headline,
        "value_score": value_score,
        "quality_score": quality_score,
        "buy_potential": bp,
        "checks": [c.__dict__ for c in checks],
        "value_red_flags": value_red_flags,
        "quality_red_flags": quality_red_flags,
        "red_flags": quality_red_flags,
        "metrics": {
            "pe": _safe_float(row.get("price_earnings_ttm")),
            "fwd_pe": _safe_float(row.get("price_earnings_fwd")),
            "peg": _effective_peg(row, _safe_float(row.get("price_earnings_ttm"))),
            "pb": _safe_float(row.get("price_book_fq")),
            "ev_ebitda": _safe_float(row.get("enterprise_value_ebitda_ttm")),
            "fcf_yield_pct": _safe_float(row.get("fcf_yield_pct")),
            "p_fcf": _safe_float(row.get("price_free_cash_flow_ttm")),
            "de": _safe_float(row.get("debt_to_equity")),
            "roe": _safe_float(row.get("return_on_equity")),
            "roic": _safe_float(row.get("return_on_invested_capital_fq")),
                    "rev_growth": _safe_float(row.get("total_revenue_yoy_growth_ttm")),
                    "gross_margin": _safe_float(row.get("gross_margin")),
                    "op_margin": _safe_float(row.get("operating_margin")),
                },
        "vs_sector": {
            "pe_median": sector_pe,
            "pe_discount_pct": _discount_vs_median(
                row.get("price_earnings_ttm"), sector_pe
            ),
            "ev_ebitda_median": sector_ev,
            "ev_discount_pct": _discount_vs_median(
                row.get("enterprise_value_ebitda_ttm"), sector_ev
            ),
        },
    }


def _normalize_query_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    seen: dict[str, int] = {}
    renamed: list[str] = []
    for c in df.columns:
        if c in seen:
            seen[c] += 1
            renamed.append(f"{c}__{seen[c]}")
        else:
            seen[c] = 0
            renamed.append(str(c))
    df = df.copy()
    df.columns = renamed
    if "ticker__1" in df.columns:
        df["ticker_symbol"] = df["ticker"].fillna(df["ticker__1"])
    elif "ticker" in df.columns:
        df["ticker_symbol"] = df["ticker"]
    else:
        df["ticker_symbol"] = df.get("name", pd.Series(dtype=str))
    for c in NUMERIC_CLEAN:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    if "free_cash_flow_ttm" in df.columns and "market_cap_basic" in df.columns:
        df["fcf_yield_pct"] = np.where(
            (df["free_cash_flow_ttm"] > 0) & (df["market_cap_basic"] > 0),
            df["free_cash_flow_ttm"] / df["market_cap_basic"] * 100.0,
            np.nan,
        )
    return df


def lookup_stock(symbol: str) -> dict[str, Any] | None:
    from intelligence.symbols import resolve_user_symbol

    sym = resolve_user_symbol(symbol)
    _, raw = (
        Query()
        .set_markets(MARKET)
        .select(*SCAN_COLUMNS)
        .where(col("name") == sym)
        .limit(1)
        .get_scanner_data()
    )
    df = _normalize_query_df(raw)
    if df.empty:
        return None
    universe, _ = fetch_universe(ScreenParams(min_market_cap=1e9, strict=False, min_score=0))
    row = df.iloc[0]
    sector = str(row.get("sector"))
    bench = compute_sector_benchmarks(universe).get(sector, {})
    return sanitize_for_json(_stock_record(row, bench))


def run_screen(params: ScreenParams) -> dict[str, Any]:
    t0 = time.time()
    df, universe_total = fetch_universe(params)
    if df.empty:
        return {
            "ok": True,
            "stocks": [],
            "meta": {"universe": 0, "matched": 0, "elapsed_sec": round(time.time() - t0, 2)},
            "sector_benchmarks": {},
            "leaders": {},
        }

    benchmarks = compute_sector_benchmarks(df)
    leaders = sector_leaders(df, n=3)

    results: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        bench = benchmarks.get(str(row.get("sector")), {})
        rec = _stock_record(row, bench)
        if params.strict and rec["quality_red_flags"]:
            continue
        if params.strict and any(
            c["id"] in QUALITY_CHECK_IDS and c["status"] == "fail" for c in rec["checks"]
        ):
            continue
        if params.strict and rec["score"] < params.min_score:
            continue
        results.append(rec)

    results.sort(key=lambda x: (-x["score"], x["metrics"].get("pe") or 999))

    payload = {
        "ok": True,
        "stocks": results[:200],
        "meta": {
            "universe": len(df),
            "universe_total_reported": universe_total,
            "matched": len(results),
            "elapsed_sec": round(time.time() - t0, 2),
            "min_score": params.min_score,
            "strict": params.strict,
            "sector": params.sector,
            "sectors_available": list_sectors(params.min_market_cap),
        },
        "leaders": leaders,
    }
    return sanitize_for_json(payload)


def run_leaderboard(limit: int = 500, min_market_cap: float = 1e9) -> dict[str, Any]:
    """Top N US common stocks by market cap with full scores (no strict filter)."""
    params = ScreenParams(
        min_market_cap=min_market_cap,
        min_score=0,
        strict=False,
        max_results=limit,
    )
    result = run_screen(params)
    stocks = sorted(
        result.get("stocks") or [],
        key=lambda x: -(x.get("market_cap_basic") or 0),
    )[:limit]
    result["stocks"] = stocks
    result["meta"] = {
        **(result.get("meta") or {}),
        "mode": "leaderboard",
        "limit": limit,
        "matched": len(stocks),
    }
    return result