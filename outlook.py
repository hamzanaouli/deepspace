"""Deterministic rating outlook — traceable reasons for each signal."""

from __future__ import annotations

from typing import Any

from buy_signal import buy_potential


def _check_failures(scan_row: dict | None) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for c in (scan_row or {}).get("checks") or []:
        if c.get("status") != "fail":
            continue
        out.append(
            {
                "id": str(c.get("id", "")),
                "label": str(c.get("label", "Check failed")),
                "detail": str(c.get("detail", "")),
                "category": str(c.get("category", "")),
            }
        )
    return out


def _check_warnings(scan_row: dict | None) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for c in (scan_row or {}).get("checks") or []:
        if c.get("status") != "warn":
            continue
        out.append(
            {
                "id": str(c.get("id", "")),
                "label": str(c.get("label", "")),
                "detail": str(c.get("detail", "")),
            }
        )
    return out


def deterministic_outlook(
    scan_row: dict[str, Any] | None,
    headline_scores: dict[str, float],
    categories: list[dict] | None = None,
) -> dict[str, Any]:
    headline = float((scan_row or {}).get("score") or 0)
    value_s = float((scan_row or {}).get("value_score") or 0)
    quality_s = float((scan_row or {}).get("quality_score") or 0)
    flags = list((scan_row or {}).get("quality_red_flags") or [])
    bp = buy_potential(headline, value_s, quality_s, flags)

    negatives: list[dict[str, str]] = []
    positives: list[dict[str, str]] = []
    rule_trace: list[str] = []

    for i, text in enumerate(flags):
        negatives.append({"source": "quality_red_flag", "text": text, "rank": str(i + 1)})

    for cf in _check_failures(scan_row):
        negatives.append(
            {
                "source": "check_fail",
                "text": f"{cf['label']}: {cf['detail']}".strip(": "),
                "id": cf["id"],
            }
        )

    weak = sorted(categories or [], key=lambda x: float(x.get("score") or 0))
    strong = sorted(categories or [], key=lambda x: -float(x.get("score") or 0))
    for c in weak[:4]:
        sc = float(c.get("score") or 0)
        if sc < 58:
            negatives.append(
                {
                    "source": "category",
                    "text": f"{c.get('title')} scored {sc:.0f} ({c.get('band', '')})",
                    "id": str(c.get("id", "")),
                }
            )
    for c in strong[:4]:
        sc = float(c.get("score") or 0)
        if sc >= 72:
            positives.append(
                {
                    "source": "category",
                    "text": f"{c.get('title')} scored {sc:.0f}",
                    "id": str(c.get("id", "")),
                }
            )

    for cf in (scan_row or {}).get("checks") or []:
        if cf.get("status") == "pass" and cf.get("category") in ("Valuation", "Quality"):
            positives.append(
                {
                    "source": "check_pass",
                    "text": f"{cf.get('label')} — {cf.get('detail', '')}".strip(),
                    "id": str(cf.get("id", "")),
                }
            )

    sig = bp["signal"]
    if sig == "AVOID":
        if flags:
            rule_trace.append(f"Rule: AVOID — {len(flags)} quality red flag(s) present.")
        if quality_s < 50:
            rule_trace.append(f"Rule: AVOID — quality score {quality_s:.1f} is below 50.")
        if not rule_trace:
            rule_trace.append("Rule: AVOID — quality gate triggered.")
    elif sig == "PASS":
        rule_trace.append(
            f"Rule: PASS — headline {headline:.1f} below attractiveness band (value {value_s:.1f}, quality {quality_s:.1f})."
        )
    elif sig == "WATCH":
        rule_trace.append(
            f"Rule: WATCH — mixed headline {headline:.1f} (value {value_s:.1f}, quality {quality_s:.1f})."
        )
    elif sig == "BUY":
        rule_trace.append(
            f"Rule: BUY — headline {headline:.1f} with quality {quality_s:.1f} >= 65."
        )
    elif sig == "STRONG_BUY":
        rule_trace.append(
            f"Rule: STRONG_BUY — headline {headline:.1f}, value {value_s:.1f}, quality {quality_s:.1f} all >= 72."
        )

    bq = headline_scores.get("business_quality")
    gr = headline_scores.get("growth_sustainability")
    val = headline_scores.get("valuation")
    name = (scan_row or {}).get("name") or (scan_row or {}).get("ticker") or "—"

    summary_lines = [
        f"Outlook: {bp['label'].upper()} — {bp['thesis']}",
        f"Scores — headline {headline:.0f}, value {value_s:.0f}, quality {quality_s:.0f}; "
        f"business quality {bq:.0f}, growth {gr:.0f}, valuation lens {val:.0f}.",
    ]
    if sig in ("AVOID", "PASS") and negatives:
        summary_lines.append("What lowered the rating:")
        for n in negatives[:8]:
            summary_lines.append(f"  • [{n['source']}] {n['text']}")
    if rule_trace:
        summary_lines.append(rule_trace[0])
    if positives and sig not in ("AVOID",):
        summary_lines.append("Supporting strengths:")
        for p in positives[:5]:
            summary_lines.append(f"  • {p['text']}")

    return {
        "signal": bp,
        "headline": headline,
        "value_score": value_s,
        "quality_score": quality_s,
        "headline_scores": headline_scores,
        "negative_drivers": negatives,
        "positive_drivers": positives[:10],
        "rule_trace": rule_trace,
        "summary_text": "\n".join(summary_lines),
        "summary_paragraph": " ".join(summary_lines[:2]),
        "entity_name": name,
    }