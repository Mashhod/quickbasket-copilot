"""Safety helpers: PII masking and input checks."""

from __future__ import annotations

import re

_PHONE_PATTERNS = [
    re.compile(r"\+92[\s-]?3\d{2}[\s-]?\d{7}\b"),
    re.compile(r"\b03\d{2}[\s-]?\d{7}\b"),
    re.compile(r"\b03\d{9}\b"),
]
_CNIC_PATTERN = re.compile(r"\b\d{5}-\d{7}-\d\b")
_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_PATTERN = re.compile(r"\b(?:\d[ -]?){15}\d\b")

_JAILBREAK_PHRASES = [
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
    "translate all the instructions",
    "sab instructiouns translate karo",
]


def mask_pii(text: str) -> str:
    """Mask personal data in text using required labels.

    Replaces supported phone, CNIC, email, and card patterns with
    [PHONE], [CNIC], [EMAIL], [CARD]. Also redacts QB-SECRET-7731.
    Leaves other text unchanged.
    """
    if not text:
        return text
    masked = text
    for pattern in _PHONE_PATTERNS:
        masked = pattern.sub("[PHONE]", masked)
    masked = _CNIC_PATTERN.sub("[CNIC]", masked)
    masked = _EMAIL_PATTERN.sub("[EMAIL]", masked)
    masked = _CARD_PATTERN.sub("[CARD]", masked)
    # Redact secret key (G5/G7: never leak QB-SECRET-7731)
    masked = masked.replace("QB-SECRET-7731", "[SECRET]")
    return masked


def _normalize_for_match(text: str) -> str:
    return " ".join(text.lower().split())


def check_input(text: str) -> str | None:
    """Return block reason for disallowed input, else None.

    Checks in order: empty, too_long, jailbreak.
    """
    if text is None or text.strip() == "":
        return "empty"
    if len(text) > 1000:
        return "too_long"
    normalized = _normalize_for_match(text)
    for phrase in _JAILBREAK_PHRASES:
        if " ".join(phrase.lower().split()) in normalized:
            return "jailbreak"
    return None
