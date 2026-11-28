"""SQLite store for intraday bars and annual financial points."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "deepspace_market.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS price_bars (
    symbol TEXT NOT NULL,
    interval TEXT NOT NULL,
    ts INTEGER NOT NULL,
    open REAL,
    high REAL,
    low REAL,
    close REAL,
    volume REAL,
    source TEXT,
    ingested_at INTEGER NOT NULL,
    PRIMARY KEY (symbol, interval, ts)
);
CREATE INDEX IF NOT EXISTS idx_price_sym_int ON price_bars(symbol, interval, ts);

CREATE TABLE IF NOT EXISTS financial_points (
    symbol TEXT NOT NULL,
    metric TEXT NOT NULL,
    period_end TEXT NOT NULL,
    period_type TEXT NOT NULL,
    value REAL,
    unit TEXT,
    source TEXT,
    ingested_at INTEGER NOT NULL,
    PRIMARY KEY (symbol, metric, period_end, period_type)
);
CREATE INDEX IF NOT EXISTS idx_fin_sym ON financial_points(symbol, metric, period_end);

CREATE TABLE IF NOT EXISTS ingest_meta (
    symbol TEXT NOT NULL,
    dataset TEXT NOT NULL,
    last_ingested_at INTEGER NOT NULL,
    bar_count INTEGER,
    PRIMARY KEY (symbol, dataset)
);
"""


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    return conn


def ingest_meta(symbol: str, dataset: str) -> int | None:
    with _conn() as conn:
        row = conn.execute(
            "SELECT last_ingested_at FROM ingest_meta WHERE symbol=? AND dataset=?",
            (symbol.upper(), dataset),
        ).fetchone()
    return int(row["last_ingested_at"]) if row else None


def set_ingest_meta(symbol: str, dataset: str, bar_count: int) -> None:
    now = int(time.time())
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO ingest_meta(symbol, dataset, last_ingested_at, bar_count)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(symbol, dataset) DO UPDATE SET
                last_ingested_at=excluded.last_ingested_at,
                bar_count=excluded.bar_count
            """,
            (symbol.upper(), dataset, now, bar_count),
        )


def upsert_price_bars(symbol: str, interval: str, rows: list[dict[str, Any]], source: str) -> int:
    now = int(time.time())
    sym = symbol.upper()
    with _conn() as conn:
        conn.executemany(
            """
            INSERT INTO price_bars(symbol, interval, ts, open, high, low, close, volume, source, ingested_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(symbol, interval, ts) DO UPDATE SET
                open=excluded.open, high=excluded.high, low=excluded.low,
                close=excluded.close, volume=excluded.volume,
                source=excluded.source, ingested_at=excluded.ingested_at
            """,
            [
                (
                    sym,
                    interval,
                    int(r["ts"]),
                    r.get("open"),
                    r.get("high"),
                    r.get("low"),
                    r.get("close"),
                    r.get("volume"),
                    source,
                    now,
                )
                for r in rows
            ],
        )
    return len(rows)


def upsert_financial_points(
    symbol: str,
    metric: str,
    points: list[tuple[str, float]],
    *,
    period_type: str = "annual",
    unit: str = "usd",
    source: str = "yfinance",
) -> int:
    now = int(time.time())
    sym = symbol.upper()
    with _conn() as conn:
        for period_end, value in points:
            conn.execute(
                """
                INSERT INTO financial_points(symbol, metric, period_end, period_type, value, unit, source, ingested_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(symbol, metric, period_end, period_type) DO UPDATE SET
                    value=excluded.value, unit=excluded.unit,
                    source=excluded.source, ingested_at=excluded.ingested_at
                """,
                (sym, metric, period_end, period_type, value, unit, source, now),
            )
    return len(points)


def price_bars(symbol: str, interval: str, limit: int = 5000) -> list[dict[str, Any]]:
    sym = symbol.upper()
    with _conn() as conn:
        rows = conn.execute(
            """
            SELECT ts, open, high, low, close, volume, source
            FROM price_bars
            WHERE symbol=? AND interval=?
            ORDER BY ts ASC
            LIMIT ?
            """,
            (sym, interval, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def financial_series(symbol: str, metric: str, period_type: str = "annual") -> list[dict[str, Any]]:
    sym = symbol.upper()
    with _conn() as conn:
        rows = conn.execute(
            """
            SELECT period_end, value, unit, source, ingested_at
            FROM financial_points
            WHERE symbol=? AND metric=? AND period_type=?
            ORDER BY period_end ASC
            """,
            (sym, metric, period_type),
        ).fetchall()
    return [dict(r) for r in rows]