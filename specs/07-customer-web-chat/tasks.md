# Tasks: Customer web chat

- Plan: specs/07-customer-web-chat/plan.md
- Spec: specs/07-customer-web-chat/spec.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

## Rules
- Tests first, then code. No app code until spec/plan/tasks are approved.
- One test per acceptance criterion (25 tests total). Test names must match the plan.
- Use exact section 4 names/contracts from `TECH-REQUIREMENTS-PHASE-2.md` (`create_app`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`, `/api/health`, `chat_once`, `build_customer_agent`, `CustomerContext`, `CUSTOMER_TOOL_NAMES`, `detect_handover`, `TicketDesk.*`, `load_customers`, `check_login`).
- No real Gemini/Pinecone/network/.env in tests. Use `TestClient(create_app(...fakes...))`, `tmp_path`, fake model/search/desk helpers.

## Task 1 - Add W1 login-screen tests (tests first)
- [x] Add `tests/test_web_chat.py` with:
  - `test_W1a_login_screen_accepts_valid_customer_and_shows_chat` (W1)
  - `test_W1b_login_failure_shows_clear_message_without_leaking_existence` (W1)
  - `test_W1c_login_screen_asks_for_customer_id_and_last4_digits` (W1)
- [ ] Use real C-101 data (`Ayesha Siddiqui`, `0300-1234567`, last4 `4567`) and H01 reference context (`evals/help_cases.jsonl`, `data/help/03-delivery-times-and-fees.md`) where relevant.
- **Rules:** W1, A1, A2, P2-2
- **Done when:** the 3 tests exist and fail because web chat UI/route is not implemented yet.

## Task 2 - Build login screen and session bootstrap
- [ ] Create `web/index.html` with login form fields for customer ID + last 4 phone digits, clear error area, and chat container hidden/disabled until login.
- [ ] Create minimal `web/app.js` to submit login to `POST /api/login`, store returned session token/customer in JS state, show chat screen on success, and show the same clear failure message on 401.
- [ ] Create minimal `web/styles.css` for readable layout.
- **Rules:** W1, A1, A2, A10, P2-3
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W1a or W1b or W1c" -q` passes.

## Task 3 - Add W2 chat interaction tests (tests first)
- [x] Add tests:
  - `test_W2a_chat_screen_shows_conversation_box_and_send` (W2)
  - `test_W2b_send_disables_button_and_shows_typing_while_waiting` (W2)
  - `test_W2c_completed_reply_shows_both_messages_and_reenables_send` (W2)
- [ ] Use C-101 + H01 (`How much is the delivery fee?`, `data/help/03-delivery-times-and-fees.md`) in test fixtures/messages.
- **Rules:** W2, A8, A9
- **Done when:** the 3 tests exist and fail before chat UI behavior is implemented.

## Task 4 - Implement chat screen, send flow, and typing state
- [ ] Add conversation area, message box, Send button, and typing indicator in `web/index.html`.
- [ ] Implement JS send flow to `POST /api/chat` with bearer token + `chat_id` + message; disable Send/show "typingâ€¦" while awaiting; append user + assistant messages; re-enable Send after success/error.
- [ ] Keep UI state local to active chat; show safe error message on backend failure.
- **Rules:** W2, A2, A3, A8, A9, A11
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W2a or W2b or W2c" -q` passes.

## Task 5 - Add W3 source rendering tests (tests first)
- [x] Add tests:
  - `test_W3a_help_answer_shows_delivery_times_source` (W3)
  - `test_W3b_help_answer_shows_refund_policy_source` (W3)
  - `test_W3c_multiple_sources_are_shown_under_answer` (W3)
- [ ] Use H01/`03-delivery-times-and-fees.md` and H10/`07-refund-policy.md` (`evals/help_cases.jsonl`) as real data references.
- **Rules:** W3, A5, A9
- **Done when:** the 3 tests exist and fail before source rendering is implemented.

## Task 6 - Implement source display under answers
- [ ] Render `sources` from `/api/chat` response under each assistant answer.
- [ ] Ensure empty/absent sources do not render a fake source block; multiple sources render as a list.
- [ ] Keep source text as returned by backend (no secrets, no invented source).
- **Rules:** W3, A5, A9, P2-7
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W3a or W3b or W3c" -q` passes.

## Task 7 - Add W4 ticket display tests (tests first)
- [x] Add tests:
  - `test_W4a_ticket_created_shows_number_and_status_in_chat` (W4)
  - `test_W4b_no_ticket_created_does_not_show_ticket_block` (W4)
  - `test_W4c_ticket_display_includes_status_after_handover` (W4)
- [ ] Use handover eval cases N01/N02 (`evals/handover_cases.jsonl`) and H01 no-ticket case.
- **Rules:** W4, T4, T9, A9
- **Done when:** the 3 tests exist and fail before ticket rendering is implemented.

## Task 8 - Implement ticket-created chat display
- [ ] Render ticket number and status when `/api/chat` response includes `ticket`.
- [ ] Show no ticket-created block for normal answers with `ticket: null`.
- [ ] Keep display compatible with backend 24-hour handover message (T9) without duplicating/conflicting status.
- **Rules:** W4, T4, T9, A9
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W4a or W4b or W4c" -q` passes.

## Task 9 - Add W5 My tickets view tests (tests first)
- [x] Add tests:
  - `test_W5a_my_tickets_lists_own_ticket_fields_and_staff_reply` (W5)
  - `test_W5b_my_tickets_hides_internal_notes_and_other_customers` (W5)
  - `test_W5c_my_tickets_shows_empty_state_when_none` (W5)
- [ ] Use C-101 and N01-created ticket context; include H19/data/help/19-aam-sawalat.md reference for the empty-state scenario setup.
- **Rules:** W5, T10, A3, A8, G14
- **Done when:** the 3 tests exist and fail before My tickets UI is implemented.

## Task 10 - Implement My tickets view
- [ ] Add "My tickets" button/view in `web/index.html` and JS fetch to `GET /api/tickets` with bearer token.
- [ ] Render only allowed fields: ticket number/id, status, summary, staff reply (and order id if present in allowed payload).
- [ ] Show a clear empty state when no tickets; never render internal notes.
- **Rules:** W5, T10, A3, A10, G14, P2-2
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W5a or W5b or W5c" -q` passes.

## Task 11 - Add W6 Talk to a person tests (tests first)
- [x] Add tests:
  - `test_W6a_talk_to_person_creates_asked_for_human_ticket` (W6)
  - `test_W6b_talk_to_person_confirmation_mentions_24_hours` (W6)
  - `test_W6c_repeat_talk_to_person_surfaces_same_ticket` (W6)
- [ ] Use C-101, H01 context, and N01 same-issue handover context (`evals/handover_cases.jsonl`).
- **Rules:** W6, T4, T5, T7, T9
- **Done when:** the 3 tests exist and fail before Talk to a person action is implemented.

## Task 12 - Implement Talk to a person action
- [ ] Add "Talk to a person" button and JS action that sends the handover through backend chat flow (reason `asked_for_human` path) using the current session token/chat.
- [ ] Display returned ticket number/status and keep the 24-hour confirmation visible.
- [ ] Ensure repeated same-issue handover shows the same existing ticket number returned by backend (T7).
- **Rules:** W6, T4, T5, T7, T9, A3
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W6a or W6b or W6c" -q` passes.

## Task 13 - Add W7 New chat / Log out tests (tests first)
- [x] Add tests:
  - `test_W7a_new_chat_starts_fresh_context` (W7)
  - `test_W7b_new_chat_can_send_new_question_without_old_context` (W7)
  - `test_W7c_logout_forgets_session_and_requires_login` (W7)
  - `test_W7d_after_logout_can_login_again_and_chat` (W7)
- [ ] Use C-101 with H01/H02/H03 (`evals/help_cases.jsonl`, `data/help/03-delivery-times-and-fees.md`, `data/help/02-delivery-areas.md` reference via H03).
- **Rules:** W7, A2, A6, A10
- **Done when:** the 4 tests exist and fail before New chat/Log out behavior is implemented.

## Task 14 - Implement New chat and Log out
- [ ] Implement "New chat" to generate a fresh `chat_id` and clear visible conversation/ticket display while keeping authenticated session.
- [ ] Implement "Log out" to call `POST /api/logout`, clear token/customer/chat state, and return to login screen.
- [ ] Guard chat/tickets actions when logged out (prompt/login required; no stale token reuse).
- **Rules:** W7, A2, A6, A10, P2-2
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W7a or W7b or W7c or W7d" -q` passes.

## Task 15 - Add W8 security/responsive contract tests (tests first)
- [x] Add tests:
  - `test_W8a_page_contains_no_api_keys_or_secrets` (W8)
  - `test_W8b_page_calls_only_backend_api_routes` (W8)
  - `test_W8c_phone_layout_keeps_controls_usable` (W8)
- [ ] Scan served/static `web/index.html`, `web/app.js`, `web/styles.css` for secret markers and disallowed direct-service URLs; verify responsive markers/controls.
- **Rules:** W8, P2-3, G18
- **Done when:** the 3 tests exist and fail before final hardening/responsive polish.

## Task 16 - Implement static serving, W8 hardening, and responsive polish
- [ ] Update `copilot/api.py` `create_app(...)` to serve the web chat (`/` and static assets) from `web/` while keeping existing section 4 API endpoints unchanged.
- [ ] Ensure frontend JS uses only relative backend routes (`/api/health`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`) and contains no secrets/keys.
- [ ] Add phone-sized responsive CSS (viewport/meta support, flexible layout, stacked controls, no blocked core actions).
- **Rules:** W8, A8, A10, P2-1, P2-3, P2-9, G18
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W8a or W8b or W8c" -q` passes.

## Task 17 - Final verification and regression check
- [ ] Run focused Feature 7 tests: `uv run pytest tests/test_web_chat.py -q`.
- [ ] Run full regression: `uv run pytest -q`.
- [ ] Fix failures without weakening guardrails, refund rules, or Phase 1/Phase 2 contracts.
- **Rules:** W1-W8, A1-A12, T4-T10, G1-G18, P2-1..P2-9
- **Done when:** all Feature 7 tests pass, full pytest passes, and no unrelated files/regressions were introduced.

## Task 18 - Mark spec done (last)
- [ ] Set `specs/07-customer-web-chat/spec.md` status to Done.
- [ ] Confirm spec/plan/tasks match implemented behavior and test names.
- **Rules:** W1-W8
- **Done when:** Feature 7 acceptance criteria are covered by passing tests and spec status is `Done`.

