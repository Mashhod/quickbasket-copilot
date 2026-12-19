# Tasks - Feature 1: Store tools and privacy

- Feature: `01-store-tools`
- Status: In progress
- Rule: specs/plan/tasks committed before app code; tests before implementation; one task at a time.

## Task 1 - Scaffold and contract stubs (no business logic)
- [ ] Create Python project metadata with uv (Python 3.12/3.13, deps per TECH-REQ).
- [ ] Add package/test scaffolding: `copilot/__init__.py`, `tests/__init__.py`, `tests/fakes.py` placeholder.
- [ ] Add contract stubs: `copilot/config.py`, `copilot/safety.py`, `copilot/store.py`.
- [ ] Verify: `uv run pytest -q` runs (no failing tests; empty or scaffold-only).
- [ ] Commit.

## Task 2 - R1/R3/R4/R5 tests then implementation
- [ ] Write tests for order ID normalization and PII masking (including QB-1018 note case).
- [ ] Implement `normalize_order_id` and `mask_pii` (and minimal `check_input` contract).
- [ ] Verify: targeted pytest for R1/R3/R4/R5 passes.
- [ ] Commit.

## Task 3 - R2/R6 tests then implementation
- [ ] Write tests for `get_order` enrichment/masking/unknown and `find_products` behavior.
- [ ] Implement `Store` data loading/indexing, `get_order`, `find_products`.
- [ ] Verify: targeted pytest for R2/R6 passes.
- [ ] Commit.

## Task 4 - R7-R14 tests then implementation
- [ ] Write tests for refund eligibility matrix/boundaries/amount/duplicates/recheck.
- [ ] Implement shared refund validator, `check_refund`, `issue_refund`.
- [ ] Verify: targeted pytest for R7-R14 passes.
- [ ] Commit.

## Task 5 - R15-R18 tests then implementation
- [ ] Write tests for ticket validation/IDs and per-store isolation.
- [ ] Implement `create_ticket`, `list_tickets`, `list_refunds`.
- [ ] Verify: `uv run pytest -q` all passes.
- [ ] Commit.

## Deferred (by dependency/order)
- S7 "fake model works inside an agent that calls one tool" -> Feature 2 (agent exists there).
- Real model/config smoke (`uv run python -m copilot.config`) -> Feature 2 when config/CLI are fully wired.
