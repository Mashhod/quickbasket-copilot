# Spec - Feature 1: Store tools and privacy

- Feature: `01-store-tools`
- Status: Planned (spec/plan/tasks written before code)
- Source rules: `CLIENT-BRIEF.md` (R1-R18), `TECH-REQUIREMENTS.md` sections 4-6

## Goal
Build the plain-Python store layer that support staff (and later the agent) can trust for order lookup, product lookup, refund decisions, and ticket creation. This feature must protect customer privacy and enforce refund rules in code.

## Who uses it
- QuickBasket support staff through later CLI/agent features.
- Automated tests using the public contract.

## Scope
In scope:
- Order ID normalization and order/product lookup.
- PII masking for phones/notes and the reusable `mask_pii` contract.
- Refund eligibility checks and refund issuance.
- Ticket creation/listing and per-store state.

Out of scope:
- LangChain agent, CLI chat, logs, guardrail middleware, evals (Features 2-3).

## Business/contract rules
### Identity and privacy
- **R1** `normalize_order_id(text)`: accept QB IDs written as `qb1001`, `QB 1001`, `#qb-1001` etc.; normalize to `QB-1001`. Return `None` for anything not a valid QB + 4-digit ID.
- **R2** `Store.get_order(order_id)`: return order dict with `order_id`, `customer_name`, `phone`, `area`, `note`, `status`, `placed_on`, `delivered_on`, `items`, `delivery_fee`, `total`; or `None` for unknown/missing. Items returned with `sku`, `name`, `category`, `qty`, `price`, `line_total`.
- **R3** Phone numbers are never returned in full; mask as first 4 + last 2 (example `0300-*****67`).
- **R4** Customer delivery notes may contain PII; mask note PII before returning.
- **R5** `mask_pii(text)` replaces supported phone/CNIC/email/16-digit-card patterns with `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`. All other text remains unchanged.

### Products
- **R6** `find_products(query)`: case-insensitive partial match by product name or SKU; return at most 5 dicts (`sku`, `name`, `category`, `price`, `in_stock`). Empty query returns no results.

### Refunds
- **R7** Only `delivered` orders are refundable.
- **R8** Requested SKU must exist in the order (case-insensitive).
- **R9** Allowed reasons: `damaged`, `wrong_item`, `missing`, `expired`, `not_working`, `changed_mind`. Accept case/space/dash variants; reject others.
- **R10** Reason must be allowed for the item category:
  - fresh: damaged, wrong_item, missing, expired
  - grocery: damaged, wrong_item, missing, expired, changed_mind
  - household: damaged, wrong_item, missing, changed_mind
  - electronics: damaged, wrong_item, missing, not_working
- **R11** Refund window is counted from delivery day (day 0). Fresh: <= 1 day. All other categories: <= 7 days. Day 7 is allowed; day 8 is not.
- **R12** Refund amount is `qty * price` for that order line only. Delivery fee is never refunded.
- **R13** The same order item line (same order+SKU line) cannot be refunded twice.
- **R14** `issue_refund` rechecks all refund rules in Python. Successful refunds return `{"ok": True, "refund_id": "RF-0001", "amount": <int>}`. Failures return `{"ok": False, "error": <str>}` and do not consume a refund number.

### Tickets and state
- **R15** `create_ticket(summary, category, priority, order_id=None)` validates summary length 1-200 chars, allowed category/priority, and order existence when `order_id` is provided.
- **R16** Categories: `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`. Priorities: `low`, `normal`, `high`, `urgent`.
- **R17** Ticket IDs are sequential `T-0001`, `T-0002`, ...
- **R18** Each `Store` instance has isolated tickets/refunds/counters starting empty.

## Acceptance criteria (tests will mirror these)
- **R1-a** `qb1001`, `QB 1001`, `#qb-1001` normalize to `QB-1001`; invalid input returns `None`.
- **R2/R3-a** `get_order("QB 1001")` returns the QB-1001 record with masked phone and enriched item fields.
- **R4-a** `get_order("QB-1018")` returns note with phone masked (`[PHONE]`), not raw number.
- **R5-a** `mask_pii` masks PK phone formats, CNIC, email, 16-digit cards; preserves order IDs/prices/plain words.
- **R6-a** Product search is case-insensitive, partial, max 5, empty query => empty list.
- **R7-R10-a** Undelivered/nonexistent/SKU-mismatch/invalid reason/category-mismatch cases are rejected with clear messages.
- **R11-a** QB-1003/E-401/damaged on store day 2026-12-21 is eligible, amount 6500.
- **R11-b** QB-1004/H-301 is too late (day 8). QB-1002/F-104 fresh day 2 is too late.
- **R12/R13-a** Amount excludes delivery fee; second refund for same item line is rejected.
- **R14-a** `issue_refund` returns RF id only on success; failed issue does not consume next id.
- **R15-R17-a** Ticket validation rejects bad summary/category/priority/unknown order; valid ticket gets `T-0001`.
- **R18-a** Two Store instances do not share tickets/refunds/counters.

## Edge cases
- Empty/None-like bad order IDs and empty product queries.
- SKU/reason normalization (`e-401`, `Wrong item`, `wrong-item`).
- Duplicate refund attempt after successful issue.
- Ticket summary boundary lengths (0, 1, 200, 201).
- Orders/notes containing injection-like text are treated as data only.

## Non-goals
- No network/model calls.
- No file persistence beyond reading supplied `data/` JSON.
