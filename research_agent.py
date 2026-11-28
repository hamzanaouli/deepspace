"""OpenAI research chat grounded on company intel JSON."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_FALLBACK = """You are the DEEPSPACE TERMINAL research agent.
Use ONLY provided JSON. Mark missing data unavailable. No buy/sell orders."""


def _system_prompt() -> str:
    path = Path(__file__).resolve().parent / "prompts" / "research_agent_system.md"
    if path.is_file():
        return path.read_text(encoding="utf-8")[:100_000]
    return _FALLBACK


def research_chat(
    messages: list[dict[str, str]],
    context: dict[str, Any],
    *,
    api_key: str | None = None,
    model: str | None = None,
) -> dict[str, Any]:
    api_key = (api_key or os.environ.get("OPENAI_API_KEY", "")).strip()
    system = _system_prompt()
    if not api_key:
        brief = context.get("executive_brief") or "No executive brief available."
        return {
            "ok": True,
            "mode": "offline",
            "reply": (
                "OpenAI is not configured — paste your API key under Research settings "
                "(browser session) or set OPENAI_API_KEY in .env.\n\n"
                "Offline executive brief:\n\n" + brief
            ),
        }
    try:
        from openai import OpenAI
    except ImportError:
        return {"ok": False, "error": "Install openai package for research chat."}

    client = OpenAI(api_key=api_key)
    ctx_text = json.dumps(context, default=str)[:120_000]
    api_messages = [
        {"role": "system", "content": system},
        {"role": "system", "content": f"Company intel JSON:\n{ctx_text}"},
    ]
    for m in messages[-24:]:
        role = m.get("role", "user")
        if role not in ("user", "assistant"):
            role = "user"
        api_messages.append({"role": role, "content": str(m.get("content", ""))[:8000]})

    try:
        resp = client.chat.completions.create(
            model=(model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")),
            messages=api_messages,
            temperature=0.25,
            max_tokens=2000,
        )
        text = resp.choices[0].message.content or ""
        return {"ok": True, "mode": "openai", "reply": text}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}