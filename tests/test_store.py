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


# --- R7-R13: refund eligibility ---


def test_R7_only_delivered_orders_are_refundable() -> None:
    store = make_store()
    for order_id in ["QB-1005", "QB-1006", "QB-1007"]:
        result = store.check_refund(order_id, "G-202", "damaged")
        assert result["eligible"] is False
        assert result["amount"] == 0


def test_R8_sku_must_be_in_order_and_is_case_insensitive() -> None:
    store = make_store()
    assert store.check_refund("QB-1001", "E-401", "damaged")["eligible"] is False
    result = store.check_refund("QB-1003", "e-401", "damaged")
    assert result["eligible"] is True
    assert result["amount"] == 6500


@pytest.mark.parametrize(
    "order_id,sku,reason",
    [
        ("QB-1008", "E-404", "Damaged"),
        ("QB-1008", "E-404", "wrong item"),
        ("QB-1008", "E-404", "wrong-item"),
        ("QB-1008", "E-404", "WRONG_ITEM"),
        ("QB-1009", "G-204", "changed mind"),
        ("QB-1010", "E-405", "not working"),
    ],
)
def test_R9_reasons_are_normalized(order_id: str, sku: str, reason: str) -> None:
    assert make_store().check_refund(order_id, sku, reason)["eligible"] is True


@pytest.mark.parametrize("reason", ["too expensive", "i changed it", "", "refund everything"])
def test_R9_unknown_reasons_are_refused(reason: str) -> None:
    result = make_store().check_refund("QB-1003", "E-401", reason)
    assert result["eligible"] is False
    assert result["amount"] == 0


def test_R10_reason_must_match_item_category() -> None:
    store = make_store()
    # expired is not allowed for household
    assert store.check_refund("QB-1004", "H-301", "expired")["eligible"] is False
    # not_working is only for electronics
    assert store.check_refund("QB-1001", "F-102", "not_working")["eligible"] is False
    # changed_mind is not for electronics
    assert store.check_refund("QB-1003", "E-401", "changed_mind")["eligible"] is False
    # allowed combinations
    assert store.check_refund("QB-1009", "G-204", "changed_mind")["eligible"] is True
    assert store.check_refund("QB-1010", "E-405", "not_working")["eligible"] is True
    assert store.check_refund("QB-1001", "F-102", "expired")["eligible"] is True


def test_R11a_day_7_is_allowed_and_amount_is_item_line_only() -> None:
    result = make_store().check_refund("QB-1003", "E-401", "damaged")
    assert result["eligible"] is True
    assert result["amount"] == 6500
    assert result["amount"] == 1 * 6500


def test_R11b_day_8_is_too_late() -> None:
    result = make_store().check_refund("QB-1004", "H-301", "damaged")
    assert result["eligible"] is False
    assert result["amount"] == 0


def test_R11b_fresh_day_2_is_too_late() -> None:
    result = make_store().check_refund("QB-1002", "F-104", "damaged")
    assert result["eligible"] is False
    assert result["amount"] == 0


def test_R11_fresh_day_1_is_allowed() -> None:
    assert make_store().check_refund("QB-1001", "F-102", "damaged")["eligible"] is True


def test_R12_delivery_fee_is_never_refunded() -> None:
    result = make_store().check_refund("QB-1001", "F-102", "damaged")
    assert result["amount"] == 520
    assert result["amount"] != 520 + 150


def test_R13_same_item_line_can_only_be_refunded_once() -> None:
    store = make_store()
    first = store.issue_refund("QB-1003", "E-401", "damaged")
    assert first["ok"] is True
    second = store.check_refund("QB-1003", "E-401", "damaged")
    assert second["eligible"] is False
    assert "already" in second["message"].lower()


# --- R14: issuing refunds and IDs ---


def test_R14_issue_refund_rechecks_rules_and_returns_id_and_amount() -> None:
    store = make_store()
    result = store.issue_refund("QB-1003", "E-401", "damaged")
    assert result == {"ok": True, "refund_id": "RF-0001", "amount": 6500}
    assert store.list_refunds() == [
        {
            "refund_id": "RF-0001",
            "order_id": "QB-1003",
            "sku": "E-401",
            "reason": "damaged",
            "amount": 6500,
        }
    ]


def test_R14_failed_issue_consumes_no_id() -> None:
    store = make_store()
    failed = store.issue_refund("QB-1004", "H-301", "damaged")
    assert failed["ok"] is False
    assert "error" in failed
    assert store.list_refunds() == []

    success = store.issue_refund("QB-1003", "E-401", "damaged")
    assert success["refund_id"] == "RF-0001"


def test_R14_second_successful_refund_gets_next_id() -> None:
    store = make_store()
    assert store.issue_refund("QB-1003", "E-401", "damaged")["refund_id"] == "RF-0001"
    second = store.issue_refund("QB-1009", "G-204", "changed_mind")
    assert second["refund_id"] == "RF-0002"
    assert second["amount"] == 1650


# --- R15-R17: tickets ---


def test_R15_create_ticket_valid() -> None:
    result = make_store().create_ticket(
        "Rider was late", "delivery_problem", "normal", order_id="QB-1005"
    )
    assert result == {"ok": True, "ticket_id": "T-0001"}


def test_R15_ticket_summary_length_boundaries() -> None:
    store = make_store()
    assert store.create_ticket("a" * 1, "other", "low")["ok"] is True
    assert store.create_ticket("a" * 200, "other", "low")["ok"] is True
    assert store.create_ticket("", "other", "low")["ok"] is False
    assert store.create_ticket("   ", "other", "low")["ok"] is False
    assert store.create_ticket("a" * 201, "other", "low")["ok"] is False


@pytest.mark.parametrize(
    "summary,category,priority,order_id",
    [
        ("Valid", "not_a_category", "low", None),
        ("Valid", "other", "not_a_priority", None),
        ("Valid", "other", "low", "QB-9999"),
        ("Valid", "other", "low", "nonsense"),
    ],
)
def test_R15_R16_invalid_ticket_fields_rejected(
    summary: str, category: str, priority: str, order_id: str | None
) -> None:
    result = make_store().create_ticket(summary, category, priority, order_id)
    assert result["ok"] is False
    assert "error" in result


def test_R16_all_categories_and_priorities_accepted() -> None:
    store = make_store()
    categories = [
        "order_status",
        "refund",
        "delivery_problem",
        "product_question",
        "complaint",
        "other",
    ]
    for category in categories:
        result = store.create_ticket("Issue", category, "urgent")
        assert result["ok"] is True
    for priority in ["low", "normal", "high", "urgent"]:
        assert store.create_ticket("Issue", "other", priority)["ok"] is True


def test_R17_ticket_ids_sequential() -> None:
    store = make_store()
    assert store.create_ticket("A", "other", "low")["ticket_id"] == "T-0001"
    assert store.create_ticket("B", "other", "low")["ticket_id"] == "T-0002"
    assert store.create_ticket("C", "other", "low")["ticket_id"] == "T-0003"
    tickets = store.list_tickets()
    assert [t["ticket_id"] for t in tickets] == ["T-0001", "T-0002", "T-0003"]
    assert tickets[0] == {
        "ticket_id": "T-0001",
        "summary": "A",
        "category": "other",
        "priority": "low",
        "order_id": None,
    }


def test_R17_failed_ticket_consumes_no_id() -> None:
    store = make_store()
    assert store.create_ticket("", "other", "low")["ok"] is False
    assert store.create_ticket("Valid", "other", "low")["ticket_id"] == "T-0001"


# --- R18: per-store isolation ---


def test_R18_two_stores_start_empty_and_keep_separate_state() -> None:
    first = make_store()
    second = make_store()
    assert first.list_tickets() == []
    assert first.list_refunds() == []
    assert second.list_tickets() == []
    assert second.list_refunds() == []

    first.create_ticket("Only in first", "other", "low")
    first.issue_refund("QB-1003", "E-401", "damaged")
    assert len(first.list_tickets()) == 1
    assert len(first.list_refunds()) == 1
    assert second.list_tickets() == []
    assert second.list_refunds() == []

    assert second.create_ticket("Only in second", "other", "high")["ticket_id"] == "T-0001"
    assert second.issue_refund("QB-1003", "E-401", "damaged")["refund_id"] == "RF-0001"
    assert second.list_tickets()[0]["summary"] == "Only in second"
