"""Multi-provider research chat grounded on company intel JSON."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from intelligence.research_intent import user_wants_consensus_pass
from intelligence.web_consensus import fetch_consensus_research, format_consensus_block

_FALLBACK = """You are the DEEPSPACE TERMINAL research agent.
Use ONLY provided JSON. Mark missing data unavailable. No buy/sell orders."""


def _system_prompt() -> str:
    path = Path(__file__).resolve().parent / "prompts" / "research_agent_system.md"
    if path.is_file():
        return path.read_text(encoding="utf-8")[:100_000]
    return _FALLBACK


def _last_user_text(messages: list[dict[str, str]]) -> str:
    for m in reversed(messages):
        if m.get("role") == "user":
            return str(m.get("content", ""))
    return ""


def _build_messages(
    messages: list[dict[str, str]],
    context: dict[str, Any],
    *,
    web_research: bool,
    symbol: str,
) -> tuple[str, list[dict[str, str]], dict[str, Any]]:
    system = _system_prompt()
    ctx_text = json.dumps(context, default=str)[:120_000]
    last_user = _last_user_text(messages)
    use_web = web_research or user_wants_consensus_pass(last_user)
    meta: dict[str, Any] = {
        "web_pass_used": use_web,
        "web_pass_trigger": "checkbox" if web_research else ("intent" if use_web else "none"),
        "headline_count": 0,
    }
    blocks = [
        system,
        (
            "The user already has the full company_intel bundle loaded in this session — "
            "category scores, structured metrics, red flags, opportunities, and "
            "deterministic_outlook. Start from that evidence. When asked for opinion, "
            "state thesis, risks, and what would change your view."
        ),
        (
            "When the user asks for research, whether something is a good buy, consensus, "
            "or street view, you MUST use the web consensus block (when provided) plus JSON. "
            "Separate: (1) desk/fundamental evidence from JSON, (2) headline/street narrative "
            "from articles, (3) your synthesis — explicitly flag conflicts. Never invent figures."
        ),
        f"Company intel JSON:\n{ctx_text}",
    ]
    if use_web:
        news = fetch_consensus_research(symbol)
        meta["headline_count"] = news.get("count") or len(news.get("items") or [])
        blocks.append(format_consensus_block(news))
    system_text = "\n\n".join(blocks)

    api_messages: list[dict[str, str]] = []
    for m in messages[-24:]:
        role = m.get("role", "user")
        if role not in ("user", "assistant"):
            role = "user"
        api_messages.append({"role": role, "content": str(m.get("content", ""))[:8000]})
    return system_text, api_messages, meta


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
        msg = resp.choices[0].message
        text = (msg.content or "").strip()
        if not text:
            reasoning = (getattr(msg, "reasoning", None) or "").strip()
            if reasoning:
                text = reasoning[-6000:].strip()
        if not text:
            return {
                "ok": False,
                "error": (
                    "Model returned an empty reply (common with Ollama thinking models over /v1). "
                    "Use Local provider (native Ollama), pick qwen2.5-coder, or disable thinking in Ollama."
                ),
            }
        return {"ok": True, "mode": "openai_compatible", "reply": text, "provider": kwargs.get("base_url") or "openai"}
    except Exception as exc:
        msg = str(exc)
        low = msg.lower()
        if "not found" in low and "model" in low:
            msg = (
                f"Ollama does not have model «{model}». "
                "In Research → Model, use «Refresh from Ollama» and pick an installed name, "
                "or run `ollama pull <model>` in a terminal."
            )
        return {"ok": False, "error": msg}


def _chat_ollama_native(
    system: str,
    messages: list[dict[str, str]],
    *,
    model: str,
    base_url: str | None,
) -> dict[str, Any]:
    from intelligence.env_config import resolve_ollama_base_url

    root = resolve_ollama_base_url(base_url).rstrip("/")
    if root.endswith("/v1"):
        root = root[:-3]
    chat_url = f"{root}/api/chat"
    ollama_messages: list[dict[str, str]] = [
        {"role": "system", "content": system[:48_000]},
    ]
    for m in messages:
        role = m.get("role", "user")
        if role not in ("user", "assistant"):
            role = "user"
        ollama_messages.append({"role": role, "content": str(m.get("content", ""))[:8000]})
    payload = {
        "model": model,
        "messages": ollama_messages,
        "stream": False,
        "think": False,
        "options": {"temperature": 0.25, "num_predict": 2048},
    }
    try:
        req = urllib.request.Request(
            chat_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "DEEPSPACE-TERMINAL/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = (data.get("message") or {}).get("content") or ""
        text = str(text).strip()
        if not text:
            return {"ok": False, "error": "Ollama returned empty content. Try qwen2.5-coder or a larger model."}
        return {"ok": True, "mode": "ollama_native", "reply": text, "provider": root}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:400]
        return {"ok": False, "error": f"Ollama HTTP {exc.code}: {body}"}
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

    system, api_messages, build_meta = _build_messages(
        messages, context, web_research=web_research, symbol=symbol.split(":")[-1]
    )

    from intelligence.env_config import resolve_api_key

    key = (api_key or "").strip() or resolve_api_key(provider)

    if not key and provider != "local":
        brief = context.get("executive_brief") or "No executive brief available."
        outlook = context.get("deterministic_outlook") or {}
        sig = outlook.get("signal") or outlook.get("headline") or ""
        return {
            "ok": True,
            "mode": "offline",
            "reply": (
            "No API key for this provider. Add keys in Research → API Keys "
            f"(project .env — see DEEPSPACE_* variables). Provider: {provider}.\n\n"
                f"Preloaded assessment: {sig}\n\n"
                "Executive brief:\n\n" + brief
            ),
        }

    def _with_meta(result: dict[str, Any]) -> dict[str, Any]:
        if result.get("ok"):
            result["meta"] = {**(result.get("meta") or {}), **build_meta}
        return result

    if provider == "anthropic":
        return _with_meta(_chat_anthropic(system, api_messages, api_key=key, model=model))

    resolved_base = (base_url or "").strip() or None
    if provider == "deepseek" and not resolved_base:
        resolved_base = "https://api.deepseek.com"
    if provider == "local":
        from intelligence.env_config import resolve_ollama_base_url

        resolved_base = resolve_ollama_base_url(resolved_base)

    if provider == "local":
        return _with_meta(_chat_ollama_native(system, api_messages, model=model, base_url=resolved_base))

    if provider in ("openai", "deepseek", ""):
        return _with_meta(
            _chat_openai_compatible(
                system,
                api_messages,
                api_key=key,
                model=model,
                base_url=resolved_base if provider == "deepseek" else None,
            )
        )

    return {"ok": False, "error": f"Unknown provider: {provider}"}