"""Per-company intelligence payload for DeepSpace terminal."""

from __future__ import annotations

import time
from typing import Any

from buy_signal import buy_potential
from outlook import deterministic_outlook
from intelligence.framework import FRAMEWORK_SECTIONS, SCORE_BANDS
from intelligence.metric_registry import REGISTRY, metric_record
from intelligence.trends import yfinance_trends

_INTEL_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_TTL = 900


from intelligence.symbols import tv_symbol_to_yf as _tv_symbol_to_yf


def _band(score: float) -> str:
    for lo, hi, label in SCORE_BANDS:
        if lo <= score <= hi:
            return label
    return "—"


def _clamp_score(x: float) -> float:
    return round(max(0.0, min(100.0, x)), 1)


def _category_scores(scan_row: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    m = (scan_row or {}).get("metrics") or {}
    vs = (scan_row or {}).get("vs_sector") or {}
    value = float((scan_row or {}).get("value_score") or 50)
    quality = float((scan_row or {}).get("quality_score") or 50)
    headline = float((scan_row or {}).get("score") or 50)

    pe_disc = vs.get("pe_discount_pct")
    ev_disc = vs.get("ev_discount_pct")
    val_score = value
    if pe_disc is not None and pe_disc > 0:
        val_score = min(100, val_score + min(15, pe_disc / 4))
    if ev_disc is not None and ev_disc > 0:
        val_score = min(100, val_score + min(10, ev_disc / 5))

    roe = m.get("roe")
    roic = m.get("roic")
    prof = quality
    if roe is not None and roe > 15:
        prof = min(100, prof + 5)
    if roic is not None and roic > 12:
        prof = min(100, prof + 5)

    rev_g = m.get("rev_growth")
    growth = 50.0
    if rev_g is not None:
        if rev_g >= 25:
            growth = 85
        elif rev_g >= 10:
            growth = 72
        elif rev_g >= 0:
            growth = 58
        else:
            growth = 35

    de = m.get("de")
    health = quality
    if de is not None:
        if de < 0.5:
            health = min(100, health + 8)
        elif de > 2.5:
            health = max(20, health - 15)

    fcf = m.get("fcf_yield_pct")
    eff = 55.0
    if fcf is not None:
        if fcf >= 8:
            eff = 80
        elif fcf >= 4:
            eff = 65
        else:
            eff = 45

    flags = (scan_row or {}).get("quality_red_flags") or []
    risk = 80.0 - len(flags) * 12
    risk = _clamp_score(risk)

    ids = {s["id"]: s for s in FRAMEWORK_SECTIONS}
    mapping = {
        "profitability": prof,
        "growth": growth,
        "financial_health": health,
        "valuation": val_score,
        "efficiency": eff,
        "employees": 50.0,
        "management": quality * 0.9 + 5,
        "competitive": headline,
        "capital": (value + quality) / 2,
        "risk": risk,
        "industry": 60.0,
        "shareholder": quality,
        "sentiment": max(25, min(85, headline - 5)),
        "regulatory": 50.0,
        "macro": 55.0,
    }
    out: dict[str, dict[str, Any]] = {}
    for cid, score in mapping.items():
        sc = _clamp_score(score)
        meta = ids.get(cid, {})
        out[cid] = {
            "id": cid,
            "title": meta.get("title", cid),
            "score": sc,
            "band": _band(sc),
            "brief": meta.get("brief", ""),
            "sources": meta.get("sources", []),
        }
    return out


def _headline_scores(scan_row: dict[str, Any] | None) -> dict[str, float]:
    cats = _category_scores(scan_row)
    bq = sum(cats[k]["score"] for k in ("profitability", "efficiency", "competitive", "management")) / 4
    gr = sum(cats[k]["score"] for k in ("growth", "industry", "capital")) / 3
    val = cats["valuation"]["score"]
    return {
        "business_quality": _clamp_score(bq),
        "growth_sustainability": _clamp_score(gr),
        "valuation": _clamp_score(val),
    }


def _executive_brief(symbol: str, scan_row: dict[str, Any] | None, cats: dict) -> str:
    name = (scan_row or {}).get("name") or symbol
    sector = (scan_row or {}).get("sector") or "—"
    headlines = _headline_scores(scan_row)
    bp = buy_potential(
        float((scan_row or {}).get("score") or 0),
        float((scan_row or {}).get("value_score") or 0),
        float((scan_row or {}).get("quality_score") or 0),
        (scan_row or {}).get("quality_red_flags"),
    )
    top = sorted(cats.values(), key=lambda x: -x["score"])[:3]
    weak = sorted(cats.values(), key=lambda x: x["score"])[:2]
    parts = [
        f"{name} ({sector}): DeepSpace rates business quality {headlines['business_quality']:.0f}, "
        f"growth sustainability {headlines['growth_sustainability']:.0f}, valuation {headlines['valuation']:.0f}.",
        f"Signal: {bp['label']} — {bp['thesis']}",
        "Strengths: " + ", ".join(f"{t['title']} ({t['score']:.0f})" for t in top) + ".",
        "Watch: " + ", ".join(f"{t['title']} ({t['score']:.0f})" for t in weak) + ".",
    ]
    flags = (scan_row or {}).get("quality_red_flags") or []
    if flags:
        parts.append("Red flags: " + "; ".join(flags[:3]) + ".")
    return " ".join(parts)


def _yf_snapshot(symbol: str) -> dict[str, Any]:
    try:
        import yfinance as yf
    except ImportError:
        return {"available": False, "reason": "yfinance not installed"}
    sym = _tv_symbol_to_yf(symbol)
    try:
        t = yf.Ticker(sym)
        info = t.info or {}
        hist = t.history(period="1y", interval="1d")
        closes = hist["Close"].tolist()[-60:] if not hist.empty else []
        spark = [round(float(x), 2) for x in closes]
        return {
            "available": True,
            "symbol": sym,
            "longName": info.get("longName") or info.get("shortName"),
            "website": info.get("website"),
            "employees": info.get("fullTimeEmployees"),
            "summary": (info.get("longBusinessSummary") or "")[:1200],
            "sparkline_1y": spark,
            "revenue_growth": info.get("revenueGrowth"),
            "profitMargins": info.get("profitMargins"),
            "trailingPE": info.get("trailingPE"),
        }
    except Exception as exc:
        return {"available": False, "reason": str(exc)}


def _structured_metrics(scan_row: dict[str, Any] | None, trends: dict) -> list[dict]:
    m = (scan_row or {}).get("metrics") or {}
    vs = (scan_row or {}).get("vs_sector") or {}
    out: list[dict] = []
    mapping = {
        "revenue_growth_yoy": (m.get("rev_growth"), "percent", "Revenue vs prior year."),
        "gross_margin": (m.get("gross_margin"), "percent", "Gross profit / revenue."),
        "operating_margin": (m.get("op_margin"), "percent", "Operating income / revenue."),
        "roe": (m.get("roe"), "percent", "Return on equity."),
        "roic": (m.get("roic"), "percent", "Return on invested capital."),
        "fcf_yield": (m.get("fcf_yield_pct"), "percent", "Free cash flow / market cap."),
        "pe_ttm": (m.get("pe"), "ratio", "Price / earnings TTM."),
        "forward_pe": (m.get("fwd_pe"), "ratio", "Forward P/E."),
        "peg": (m.get("peg"), "ratio", "PEG ratio."),
        "ev_ebitda": (m.get("ev_ebitda"), "ratio", "EV / EBITDA."),
        "pb": (m.get("pb"), "ratio", "Price / book."),
        "debt_to_equity": (m.get("de"), "ratio", "Leverage vs equity."),
        "revenue_cagr_3y": (trends.get("revenue_cagr_3y"), "percent", "3-year revenue CAGR."),
        "revenue_cagr_5y": (trends.get("revenue_cagr_5y"), "percent", "5-year revenue CAGR."),
    }
    for mid, (val, unit, meaning) in mapping.items():
        trend = trends.get("revenue_trend") if "revenue" in mid else "unknown"
        out.append(
            metric_record(
                mid,
                float(val) if val is not None else None,
                unit=unit,
                trend=trend if val is not None else "unknown",
                industry_percentile=vs.get("pe_discount_pct") if mid == "pe_ttm" else None,
                source="tradingview" if mid in m or mid in ("pe_ttm", "peg") else "yfinance",
                meaning=meaning,
            )
        )
    for reg in REGISTRY:
        if reg["id"] in mapping:
            continue
        out.append(
            metric_record(
                reg["id"],
                None,
                unit=reg.get("unit", ""),
                status="unavailable",
                meaning=reg["label"],
            )
        )
    return out


def _flags_and_opportunities(scan_row: dict | None, trends: dict) -> dict[str, list[str]]:
    red: list[str] = []
    opp: list[str] = []
    if scan_row:
        red.extend(scan_row.get("quality_red_flags") or [])
    if trends.get("margin_trend") == "deteriorating":
        red.append("Gross margin trend deteriorating (yfinance history).")
    if trends.get("margin_trend") == "improving":
        opp.append("Gross margin trend improving.")
    if trends.get("fcf_trend") == "improving":
        opp.append("Free cash flow trend improving.")
    if trends.get("revenue_trend") == "improving":
        opp.append("Revenue trend improving over reported fiscal years.")
    return {"red_flags": red, "opportunities": opp}


def build_company_intel(
    symbol: str,
    scan_row: dict[str, Any] | None = None,
    *,
    use_cache: bool = True,
) -> dict[str, Any]:
    key = f"{symbol}:{scan_row.get('score') if scan_row else ''}"
    now = time.time()
    if use_cache and key in _INTEL_CACHE:
        ts, payload = _INTEL_CACHE[key]
        if now - ts < _CACHE_TTL:
            return payload

    yf = _yf_snapshot(symbol)
    trends = yfinance_trends(symbol)
    cats = _category_scores(scan_row)
    metrics = _structured_metrics(scan_row, trends)
    flags_opp = _flags_and_opportunities(scan_row, trends)
    headlines = _headline_scores(scan_row)
    bp = buy_potential(
        float((scan_row or {}).get("score") or 0),
        float((scan_row or {}).get("value_score") or 0),
        float((scan_row or {}).get("quality_score") or 0),
        (scan_row or {}).get("quality_red_flags"),
    )
    cat_list = list(cats.values())
    outlook = deterministic_outlook(scan_row, headlines, cat_list)
    tv_sym = str((scan_row or {}).get("ticker") or symbol)
    payload = {
        "ok": True,
        "symbol": _tv_symbol_to_yf(symbol),
        "ticker_tv": tv_sym,
        "name": (scan_row or {}).get("name"),
        "sector": (scan_row or {}).get("sector"),
        "industry": (scan_row or {}).get("industry"),
        "description": (scan_row or {}).get("description"),
        "scan": scan_row,
        "headline_scores": headlines,
        "buy_potential": bp,
        "deterministic_outlook": outlook,
        "categories": cat_list,
        "category_map": cats,
        "executive_brief": _executive_brief(symbol, scan_row, cats),
        "structured_metrics": metrics,
        "historical_trends": trends,
        "red_flags_panel": flags_opp["red_flags"],
        "opportunities_panel": flags_opp["opportunities"],
        "yfinance": yf,
        "provenance": {
            "scanner": "tradingview-screener",
            "charts": "tradingview-widget",
            "fundamentals_extra": "yfinance" if yf.get("available") else "unavailable",
        },
    }
    _INTEL_CACHE[key] = (now, payload)
    return payload