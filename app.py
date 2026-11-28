#!/usr/bin/env python3
"""DEEPSPACE TERMINAL — http://127.0.0.1:8765"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, redirect, render_template, request

from intelligence.company_intel import build_company_intel
from intelligence.framework import FRAMEWORK_SECTIONS
from intelligence.hyperliquid import fetch_l2_book
from intelligence.metric_registry import registry_for_api
from intelligence.chart_series import build_chart_bundle
from intelligence.sparklines import sparklines_for_symbols
from intelligence.env_config import ENV_VARS, env_status, merge_env_updates, provider_needs_api_key, reload_env, resolve_api_key
from intelligence.ollama_client import list_ollama_models
from research_agent import research_chat
from screener_logic import ScreenParams, list_sectors, lookup_stock, run_leaderboard, run_screen, sanitize_for_json

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

app = Flask(__name__)

_CACHE: dict | None = None
_CACHE_KEY: tuple | None = None
_LEADERBOARD_CACHE: dict | None = None

_BAD_JSON_FLOAT = re.compile(r":\s*NaN\b|:\s*Infinity\b|:\s*-Infinity\b")
_DEBUG_LOG = Path(__file__).resolve().parent / "debug-598508.log"


def _agent_log(location: str, message: str, data: dict, hypothesis_id: str) -> None:
    # #region agent log
    try:
        import time as _t

        line = json.dumps(
            {
                "sessionId": "598508",
                "timestamp": int(_t.time() * 1000),
                "location": location,
                "message": message,
                "data": data,
                "hypothesisId": hypothesis_id,
            }
        )
        with _DEBUG_LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    # #endregion


def safe_json_response(payload: Any, status: int = 200):
    cleaned = sanitize_for_json(payload)
    text = json.dumps(cleaned, allow_nan=False)
    if _BAD_JSON_FLOAT.search(text) or "NaN" in text:
        raise RuntimeError("API response still contains NaN/Infinity after sanitization")
    json.loads(text)
    return app.response_class(response=text, status=status, mimetype="application/json")


def _parse_params() -> ScreenParams:
    data = request.get_json(silent=True) or request.args
    min_cap_b = float(data.get("min_market_cap_b", 2))
    min_score = float(data.get("min_score", 72))
    strict = str(data.get("strict", "1")).lower() not in ("0", "false", "no")
    raw_sector = data.get("sector")
    sector = None
    if raw_sector is not None:
        s = str(raw_sector).strip()
        if s and s.lower() not in ("all", "any", ""):
            sector = s
    return ScreenParams(
        min_market_cap=min_cap_b * 1e9,
        min_score=min_score,
        strict=strict,
        sector=sector,
    )


def _symbol_match(stock: dict, symbol: str) -> bool:
    sym = symbol.strip().upper()
    if ":" in sym:
        sym = sym.split(":")[-1]
    t = str(stock.get("ticker") or "")
    bare = t.split(":")[-1].upper() if t else ""
    name = str(stock.get("name") or "").upper()
    return bare == sym or name == sym or t.upper() == sym


def _scan_row_for_symbol(symbol: str) -> dict[str, Any] | None:
    global _CACHE, _LEADERBOARD_CACHE
    for cache in (_CACHE, _LEADERBOARD_CACHE):
        if cache and cache.get("stocks"):
            for s in cache["stocks"]:
                if _symbol_match(s, symbol):
                    return s
    try:
        return lookup_stock(symbol)
    except Exception:
        return None


@app.route("/")
def root():
    return redirect("/screener")


@app.route("/desk")
def desk():
    return render_template("desk.html", page_id="desk")


@app.route("/screener")
def screener_view():
    return render_template("screener_terminal.html", page_id="screener")


@app.route("/intel")
def intel_view():
    return render_template("intel.html", page_id="intel")


@app.route("/research")
def research_view():
    return render_template("research.html", page_id="research")


@app.route("/reference")
def reference_view():
    return render_template("reference.html", page_id="reference")


@app.route("/docs")
def docs_view():
    return render_template("docs.html", page_id="docs")


@app.route("/health")
def health():
    return safe_json_response({"ok": True, "service": "deepspace-terminal", "port": 8765})


@app.route("/api/sparklines")
def api_sparklines():
    raw = request.args.get("symbols", "")
    symbols = [s.strip() for s in raw.split(",") if s.strip()]
    if not symbols:
        return safe_json_response({"ok": True, "sparklines": {}})
    try:
        data = sparklines_for_symbols(symbols)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500
    return safe_json_response({"ok": True, "sparklines": data})


@app.route("/api/framework")
def api_framework():
    return safe_json_response({"ok": True, **registry_for_api(), "sections": FRAMEWORK_SECTIONS})


@app.route("/api/hyperliquid/<coin>")
def api_hyperliquid(coin: str):
    result = fetch_l2_book(coin)
    _agent_log(
        "app.py:api_hyperliquid",
        "hl_book",
        {"input": coin, "coin": result.get("coin"), "ok": result.get("ok"), "error": result.get("error")},
        "H3",
    )
    return safe_json_response(result)


@app.route("/api/company/<symbol>/charts")
def api_company_charts(symbol: str):
    force = str(request.args.get("refresh", "0")).lower() in ("1", "true", "yes")
    try:
        payload = build_chart_bundle(symbol, force=force)
        _agent_log(
            "app.py:api_company_charts",
            "charts_ok",
            {"symbol": symbol, "ok": payload.get("ok"), "intraday_n": len((payload.get("intraday_5m") or {}).get("labels") or [])},
            "H1",
        )
    except Exception as exc:
        _agent_log("app.py:api_company_charts", "charts_error", {"symbol": symbol, "error": str(exc)}, "H1")
        return safe_json_response(
            {
                "ok": True,
                "symbol": symbol,
                "has_intraday": False,
                "has_daily": False,
                "intraday_5m": None,
                "daily_5y": None,
                "annual": {},
                "messages": {"intraday": "Could not load session data.", "error": str(exc)},
            }
        )
    return safe_json_response(payload)


@app.route("/api/company/<symbol>/intel")
def api_company_intel(symbol: str):
    scan_row = _scan_row_for_symbol(symbol)
    try:
        payload = build_company_intel(symbol, scan_row)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500
    return safe_json_response(payload)


@app.route("/api/ollama/models", methods=["GET"])
def api_ollama_models():
    base = str(request.args.get("base_url") or "").strip() or None
    result = list_ollama_models(base)
    _agent_log(
        "app.py:api_ollama_models",
        "ollama_tags",
        {
            "ok": result.get("ok"),
            "count": result.get("count", 0),
            "root": result.get("root_url"),
            "error": (result.get("error") or "")[:120] if not result.get("ok") else None,
        },
        "H5",
    )
    status = 200 if result.get("ok") else 503
    return safe_json_response(result, status=status)


@app.route("/api/settings/env", methods=["GET", "POST"])
def api_settings_env():
    if request.method == "GET":
        return safe_json_response(env_status())
    data = request.get_json(silent=True) or {}
    updates: dict[str, str] = {}
    for prov, var in ENV_VARS.items():
        if prov == "ollama_base":
            if data.get("ollama_base_url") or data.get(var):
                updates[var] = str(data.get(var) or data.get("ollama_base_url") or "").strip()
            continue
        if data.get(var):
            updates[var] = str(data[var]).strip()
        elif data.get(prov):
            updates[var] = str(data[prov]).strip()
    if data.get("keys") and isinstance(data["keys"], dict):
        for k, v in data["keys"].items():
            key = str(k).strip()
            if key in ENV_VARS.values() and str(v).strip():
                updates[key] = str(v).strip()
    result = merge_env_updates(updates)
    if result.get("ok"):
        _agent_log(
            "app.py:api_settings_env",
            "env_written",
            {"keys_written": result.get("written", [])},
            "H2",
        )
    status = 200 if result.get("ok") else 400
    return safe_json_response(result, status=status)


@app.route("/api/research/chat", methods=["POST"])
def api_research_chat():
    data = request.get_json(silent=True) or {}
    symbol = str(data.get("symbol") or "AAPL")
    messages = data.get("messages") or []
    context = data.get("context")
    if not context:
        scan_row = _scan_row_for_symbol(symbol)
        context = build_company_intel(symbol, scan_row)
    llm = data.get("llm") if isinstance(data.get("llm"), dict) else {}
    provider = str(llm.get("provider") or data.get("provider") or "openai").strip().lower()
    model = str(llm.get("model") or data.get("openai_model") or "").strip() or None
    base_url = str(llm.get("base_url") or "").strip() or None
    reload_env()
    api_key = str(llm.get("api_key") or data.get("openai_api_key") or "").strip() or None
    if not api_key:
        api_key = resolve_api_key(provider) or None
    from intelligence.research_intent import user_wants_consensus_pass

    web_flag = str(data.get("web_research", "0")).lower() in ("1", "true", "yes")
    last_user = ""
    for m in reversed(messages):
        if isinstance(m, dict) and m.get("role") == "user":
            last_user = str(m.get("content", ""))
            break
    web_intent = user_wants_consensus_pass(last_user)
    web_research = web_flag or web_intent
    _agent_log(
        "app.py:api_research_chat",
        "chat_request",
        {
            "symbol": symbol,
            "provider": provider,
            "has_env_key": bool(api_key) if provider_needs_api_key(provider) else True,
            "needs_key": provider_needs_api_key(provider),
            "web_research": web_research,
            "web_flag": web_flag,
            "web_intent": web_intent,
            "msg_count": len(messages),
        },
        "H4",
    )
    result = research_chat(
        messages,
        context,
        api_key=api_key,
        model=model,
        provider=provider,
        base_url=base_url,
        web_research=web_research,
        symbol=symbol,
    )
    reply_len = len(str(result.get("reply") or ""))
    _agent_log(
        "app.py:api_research_chat",
        "chat_result",
        {
            "ok": result.get("ok"),
            "mode": result.get("mode"),
            "reply_len": reply_len,
            "error": (str(result.get("error") or ""))[:200] if not result.get("ok") or not reply_len else None,
        },
        "H6",
    )
    status = 200 if result.get("ok") else 500
    return safe_json_response(result, status=status)


@app.route("/api/screen", methods=["GET", "POST"])
def api_screen():
    global _CACHE, _CACHE_KEY, _LEADERBOARD_CACHE
    data = request.get_json(silent=True) or request.args
    mode = str(data.get("mode", "")).lower()
    force = str(data.get("refresh", "0")).lower() in ("1", "true", "yes")

    if mode == "leaderboard":
        limit = int(data.get("limit", 500))
        if not force and _LEADERBOARD_CACHE is not None:
            return safe_json_response(_LEADERBOARD_CACHE)
        try:
            result = run_leaderboard(limit=limit)
        except Exception as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500
        _LEADERBOARD_CACHE = result
        return safe_json_response(result)

    params = _parse_params()
    key = (params.min_market_cap, params.min_score, params.strict, params.sector)
    if not force and _CACHE is not None and _CACHE_KEY == key:
        return safe_json_response(_CACHE)
    try:
        result = run_screen(params)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500
    _CACHE = result
    _CACHE_KEY = key
    return safe_json_response(result)


@app.route("/api/sectors")
def api_sectors():
    data = request.get_json(silent=True) or request.args
    min_cap_b = float(data.get("min_market_cap_b", 2))
    try:
        sectors = list_sectors(min_market_cap=min_cap_b * 1e9)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500
    return safe_json_response({"ok": True, "sectors": sectors})


@app.route("/api/checklist")
def api_checklist():
    matrix = [
        {
            "category": "Is it cheap?",
            "metric": "Price vs growth (PEG)",
            "benchmark": "Below 1.0",
            "red_flag": "Very low price because profits are falling",
        },
        {
            "category": "Is it cheap?",
            "metric": "Business value vs cash earnings",
            "benchmark": "Below 6–8× (or below peers)",
            "red_flag": "Much pricier than similar companies",
        },
        {
            "category": "Can it survive?",
            "metric": "Debt vs ownership",
            "benchmark": "Debt modest relative to equity",
            "red_flag": "Heavy debt load",
        },
        {
            "category": "Real cash",
            "metric": "Free cash as % of share price",
            "benchmark": "Above 8–10%",
            "red_flag": "Profits on paper but little real cash",
        },
        {
            "category": "Does the business work?",
            "metric": "Return on capital and equity",
            "benchmark": "Strong, consistent returns",
            "red_flag": "Returns shrinking over time",
        },
        {
            "category": "Market mood",
            "metric": "Short sellers",
            "benchmark": "Less than 8% of shares",
            "red_flag": "Many betting against the stock",
        },
    ]
    return safe_json_response(matrix)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8765, debug=False)