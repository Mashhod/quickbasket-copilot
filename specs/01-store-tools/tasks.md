# Tasks - Feature 1: Store tools and privacy

- Feature: `01-store-tools`
- Status: Done

## Task 1 - Scaffold and contract stubs (no business logic)
- [x] Create Python project metadata with uv (Python 3.12/3.13, deps per TECH-REQ).
- [x] Add package/test scaffolding: `copilot/__init__.py`, `tests/__init__.py`, `tests/fakes.py` placeholder.
- [x] Add contract stubs: `copilot/config.py`, `copilot/safety.py`, `copilot/store.py`.
- [x] Verify: `uv run pytest -q` runs (no failing tests; empty or scaffold-only).
- [x] Commit (`1d39cb0`).

## Task 2 - R1/R3/R4/R5 tests then implementation
- [x] Write tests for order ID normalization and PII masking (including QB-1018 note case).
- [x] Implement `normalize_order_id` and `mask_pii` (and `check_input` contract).
- [x] Verify targeted pytest for R1/R3/R4/R5 passes (25 passed).
- [x] Commit (`bf99d7f`).

## Task 3 - R2/R6 tests then implementation
- [x] Write tests for `get_order` enrichment/masking/unknown and `find_products` behavior.
- [x] Implement `Store` data loading/indexing, `get_order`, `find_products`.
- [x] Verify targeted pytest for R2/R6 passes (34 passed total).
- [x] Commit (`1df4cdf`).

## Task 4 - R7-R14 tests then implementation
- [x] Write tests for refund eligibility matrix/boundaries/amount/duplicates/recheck.
- [x] Implement shared refund validator, `check_refund`, `issue_refund`.
- [x] Verify targeted pytest for R7-R14 passes (56 passed total).
- [x] Commit (`7e7d994`).

## Task 5 - R15-R18 tests then implementation
- [x] Write tests for ticket validation/IDs and per-store isolation.
- [x] Implement `create_ticket`, `list_tickets`, `list_refunds`.
- [x] Verify: `uv run pytest -q` all passes (72 passed).
- [x] Commit.

## Deferred (by dependency/order)
- S7 "fake model works inside an agent that calls one tool" -> Feature 2 (agent exists there).
- Real model/config smoke (`uv run python -m copilot.config`) -> Feature 2 when config/CLI are fully wired.
