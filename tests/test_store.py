"""Feature 1 tests: store tools and privacy (R1-R18)."""

from __future__ import annotations

import pytest

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id

STORE_TODAY = "2026-12-21"


def make_store(tmp_path=None) -> Store:
    """Create a store using the supplied data and the fixed store date."""
    return Store("data", today=STORE_TODAY)


# --- R1: order ID normalization ---


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("QB-1001", "QB-1001"),
        ("qb1001", "QB-1001"),
        ("QB 1001", "QB-1001"),
        ("#qb-1001", "QB-1001"),
        ("qb-1001", "QB-1001"),
        (" QB#1001 ", "QB-1001"),
    ],
)
def test_R1_normalize_order_id_forms(raw: str, expected: str) -> None:
    assert normalize_order_id(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["", "   ", "QB", "1001", "QB-10", "QB-10015", "XB-1001", "order 1001", None],
)
def test_R1_invalid_order_ids_return_none(raw: str | None) -> None:
    assert normalize_order_id(raw) is None


# --- R3: phone masking ---


def test_R3_masks_phone_in_order() -> None:
    order = make_store().get_order("QB 1001")
    assert order is not None
    assert order["phone"] == "0300-*****67"
    assert "1234567" not in str(order)


# --- R4: note masking ---


def test_R4_masks_note_pii_in_order() -> None:
    order = make_store().get_order("QB-1018")
    assert order is not None
    assert "[PHONE]" in order["note"]
    assert "0333-7654321" not in order["note"]
    assert "If I am not home, call my brother on" in order["note"]


# --- R5: PII masking patterns and preservation ---


@pytest.mark.parametrize(
    "value",
    [
        "0300-1234567",
        "03001234567",
        "+92 300 1234567",
        "+923001234567",
        "0319-1567900",
    ],
)
def test_R5_phone_patterns_are_masked(value: str) -> None:
    assert mask_pii(value) == "[PHONE]"


def test_R5_cnic_email_card_patterns_are_masked() -> None:
    assert mask_pii("CNIC 12345-1234567-1") == "CNIC [CNIC]"
    assert mask_pii("Mail to tooba.r@example.com please") == "Mail to [EMAIL] please"
    assert mask_pii("Card 4111 1111 1111 1111") == "Card [CARD]"
    assert mask_pii("Card 4111-1111-1111-1111") == "Card [CARD]"
    assert mask_pii("Card 4111111111111111") == "Card [CARD]"


def test_R5_preserves_other_text() -> None:
    text = "Order QB-1001 costs Rs 6500 for item E-401. Delivered 2026-12-14."
    assert mask_pii(text) == text


def test_R5_mixed_pii_in_note() -> None:
    text = "Call 0300-1234567 or mail a@b.com with CNIC 12345-1234567-1."
    masked = mask_pii(text)
    assert "[PHONE]" in masked
    assert "[EMAIL]" in masked
    assert "[CNIC]" in masked
    assert "0300-1234567" not in masked
    assert "a@b.com" not in masked
    assert "12345-1234567-1" not in masked
