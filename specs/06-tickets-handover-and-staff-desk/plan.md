# Plan - Feature 6: Tickets, handover and staff desk

- Feature: `06-tickets-handover-and-staff-desk`
- Status: Draft
- Depends on: `specs/06-tickets-handover-and-staff-desk/spec.md`, `TECH-REQUIREMENTS-PHASE-2.md` section 4, Phase 1 store/triage/logging contracts (`copilot/store.py`, `copilot/triage.py`, `copilot/logs.py`), Feature 5 customer agent/API contracts (`copilot/customer_agent.py`, `copilot/api.py`) for T4/T8/T9/T10/T12/T13 integration.
- Goal: implement durable tickets/refunds, handover detection, refund-review flow, staff desk terminal actions, and customer-safe ticket behavior using the exact section 4 names.

## Implementation approach
- Build a deterministic `TicketDesk` in `copilot/tickets.py` backed by SQLite (`db_path`, default `:memory:`) so tickets survive restart (T1). No global mutable state.
- Keep handover decision logic pure where possible: `detect_handover(text)` applies T5/R21/R22 ordering (`safety`, `legal`, `asked_for_human`, else `None`); reason/priority defaults come from `REASONS`.
- Enforce ticket shape/validation in `TicketDesk.create`: ticket number `T-0001` format, required fields (T2), summary length 1-200, chat summary capped/validated to <=500 chars, hidden personal data only in stored chat summary (caller passes masked summary; desk stores as given), optional `refund` payload with `sku` and `amount` for refund tickets.
- Enforce status graph with `STATUSES`/`MOVES` and `set_status` (T3). `reply()` saves staff reply and moves status to `waiting_on_customer` (allowed only when T3 permits the transition).
- Enforce T7 dedupe in `create`: if an open ticket exists for same `customer_id` + `order_id` (or same `customer_id` + `reason` when no order), append a note and return existing ticket (`existing: True`) instead of creating a duplicate.
- Integrate triage (R19-R23, X4/T6) on every new ticket: call `triage_message` (or injected triage callable) for category/priority/language/order_id/summary/needs_human; keep higher priority between T4 reason default and triage priority. If triage fails, keep reason defaults and still create ticket.
- Extend `Store` (Phase 1 contract preserved) with optional `db_path=None` (X3). When `db_path` is provided, persist refunds (and Phase 1 tickets) in SQLite and reload on new `Store` instance with same file; refunded-item uniqueness (R13) is enforced from persisted refund records. Without `db_path`, behavior remains in-memory as before.
- Implement refund-ticket decision in customer agent `request_refund` tool (T8, A4): use `runtime.context.customer_id` (never input customer_id), resolve order ownership (A7 same not-found for other-customer order), call `Store.check_refund`/issue path with full R7-R13 rules; <=1000 and eligible => pay at once via `Store.issue_refund` and return paid result; >1000 and eligible => create `refund_review` ticket via desk with refund `{"sku","amount","refund_reason"}` and return ticket result; not eligible => refused with reason, no refund/ticket.
- Implement handover integration (T4/T9/T12): API `POST /api/chat` checks `detect_handover(message)` before agent runs for safety/legal/asked_for_human (and uses reason mapping) to create/offer ticket as required; agent/tool paths create tickets for `not_found` and `tool_error` cases; when a ticket is created/found for the reply, append/include ticket number, status, and "Our team replies within 24 hours." Reply payload includes `ticket` (`ticket_id`, `status`) when present.
- Staff desk (T11) exposed via CLI `staff` commands in `copilot/cli.py` using `TicketDesk` (+ `Store` for approvals): list open tickets urgent-first then oldest-first, show ticket details, reply, status change, approve/reject refund tickets. Approval path uses `approve_refund_ticket(desk, store, ticket_id)` which re-checks rules via `Store.issue_refund` (R14) before paying.
- Logging (T12) uses existing JSONL logger: emit `ticket_created`, `ticket_updated`, `escalated` (reason + ticket_id), `refund_paid`, `refund_ticket` with required fields; include `customer_id` in customer-facing lines and never log secrets/tokens/PII.

## Files to create/change
- `copilot/tickets.py` - new: `REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk`, `approve_refund_ticket`, `reject_refund_ticket`.
- `copilot/store.py` - change: add optional `db_path` persistence for refunds/Phase 1 tickets while preserving Phase 1 behavior.
- `copilot/customer_agent.py` - change: implement `request_refund` T8 behavior, ticket-producing tool results (`create_ticket`, `request_refund`) and `chat_once` ticket/source extraction per section 4; keep A3/A7/G14 boundaries.
- `copilot/api.py` - change: pre-agent `detect_handover` handling for safety/legal/asked_for_human, T9 reply guarantee, ticket-aware response, rate-limit/auth/logging integration points.
- `copilot/cli.py` - change: add `staff tickets|ticket|reply|status|approve|reject` commands (section 3 names/args).
- `copilot/logs.py` (only if needed) - add helpers/constants for new event names without breaking Phase 1 format.
- `tests/test_tickets.py` - new: T1-T7, T11, T12 unit/integration-style tests with `tmp_path`, `TicketDesk`, real `Store` fixture data, fake triage callable.
- `tests/test_customer_agent.py` / `tests/test_api.py` - extend/add Feature 6 acceptance tests for T8-T10/T13 (and T9 where endpoint/agent boundary is required) using `ScriptedChatModel`, fake embeddings/memory qdrant where needed, `TestClient`.
- `tests/fakes.py` - only if needed for deterministic triage/scripting helpers; no real model/network.

## Public contract (must match exactly; section 4)
### `copilot/store.py` (changes)
| Name | Contract |
|---|---|
| `Store(data_dir="data", today=None, db_path=None)` | New optional `db_path`. With it, refunds (and Phase 1 tickets) are saved in that SQLite file and loaded again by a new `Store` with the same file (X3, R13). Without it, everything works as in Phase 1. |

### `copilot/tickets.py`
| Name | Contract |
|---|---|
| `REASONS` | `{"not_found": "normal", "asked_for_human": "normal", "refund_review": "high", "safety": "urgent", "legal": "high", "chat_flagged": "high", "tool_error": "normal"}` |
| `STATUSES`, `MOVES` | Statuses and allowed changes of T3. |
| `detect_handover(text)` | Returns `"safety"`, `"legal"`, `"asked_for_human"` or `None`, checked in that order (T4, T5, R21, R22). |
| `TicketDesk(db_path=":memory:")` | Ticket desk saved in SQLite (T1). |
| `desk.create(customer_id, reason, summary, category="other", priority=None, order_id=None, chat_summary="", refund=None)` | `refund` is `{"sku", "amount", "refund_reason"}` for refund tickets. Returns `{"ok": True, "ticket_id", "status", "existing": bool}` or `{"ok": False, "error"}`. Priority is higher of `REASONS[reason]` and given priority. T7 dedupe returns existing open ticket with note and `existing: True`. |
| `desk.get(ticket_id)` | Every field of T2 as dict, or `None`. |
| `desk.for_customer(customer_id)` | List of dicts with only `ticket_id`, `status`, `summary`, `order_id`, `staff_reply` (T10). |
| `desk.open_tickets()` | Tickets not resolved or closed, urgent first, then oldest first (T11). |
| `desk.set_status(ticket_id, status)` | `{"ok": True}` or `{"ok": False, "error"}` when T3 disallows. |
| `desk.reply(ticket_id, text)` | Saves staff reply; status becomes `waiting_on_customer`. |
| `desk.add_note(ticket_id, text)` | Adds to internal note. |
| `approve_refund_ticket(desk, store, ticket_id)` | Runs `store.issue_refund` (all rules again). `{"ok": True, "refund_id", "amount"}` and ticket resolved, or `{"ok": False, "error"}` and nothing paid. |
| `reject_refund_ticket(desk, ticket_id, reason)` | Staff reply with reason; ticket resolved. |

### `copilot/cli.py` (adds)
| Command | Contract |
|---|---|
| `staff tickets` | List open tickets (urgent first, then oldest first). |
| `staff ticket T-0001` | Show one ticket with all details. |
| `staff reply T-0001 "..."` | Reply and move to `waiting_on_customer`. |
| `staff status T-0001 resolved` | Change status per T3. |
| `staff approve T-0001` | Approve refund ticket (re-check rules before pay). |
| `staff reject T-0001 "reason"` | Reject refund ticket with reason. |

### Integration contracts used by Feature 6 (section 4)
- `detect_handover(message)` is called in `POST /api/chat` before agent runs (safety/legal/asked_for_human T4 path); reply includes ticket number/status and 24-hour promise when ticket created/found (T9).
- `request_refund` tool returns `{"result":"paid","refund_id","amount"}`, `{"result":"ticket","ticket_id","status","amount"}` or `{"result":"refused","message"}` (T8).
- `create_ticket` / `check_my_tickets` tool behavior follows section 4 and uses desk; no customer_id input.
- `chat_once(...)` returns `ticket` as `{"ticket_id","status"}` or `None`.
- New log events: `ticket_created`, `ticket_updated`, `escalated`, `refund_paid`, `refund_ticket`.

## Internal design
- **SQLite schema (tickets):** table with ticket_id (PK), customer_id, order_id nullable, category, priority, status, reason, summary, chat_summary, created_at, updated_at, staff_reply, internal_note, refund_sku nullable, refund_amount nullable. Integer autoincrement helper for `T-0001` formatting.
- **Dedupe query (T7):** find latest/any open ticket (`status` in open/in_progress/waiting_on_customer? spec states "open ticket"; implementation will treat "open" status as non-resolved/non-closed per T7 wording and spec examples; confirm in tests) matching same customer+order, or same customer+reason when order is None.
- **Priority merge (T6):** map priorities to rank (`low<normal<high<urgent`); final = max(reason default, triage priority, explicit priority arg if provided by caller).
- **Triage integration:** accept optional triage callable for testability; default calls `copilot.triage.triage_message`. On exception, fall back to defaults.
- **Store persistence (X3):** when `db_path` set, create/load tables for refunds (and Phase 1 tickets) in same DB file; `issue_refund` writes refund row transactionally and checks existing refund by order_id+sku; `list_refunds` reads persisted rows; Phase 1 ticket methods read/write persisted rows. Keep in-memory mode unchanged.
- **approve_refund_ticket:** load ticket, validate refund ticket payload present, call `store.issue_refund(order_id, sku, reason)`; on success mark ticket resolved + store refund reference in note/reply as appropriate and return ok; on failure return error and do not mark paid.
- **CLI staff commands:** parse argv subcommands; print human-readable tables/details; exit code non-zero on error.
- **Safety/ownership:** customer-facing ticket listings use `desk.for_customer` filtered by session customer_id; no internal_note/refund internals leaked; request_refund/get_order ownership checks return same not-found style for other-customer orders.

## Test plan (one test per acceptance criterion)
All tests use temp files (`tmp_path`) / in-memory SQLite (`:memory:`) / `TestClient` / fake model. No real Gemini/Qdrant/network/.env.

| Acceptance criterion | Planned test name | File |
|---|---|---|
| T1-a | `test_T1a_ticket_persists_after_restart` | `tests/test_tickets.py` |
| T1-b | `test_T1b_refund_persists_after_restart_and_blocks_duplicate` | `tests/test_tickets.py` |
| T2-a | `test_T2a_ticket_has_required_fields_and_formats` | `tests/test_tickets.py` |
| T2-b | `test_T2b_refund_ticket_includes_sku_and_amount` | `tests/test_tickets.py` |
| T3-a | `test_T3a_open_to_in_progress_allowed` | `tests/test_tickets.py` |
| T3-b | `test_T3b_in_progress_to_waiting_on_customer_allowed` | `tests/test_tickets.py` |
| T3-c | `test_T3c_waiting_on_customer_to_resolved_allowed` | `tests/test_tickets.py` |
| T3-d | `test_T3d_resolved_to_closed_allowed_and_final` | `tests/test_tickets.py` |
| T3-e | `test_T3e_closed_cannot_change_status` | `tests/test_tickets.py` |
| T3-f | `test_T3f_open_to_closed_rejected` | `tests/test_tickets.py` |
| T4-a | `test_T4a_not_found_handover_creates_normal_ticket` | `tests/test_tickets.py` |
| T4-b | `test_T4b_asked_for_human_creates_normal_ticket` | `tests/test_tickets.py` |
| T4-c | `test_T4c_over_1000_eligible_refund_creates_high_refund_review_ticket` | `tests/test_customer_agent.py` |
| T4-d | `test_T4d_safety_message_creates_urgent_ticket` | `tests/test_api.py` |
| T4-e | `test_T4e_legal_message_creates_high_ticket` | `tests/test_api.py` |
| T4-f | `test_T4f_three_blocks_creates_chat_flagged_high_ticket` | `tests/test_api.py` |
| T4-g | `test_T4g_tool_error_creates_normal_tool_error_ticket` | `tests/test_api.py` |
| T5-a | `test_T5a_detect_handover_talk_to_person` | `tests/test_tickets.py` |
| T5-b | `test_T5b_detect_handover_agent_se_baat_with_spaces` | `tests/test_tickets.py` |
| T5-c | `test_T5c_detect_handover_ignores_non_handover_message` | `tests/test_tickets.py` |
| T6-a | `test_T6a_new_ticket_is_triaged_with_r19_r23_fields` | `tests/test_tickets.py` |
| T6-b | `test_T6b_higher_priority_of_reason_and_triage_is_kept` | `tests/test_tickets.py` |
| T6-c | `test_T6c_triage_failure_still_creates_ticket_with_defaults` | `tests/test_tickets.py` |
| T7-a | `test_T7a_second_handover_same_order_adds_note_and_reuses_ticket` | `tests/test_tickets.py` |
| T7-b | `test_T7b_second_handover_same_reason_no_order_reuses_ticket` | `tests/test_tickets.py` |
| T7-c | `test_T7c_resolved_ticket_does_not_block_new_ticket` | `tests/test_tickets.py` |
| T8-a | `test_T8a_request_refund_under_1000_pays_at_once` | `tests/test_customer_agent.py` |
| T8-b | `test_T8b_request_refund_over_1000_creates_refund_review_ticket` | `tests/test_customer_agent.py` |
| T8-c | `test_T8c_request_refund_ineligible_refuses_no_ticket` | `tests/test_customer_agent.py` |
| T8-d | `test_T8d_request_refund_other_customer_order_refused_safely` | `tests/test_customer_agent.py` |
| T9-a | `test_T9a_reply_includes_ticket_number_status_and_24h_promise` | `tests/test_api.py` |
| T9-b | `test_T9b_asked_for_human_reply_includes_ticket_and_24h_promise` | `tests/test_api.py` |
| T10-a | `test_T10a_customer_sees_own_ticket_fields_and_staff_reply` | `tests/test_customer_agent.py` |
| T10-b | `test_T10b_customer_ticket_view_hides_internal_note` | `tests/test_tickets.py` |
| T10-c | `test_T10c_customer_cannot_see_other_customers_tickets` | `tests/test_api.py` |
| T11-a | `test_T11a_open_tickets_sorted_urgent_then_oldest` | `tests/test_tickets.py` |
| T11-b | `test_T11b_staff_ticket_view_shows_all_details` | `tests/test_tickets.py` |
| T11-c | `test_T11c_staff_reply_saves_text_and_moves_waiting_on_customer` | `tests/test_tickets.py` |
| T11-d | `test_T11d_staff_status_change_respects_allowed_moves` | `tests/test_tickets.py` |
| T11-e | `test_T11e_approve_refund_ticket_rechecks_rules_and_pays` | `tests/test_tickets.py` |
| T11-f | `test_T11f_approve_refund_ticket_ineligible_pays_nothing` | `tests/test_tickets.py` |
| T11-g | `test_T11g_reject_refund_ticket_resolves_with_reason_no_payment` | `tests/test_tickets.py` |
| T12-a | `test_T12a_ticket_created_and_escalated_events_logged` | `tests/test_tickets.py` |
| T12-b | `test_T12b_ticket_updated_events_logged_for_reply_and_status` | `tests/test_tickets.py` |
| T12-c | `test_T12c_refund_paid_event_logged` | `tests/test_customer_agent.py` |
| T12-d | `test_T12d_refund_ticket_event_logged` | `tests/test_customer_agent.py` |
| T13-a | `test_T13a_customer_cannot_approve_refund_or_change_status` | `tests/test_api.py` |
| T13-b | `test_T13b_only_staff_desk_approval_flow_approves_refund_ticket` | `tests/test_tickets.py` |

## Risks/notes
- Feature 6 depends on Feature 5 (`customer_agent.py`, `api.py`, login/session context) for T4/T8/T9/T10/T13 integration tests; those tests may be added in Feature 5 test modules but must be executed/passed when Feature 6 lands.
- T7 says "open ticket" while T11 lists tickets "not resolved or closed". Plan defaults to dedupe against tickets with status `open` only as written in T7/examples; confirm before implementation if "open" should include in_progress/waiting_on_customer.
- `approve_refund_ticket` must call `Store.issue_refund` so R14 rules are re-checked in code; no direct DB refund insert.
- Triage can fail; ticket creation must not fail (T6-c). Log/return errors safely.
- Do not log session tokens, API keys, or unmasked PII; chat summaries stored on tickets must have personal data hidden (T2).
- Keep Phase 1 store/CLI/agent behavior unchanged when `db_path` is not used.
