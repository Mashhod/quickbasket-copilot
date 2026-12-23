# Tasks - Feature 6: Tickets, handover and staff desk

- Feature: `06-tickets-handover-and-staff-desk`
- Status: Draft
- Spec: `specs/06-tickets-handover-and-staff-desk/spec.md`
- Plan: `specs/06-tickets-handover-and-staff-desk/plan.md`

## Rules
- Tests first, then code. No app code until spec/plan/tasks are approved.
- One test per acceptance criterion (44 tests total). Test names must match the plan.
- Each task is <= 30 minutes and has rule numbers + a "Done when" check.
- Use exact section 4 names from `TECH-REQUIREMENTS-PHASE-2.md`.
- No real Gemini/pinecone/network/.env in tests. Use `tmp_path`, `:memory:`, fake models/triage.

## Task 1 - Add T1-T2 persistence/shape tests (tests first)
- [x] Add `tests/test_tickets.py` with:
  - `test_T1a_ticket_persists_after_restart` (T1)
  - `test_T1b_refund_persists_after_restart_and_blocks_duplicate` (T1, R13, X3)
  - `test_T2a_ticket_has_required_fields_and_formats` (T2)
  - `test_T2b_refund_ticket_includes_sku_and_amount` (T2)
- [ ] Use real `data/` fixtures (QB-1001/C-101, QB-1003/C-103), `tmp_path` DB file, and exact section 4 names (`TicketDesk`, `Store(db_path=...)`).
- **Rules:** T1, T2, R13, X3
- **Done when:** the 4 tests exist and fail only because Feature 6 contract/implementation is missing (not due to syntax/import errors in test file).

## Task 2 - Implement durable TicketDesk/Store persistence for T1-T2
- [x] Implement `copilot/tickets.py` minimum contract: `REASONS`, `STATUSES`, `MOVES`, `TicketDesk(db_path=":memory:")`, `create()`, `get()`.
- [x] Implement `Store(..., db_path=None)` persistence for refunds (and Phase 1 tickets) with reload-on-restart behavior; preserve Phase 1 no-db behavior.
- [x] Enforce T2 fields/validation: `T-0001` ID format, summary 1-200 chars, chat summary <=500 chars, required fields, refund ticket `sku`+`amount`.
- **Rules:** T1, T2, R13, X3, P2-1
- **Done when:** `uv run pytest tests/test_tickets.py -k "T1a or T1b or T2a or T2b" -q` passes.

## Task 3 - Add T3 status-transition tests (tests first)
- [x] Add tests:
  - `test_T3a_open_to_in_progress_allowed` (T3)
  - `test_T3b_in_progress_to_waiting_on_customer_allowed` (T3)
  - `test_T3c_waiting_on_customer_to_resolved_allowed` (T3)
  - `test_T3d_resolved_to_closed_allowed_and_final` (T3)
  - `test_T3e_closed_cannot_change_status` (T3)
  - `test_T3f_open_to_closed_rejected` (T3)
- **Rules:** T3
- **Done when:** 6 tests exist and fail before status-graph implementation.

## Task 4 - Implement status graph and set_status for T3
- [x] Implement `STATUSES` and `MOVES` exactly as T3/section 4.
- [x] Implement `desk.set_status(ticket_id, status)` returning `{"ok": True}` or `{"ok": False, "error"}` with no state change on invalid transition.
- **Rules:** T3
- **Done when:** `uv run pytest tests/test_tickets.py -k "T3a or T3b or T3c or T3d or T3e or T3f" -q` passes.

## Task 5 - Add T5/T4 handover-detection tests (tests first)
- [x] Add tests:
  - `test_T5a_detect_handover_talk_to_person` (T5)
  - `test_T5b_detect_handover_agent_se_baat_with_spaces` (T5)
  - `test_T5c_detect_handover_ignores_non_handover_message` (T5)
  - `test_T4a_not_found_handover_creates_normal_ticket` (T4)
  - `test_T4b_asked_for_human_creates_normal_ticket` (T4)
- [ ] Cover real eval/help context (N01/N02 wording) and support-hours handover phrases.
- **Rules:** T4, T5, R21, R22
- **Done when:** 5 tests exist and fail before detection/create-handover wiring.

## Task 6 - Implement detect_handover and reason/priority defaults for T4/T5
- [x] Implement `detect_handover(text)` with order `safety`, `legal`, `asked_for_human`, else `None`; case/space tolerant for T5 phrases.
- [x] Implement `REASONS` exact mapping.
- [x] Ensure `TicketDesk.create()` applies reason default priority when no explicit priority is provided.
- **Rules:** T4, T5, R21, R22
- **Done when:** `uv run pytest tests/test_tickets.py -k "T4a or T4b or T5a or T5b or T5c" -q` passes.

## Task 7 - Add T6 triage integration tests (tests first)
- [x] Add tests:
  - `test_T6a_new_ticket_is_triaged_with_r19_r23_fields` (T6, R19-R23)
  - `test_T6b_higher_priority_of_reason_and_triage_is_kept` (T6)
  - `test_T6c_triage_failure_still_creates_ticket_with_defaults` (T6)
- [ ] Use deterministic fake triage callable/object (no real model).
- **Rules:** T6, R19, R20, R21, R22, R23, X4
- **Done when:** 3 tests exist and fail before triage integration.

## Task 8 - Implement T6 triage merge/fallback
- [x] Integrate triage into `TicketDesk.create()` (or equivalent creation path) so every new ticket is triaged.
- [x] Keep higher priority of T4 reason and triage result; preserve category/language/order_id/summary/needs-human fields.
- [x] On triage exception, fall back to reason defaults and still create ticket.
- **Rules:** T6, R19-R23, X4
- **Done when:** `uv run pytest tests/test_tickets.py -k "T6a or T6b or T6c" -q` passes.

## Task 9 - Add T7 dedupe tests (tests first)
- [x] Add tests:
  - `test_T7a_second_handover_same_order_adds_note_and_reuses_ticket` (T7)
  - `test_T7b_second_handover_same_reason_no_order_reuses_ticket` (T7)
  - `test_T7c_resolved_ticket_does_not_block_new_ticket` (T7)
- **Rules:** T7
- **Done when:** 3 tests exist and fail before dedupe logic.

## Task 10 - Implement T7 dedupe and note append
- [x] Implement open-ticket reuse for same customer+order, or same customer+reason when order is missing.
- [x] On reuse: append note, update timestamp, return existing `ticket_id`/status with `existing: True`.
- [x] Ensure resolved/closed tickets do not block new ticket creation.
- **Rules:** T7
- **Done when:** `uv run pytest tests/test_tickets.py -k "T7a or T7b or T7c" -q` passes.

## Task 11 - Add T11 staff-desk behavior tests (tests first)
- [x] Add tests:
  - `test_T11a_open_tickets_sorted_urgent_then_oldest` (T11)
  - `test_T11b_staff_ticket_view_shows_all_details` (T11)
  - `test_T11c_staff_reply_saves_text_and_moves_waiting_on_customer` (T11)
  - `test_T11d_staff_status_change_respects_allowed_moves` (T11)
  - `test_T11e_approve_refund_ticket_rechecks_rules_and_pays` (T11, R14, T8)
  - `test_T11f_approve_refund_ticket_ineligible_pays_nothing` (T11, R14)
  - `test_T11g_reject_refund_ticket_resolves_with_reason_no_payment` (T11)
- **Rules:** T11, T3, R14
- **Done when:** 7 tests exist and fail before desk/staff methods are complete.

## Task 12 - Implement TicketDesk staff methods and refund approval/rejection
- [x] Implement `open_tickets()`, `add_note()`, `reply()`, `approve_refund_ticket()`, `reject_refund_ticket()` with exact section 4 signatures/returns.
- [x] `reply()` stores staff reply and moves to `waiting_on_customer` (T3-checked).
- [x] `approve_refund_ticket()` re-checks rules by calling `Store.issue_refund()`; on ineligible/no-pay returns error and leaves money unrefunded.
- [x] `reject_refund_ticket()` records reason as staff reply and resolves ticket.
- **Rules:** T11, T3, R14, X2
- **Done when:** `uv run pytest tests/test_tickets.py -k "T11a or T11b or T11c or T11d or T11e or T11f or T11g" -q` passes.

## Task 13 - Add T12 logging tests (tests first)
- [x] Add tests:
  - `test_T12a_ticket_created_and_escalated_events_logged` (T12)
  - `test_T12b_ticket_updated_events_logged_for_reply_and_status` (T12)
- [ ] Assert JSONL event names/levels/required fields (`ticket_id`, `reason`, `priority`, `status`) and no secrets/tokens.
- **Rules:** T12, A12, L1-L8
- **Done when:** 2 tests exist and fail before logging hooks are added.

## Task 14 - Implement T12 ticket/escalation/update logging hooks
- [x] Add/route logging for `ticket_created`, `ticket_updated`, `escalated` in ticket creation/reply/status paths.
- [x] Include `customer_id` when available and keep Phase 1 log format.
- **Rules:** T12, A12
- **Done when:** `uv run pytest tests/test_tickets.py -k "T12a or T12b" -q` passes.

## Task 15 - Add T8 customer refund-flow tests (tests first)
- [x] Add `tests/test_customer_agent.py` tests:
  - `test_T8a_request_refund_under_1000_pays_at_once` (T8, R14)
  - `test_T8b_request_refund_over_1000_creates_refund_review_ticket` (T8, T4)
  - `test_T8c_request_refund_ineligible_refuses_no_ticket` (T8, R7-R13)
  - `test_T8d_request_refund_other_customer_order_refused_safely` (T8, A7, G14)
- [ ] Use scripted/fake model, real Store data, `TicketDesk(":memory:")`, and context `customer_id` from runtime/session.
- **Rules:** T8, T4, R7-R14, A3, A7, G14, X2
- **Done when:** 4 tests exist and fail before `request_refund` implementation.

## Task 16 - Implement request_refund tool behavior for T8
- [x] Implement/finish `request_refund` in `copilot/customer_agent.py` with exact return shapes from section 4.
- [x] Enforce ownership via `runtime.context.customer_id`; other-customer order behaves as unknown.
- [x] Eligible <=1000: pay via `Store.issue_refund`; eligible >1000: create `refund_review` ticket (no payment); ineligible: refuse with reason.
- **Rules:** T8, R7-R14, A3, A7, G14, X2
- **Done when:** `uv run pytest tests/test_customer_agent.py -k "T8a or T8b or T8c or T8d" -q` passes.

## Task 17 - Add T10 customer ticket-visibility tests (tests first)
- [x] Add tests:
  - `test_T10a_customer_sees_own_ticket_fields_and_staff_reply` in `tests/test_customer_agent.py` (T10)
  - `test_T10b_customer_ticket_view_hides_internal_note` in `tests/test_tickets.py` (T10)
  - `test_T10c_customer_cannot_see_other_customers_tickets` in `tests/test_api.py` (T10, A7/G14)
- **Rules:** T10, A3, A7, G14
- **Done when:** 3 tests exist and fail before visibility wiring is complete.

## Task 18 - Implement customer ticket listing/visibility for T10
- [x] Implement `desk.for_customer(customer_id)` to return only allowed fields (`ticket_id`, `status`, `summary`, `order_id`, `staff_reply`).
- [x] Wire `check_my_tickets` tool and `/api/tickets` to session customer identity only.
- [x] Ensure no internal notes or other-customer records leak.
- **Rules:** T10, A3, A7, G14, P2-2
- **Done when:** `uv run pytest -k "T10a or T10b or T10c" -q` passes.

## Task 19 - Add T9/T4 API handover-reply tests (tests first)
- [x] Add `tests/test_api.py` tests:
  - `test_T9a_reply_includes_ticket_number_status_and_24h_promise` (T9, T4)
  - `test_T9b_asked_for_human_reply_includes_ticket_and_24h_promise` (T9, T5)
  - `test_T4d_safety_message_creates_urgent_ticket` (T4, R21)
  - `test_T4e_legal_message_creates_high_ticket` (T4, R22)
  - `test_T4f_three_blocks_creates_chat_flagged_high_ticket` (T4, G4)
  - `test_T4g_tool_error_creates_normal_tool_error_ticket` (T4, A11)
- [ ] Use `TestClient(create_app(...fakes...))` and scripted/fake agent behavior; no network.
- **Rules:** T4, T5, T9, R21, R22, G4, A11
- **Done when:** 6 tests exist and fail before API handover wiring.

## Task 20 - Implement API handover detection and T9 response guarantee
- [x] In `POST /api/chat`, call `detect_handover(message)` before agent run for safety/legal/asked_for_human paths.
- [x] Ensure tool/agent paths can surface `not_found` / `tool_error` tickets; API includes ticket number/status and 24-hour promise when ticket created/found.
- [x] Keep backend error-safe (A11) and preserve A3/A10/A12 behavior.
- **Rules:** T4, T5, T9, A3, A10, A11, A12
- **Done when:** `uv run pytest tests/test_api.py -k "T9a or T9b or T4d or T4e or T4f or T4g" -q` passes.

## Task 21 - Add T12 refund-event and T13 permission tests (tests first)
- [x] Add tests:
  - `test_T12c_refund_paid_event_logged` in `tests/test_customer_agent.py` (T12)
  - `test_T12d_refund_ticket_event_logged` in `tests/test_customer_agent.py` (T12)
  - `test_T13a_customer_cannot_approve_refund_or_change_status` in `tests/test_api.py` (T13)
  - `test_T13b_only_staff_desk_approval_flow_approves_refund_ticket` in `tests/test_tickets.py` (T13)
- **Rules:** T12, T13, A12, P2-8
- **Done when:** 4 tests exist and fail before final permission/log wiring.

## Task 22 - Implement refund logging and customer/staff permission boundaries
- [x] Emit `refund_paid` and `refund_ticket` events with required fields.
- [x] Ensure no customer endpoint/tool path approves refunds or changes ticket status; only staff desk/CLI approval flow does.
- [x] Keep refusal/error responses safe and logged without secrets/PII.
- **Rules:** T12, T13, A12, P2-2, P2-8
- **Done when:** `uv run pytest -k "T12c or T12d or T13a or T13b" -q` passes.

## Task 23 - Add staff CLI commands for T11
- [x] Add `copilot/cli.py` `staff` subcommands: `tickets`, `ticket`, `reply`, `status`, `approve`, `reject` with section 3 argument shapes.
- [x] Wire commands to `TicketDesk`/`Store` and print clear outputs/errors.
- [x] Keep existing Phase 1 CLI commands working unchanged.
- **Rules:** T11, P2-1
- **Done when:** manual smoke commands work against a temp DB and existing CLI tests still pass.

## Task 24 - Final verification and regression check
- [x] Run focused Feature 6 tests: `uv run pytest tests/test_tickets.py tests/test_customer_agent.py tests/test_customer_api.py -q`.
- [x] Run full regression: `uv run pytest -q`.
- [x] Fix failures without weakening guardrails, refund rules, or contracts.
- **Rules:** T1-T13, R7-R14, G1-G10, P2-1..P2-9
- **Done when:** all targeted Feature 6 tests pass, full pytest passes, and no unrelated files/regressions were introduced.
