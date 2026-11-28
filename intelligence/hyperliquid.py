"""Hyperliquid L2 order book — crypto + xyz equity perps."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

HL_INFO = "https://api.hyperliquid.xyz/info"


def resolve_hl_coin(symbol: str) -> str:
    """Map screener ticker to Hyperliquid coin id (xyz:AAPL for US equities)."""
    s = str(symbol or "").strip()
    if not s:
        return ""
    if ":" in s:
        dex, tail = s.split(":", 1)
        return f"{dex.strip().lower()}:{tail.strip().upper()}"
    sym = s.upper()
    if sym in ("BTC", "ETH", "SOL", "DOGE", "XRP", "AVAX", "LINK", "ARB", "OP"):
        return sym
    if sym.replace(".", "").isalnum() and len(sym) <= 12:
        return f"xyz:{sym.replace('-', '')}"
    return sym


def _post(payload: dict) -> Any:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        HL_INFO,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode())


def _enrich_side(levels: list, *, reverse_cum: bool) -> list[dict]:
    rows: list[dict] = []
    cum = 0.0
    parsed: list[tuple[float, float, float]] = []
    for lv in levels:
        try:
            px = float(lv["px"])
            sz = float(lv["sz"])
        except (KeyError, TypeError, ValueError):
            continue
        notional = px * sz
        parsed.append((px, sz, notional))
    if reverse_cum:
        parsed = list(reversed(parsed))
    running = 0.0
    out: list[dict] = []
    for px, sz, notional in parsed:
        running += notional
        out.append(
            {
                "px": px,
                "sz": sz,
                "notional": round(notional, 2),
                "total_notional": round(running, 2),
            }
        )
    if reverse_cum:
        out = list(reversed(out))
    max_total = max((r["total_notional"] for r in out), default=1.0)
    for r in out:
        r["depth_pct"] = round(r["total_notional"] / max_total * 100, 1) if max_total else 0
    return out


def fetch_l2_book(coin: str) -> dict[str, Any]:
    coin = resolve_hl_coin(coin)
    if not coin:
        return {"ok": False, "error": "coin required"}
    try:
        raw = _post({"type": "l2Book", "coin": coin})
    except urllib.error.HTTPError:
        return {
            "ok": False,
            "coin": coin,
            "supported": False,
            "error": "Not listed on trade.xyz perpetuals (or book unavailable).",
        }
    except Exception as exc:
        err = str(exc)
        if "500" in err or "404" in err:
            return {
                "ok": False,
                "coin": coin,
                "supported": False,
                "error": "Not listed on trade.xyz perpetuals (or book unavailable).",
            }
        return {"ok": False, "coin": coin, "supported": False, "error": err}

    levels = raw.get("levels") or [[], []]
    bids_raw, asks_raw = levels[0], levels[1]

    asks = _enrich_side(asks_raw, reverse_cum=False)
    # Display asks high → low (book style)
    asks.sort(key=lambda x: -x["px"])
    bids = _enrich_side(bids_raw, reverse_cum=False)
    bids.sort(key=lambda x: -x["px"])

    if not bids and not asks:
        return {
            "ok": False,
            "coin": coin,
            "supported": False,
            "error": "No trade.xyz order book for this symbol.",
        }

    best_bid = bids[0]["px"] if bids else None
    best_ask = asks[-1]["px"] if asks else None
    spread = None
    spread_pct = None
    if best_bid is not None and best_ask is not None:
        spread = round(best_ask - best_bid, 6)
        mid = (best_ask + best_bid) / 2
        spread_pct = round(spread / mid * 100, 4) if mid else None

    bid_depth = sum(r["notional"] for r in bids[:20])
    ask_depth = sum(r["notional"] for r in asks[:20])
    total_depth = bid_depth + ask_depth
    bid_pct = round(bid_depth / total_depth * 100, 1) if total_depth else 50.0
    ask_pct = round(ask_depth / total_depth * 100, 1) if total_depth else 50.0
    if bid_pct >= 55:
        lean = "long"
        lean_label = "Bid-heavy (long / support side)"
    elif ask_pct >= 55:
        lean = "short"
        lean_label = "Ask-heavy (short / offer side)"
    else:
        lean = "balanced"
        lean_label = "Balanced book"

    return {
        "ok": True,
        "coin": coin,
        "venue": "trade.xyz",
        "market_type": "24/7 crypto perpetual (Hyperliquid xyz)",
        "time": raw.get("time"),
        "bids": bids[:20],
        "asks": asks[:20],
        "best_bid": best_bid,
        "best_ask": best_ask,
        "spread": spread,
        "spread_pct": spread_pct,
        "bid_depth_notional_20": round(bid_depth, 2),
        "ask_depth_notional_20": round(ask_depth, 2),
        "quote_ccy": "USDC",
        "book_imbalance": {
            "bid_depth": round(bid_depth, 2),
            "ask_depth": round(ask_depth, 2),
            "bid_pct": bid_pct,
            "ask_pct": ask_pct,
            "lean": lean,
            "lean_label": lean_label,
        },
    }