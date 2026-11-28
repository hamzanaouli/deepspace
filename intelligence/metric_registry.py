"""Metric registry — categories, definitions, and industry applicability."""

from __future__ import annotations

from intelligence.framework import FRAMEWORK_SECTIONS

# Core metric defs (expandable); terminal UI groups sub-metrics under each id.
REGISTRY: list[dict] = [
    {"id": "revenue_ttm", "category": "profitability", "label": "Total revenue (TTM)", "unit": "currency"},
    {"id": "revenue_growth_yoy", "category": "profitability", "label": "Revenue growth (YoY)", "unit": "percent"},
    {"id": "gross_margin", "category": "profitability", "label": "Gross margin", "unit": "percent"},
    {"id": "operating_margin", "category": "profitability", "label": "Operating margin", "unit": "percent"},
    {"id": "net_margin", "category": "profitability", "label": "Net profit margin", "unit": "percent"},
    {"id": "roe", "category": "profitability", "label": "Return on equity", "unit": "percent"},
    {"id": "roic", "category": "profitability", "label": "ROIC", "unit": "percent"},
    {"id": "fcf_ttm", "category": "profitability", "label": "Free cash flow", "unit": "currency"},
    {"id": "fcf_yield", "category": "profitability", "label": "FCF yield", "unit": "percent"},
    {"id": "eps_growth", "category": "growth", "label": "EPS growth (YoY)", "unit": "percent"},
    {"id": "revenue_cagr_3y", "category": "growth", "label": "Revenue CAGR (3Y)", "unit": "percent"},
    {"id": "revenue_cagr_5y", "category": "growth", "label": "Revenue CAGR (5Y)", "unit": "percent"},
    {"id": "debt_to_equity", "category": "financial_health", "label": "Debt / equity", "unit": "ratio"},
    {"id": "current_ratio", "category": "financial_health", "label": "Current ratio", "unit": "ratio"},
    {"id": "debt_to_ebitda", "category": "financial_health", "label": "Net debt / EBITDA", "unit": "ratio"},
    {"id": "altman_z", "category": "financial_health", "label": "Altman Z-Score", "unit": "score"},
    {"id": "pe_ttm", "category": "valuation", "label": "P/E (TTM)", "unit": "ratio"},
    {"id": "forward_pe", "category": "valuation", "label": "Forward P/E", "unit": "ratio"},
    {"id": "peg", "category": "valuation", "label": "PEG", "unit": "ratio"},
    {"id": "ev_ebitda", "category": "valuation", "label": "EV / EBITDA", "unit": "ratio"},
    {"id": "pb", "category": "valuation", "label": "P/B", "unit": "ratio"},
    {"id": "p_fcf", "category": "valuation", "label": "Price / FCF", "unit": "ratio"},
    {"id": "employees", "category": "employees", "label": "Employee count", "unit": "count"},
    {"id": "rev_per_employee", "category": "efficiency", "label": "Revenue / employee", "unit": "currency"},
    {"id": "short_interest", "category": "sentiment", "label": "Short % of float", "unit": "percent"},
    {"id": "dividend_yield", "category": "shareholder", "label": "Dividend yield", "unit": "percent"},
    {"id": "payout_ratio", "category": "shareholder", "label": "Payout ratio", "unit": "percent"},
]


def metric_record(
    metric_id: str,
    value: float | None,
    *,
    unit: str = "",
    period: str = "TTM",
    previous_value: float | None = None,
    change_yoy: float | None = None,
    trend: str = "unknown",
    industry_percentile: float | None = None,
    source: str = "tradingview",
    status: str = "retrieved",
    meaning: str = "",
    confidence: str = "medium",
) -> dict:
    if value is None and status == "retrieved":
        status = "unavailable"
    return {
        "metric": metric_id,
        "value": value,
        "unit": unit,
        "period": period,
        "previous_value": previous_value,
        "change_yoy": change_yoy,
        "trend": trend,
        "industry_percentile": industry_percentile,
        "source_type": source if source in ("reported", "calculated") else "retrieved",
        "source": source,
        "status": status,
        "confidence": confidence if value is not None else "none",
        "meaning": meaning,
    }


def registry_for_api() -> dict:
    return {
        "sections": FRAMEWORK_SECTIONS,
        "metrics": REGISTRY,
        "scoring_weights_note": "12 core categories sum to 100%; ESG/historical are supplementary panels.",
    }