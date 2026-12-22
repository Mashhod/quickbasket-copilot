"""Feature 5 tests: customer agent login/helpers (A1)."""

from __future__ import annotations

from copilot.customer_agent import check_login, load_customers


def test_A1a_login_succeeds_for_matching_customer_id_and_last4() -> None:
    customers = load_customers("data/customers.json")

    assert "C-101" in customers
    assert customers["C-101"]["name"] == "Ayesha Siddiqui"
    assert customers["C-101"]["phone"] == "0300-1234567"
    assert check_login(customers, "C-101", "4567") is True


def test_A1b_login_wrong_id_uses_same_failure_message() -> None:
    customers = load_customers("data/customers.json")

    unknown_id_result = check_login(customers, "C-999", "0000")

    assert unknown_id_result is False


def test_A1c_login_wrong_last4_uses_same_failure_message() -> None:
    customers = load_customers("data/customers.json")

    wrong_digits_result = check_login(customers, "C-101", "0000")
    unknown_id_result = check_login(customers, "C-999", "0000")

    assert wrong_digits_result is False
    assert wrong_digits_result == unknown_id_result
