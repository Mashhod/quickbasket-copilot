"""Customer-facing assistant helpers (Phase 2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_CUSTOMERS_PATH = "data/customers.json"


def load_customers(path: str | Path = DEFAULT_CUSTOMERS_PATH) -> dict[str, dict[str, Any]]:
    """Load customer records keyed by customer ID."""
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    return {str(record["customer_id"]): record for record in records}


def check_login(
    customers: dict[str, dict[str, Any]], customer_id: str, last4: str
) -> bool:
    """Return True only when ``customer_id`` exists and ``last4`` matches its phone."""
    customer = customers.get(customer_id)
    if not customer:
        return False
    digits = "".join(char for char in str(last4) if char.isdigit())
    phone_digits = "".join(char for char in str(customer.get("phone", "")) if char.isdigit())
    return len(digits) == 4 and phone_digits.endswith(digits)
