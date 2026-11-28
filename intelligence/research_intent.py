"""Detect when a user message should trigger a public consensus / news pass."""

from __future__ import annotations

import re

# Phrases that mean: pull street/media narrative, not JSON-only chat.
_RESEARCH_CONSENSUS = re.compile(
    r"(?:"
    r"do\s+research(?:\s+and|\s+on|\s+into)?|research\s+(?:on|into|about|whether|and)|"
    r"good\s+buy|worth\s+buying|should\s+i\s+buy|is\s+it\s+a\s+buy|"
    r"buy\s+or\s+sell|investment\s+thesis|"
    r"consensus|street\s+view|analyst\s+(?:view|rating|consensus)|"
    r"what\s+(?:do|does)\s+(?:the\s+)?(?:street|analysts)|"
    r"meat\s+and\s+potatoes|headlines?\s+and\s+narrative"
    r")",
    re.IGNORECASE,
)


def user_wants_consensus_pass(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    return bool(_RESEARCH_CONSENSUS.search(t))