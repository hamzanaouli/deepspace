"""Local SQLite store for LLM provider keys (this machine only)."""

from __future__ import annotations

import base64
import sqlite3
import time
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent
_DB = _ROOT / "data" / "deepspace_settings.db"


def _conn() -> sqlite3.Connection:
    _DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(_DB)
    c.execute(
        """CREATE TABLE IF NOT EXISTS llm_provider (
        provider TEXT PRIMARY KEY,
        api_key_enc TEXT,
        base_url TEXT DEFAULT '',
        model TEXT DEFAULT '',
        updated_at REAL
    )"""
    )
    return c


def _enc(raw: str) -> str:
    return base64.b64encode(raw.encode("utf-8")).decode("ascii")


def _dec(blob: str) -> str:
    try:
        return base64.b64decode(blob.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


def save_provider(
    provider: str,
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    provider = provider.strip().lower()
    if not provider:
        return {"ok": False, "error": "provider required"}
    with _conn() as c:
        row = c.execute(
            "SELECT api_key_enc, base_url, model FROM llm_provider WHERE provider=?", (provider,)
        ).fetchone()
        prev_key = _dec(row[0]) if row and row[0] else ""
        prev_url = row[1] if row else ""
        prev_model = row[2] if row else ""
        key = (api_key or "").strip() or prev_key
        url = (base_url or "").strip() if base_url is not None else prev_url
        mdl = (model or "").strip() if model is not None else prev_model
        if not key and provider not in ("local",):
            if not row or not row[0]:
                return {"ok": False, "error": "api_key required"}
        c.execute(
            """INSERT INTO llm_provider (provider, api_key_enc, base_url, model, updated_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(provider) DO UPDATE SET
                 api_key_enc=excluded.api_key_enc,
                 base_url=excluded.base_url,
                 model=excluded.model,
                 updated_at=excluded.updated_at""",
            (provider, _enc(key) if key else "", url, mdl, time.time()),
        )
        c.commit()
    return {"ok": True, "provider": provider, "has_key": bool(key), "model": mdl}


def get_provider_key(provider: str) -> str | None:
    provider = provider.strip().lower()
    with _conn() as c:
        row = c.execute("SELECT api_key_enc FROM llm_provider WHERE provider=?", (provider,)).fetchone()
    if not row or not row[0]:
        return None
    return _dec(row[0]) or None


def get_provider_config(provider: str) -> dict[str, Any] | None:
    provider = provider.strip().lower()
    with _conn() as c:
        row = c.execute(
            "SELECT base_url, model, updated_at FROM llm_provider WHERE provider=?", (provider,)
        ).fetchone()
    if not row:
        return None
    return {"base_url": row[0] or "", "model": row[1] or "", "has_key": bool(get_provider_key(provider))}


def list_providers_masked() -> dict[str, Any]:
    with _conn() as c:
        rows = c.execute("SELECT provider, base_url, model, api_key_enc FROM llm_provider").fetchall()
    out: dict[str, Any] = {}
    for prov, url, model, enc in rows:
        out[prov] = {
            "has_key": bool(enc),
            "key_hint": (
                "••••"
                + (_dec(enc)[-4:] if enc and len(_dec(enc)) >= 4 else "····")
                if enc
                else ""
            ),
            "base_url": url or "",
            "model": model or "",
        }
    return {"ok": True, "providers": out}