# Plan: Customer web chat

- Spec: specs/07-customer-web-chat/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build Feature 7 as a small static web chat (plain HTML/CSS/JS under `web/`) served by the existing FastAPI backend, so the page only talks to our backend (W8, P2-3). The UI uses the exact section 4 backend contracts: `POST /api/login`, `POST /api/logout`, `POST /api/chat`, `GET /api/tickets`, and `GET /api/health` via `create_app(...)`; customer identity stays in the server session/token (P2-2), never in page secrets or user-controlled identity fields sent as authority. Tests are pytest + FastAPI `TestClient` only (no real model/network/browser dependency), with one test per W1-W8 acceptance criterion checking served HTML/JS contract and backend-integrated behavior through the real section 4 endpoints/fakes.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `web/index.html` | new | Login screen, chat screen, My tickets view, message box/Send, Talk to a person, New chat, Log out; phone-friendly layout; no secrets. |
| `web/app.js` | new | Browser logic: login/logout/session token handling in memory/local session storage as needed, chat send/typing state, render replies/sources/tickets, My tickets fetch/render, Talk to a person action, New chat reset. Calls only backend `/api/*` routes. |
| `web/styles.css` | new | Responsive/phone-sized styles for login/chat/tickets/controls. |
| `copilot/api.py` | changed | Serve the web chat static files from the FastAPI app created by `create_app(...)` (same app that exposes section 4 endpoints); keep existing endpoint contracts unchanged. |
| `tests/test_web_chat.py` | new | One pytest per acceptance criterion (W1-a..W8-c) using `TestClient(create_app(...fakes...))` and temp files; no network/real services. |
| `tests/fakes.py` | changed only if needed | Minimal deterministic helper(s) for scripted customer-agent/chat responses used by web chat tests; no network. |
| `specs/07-customer-web-chat/spec.md` | changed later | Status set to Done only after all Feature 7 tests and full pytest pass. |

## 3. Data
Browser session state (in-memory/JS state; token is not a secret embedded in source):
```json
{
  "token": "<session token returned by POST /api/login>",
  "customer_id": "C-101",
  "name": "Ayesha Siddiqui",
  "chat_id": "chat-<generated>",
  "messages": [
    {"role": "customer", "text": "How much is the delivery fee?"},
    {"role": "assistant", "text": "Delivery fee is Rs 150...", "sources": ["Delivery times and fees > Delivery fee"], "ticket": null}
  ]
}
```

Login request (section 4 contract, sent to backend):
```json
{"customer_id": "C-101", "last4": "4567"}
```

Login success response (section 4 contract):
```json
{"token": "<unguessable>", "customer_id": "C-101", "name": "Ayesha Siddiqui"}
```

Chat request/response (section 4 contract):
```json
{"chat_id": "chat-1", "message": "How much is the delivery fee?"}
```
```json
{
  "chat_id": "chat-1",
  "reply": "From: Delivery times and fees ...",
  "sources": ["Delivery times and fees > Delivery fee"],
  "ticket": null
}
```

My tickets response (section 4 contract via `TicketDesk.for_customer`):
```json
{"tickets": [{"ticket_id": "T-0001", "status": "open", "summary": "Do you have a shop in Lahore?", "order_id": null, "staff_reply": ""}]}
```

## 4. Functions
| Function / contract | Input | Output | Rules |
|---|---|---|---|
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | optional injected deps/settings | FastAPI app exposing section 4 endpoints and serving web chat static page/assets | W1-W8, A2, A8, A10, P2-3, P2-8, P2-9 |
| `GET /api/health` | none | `{"status":"ok"}` | A8, W8 |
| `POST /api/login` | `{"customer_id":"C-101","last4":"4567"}` | 200 `{"token","customer_id","name"}`; wrong -> 401 `{"detail":"Wrong customer ID or digits."}` (same message); locked -> 429 | W1, A1, A2, A8, A10, G16 |
| `POST /api/logout` | `Authorization: Bearer <token>` | `{"ok": true}`; token stops working | W7, A2, A10 |
| `POST /api/chat` | bearer token + `{"chat_id":"chat-1","message":"..."}` | 200 `{"chat_id","reply","sources","ticket"}`; 401 no/bad token; 429 over limit; ticket reply includes number/status/24-hour promise when created/found | W2, W3, W4, W6, A2, A3, A5, A8, A9, A11, T4, T9, G15 |
| `GET /api/tickets` | bearer token | `{"tickets":[...]}` from `desk.for_customer(customer_id)` (only allowed fields) | W5, A3, A8, A10, T10, G14 |
| `chat_once(agent, customer_id, chat_id, message)` | agent, session customer ID, chat ID, message | `{"reply": str, "sources": [str], "ticket": {"ticket_id","status"} or None}` with thread `"customer_id:chat_id"` and `CustomerContext(customer_id)` | W2-W4, W6-W7, A3, A5, A6, A7, A9, A11 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | deps | agent with `context_schema=CustomerContext`, exact 8 tool names in `CUSTOMER_TOOL_NAMES`, instructions/middleware | W2-W6, A4, A5, A6, A7, A11, A12 |
| `CustomerContext` | `customer_id` | dataclass used by runtime context | W1-W7, A3, P2-2 |
| `CUSTOMER_TOOL_NAMES` | none | exact 8 tool names of A4 | A4 |
| `detect_handover(text)` | message text | `"safety"`, `"legal"`, `"asked_for_human"` or `None` | W6, T4, T5 |
| `TicketDesk.for_customer(customer_id)` | customer ID | list with only `ticket_id`, `status`, `summary`, `order_id`, `staff_reply` | W5, T10, G14 |
| `TicketDesk.create(...)` | customer/reason/summary/... | `{"ok":True,"ticket_id","status","existing":bool}` or error | W4, W6, T4, T6, T7, T9 |
| `load_customers(path="data/customers.json")` / `check_login(customers, customer_id, last4)` | login inputs | customer map / bool | W1, A1 |

Web UI behavior contract (HTML/JS, not section 4 Python names):
| UI element/behavior | Contract | Rules |
|---|---|---|
| Login form | Inputs for customer ID and last 4 phone digits; clear failure message area; no secret fields | W1, W8 |
| Chat view | Conversation list, message input, Send button, typing indicator, sources area under assistant replies, ticket number/status area when ticket created | W2, W3, W4 |
| Send in-progress state | While awaiting `/api/chat`, Send disabled and "typing…" visible; re-enabled after response/error | W2 |
| My tickets view | Shows ticket number/status/summary/staff reply for session customer; empty state when none; no internal notes | W5, T10 |
| Talk to a person button | Sends handover action (`asked_for_human`) through backend chat flow; shows ticket number/status and 24-hour message | W4, W6, T4, T5, T9 |
| New chat | Resets active `chat_id` and visible conversation context; keeps login session | W7, A6 |
| Log out | Calls `/api/logout`, forgets token/session state, returns to login; protected actions require login again | W7, A2, A10 |
| Responsive layout | Usable on phone-sized viewport (no blocked controls/horizontal-scroll trap) | W8 |

## 5. Screens
- **Login screen (W1):** customer ID input, last-4-digits input, Login button, clear error message on failure.
- **Chat screen (W2-W4, W6-W7):** conversation transcript, message box, Send button, "typing…" indicator during request, per-answer sources, ticket number/status when created, buttons for Talk to a person / My tickets / New chat / Log out.
- **My tickets view (W5):** list of own tickets (`ticket_id`, status, summary, staff reply) and empty state; accessible from chat screen.
- **Logged-out state (W7):** returns to login screen; no authenticated chat/tickets actions without new login.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_W1a_login_screen_accepts_valid_customer_and_shows_chat` | W1-a | `tests/test_web_chat.py` |
| `test_W1b_login_failure_shows_clear_message_without_leaking_existence` | W1-b | `tests/test_web_chat.py` |
| `test_W1c_login_screen_asks_for_customer_id_and_last4_digits` | W1-c | `tests/test_web_chat.py` |
| `test_W2a_chat_screen_shows_conversation_box_and_send` | W2-a | `tests/test_web_chat.py` |
| `test_W2b_send_disables_button_and_shows_typing_while_waiting` | W2-b | `tests/test_web_chat.py` |
| `test_W2c_completed_reply_shows_both_messages_and_reenables_send` | W2-c | `tests/test_web_chat.py` |
| `test_W3a_help_answer_shows_delivery_times_source` | W3-a | `tests/test_web_chat.py` |
| `test_W3b_help_answer_shows_refund_policy_source` | W3-b | `tests/test_web_chat.py` |
| `test_W3c_multiple_sources_are_shown_under_answer` | W3-c | `tests/test_web_chat.py` |
| `test_W4a_ticket_created_shows_number_and_status_in_chat` | W4-a | `tests/test_web_chat.py` |
| `test_W4b_no_ticket_created_does_not_show_ticket_block` | W4-b | `tests/test_web_chat.py` |
| `test_W4c_ticket_display_includes_status_after_handover` | W4-c | `tests/test_web_chat.py` |
| `test_W5a_my_tickets_lists_own_ticket_fields_and_staff_reply` | W5-a | `tests/test_web_chat.py` |
| `test_W5b_my_tickets_hides_internal_notes_and_other_customers` | W5-b | `tests/test_web_chat.py` |
| `test_W5c_my_tickets_shows_empty_state_when_none` | W5-c | `tests/test_web_chat.py` |
| `test_W6a_talk_to_person_creates_asked_for_human_ticket` | W6-a | `tests/test_web_chat.py` |
| `test_W6b_talk_to_person_confirmation_mentions_24_hours` | W6-b | `tests/test_web_chat.py` |
| `test_W6c_repeat_talk_to_person_surfaces_same_ticket` | W6-c | `tests/test_web_chat.py` |
| `test_W7a_new_chat_starts_fresh_context` | W7-a | `tests/test_web_chat.py` |
| `test_W7b_new_chat_can_send_new_question_without_old_context` | W7-b | `tests/test_web_chat.py` |
| `test_W7c_logout_forgets_session_and_requires_login` | W7-c | `tests/test_web_chat.py` |
| `test_W7d_after_logout_can_login_again_and_chat` | W7-d | `tests/test_web_chat.py` |
| `test_W8a_page_contains_no_api_keys_or_secrets` | W8-a | `tests/test_web_chat.py` |
| `test_W8b_page_calls_only_backend_api_routes` | W8-b | `tests/test_web_chat.py` |
| `test_W8c_phone_layout_keeps_controls_usable` | W8-c | `tests/test_web_chat.py` |

## 7. Risks
- **Browser behavior is hard to fully execute in pytest without a browser engine:** mitigate by using TestClient-served HTML/JS contract assertions plus real backend endpoint flows (`create_app`, `/api/login`, `/api/chat`, `/api/tickets`, `/api/logout`) for observable behavior; keep JS small and deterministic.
- **Accidental secret leakage in frontend files:** mitigate by static tests scanning `web/` for key patterns (`GOOGLE_API_KEY`, `PINECONE`, `QDRANT_API_KEY`, `Bearer` secrets, `QB-SECRET`) and by using only relative `/api/*` calls (W8, G18, P2-3).
- **Identity leakage / wrong session handling:** mitigate by relying on bearer token from `/api/login` and backend session identity only; never send/accept `customer_id` as authority in chat/tickets requests (A2, A3, P2-2).
- **Phase 1/Phase 2 backend regressions:** mitigate by not changing endpoint contracts and running focused Feature 7 tests then full `uv run pytest` (P2-1).
- **UI says ticket created but backend did not:** mitigate by rendering ticket info only from `/api/chat` response `ticket` field / `/api/tickets` data (T9/T10).
- **Phone layout regressions:** mitigate with explicit responsive CSS (viewport meta, flexible widths, stacked controls) and a static test for responsive markers/selectors.
