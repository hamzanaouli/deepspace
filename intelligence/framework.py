"""15-category intelligence framework metadata for DeepSpace terminal."""

from __future__ import annotations

FRAMEWORK_SECTIONS = [
    {
        "id": "profitability",
        "title": "Profitability & Financial Performance",
        "weight": 12,
        "brief": "Revenue, margins, returns, and cash conversion versus history and peers.",
        "sources": ["tradingview", "yfinance"],
    },
    {
        "id": "growth",
        "title": "Growth Potential",
        "weight": 12,
        "brief": "Historical and forward growth, R&D, and market expansion signals.",
        "sources": ["tradingview", "yfinance"],
    },
    {
        "id": "financial_health",
        "title": "Financial Health",
        "weight": 10,
        "brief": "Liquidity, leverage, and resilience through cycles.",
        "sources": ["tradingview", "yfinance"],
    },
    {
        "id": "valuation",
        "title": "Valuation",
        "weight": 12,
        "brief": "Price versus earnings, cash flow, assets, and peers.",
        "sources": ["tradingview"],
    },
    {
        "id": "efficiency",
        "title": "Operational Efficiency",
        "weight": 10,
        "brief": "Asset turnover, working capital, and expense discipline.",
        "sources": ["tradingview", "yfinance"],
    },
    {
        "id": "employees",
        "title": "Employee Treatment",
        "weight": 8,
        "brief": "Workforce scale and trends from public disclosures.",
        "sources": ["yfinance", "filings"],
    },
    {
        "id": "management",
        "title": "Management & Governance",
        "weight": 8,
        "brief": "Capital allocation, payouts, and governance proxies.",
        "sources": ["tradingview", "yfinance"],
    },
    {
        "id": "competitive",
        "title": "Competitive Advantage",
        "weight": 8,
        "brief": "Market position and peer-relative strength.",
        "sources": ["tradingview"],
    },
    {
        "id": "capital",
        "title": "Capital Allocation",
        "weight": 7,
        "brief": "Reinvestment, buybacks, dividends, and debt paydown.",
        "sources": ["yfinance", "tradingview"],
    },
    {
        "id": "risk",
        "title": "Risk Assessment",
        "weight": 7,
        "brief": "Financial, operational, and accounting red flags.",
        "sources": ["screener", "tradingview"],
    },
    {
        "id": "industry",
        "title": "Industry Outlook",
        "weight": 3,
        "brief": "Sector growth context from scan medians.",
        "sources": ["tradingview"],
    },
    {
        "id": "shareholder",
        "title": "Shareholder Returns",
        "weight": 3,
        "brief": "Dividends, buybacks, and dilution.",
        "sources": ["tradingview", "yfinance"],
    },
    {
        "id": "sentiment",
        "title": "Market Sentiment",
        "weight": 3,
        "brief": "Short interest and price momentum proxies from scanner fields.",
        "sources": ["tradingview"],
    },
    {
        "id": "regulatory",
        "title": "Regulatory & Compliance",
        "weight": 2,
        "brief": "Filing links and sector-specific disclosure flags (light v1).",
        "sources": ["filings"],
    },
    {
        "id": "macro",
        "title": "Macroeconomic Sensitivity",
        "weight": 2,
        "brief": "Sector cyclicality versus current macro regime (proxy from sector growth).",
        "sources": ["tradingview"],
    },
]

SCORE_BANDS = [
    (90, 100, "Exceptional"),
    (80, 89, "Strong"),
    (70, 79, "Above average"),
    (60, 69, "Average"),
    (40, 59, "Below average"),
    (20, 39, "Weak"),
    (0, 19, "Critical weakness"),
]