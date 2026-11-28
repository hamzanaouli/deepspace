"""Multi-query news RSS pass for street consensus and reputable headline narrative."""

from __future__ import annotations

import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape
from typing import Any

from intelligence.web_outlook import fetch_news_outlook

# Ordered: analyst tone first, then fundamentals, tier-1 outlets, risk.
_QUERY_BUCKETS: tuple[tuple[str, str], ...] = (
    ("analyst", "{sym} stock analyst consensus rating price target"),
    ("earnings", "{sym} earnings revenue guidance outlook"),
    ("reputable", "{sym} stock (site:reuters.com OR site:bloomberg.com OR site:wsj.com OR site:ft.com)"),
    ("risk", "{sym} stock SEC lawsuit investigation downgrade"),
)


def _fetch_google_rss(query: str, *, limit: int = 6) -> list[dict[str, str]]:
    q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "DEEPSPACE-TERMINAL/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
        root = ET.fromstring(raw)
        items: list[dict[str, str]] = []
        for item in root.findall(".//item")[:limit]:
            title_el = item.find("title")
            pub = item.find("pubDate")
            link = item.find("link")
            desc = item.find("description")
            title = unescape(title_el.text or "") if title_el is not None else ""
            title = re.sub(r"\s+", " ", title).strip()
            if not title:
                continue
            snippet = ""
            if desc is not None and desc.text:
                snippet = re.sub(r"<[^>]+>", " ", unescape(desc.text))
                snippet = re.sub(r"\s+", " ", snippet).strip()[:400]
            items.append(
                {
                    "title": title[:300],
                    "snippet": snippet,
                    "published": (pub.text or "")[:80] if pub is not None else "",
                    "link": (link.text or "")[:500] if link is not None else "",
                }
            )
        return items
    except Exception:
        return []


def _guess_outlet(title: str, link: str) -> str:
    blob = f"{title} {link}".lower()
    for name in ("reuters", "bloomberg", "wsj", "wall street journal", "financial times", "cnbc", "barron"):
        if name in blob:
            return name.title()
    if " - " in title:
        return title.rsplit(" - ", 1)[-1].strip()[:40]
    return "News"


def fetch_consensus_research(symbol: str, *, per_query: int = 5) -> dict[str, Any]:
    sym = str(symbol or "").strip().upper()
    if not sym:
        return {"ok": False, "error": "symbol required", "items": [], "by_bucket": {}}

    seen: set[str] = set()
    merged: list[dict[str, str]] = []
    by_bucket: dict[str, list[dict[str, str]]] = {k: [] for k, _ in _QUERY_BUCKETS}

    for bucket, template in _QUERY_BUCKETS:
        q = template.format(sym=sym)
        for row in _fetch_google_rss(q, limit=per_query):
            key = row["title"].lower()
            if key in seen:
                continue
            seen.add(key)
            row = {**row, "bucket": bucket, "outlet": _guess_outlet(row["title"], row.get("link", ""))}
            by_bucket[bucket].append(row)
            merged.append(row)

    if not merged:
        fallback = fetch_news_outlook(sym, limit=8)
        for row in fallback.get("items") or []:
            key = row.get("title", "").lower()
            if key in seen:
                continue
            seen.add(key)
            enriched = {
                **row,
                "bucket": "general",
                "snippet": "",
                "outlet": _guess_outlet(row.get("title", ""), row.get("link", "")),
            }
            by_bucket.setdefault("general", []).append(enriched)
            merged.append(enriched)

    return {
        "ok": True,
        "symbol": sym,
        "source": "google_news_rss_multi",
        "items": merged[:24],
        "by_bucket": {k: v for k, v in by_bucket.items() if v},
        "count": len(merged),
    }


def format_consensus_block(payload: dict[str, Any]) -> str:
    if not payload.get("items"):
        return (
            "Automated web consensus pass returned no headlines. "
            "Reason from company_intel JSON only and state that the news pass was empty."
        )
    lines = [
        "Automated web consensus pass (Google News RSS — tier-1 outlets when matched). "
        "These are narrative signals only; cross-check every claim against company_intel JSON. "
        "Summarize: street/analyst tone, earnings narrative, reputable press angle, and risk headlines. "
        "State where headline narrative disagrees with desk scores.",
        "",
    ]
    bucket_labels = {
        "analyst": "Analyst / consensus tone",
        "earnings": "Earnings & fundamentals narrative",
        "reputable": "Tier-1 press (Reuters, Bloomberg, WSJ, FT when present)",
        "risk": "Risk / legal / downgrade",
        "general": "General headlines",
    }
    by_bucket = payload.get("by_bucket") or {}
    for bucket, label in bucket_labels.items():
        rows = by_bucket.get(bucket) or []
        if not rows:
            continue
        lines.append(f"### {label}")
        for it in rows[:6]:
            outlet = it.get("outlet") or "News"
            title = it.get("title") or ""
            snippet = it.get("snippet") or ""
            pub = it.get("published") or ""
            line = f"- [{outlet}] {title}"
            if pub:
                line += f" ({pub})"
            if snippet:
                line += f" — {snippet}"
            lines.append(line)
        lines.append("")
    return "\n".join(lines).strip()