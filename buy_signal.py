"""Buy potential signal from balanced value/quality scores."""

from __future__ import annotations


def buy_potential(
    headline: float,
    value_score: float,
    quality_score: float,
    quality_red_flags: list[str] | None = None,
) -> dict[str, str]:
    flags = quality_red_flags or []
    if flags or quality_score < 50:
        return {
            "signal": "AVOID",
            "label": "Avoid",
            "thesis": flags[0] if flags else "Quality concerns dominate the picture.",
        }
    if headline >= 80 and value_score >= 72 and quality_score >= 72:
        return {
            "signal": "STRONG_BUY",
            "label": "Strong opportunity",
            "thesis": "Attractive valuation with solid business quality.",
        }
    if headline >= 72 and quality_score >= 65:
        return {
            "signal": "BUY",
            "label": "Buy",
            "thesis": "Favorable balance of price and fundamentals.",
        }
    if headline >= 55 or (value_score >= 60 and quality_score >= 70):
        return {
            "signal": "WATCH",
            "label": "Watch",
            "thesis": "Mixed picture — monitor for a better entry or improving trends.",
        }
    return {
        "signal": "PASS",
        "label": "Pass",
        "thesis": "Does not meet minimum attractiveness thresholds.",
    }