"""Multi-provider research chat grounded on company intel JSON."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from intelligence.web_outlook import fetch_news_outlook

_FALLBACK = """You are the DEEPSPACE TERMINAL research agent.
Use ONLY provided JSON. Mark missing data unavailable. No buy/sell orders."""


def _system_prompt() -> str:
    path = Path(__file__).resolve().parent / "prompts" / "research_agent_system.md"
    if path.is_file():
        return path.read_text(encoding="utf-8")[:100_000]
    return _FALLBACK


def _build_messages(
    messages: list[dict[str, str]],
    context: dict[str, Any],
    *,
    web_research: bool,
    symbol: str,
) -> tuple[str, list[dict[str, str]]]:
    system = _system_prompt()
    ctx_text = json.dumps(context, default=str)[:120_000]
    blocks = [
        system,
        (
            "The user already has the full company_intel bundle loaded in this session — "
            "category scores, structured metrics, red flags, opportunities, and "
            "deterministic_outlook. Start from that evidence. When asked for opinion, "
            "state thesis, risks, and what would change your view."
        ),
        f"Company intel JSON:\n{ctx_text}",
    ]
    if web_research:
        news = fetch_news_outlook(symbol)
        if news.get("items"):
            lines = [f"- {it['title']}" for it in news["items"][:8]]
            blocks.append(
                "Public news headline pass (unverified narrative — cross-check vs JSON):\n"
                + "\n".join(lines)
            )
        else:
            blocks.append(
                "Web outlook requested but headline fetch returned no items. "
                "Reason from JSON only and say news pass was empty."
            )
    system_text = "\n\n".join(blocks)

    api_messages: list[dict[str, str]] = []
    for m in messages[-24:]:
        role = m.get("role", "user")
        if role not in ("user", "assistant"):
            role = "user"
        api_messages.append({"role": role, "content": str(m.get("content", ""))[:8000]})
    return system_text, api_messages


def _chat_openai_compatible(
    system: str,
    messages: list[dict[str, str]],
    *,
    api_key: str,
    model: str,
    base_url: str | None,
) -> dict[str, Any]:
    try:
        from openai import OpenAI
    except ImportError:
        return {"ok": False, "error": "Install openai package for this provider."}

    kwargs: dict[str, Any] = {"api_key": api_key or "not-needed"}
    if base_url:
        kwargs["base_url"] = base_url.rstrip("/")
    client = OpenAI(**kwargs)
    api_messages = [{"role": "system", "content": system}] + messages
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=api_messages,
            temperature=0.25,
            max_tokens=2500,
        )
        text = resp.choices[0].message.content or ""
        return {"ok": True, "mode": "openai_compatible", "reply": text, "provider": kwargs.get("base_url") or "openai"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _chat_anthropic(system: str, messages: list[dict[str, str]], *, api_key: str, model: str) -> dict[str, Any]:
    try:
        import anthropic
    except ImportError:
        return {"ok": False, "error": "Install anthropic package for Claude models."}

    client = anthropic.Anthropic(api_key=api_key)
    # Drop empty assistant turns; map to Anthropic format
    amessages: list[dict[str, str]] = []
    for m in messages:
        role = "assistant" if m["role"] == "assistant" else "user"
        amessages.append({"role": role, "content": m["content"]})

    try:
        resp = client.messages.create(
            model=model,
            max_tokens=2500,
            system=system[:180_000],
            messages=amessages,
            temperature=0.25,
        )
        parts = []
        for block in resp.content:
            if getattr(block, "type", None) == "text":
                parts.append(block.text)
        text = "".join(parts)
        return {"ok": True, "mode": "anthropic", "reply": text, "provider": "anthropic"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def research_chat(
    messages: list[dict[str, str]],
    context: dict[str, Any],
    *,
    api_key: str | None = None,
    model: str | None = None,
    provider: str | None = None,
    base_url: str | None = None,
    web_research: bool = False,
    symbol: str = "",
) -> dict[str, Any]:
    provider = (provider or os.environ.get("LLM_PROVIDER", "openai")).strip().lower()
    model = (model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")).strip()
    symbol = symbol or str(context.get("symbol") or context.get("ticker") or "AAPL")

    system, api_messages = _build_messages(
        messages, context, web_research=web_research, symbol=symbol.split(":")[-1]
    )

    key = (api_key or "").strip()
    if not key:
        if provider == "local":
            key = os.environ.get("LOCAL_LLM_API_KEY", "ollama")
        elif provider == "openai":
            key = os.environ.get("OPENAI_API_KEY", "").strip()
        elif provider == "anthropic":
            key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        elif provider == "deepseek":
            key = os.environ.get("DEEPSEEK_API_KEY", "").strip()

    if not key and provider != "local":
        brief = context.get("executive_brief") or "No executive brief available."
        outlook = context.get("deterministic_outlook") or {}
        sig = outlook.get("signal") or outlook.get("headline") or ""
        return {
            "ok": True,
            "mode": "offline",
            "reply": (
                "No model API key saved. Add a provider key in Research settings, "
                "or set keys in .env.\n\n"
                f"Preloaded assessment: {sig}\n\n"
                "Executive brief:\n\n" + brief
            ),
        }

    if provider == "anthropic":
        return _chat_anthropic(system, api_messages, api_key=key, model=model)

    resolved_base = (base_url or "").strip() or None
    if provider == "deepseek" and not resolved_base:
        resolved_base = "https://api.deepseek.com"
    if provider == "local" and not resolved_base:
        resolved_base = os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")

    if provider in ("openai", "deepseek", "local", ""):
        return _chat_openai_compatible(
            system,
            api_messages,
            api_key=key if provider != "local" else (key or "ollama"),
            model=model,
            base_url=resolved_base if provider in ("deepseek", "local") else None,
        )

    return {"ok": False, "error": f"Unknown provider: {provider}"}