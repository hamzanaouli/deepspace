"""Lightweight public news snippets for research agent web pass."""

from __future__ import annotations

import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape
from typing import Any


def fetch_news_outlook(symbol: str, *, limit: int = 8) -> dict[str, Any]:
    sym = str(symbol or "").strip().upper()
    if not sym:
        return {"ok": False, "error": "symbol required", "items": []}
    q = urllib.parse.quote(f"{sym} stock earnings outlook")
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
            title = unescape(title_el.text or "") if title_el is not None else ""
            title = re.sub(r"\s+", " ", title).strip()
            if not title:
                continue
            items.append(
                {
                    "title": title[:300],
                    "published": (pub.text or "")[:80] if pub is not None else "",
                    "link": (link.text or "")[:500] if link is not None else "",
                }
            )
        return {"ok": True, "symbol": sym, "items": items, "source": "google_news_rss"}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "items": []}