#!/usr/bin/env python3
"""Export Flask DEEPSPACE TERMINAL pages + static assets into terminal-brief/public."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "terminal-brief" / "public"
PAGES = ROOT / "templates"
STATIC = ROOT / "static"

sys.path.insert(0, str(ROOT))

TERMINAL_ROUTES = [
    ("/screener", "screener"),
    ("/desk", "desk"),
    ("/intel", "intel"),
    ("/research", "research"),
    ("/reference", "reference"),
    ("/docs", "docs"),
]


def main() -> None:
    from app import app

    pages_dir = OUT / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    data_dir = OUT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    static_out = OUT / "static"
    if static_out.exists():
        shutil.rmtree(static_out)
    shutil.copytree(STATIC, static_out)

    logo = ROOT / "agent logo.png"
    if logo.is_file():
        shutil.copy2(logo, static_out / "agent-logo.png")

    with app.test_client() as client:
        for route, name in TERMINAL_ROUTES:
            resp = client.get(route)
            html = resp.get_data(as_text=True)
            html = html.replace("terminal.css?v=598524", "terminal.css")
            html = html.replace("terminal.js?v=598524", "terminal.js")
            html = html.replace("?v=598523", "")
            html = html.replace("?v=598524", "")
            (pages_dir / f"{name}.html").write_text(html, encoding="utf-8")
            print(f"wrote pages/{name}.html ({len(html)} bytes)")

    try:
        from screener_logic import run_leaderboard

        payload = run_leaderboard(limit=500)
        (data_dir / "leaderboard.json").write_text(json.dumps(payload, default=str), encoding="utf-8")
        print("wrote data/leaderboard.json")
    except Exception as exc:
        print("leaderboard export skipped:", exc)

    print("Done — public export ready for deepspace deploy.")


if __name__ == "__main__":
    main()