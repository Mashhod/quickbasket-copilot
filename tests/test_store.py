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


# --- R2: order lookup and enrichment ---


def test_R2_get_order_returns_enriched_order() -> None:
    order = make_store().get_order("QB 1001")
    assert order is not None
    assert order["order_id"] == "QB-1001"
    assert set(order) == {
        "order_id",
        "customer_name",
        "phone",
        "area",
        "note",
        "status",
        "placed_on",
        "delivered_on",
        "items",
        "delivery_fee",
        "total",
    }
    assert order["customer_name"] == "Ayesha Siddiqui"
    assert order["area"] == "Gulshan-e-Iqbal"
    assert order["status"] == "delivered"
    assert order["placed_on"] == "2026-12-19"
    assert order["delivered_on"] == "2026-12-20"
    assert order["delivery_fee"] == 150
    assert order["total"] == 3020
    assert order["items"] == [
        {
            "sku": "F-102",
            "name": "Fresh milk (1 litre)",
            "category": "fresh",
            "qty": 2,
            "price": 260,
            "line_total": 520,
        },
        {
            "sku": "G-201",
            "name": "Basmati rice (5 kg)",
            "category": "grocery",
            "qty": 1,
            "price": 2350,
            "line_total": 2350,
        },
    ]


@pytest.mark.parametrize("order_id", ["QB-9999", "QB-10", "nonsense", ""])
def test_R2_unknown_order_returns_none(order_id: str) -> None:
    assert make_store().get_order(order_id) is None


# --- R6: product search ---


def test_R6_find_products_by_partial_name_case_insensitive() -> None:
    results = make_store().find_products("BASMATI")
    assert len(results) == 1
    assert results[0]["sku"] == "G-201"
    assert set(results[0]) == {"sku", "name", "category", "price", "in_stock"}
    assert results[0]["price"] == 2350
    assert results[0]["in_stock"] is True


def test_R6_find_products_by_sku_case_insensitive() -> None:
    results = make_store().find_products("e-401")
    assert len(results) == 1
    assert results[0]["sku"] == "E-401"
    assert results[0]["name"] == "Electric kettle"
    assert results[0]["category"] == "electronics"
    assert results[0]["price"] == 6500


def test_R6_find_products_max_five_results() -> None:
    results = make_store().find_products("a")
    assert len(results) <= 5


def test_R6_empty_query_returns_nothing() -> None:
    assert make_store().find_products("") == []
    assert make_store().find_products("   ") == []
