# Plan - Feature 1: Store tools and privacy

- Feature: `01-store-tools`
- Status: Planned
- Depends on: `TECH-REQUIREMENTS.md` contract and `CLIENT-BRIEF.md` R1-R18

## Implementation approach
Build a small, deterministic store module with pure validation helpers. All refund decisions happen in one internal checker used by both `check_refund` and `issue_refund` to satisfy R14/G10.

## Files to create/change
- `copilot/__init__.py` - package marker.
- `copilot/config.py` - contract stubs/real config (`get_model`, `store_today`); no model use in Feature 1 tests.
- `copilot/safety.py` - `mask_pii(text)` and `check_input(text)`.
- `copilot/store.py` - `normalize_order_id(text)` and `Store`.
- `tests/__init__.py` - package marker.
- `tests/fakes.py` - placeholder in Feature 1 (real fake in Feature 2).
- `tests/test_setup.py` - setup/data-load smoke checks.
- `tests/test_store.py` - R1-R18 tests.

## Public contract (must match exactly)
- `normalize_order_id(text: str) -> str | None`
- `Store(data_dir="data", today=None)`
- `Store.get_order(order_id: str) -> dict | None`
- `Store.find_products(query: str) -> list[dict]`
- `Store.check_refund(order_id: str, sku: str, reason: str) -> dict`
- `Store.issue_refund(order_id: str, sku: str, reason: str) -> dict`
- `Store.create_ticket(summary: str, category: str, priority: str, order_id: str | None = None) -> dict`
- `Store.list_tickets() -> list[dict]`
- `Store.list_refunds() -> list[dict]`

## Internal design
- Load `orders.json` and `products.json` once in `Store.__init__`.
- Index products by uppercased SKU; index orders by canonical order ID.
- Keep mutable state only on the instance: `_tickets`, `_refunds`, `_next_ticket`, `_next_refund`, refunded-item set.
- Normalize inputs before lookup (`order_id`, `sku`, `reason`).
- Compute refund eligibility in `_evaluate_refund(...)` returning structured result (eligible, amount, message, normalized fields). `check_refund` maps to public shape; `issue_refund` reuses it and only then increments refund counter.
- Date handling: parse ISO `YYYY-MM-DD`; use `today` argument or `store_today()`/default date string as configured.

## Test plan (tests first)
- Setup: data files load (25 orders, 20 products), required fixtures present.
- R1/R5: normalization and masking patterns/preservation.
- R2-R4/R6: order enrichment/masking/unknown and product search constraints.
- R7-R14: status, SKU, reason normalization, category matrix, day boundaries (day 7/day 8/fresh day 2), amount excludes delivery fee, duplicate refund, failed issue consumes no ID.
- R15-R18: ticket validation/categories/priorities/ID sequence, store isolation.

## Risks/notes
- Regexes must cover the exact formats from the brief without over-masking normal text.
- Refund day math must use delivery-day day-0 semantics.
- No global mutable state.
