"""Discover models from a local Ollama server (host/port only — not a model name)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from intelligence.env_config import resolve_ollama_base_url


def ollama_root_from_openai_base(base_url: str | None) -> str:
    """OpenAI client uses .../v1; Ollama's /api/tags lives on the root."""
    raw = (base_url or resolve_ollama_base_url()).strip().rstrip("/")
    if raw.endswith("/v1"):
        return raw[:-3]
    return raw


def list_ollama_models(base_url: str | None = None) -> dict[str, Any]:
    root = ollama_root_from_openai_base(base_url)
    url = f"{root}/api/tags"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "DEEPSPACE-TERMINAL/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        return {
            "ok": False,
            "error": f"Cannot reach Ollama at {root}. Is it running? ({exc.reason})",
            "root_url": root,
            "models": [],
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "root_url": root, "models": []}

    models = []
    for item in data.get("models") or []:
        name = str(item.get("name") or "").strip()
        if name:
            models.append({"id": name, "label": name})
    models.sort(key=lambda m: m["id"].lower())
    return {
        "ok": True,
        "root_url": root,
        "openai_base_url": root if root.endswith("/v1") else f"{root}/v1",
        "models": models,
        "count": len(models),
    }