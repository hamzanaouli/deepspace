"""Read and write LLM API keys in the project .env file only (never SQLite)."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = _ROOT / ".env"

# Canonical names for documentation and the Research UI
ENV_VARS = {
    "openai": "DEEPSPACE_OPENAI_API_KEY",
    "anthropic": "DEEPSPACE_ANTHROPIC_API_KEY",
    "deepseek": "DEEPSPACE_DEEPSEEK_API_KEY",
    "ollama_base": "DEEPSPACE_OLLAMA_BASE_URL",
}

LEGACY_KEY_ALIASES: dict[str, tuple[str, ...]] = {
    "openai": ("OPENAI_API_KEY",),
    "anthropic": ("ANTHROPIC_API_KEY",),
    "deepseek": ("DEEPSEEK_API_KEY",),
}

LEGACY_BASE_ALIASES: tuple[str, ...] = ("LOCAL_LLM_BASE_URL", "OLLAMA_HOST")


def reload_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(ENV_PATH, override=True)
    except ImportError:
        pass


def _read_env_lines() -> list[str]:
    if not ENV_PATH.is_file():
        return []
    with open(ENV_PATH, encoding="utf-8") as f:
        return f.read().splitlines()


def _key_hint(value: str) -> str:
    v = (value or "").strip()
    if len(v) <= 4:
        return "••••"
    return "••••" + v[-4:]


def _first_env(*names: str) -> str:
    for n in names:
        v = os.environ.get(n, "").strip()
        if v:
            return v
    return ""


def resolve_api_key(provider: str) -> str:
    provider = (provider or "openai").strip().lower()
    if provider == "local":
        return os.environ.get("LOCAL_LLM_API_KEY", "ollama")
    canonical = ENV_VARS.get(provider)
    if canonical:
        val = _first_env(canonical, *(LEGACY_KEY_ALIASES.get(provider, ())))
        if val:
            return val
    return ""


def resolve_ollama_base_url(explicit: str | None = None) -> str:
    if explicit and str(explicit).strip():
        base = str(explicit).strip().rstrip("/")
        return base if base.endswith("/v1") else f"{base}/v1"
    base = _first_env(ENV_VARS["ollama_base"], *LEGACY_BASE_ALIASES)
    if base:
        base = base.rstrip("/")
        return base if base.endswith("/v1") else f"{base}/v1"
    return "http://127.0.0.1:11434/v1"


def provider_needs_api_key(provider: str) -> bool:
    return (provider or "").strip().lower() not in ("local",)


def env_status() -> dict[str, Any]:
    reload_env()
    providers: dict[str, Any] = {}
    for prov, var in ENV_VARS.items():
        if prov == "ollama_base":
            continue
        val = _first_env(var, *(LEGACY_KEY_ALIASES.get(prov, ())))
        providers[prov] = {
            "env_var": var,
            "configured": bool(val),
            "hint": _key_hint(val) if val else None,
        }
    ollama_url = _first_env(ENV_VARS["ollama_base"], *LEGACY_BASE_ALIASES)
    providers["local"] = {
        "env_var": None,
        "configured": True,
        "needs_key": False,
        "base_url_env": ENV_VARS["ollama_base"],
        "base_url_set": bool(ollama_url),
        "base_url_hint": ollama_url or "http://127.0.0.1:11434/v1 (default)",
    }
    return {
        "ok": True,
        "env_path": str(ENV_PATH),
        "env_vars": ENV_VARS,
        "providers": providers,
    }


_ENV_LINE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


def merge_env_updates(updates: dict[str, str]) -> dict[str, Any]:
    """Merge KEY=value pairs into .env without logging values."""
    if not updates:
        return {"ok": False, "error": "No keys provided."}
    allowed = set(ENV_VARS.values())
    clean: dict[str, str] = {}
    for k, v in updates.items():
        key = str(k).strip()
        if key not in allowed:
            continue
        val = str(v).strip()
        if not val:
            continue
        clean[key] = val
    if not clean:
        return {"ok": False, "error": "No allowed keys to write."}

    lines = _read_env_lines()
    seen: set[str] = set()
    new_lines: list[str] = []
    for line in lines:
        m = _ENV_LINE.match(line)
        if m and m.group(1) in clean:
            new_lines.append(f"{m.group(1)}={clean[m.group(1)]}")
            seen.add(m.group(1))
        else:
            new_lines.append(line)
    for key, val in clean.items():
        if key not in seen:
            if new_lines and new_lines[-1].strip():
                new_lines.append("")
            new_lines.append(f"{key}={val}")
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    ENV_PATH.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    reload_env()
    status = env_status()
    return {"ok": True, "written": list(clean.keys()), "status": status}