"""Merge scanner, trends, and yfinance into structured metric values."""

from __future__ import annotations

from typing import Any

from intelligence.metric_registry import REGISTRY, metric_record


def _pct_ratio(v: Any, *, field: str = "") -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if field == "dividendYield" and abs(f) < 5:
        return round(f, 3)
    if -1.5 <= f <= 1.5:
        return round(f * 100, 3)
    return round(f, 3)


def _altman_z_approx(info: dict) -> float | None:
    """Rough public-company Altman Z from yfinance info fields when balance sheet missing."""
    try:
        ta = float(info.get("totalAssets") or 0)
        if ta <= 0:
            return None
        wc = float(info.get("workingCapital") or 0)
        re = float(info.get("retainedEarnings") or 0)
        ebit = float(info.get("ebitda") or info.get("operatingCashflow") or 0) * 0.35
        le = float(info.get("totalLiabilities") or info.get("totalDebt") or 0)
        sales = float(info.get("totalRevenue") or 0)
        z = (
            1.2 * (wc / ta)
            + 1.4 * (re / ta)
            + 3.3 * (ebit / ta)
            + 0.6 * (float(info.get("marketCap") or 0) / max(le, 1))
            + 1.0 * (sales / ta)
        )
        return round(z, 2)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def build_metric_mapping(
    scan_row: dict[str, Any] | None,
    trends: dict[str, Any],
    yf: dict[str, Any],
) -> dict[str, tuple[float | None, str, str]]:
    """metric_id -> (value, unit, meaning)."""
    m = (scan_row or {}).get("metrics") or {}
    info = (yf.get("info") or {}) if yf.get("available") else {}

    def g(key: str):
        return m.get(key)

    mapping: dict[str, tuple[float | None, str, str]] = {
        "revenue_growth_yoy": (g("rev_growth"), "percent", "Revenue vs prior year."),
        "gross_margin": (g("gross_margin"), "percent", "Gross profit / revenue."),
        "operating_margin": (g("op_margin"), "percent", "Operating income / revenue."),
        "roe": (g("roe"), "percent", "Return on equity."),
        "roic": (g("roic"), "percent", "Return on invested capital."),
        "fcf_yield": (g("fcf_yield_pct"), "percent", "Free cash flow / market cap."),
        "pe_ttm": (g("pe"), "ratio", "Price / earnings TTM."),
        "forward_pe": (g("fwd_pe"), "ratio", "Forward P/E."),
        "peg": (g("peg"), "ratio", "PEG ratio."),
        "ev_ebitda": (g("ev_ebitda"), "ratio", "EV / EBITDA."),
        "pb": (g("pb"), "ratio", "Price / book."),
        "debt_to_equity": (g("de"), "ratio", "Leverage vs equity."),
        "revenue_cagr_3y": (trends.get("revenue_cagr_3y"), "percent", "3-year revenue CAGR."),
        "revenue_cagr_5y": (trends.get("revenue_cagr_5y"), "percent", "5-year revenue CAGR."),
    }

    if info:
        rev = info.get("totalRevenue")
        fcf = info.get("freeCashflow")
        mcap = info.get("marketCap")
        ebitda = info.get("ebitda")
        debt = info.get("totalDebt")
        emp = info.get("fullTimeEmployees")

        if rev is not None:
            mapping["revenue_ttm"] = (float(rev), "currency", "Total revenue (TTM).")
        nm = info.get("profitMargins")
        if nm is not None:
            mapping["net_margin"] = (_pct_ratio(nm, field="profitMargins"), "percent", "Net profit / revenue.")
        if fcf is not None:
            mapping["fcf_ttm"] = (float(fcf), "currency", "Free cash flow (TTM).")
        eg = info.get("earningsGrowth")
        if eg is not None:
            mapping["eps_growth"] = (_pct_ratio(eg, field="earningsGrowth"), "percent", "Earnings growth (YoY).")
        cr = info.get("currentRatio")
        if cr is not None:
            mapping["current_ratio"] = (float(cr), "ratio", "Current assets / current liabilities.")
        if debt is not None and ebitda not in (None, 0):
            mapping["debt_to_ebitda"] = (round(float(debt) / float(ebitda), 3), "ratio", "Total debt / EBITDA.")
        z = _altman_z_approx(info)
        if z is not None:
            mapping["altman_z"] = (z, "score", "Altman Z (approx. from reported fields).")
        if mcap and fcf and float(fcf) > 0:
            mapping["p_fcf"] = (round(float(mcap) / float(fcf), 3), "ratio", "Market cap / FCF.")
        if emp is not None:
            mapping["employees"] = (float(emp), "count", "Reported full-time employees.")
        if rev is not None and emp:
            mapping["rev_per_employee"] = (
                round(float(rev) / float(emp), 2),
                "currency",
                "Revenue per employee.",
            )
        sp = info.get("shortPercentOfFloat")
        if sp is not None:
            mapping["short_interest"] = (_pct_ratio(sp, field="shortPercentOfFloat"), "percent", "Short interest % of float.")
        dy = info.get("dividendYield")
        if dy is not None:
            mapping["dividend_yield"] = (_pct_ratio(dy, field="dividendYield"), "percent", "Indicated dividend yield.")
        pr = info.get("payoutRatio")
        if pr is not None:
            mapping["payout_ratio"] = (_pct_ratio(pr, field="payoutRatio"), "percent", "Dividends / earnings.")

        # Fill gaps scanner missed
        for mid, yk, unit, meaning in (
            ("gross_margin", "grossMargins", "percent", "Gross profit / revenue."),
            ("operating_margin", "operatingMargins", "percent", "Operating income / revenue."),
            ("roe", "returnOnEquity", "percent", "Return on equity."),
            ("pb", "priceToBook", "ratio", "Price / book."),
            ("pe_ttm", "trailingPE", "ratio", "Price / earnings TTM."),
            ("forward_pe", "forwardPE", "ratio", "Forward P/E."),
            ("peg", "pegRatio", "ratio", "PEG ratio."),
            ("ev_ebitda", "enterpriseToEbitda", "ratio", "EV / EBITDA."),
            ("debt_to_equity", "debtToEquity", "ratio", "Total debt / equity (reported)."),
        ):
            if mapping.get(mid, (None,))[0] is None and info.get(yk) is not None:
                val = float(info[yk])
                if unit == "percent" and -1.5 <= val <= 1.5:
                    val = round(val * 100, 3)
                else:
                    val = round(val, 3)
                mapping[mid] = (val, unit, meaning)

    return mapping


def structured_metrics_list(
    scan_row: dict[str, Any] | None,
    trends: dict[str, Any],
    yf: dict[str, Any],
) -> list[dict]:
    vs = (scan_row or {}).get("vs_sector") or {}
    mapping = build_metric_mapping(scan_row, trends, yf)
    out: list[dict] = []
    for reg in REGISTRY:
        mid = reg["id"]
        val, unit, meaning = mapping.get(
            mid,
            (None, reg.get("unit", ""), reg.get("label", mid)),
        )
        trend = "unknown"
        if val is not None:
            if "revenue" in mid and trends.get("revenue_trend"):
                trend = trends["revenue_trend"]
            elif "margin" in mid and trends.get("margin_trend"):
                trend = trends["margin_trend"]
            elif "fcf" in mid and trends.get("fcf_trend"):
                trend = trends["fcf_trend"]
            else:
                trend = "stable"
        src = "tradingview" if mid in ((scan_row or {}).get("metrics") or {}) else "reported"
        if val is not None and mid not in ((scan_row or {}).get("metrics") or {}):
            src = "reported"
        out.append(
            metric_record(
                mid,
                float(val) if val is not None else None,
                unit=unit or reg.get("unit", ""),
                trend=trend,
                industry_percentile=vs.get("pe_discount_pct") if mid == "pe_ttm" else None,
                source=src,
                meaning=meaning or reg.get("label", ""),
            )
        )
    return out