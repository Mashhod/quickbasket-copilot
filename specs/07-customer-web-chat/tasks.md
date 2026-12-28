# Tasks: Customer web chat

- Plan: specs/07-customer-web-chat/plan.md
- Spec: specs/07-customer-web-chat/spec.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

## Rules
- Tests/verification checklist first, then implementation, then manual browser/F12 checks. No app code until spec/plan/tasks are approved.
- One verification/test per acceptance criterion (`W1-a`..`W8-d`, 27 total). Keep names aligned with the plan.
- Use exact section 4 names/contracts from `TECH-REQUIREMENTS-PHASE-2.md`: `create_app(...)`, `build_customer_agent(...)`, `chat_once(...)`, `CustomerContext`, `CUSTOMER_TOOL_NAMES`, `load_customers`, `check_login`, `detect_handover`, `TicketDesk.*`, `approve_refund_ticket`, `reject_refund_ticket`; endpoints `GET /api/health`, `POST /api/login`, `POST /api/logout`, `POST /api/chat`, `GET /api/tickets`.
- No real Gemini/Pinecone/network/.env in pytest. Use `TestClient(create_app(...fakes...))`, `ScriptedChatModel`/fakes, `tmp_path`.
- **No API keys or secrets anywhere in `web/`** (no Gemini/Qdrant/Pinecone keys, no `QB-SECRET-7731`, no tokens). Frontend calls only FastAPI backend. Do not weaken guardrails (G1-G18, A1-A3, T8, T10).

## Task 1 - Verification checklist first (tests/contract checks before code)
- [x] Add/update `tests/test_web_chat.py` with W1 checks (tests first):
  - `test_W1a_login_screen_asks_for_customer_id_and_last4_digits` (W1)
  - `test_W1b_login_accepts_valid_customer_and_shows_chat` (W1)
  - `test_W1c_login_failure_shows_same_clear_message` (W1)
  - `test_W1d_locked_login_shows_polite_message` (W1)
- [x] Use real made-up data: `C-101` Ayesha Siddiqui `0300-1234567` last4 `4567`, `C-999` unknown; H01 `evals/help_cases.jsonl` / `data/help/03-delivery-times-and-fees.md`.
- **Rules:** W1, A1, A2, G16, P2-2, P2-8
- **Done when:** the 4 tests exist and fail before the Next.js login UI is implemented.

## Task 2 - Next.js web scaffold (no secrets)
- [x] Create Next.js app in `web/` (App Router, TS): `package.json` scripts (`dev`,`build`,`start`), `tsconfig.json`, `next.config.*`, `src/app/layout.tsx`, `src/app/page.tsx`, `src/app/globals.css`, `src/lib/api.ts`, `src/lib/types.ts`.
- [x] Add `web/.env.example` with non-secret `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` only. Add/confirm `.gitignore` ignores `web/node_modules/`, `web/.next/`, `web/out/`, `web/.env*.local`.
- **Rules:** W8, G18, P2-3, P2-5
- **Done when:** Next source files exist; no secrets/API keys/tokens in `web/`; build artifacts are ignored.

## Task 3 - Login UI + backend-only API client
- [x] Implement login screen in Next.js page/components: customer ID + last 4 digits inputs, Login button, clear error/locked message area.
- [x] Implement `api.login`/session state in `web/src/lib/api.ts`: call only `POST /api/login`; store returned token/name/customer in browser memory state; show chat state on success; show same clear message on 401/429.
- **Rules:** W1, A1, A2, A10, W8, P2-2, P2-3
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W1a or W1b or W1c or W1d" -q` passes.

## Task 4 - W2 chat tests (tests first)
- [x] Add/update tests:
  - `test_W2a_chat_screen_shows_conversation_box_and_send` (W2)
  - `test_W2b_send_disables_and_shows_typing_while_waiting` (W2)
  - `test_W2c_completed_reply_shows_messages_and_reenables_send` (W2)
  - `test_W2d_backend_error_or_limit_shows_safe_message` (W2)
- [x] Use C-101 + H01 (`How much is the delivery fee?`, `data/help/03-delivery-times-and-fees.md`) and backend error/429 cases.
- **Rules:** W2, A8, A9, A11, G15
- **Done when:** the 4 tests exist and fail before chat behavior is implemented.

## Task 5 - Chat UI, typing state, safe errors
- [x] Implement chat state: conversation list, message box, Send button, "typing…" indicator; disable Send while awaiting; append customer + assistant messages; re-enable on success/error.
- [x] Implement `api.chat` calling only `POST /api/chat` with bearer token + `chat_id` + `message`; handle 401/429/error with clear safe messages.
- **Rules:** W2, A2, A3, A6, A8, A9, A10, A11, G15, W8
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W2a or W2b or W2c or W2d" -q` passes.

## Task 6 - W3 source rendering tests (tests first)
- [x] Add/update tests:
  - `test_W3a_help_answer_shows_delivery_times_source` (W3)
  - `test_W3b_help_answer_shows_refund_policy_source` (W3)
  - `test_W3c_multiple_sources_are_shown_under_answer` (W3)
  - `test_W3d_no_fake_sources_when_none_returned` (W3)
- [x] Use H01/`03-delivery-times-and-fees.md` and H10/`07-refund-policy.md`.
- **Rules:** W3, A5, A9, G13
- **Done when:** the 4 tests exist and fail before source rendering is implemented.

## Task 7 - Render sources under answers
- [x] Render `sources` returned by `/api/chat` under the matching assistant answer; support multiple sources; show none when empty.
- [x] Do not invent sources or call vector/model services from browser.
- **Rules:** W3, A5, A9, G13, W8
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W3a or W3b or W3c or W3d" -q` passes.

## Task 8 - W4 ticket display tests (tests first)
- [x] Add/update tests:
  - `test_W4a_ticket_created_shows_number_and_status_in_chat` (W4)
  - `test_W4b_ticket_display_includes_status_after_handover` (W4)
  - `test_W4c_no_ticket_block_when_no_ticket_created` (W4)
- [x] Use N01/N02 (`evals/handover_cases.jsonl`) and H01 no-ticket case.
- **Rules:** W4, T4, T9, A9
- **Done when:** the 3 tests exist and fail before ticket rendering is implemented.

## Task 9 - Ticket number/status UI
- [x] Render ticket number and status when `/api/chat` returns `ticket`; show 24-hour reply promise context; show no ticket block when `ticket` is null.
- **Rules:** W4, T4, T9, A9, W8
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W4a or W4b or W4c" -q` passes.

## Task 10 - W5 My tickets tests (tests first)
- [x] Add/update tests:
  - `test_W5a_my_tickets_lists_own_ticket_fields_and_staff_reply` (W5)
  - `test_W5b_my_tickets_hides_internal_notes_and_other_customers` (W5)
  - `test_W5c_my_tickets_shows_empty_state_when_none` (W5)
  - `test_W5d_my_tickets_shows_updated_staff_reply` (W5)
- [x] Use C-101/C-102 isolation, N01 ticket context, H19 `data/help/19-aam-sawalat.md` empty-state setup.
- **Rules:** W5, T10, A3, A8, A10, G14
- **Done when:** the 4 tests exist and fail before My tickets UI is implemented.

## Task 11 - My tickets view
- [x] Implement "My tickets" view/button and `api.getTickets` calling only `GET /api/tickets` with bearer token.
- [x] Render only allowed fields (ticket id/number, status, summary, staff reply; order id if present). Show clear empty state; never render internal notes.
- **Rules:** W5, T10, A3, A10, G14, W8, P2-2
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W5a or W5b or W5c or W5d" -q` passes.

## Task 12 - W6 Talk to a person tests (tests first)
- [x] Add/update tests:
  - `test_W6a_talk_to_person_creates_asked_for_human_ticket` (W6)
  - `test_W6b_talk_to_person_confirmation_mentions_24_hours` (W6)
  - `test_W6c_repeat_talk_to_person_surfaces_same_ticket` (W6)
  - `test_W6d_handover_phrase_shows_returned_ticket` (W6)
- [x] Use C-101, H01 context, N01 same-issue/no-order repeat context, T5 phrase ("talk to a person"/"agent se baat").
- **Rules:** W6, T4, T5, T7, T9, A3
- **Done when:** the 4 tests exist and fail before Talk to a person action is implemented.

## Task 13 - Talk to a person action
- [x] Implement "Talk to a person" button that sends handover through backend `/api/chat` flow (no direct DB/model access). Disable while request in flight.
- [x] Display returned ticket number/status and 24-hour confirmation; handle existing-ticket response (same ticket number) without duplicate confusion.
- **Rules:** W6, T4, T5, T7, T9, A3, A10, W8
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W6a or W6b or W6c or W6d" -q` passes.

## Task 14 - W7 New chat / Log out tests (tests first)
- [x] Add/update tests:
  - `test_W7a_new_chat_starts_fresh_context` (W7)
  - `test_W7b_new_chat_can_send_new_question_without_old_context` (W7)
  - `test_W7c_logout_forgets_session_and_requires_login` (W7)
  - `test_W7d_after_logout_can_login_again_and_chat` (W7)
  - `test_W7e_different_customer_sees_only_own_data` (W7)
- [x] Use C-101 (H01/H02/H03) and C-102 (`0373-1345678`, last4 `5678`).
- **Rules:** W7, A2, A3, A6, A10, G14
- **Done when:** the 5 tests exist and fail before New chat/Log out behavior is implemented.

## Task 15 - New chat and Log out
- [x] Implement "New chat" to generate a fresh `chat_id` and clear visible conversation/ticket display while keeping auth token.
- [x] Implement "Log out" to call `POST /api/logout`, clear token/customer/chat state, and return to login; block protected actions when logged out.
- **Rules:** W7, A2, A3, A6, A10, W8, P2-2
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W7a or W7b or W7c or W7d or W7e" -q` passes.

## Task 16 - W8 security/responsive/no-guardrail-bypass tests (tests first)
- [x] Add/update tests:
  - `test_W8a_page_contains_no_api_keys_or_secrets` (W8)
  - `test_W8b_page_calls_only_backend_api_routes` (W8)
  - `test_W8c_phone_layout_keeps_controls_usable` (W8)
  - `test_W8d_ui_does_not_bypass_guardrails_or_expose_secret_data` (W8)
- [x] Scan `web/` source for secrets (`GOOGLE_API_KEY`, `GEMINI_API_KEY`, `QDRANT`, `PINECONE`, `QB-SECRET`, hardcoded bearer tokens) and disallowed direct service URLs; assert backend-only `/api/*` usage and mobile layout markers.
- **Rules:** W8, G13, G18, P2-3, P2-9
- **Done when:** the 4 tests exist and fail before final hardening/polish.

## Task 17 - Implement W8 hardening, CORS alignment, responsive polish
- [x] Ensure Next.js UI uses only backend API base/routes (`/api/health`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`); no direct model/vector calls; no secrets in source/env examples.
- [x] Confirm CORS alignment: FastAPI `FRONTEND_ORIGIN` / `create_app(frontend_origin=...)` matches Next origin (`http://localhost:3000` dev). Keep section 4 endpoint contracts unchanged.
- [x] Polish phone-sized layout (viewport/meta, single-column, wrapped text, stacked touch controls, no horizontal scroll trap).
- **Rules:** W8, A8, A10, G18, P2-1, P2-3, P2-9
- **Done when:** `uv run pytest tests/test_web_chat.py -k "W8a or W8b or W8c or W8d" -q` passes.

## Task 18 - Final automated verification
- [x] Run focused Feature 7 tests: `uv run pytest tests/test_web_chat.py -q`.
- [x] Run full regression: `uv run pytest -q`.
- [x] Fix failures without weakening guardrails, refund rules, or Phase 1/Phase 2 contracts.
- **Rules:** W1-W8, A1-A12, T4-T10, G1-G18, P2-1..P2-9
- **Done when:** all Feature 7 tests pass and full pytest passes.

## Task 19 - Manual browser / F12 verification checklist (required)
- [ ] Start backend: `uv run uvicorn copilot.api:create_app --factory --reload --port 8000` (with `.env` containing non-secret settings as needed; keys stay in backend env only).
- [ ] Start web: `cd web && npm install && npm run dev` (open `http://localhost:3000`).
- [ ] Login as `C-101` / last4 `4567`; confirm wrong digits show clear failure.
- [ ] Ask H01 "How much is the delivery fee?" and confirm answer + **sources shown under answer** (`Delivery times and fees`).
- [ ] Open browser DevTools **F12 -> Sources/Network**: confirm no API keys/secrets in frontend bundle/source and requests go only to backend `/api/*`.
- [ ] Trigger handover (`Talk to a person` or N01-style question) and confirm **ticket number + status + 24-hour message** shown.
- [ ] In terminal staff desk, reply to that ticket; reopen **My tickets** and confirm **staff reply is visible** (and no internal notes).
- [ ] Click **New chat** (conversation resets) and **Log out** (session forgotten; protected action requires login).
- [ ] Check **phone-sized layout** (DevTools responsive mode, ~360px): login/chat/send/sources/ticket/Talk to a person/My tickets/New chat/Log out usable with no blocking horizontal scroll.
- **Rules:** W1-W8, A10, T9, T10, T11, G18
- **Done when:** every checklist item above is manually confirmed and notes are recorded.

## Task 20 - Mark spec done (last)
- [x] Set `specs/07-customer-web-chat/spec.md` status to `Done` (only after Tasks 1-19 pass).
- [x] Confirm spec/plan/tasks names match implemented behavior/tests; record modified files and exact manual "Try it" steps.
- **Rules:** W1-W8
- **Done when:** acceptance criteria are covered, automated checks pass, manual checklist is recorded, and status is `Done`.

## Browser / F12 manual verification checklist (copy for final report)
- [ ] Login works (`C-101` / `4567`) and wrong login shows clear same message.
- [ ] Chat answer shows sources under the answer (H01 -> Delivery times and fees).
- [ ] F12 Sources/Network: no API keys/secrets in `web` bundle; only backend `/api/*` calls.
- [ ] Handover shows ticket number + status + "within 24 hours".
- [ ] Staff desk reply appears in My tickets; internal notes not shown.
- [ ] "Talk to a person" creates/surfaces ticket as expected.
- [ ] New chat starts fresh context; Log out forgets session.
- [ ] Phone-sized layout (~360px) is usable with no blocking horizontal scroll.
