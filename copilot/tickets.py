"""Minimal ticket helpers for Feature 5 API pre-handover checks.

Feature 6 will replace/expand this module with full TicketDesk contract.
"""

from __future__ import annotations

import re

REASONS = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}


_HANDOVER_PATTERNS = {
    "asked_for_human": [
        r"\bhuman\b",
        r"\breal person\b",
        r"\btalk to (someone|a person)\b",
        r"\bcustomer care\b",
        r"\bmanager\b",
        r"\bagent se baat\b",
        r"\binsaan se baat\b",
        r"\bkisi se baat\b",
        r"\bbanday se baat\b",
    ],
    "safety": [r"\b(shock|smoke|spark|fire|burn|injury|electric shock)\b"],
    "legal": [r"\b(lawyer|legal|court|police|consumer court|complaint)\b"],
}


def detect_handover(text: str) -> str | None:
    """Return handover reason for T4/T5 keywords, or None."""
    lowered = " ".join((text or "").lower().split())
    if not lowered:
        return None
    for reason in ("safety", "legal", "asked_for_human"):
        for pattern in _HANDOVER_PATTERNS[reason]:
            if re.search(pattern, lowered):
                return reason
    return None
