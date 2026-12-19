"""Basic setup/contract smoke tests for Feature 1 scaffolding."""

from __future__ import annotations

import json
from pathlib import Path

from copilot.config import get_model, store_today
from copilot.safety import check_input, mask_pii
from copilot.store import Store, normalize_order_id


def test_setup_data_files_load() -> None:
    data_dir = Path("data")
    orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((data_dir / "products.json").read_text(encoding="utf-8"))
    assert len(orders) == 25
    assert len(products) == 20


def test_setup_contract_functions_exist() -> None:
    assert callable(get_model)
    assert callable(store_today)
    assert callable(mask_pii)
    assert callable(check_input)
    assert callable(normalize_order_id)
    assert Store("data", today="2026-12-21").today.isoformat() == "2026-12-21"
