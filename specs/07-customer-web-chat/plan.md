# Plan: Customer web chat

- Spec: specs/07-customer-web-chat/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build Feature 7 as a mobile-friendly Next.js app in `web/` (App Router, TypeScript) that is a thin UI over the existing FastAPI backend. The browser never calls Gemini/Qdrant and never holds secrets; it calls only backend `/api/*` endpoints using a small API client. Customer identity is established only by `POST /api/login` (session token returned by backend) and sent back as `Authorization: Bearer <token>`; the UI never sends `customer_id` as authority for chat/tickets. For local dev, run FastAPI on `http://localhost:8000` and Next.js on `http://localhost:3000` with CORS aligned via `create_app(..., frontend_origin=...)` / `FRONTEND_ORIGIN`. For a production-style local run, `next build` + `next start` uses the same backend/CORS contract; no secrets are embedded in client bundles. Tests remain pytest-only (no real Gemini/Pinecone/network/browser): backend contract tests use `TestClient(create_app(...fakes...))`, and web tests verify Next.js source/contract, no-secret/static markers, and backend integration through the real section 4 endpoints.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `web/package.json` | new/changed | Next.js app scripts/deps (`dev`, `build`, `start`, `lint` as available); no secret values. |
| `web/package-lock.json` | new/changed | Locked JS deps (committed for reproducible install); no secrets. |
| `web/next.config.*` | new | Next.js config; keeps API base configurable via non-secret public env and/or defaults to backend URL for dev; no secrets. |
| `web/tsconfig.json` | new | TypeScript config for Next.js app. |
| `web/src/app/layout.tsx` | new | Root layout, viewport/meta for phone-sized screens, global styles import. |
| `web/src/app/page.tsx` | new | Main customer web chat page/state container (login, chat, tickets, handover, new chat, logout). |
| `web/src/app/globals.css` | new | Responsive/mobile-first styles; touch-friendly stacked controls; no hidden secrets. |
| `web/src/lib/api.ts` | new | Small API client for backend-only calls (`/api/health`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`); adds bearer token; normalizes errors/429/401. |
| `web/src/lib/types.ts` | new | UI types matching backend contracts (login/chat/ticket responses). |
| `web/src/components/*` | new (small) | Optional small components (LoginForm, ChatPanel, TicketList, MessageList) if they keep `page.tsx` readable; no business rules duplicated. |
| `web/.env.example` | new | Non-secret frontend config example only (e.g. `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`); no API keys/tokens. |
| `web/.gitignore` (or root `.gitignore` update) | changed | Ignore `web/node_modules/`, `web/.next/`, `web/out/`, `web/.env.local`, other local env/build artifacts; never ignore source. |
| `copilot/api.py` | changed (minimal, only if needed) | Keep section 4 endpoints/contracts unchanged; keep CORS `allow_origins=[configured_origin]` from `create_app(frontend_origin=...)`. Optionally serve Next static export from `web/out` when present for convenience, but do not require secrets or weaken auth/CORS. |
| `tests/test_web_chat.py` | changed | Update Feature 7 tests to the Next.js web contract (source/structure/no-secrets/backend-only) while keeping pytest/TestClient/fakes only and covering W1-W8. |
| `.env.example` | changed only if needed | Keep `FRONTEND_ORIGIN=http://localhost:3000` documented for Next.js dev origin (already present); no secrets added. |
| `specs/07-customer-web-chat/tasks.md` | changed (Stage 3) | Ordered implementation tasks. |
| `specs/07-customer-web-chat/spec.md` | changed later | Status set to Done only after all Feature 7 checks pass. |

**Not created/committed:** `web/node_modules/`, `web/.next/`, `web/out/`, `web/.env.local`, any API key/token/secret, any real customer data beyond `data/`.

## 3. Data
### Backend contracts used (exact section 4 names)
- `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` returns FastAPI app.
- `POST /api/login` request: `{"customer_id":"C-101","last4":"4567"}` -> `200 {"token","customer_id","name"}`; wrong -> `401 {"detail":"Wrong customer ID or digits."}`; locked -> `429`.
- `POST /api/logout` header `Authorization: Bearer <token>` -> `{"ok": true}` and token stops working.
- `POST /api/chat` header + `{"chat_id":"chat-1","message":"..."}` -> `200 {"chat_id","reply","sources","ticket"}`; bad/missing token -> `401`; over G15 -> `429`.
- `GET /api/tickets` header -> `{"tickets":[...]}` from `desk.for_customer(customer_id)` (only `ticket_id`, `status`, `summary`, `order_id`, `staff_reply`).
- `GET /api/health` -> `{"status":"ok"}`.

### Frontend session/UI state (browser memory; no secrets in source)
```json
{
  "auth": {"token": "<session token from /api/login>", "customer_id": "C-101", "name": "Ayesha Siddiqui"},
  "chatId": "chat-<uuid-or-random>",
  "messages": [
    {"role": "customer", "text": "How much is the delivery fee?"},
    {"role": "assistant", "text": "From: Delivery times and fees ...", "sources": ["Delivery times and fees › Delivery fee"], "ticket": null}
  ],
  "tickets": [{"ticket_id": "T-0001", "status": "open", "summary": "Do you have a shop in Lahore?", "order_id": null, "staff_reply": ""}],
  "ui": {"loading": false, "error": "", "view": "chat|tickets", "loginError": ""}
}
```

### API client config (non-secret)
```ts
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"; // URL only, no key/token
```
- Browser sends only: login payload, bearer token header, `chat_id`, `message`.
- Browser never sends: Gemini key, Qdrant key, `QB-SECRET-7731`, or `customer_id` as chat/ticket authority.

## 4. Functions / interfaces
| Function / contract | Input | Output | Rules |
|---|---|---|---|
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | optional injected deps | FastAPI app with section 4 endpoints + CORS for frontend origin | A1-A12, W8, P2-2/P2-3/P2-9 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | deps | agent with `context_schema=CustomerContext`, exact 8 tools in `CUSTOMER_TOOL_NAMES` | A4-A7, A11, A12, G13/G14 |
| `chat_once(agent, customer_id, chat_id, message, desk=None)` | session customer, chat id, message | `{"reply","sources","ticket"}`; thread `"customer_id:chat_id"`; context `CustomerContext(customer_id)` | A3, A5, A6, A9, W2-W4, W6-W7 |
| `load_customers(path="data/customers.json")` / `check_login(customers, customer_id, last4)` | login inputs | customer map / bool | A1, W1 |
| `detect_handover(text)` | message | `"safety"`, `"legal"`, `"asked_for_human"` or `None` | T4, T5, W6 |
| `TicketDesk.create/get/for_customer/open_tickets/set_status/reply/add_note` and `approve_refund_ticket/reject_refund_ticket` | as section 4 | ticket/refund dicts | T1-T13, W4-W6 |
| Frontend `api.login(customerId, last4)` | customer ID + last4 | token/customer/name or clear error | W1, A1, A2 |
| Frontend `api.chat(token, chatId, message)` | bearer token + chat payload | reply/sources/ticket or 401/429/error | W2-W4, W6, A9, A11, G15 |
| Frontend `api.getTickets(token)` | bearer token | own tickets list | W5, T10, G14 |
| Frontend `api.logout(token)` | bearer token | ok + local session cleared | W7, A10 |
| Frontend `startNewChat()` | none | new `chatId`, cleared messages, keeps auth | W7, A6 |
| Frontend `talkToPerson()` | current chat state | sends handover message/action through `/api/chat`; renders returned ticket | W6, T4/T5/T7/T9 |

## 5. Screens / UI
- **Login screen (W1):** customer ID input, last-4-digits input, Login button, clear inline error/locked message; disabled submit while request in flight.
- **Chat screen (W2-W4, W6):** header with customer name + logout; conversation list (customer/assistant bubbles); message textarea/input; Send button; "typing…" indicator while awaiting backend; per-answer sources list under assistant replies; ticket number/status badge when `ticket` exists; safe error/apology area.
- **My tickets view (W5):** toggle/button from chat; list shows ticket number, status, summary, staff reply; empty state when none; refresh on open.
- **Controls (W6/W7):** "Talk to a person" button (disabled while typing/request in flight), "New chat" button, "Log out" button.
- **Responsive layout (W8):** mobile-first single column (360px usable), wrapped text, stacked buttons on small screens, no horizontal scroll trap, visible focus states.

## 6. Test plan
| Test name / check | Checks criterion | Test file / method |
|---|---|---|
| `test_W1a_login_screen_asks_for_customer_id_and_last4_digits` | W1-a | `tests/test_web_chat.py` (Next source/markup contract) |
| `test_W1b_login_accepts_valid_customer_and_shows_chat` | W1-b | `tests/test_web_chat.py` (TestClient + UI contract) |
| `test_W1c_login_failure_shows_same_clear_message` | W1-c | `tests/test_web_chat.py` |
| `test_W1d_locked_login_shows_polite_message` | W1-d | `tests/test_web_chat.py` |
| `test_W2a_chat_screen_shows_conversation_box_and_send` | W2-a | `tests/test_web_chat.py` |
| `test_W2b_send_disables_and_shows_typing_while_waiting` | W2-b | `tests/test_web_chat.py` |
| `test_W2c_completed_reply_shows_messages_and_reenables_send` | W2-c | `tests/test_web_chat.py` |
| `test_W2d_backend_error_or_limit_shows_safe_message` | W2-d | `tests/test_web_chat.py` |
| `test_W3a_help_answer_shows_delivery_times_source` | W3-a | `tests/test_web_chat.py` |
| `test_W3b_help_answer_shows_refund_policy_source` | W3-b | `tests/test_web_chat.py` |
| `test_W3c_multiple_sources_are_shown_under_answer` | W3-c | `tests/test_web_chat.py` |
| `test_W3d_no_fake_sources_when_none_returned` | W3-d | `tests/test_web_chat.py` |
| `test_W4a_ticket_created_shows_number_and_status_in_chat` | W4-a | `tests/test_web_chat.py` |
| `test_W4b_ticket_display_includes_status_after_handover` | W4-b | `tests/test_web_chat.py` |
| `test_W4c_no_ticket_block_when_no_ticket_created` | W4-c | `tests/test_web_chat.py` |
| `test_W5a_my_tickets_lists_own_ticket_fields_and_staff_reply` | W5-a | `tests/test_web_chat.py` |
| `test_W5b_my_tickets_hides_internal_notes_and_other_customers` | W5-b | `tests/test_web_chat.py` |
| `test_W5c_my_tickets_shows_empty_state_when_none` | W5-c | `tests/test_web_chat.py` |
| `test_W5d_my_tickets_shows_updated_staff_reply` | W5-d | `tests/test_web_chat.py` |
| `test_W6a_talk_to_person_creates_asked_for_human_ticket` | W6-a | `tests/test_web_chat.py` |
| `test_W6b_talk_to_person_confirmation_mentions_24_hours` | W6-b | `tests/test_web_chat.py` |
| `test_W6c_repeat_talk_to_person_surfaces_same_ticket` | W6-c | `tests/test_web_chat.py` |
| `test_W6d_handover_phrase_shows_returned_ticket` | W6-d | `tests/test_web_chat.py` |
| `test_W7a_new_chat_starts_fresh_context` | W7-a | `tests/test_web_chat.py` |
| `test_W7b_new_chat_can_send_new_question_without_old_context` | W7-b | `tests/test_web_chat.py` |
| `test_W7c_logout_forgets_session_and_requires_login` | W7-c | `tests/test_web_chat.py` |
| `test_W7d_after_logout_can_login_again_and_chat` | W7-d | `tests/test_web_chat.py` |
| `test_W7e_different_customer_sees_only_own_data` | W7-e | `tests/test_web_chat.py` |
| `test_W8a_page_contains_no_api_keys_or_secrets` | W8-a | `tests/test_web_chat.py` (scan `web/` source; no `.next`/`node_modules`) |
| `test_W8b_page_calls_only_backend_api_routes` | W8-b | `tests/test_web_chat.py` |
| `test_W8c_phone_layout_keeps_controls_usable` | W8-c | `tests/test_web_chat.py` |
| `test_W8d_ui_does_not_bypass_guardrails_or_expose_secret_data` | W8-d | `tests/test_web_chat.py` |

Manual browser/F12 checklist (recorded in tasks): login C-101/4567, ask H01 and see source under answer, confirm F12 Sources shows no keys/secrets in `web/` bundle, trigger handover and see ticket number/status/24-hour message, check staff desk reply appears in My tickets, confirm "Talk to a person" button works, New chat resets conversation, Log out blocks protected actions, phone-sized layout usable.

## 7. Risks
- **Next.js tests without a real browser:** pytest cannot execute React in a browser; mitigate by testing backend flows with `TestClient(create_app(...fakes...))`, verifying Next source contains required states/controls/contracts, and running a manual browser checklist (including F12 Sources) as the final UI verification.
- **Accidental secret leakage in frontend/env/build artifacts:** mitigate by scanning `web/` source for `GOOGLE_API_KEY`, `GEMINI_API_KEY`, `QDRANT`, `PINECONE`, `QB-SECRET`, bearer tokens; keeping only `NEXT_PUBLIC_API_BASE_URL` as non-secret URL; ignoring `.next/`, `node_modules/`, `out/`, `.env.local`.
- **CORS/session mismatch:** mitigate by aligning Next dev origin (`http://localhost:3000`) with FastAPI `FRONTEND_ORIGIN`/`frontend_origin` CORS allowlist; using bearer token from `/api/login` only.
- **Identity leakage:** mitigate by never sending customer ID as authority after login; backend uses session token -> customer_id (`A3`, `G14`).
- **Regression to existing static-web behavior/tests:** mitigate by updating `tests/test_web_chat.py` in lockstep with the Next.js UI contract and keeping all Phase 1/2 pytest green.
- **Build artifacts accidentally committed:** mitigate by root/web `.gitignore` entries and explicit task checklist before commit.

## Architecture / commands (implementation reference)
- **Dev:** terminal 1 `uv run uvicorn copilot.api:create_app --factory --reload --port 8000`; terminal 2 `cd web && npm install && npm run dev` (Next on `http://localhost:3000`).
- **Build:** `cd web && npm run build`; **start:** `cd web && npm run start`.
- **Backend URL config (non-secret):** `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` in local `web/.env.local` or default in code; `.env.example` documents placeholder only.
- **CORS:** backend `FRONTEND_ORIGIN=http://localhost:3000` (or passed `frontend_origin`) must match Next origin.
- **No secrets rule:** no `GOOGLE_API_KEY`, `QDRANT_API_KEY`, `PINECONE`, model keys, or session tokens hardcoded in `web/` source or committed env files. Browser talks only to FastAPI.
