# Plan: Customer agent and backend

- Spec: specs/05-customer-agent-and-backend/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build Feature 5 as the customer-facing agent and FastAPI backend, using only Phase 2 section 4 contracts. Add `copilot/customer_agent.py` for customer loading/login, `CustomerContext`, the 8 customer tools, `build_customer_agent(...)`, and `chat_once(...)`; add `copilot/api.py` for `create_app(...)` and the four endpoints. Reuse Phase 1 store/agent/logging/guardrail patterns, but keep customer identity in `runtime.context.customer_id` (never from message/model input) and keep Phase 1 staff copilot unchanged. Use injected fakes (`ScriptedChatModel`, fake search/tickets/store helpers, `TestClient`) so tests are offline and deterministic.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/customer_agent.py` | new | Loads customers, checks login, defines `CustomerContext`/`CUSTOMER_TOOL_NAMES`, builds the customer agent with 8 tools and middleware, and runs one chat turn (`chat_once`). |
| `copilot/api.py` | new | Creates FastAPI app (`create_app`) with `/api/health`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`; enforces token auth, session identity, CORS origin, handover pre-check, and safe errors. |
| `copilot/store.py` | changed (only if needed for A7/F5 support) | Keep Phase 1 behavior; only minimal contract-safe support if required by Feature 5 tests (prefer no change). |
| `copilot/cli.py` | changed later only if needed | No Feature 5 command required by section 3 except existing commands remain working; avoid unrelated CLI changes. |
| `tests/test_customer_agent.py` | new | Offline tests for A1-A7, A9, A11, A12 agent/tool behavior (one test per criterion assigned here) using fakes/no network. |
| `tests/test_customer_api.py` | new | Offline API tests for A2/A3/A8/A9/A10/A11/A12 endpoint behavior (one test per criterion assigned here) using `TestClient` and fakes. |
| `tests/fakes.py` | existing/changed only if needed | Reuse Phase 1 fake model helpers; add only minimal fake helpers if required for deterministic search/ticket/customer-agent tests (no network). |
| `specs/05-customer-agent-and-backend/spec.md` | changed later | Status set to Done only after all Feature 5 tests and full pytest pass. |

## 3. Data
Customer record (from `data/customers.json`):
```json
{
  "customer_id": "C-101",
  "name": "Ayesha Siddiqui",
  "phone": "0300-1234567",
  "area": "Gulshan-e-Iqbal",
  "order_ids": ["QB-1001"]
}
```

Customer context (runtime identity):
```json
{"customer_id": "C-101"}
```

Chat result (`chat_once`):
```json
{
  "reply": "From: Delivery areas ...",
  "sources": ["Delivery areas > Areas we deliver to"],
  "ticket": {"ticket_id": "T-0001", "status": "open"}
}
```

Login/session record (in-memory backend state):
```json
{
  "token": "<unguessable-random-token>",
  "customer_id": "C-101",
  "name": "Ayesha Siddiqui"
}
```

API chat response:
```json
{
  "chat_id": "chat-1",
  "reply": "... Our team replies within 24 hours.",
  "sources": ["Refund policy > Who can get a refund"],
  "ticket": {"ticket_id": "T-0001", "status": "open"}
}
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_customers(path="data/customers.json")` | path | `{customer_id: customer dict}` | A1 |
| `check_login(customers, customer_id, last4)` | customers map, customer ID, last 4 digits | `True` only when ID exists and `last4` matches last 4 phone digits | A1 |
| `CustomerContext` | dataclass fields | dataclass with `customer_id`; tools read `runtime.context.customer_id` | A3, A7 |
| `CUSTOMER_TOOL_NAMES` | none | The 8 tool names from A4 | A4 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | model/store/desk/search/customers/checkpointer/log path | Agent created with `create_agent` and `context_schema=CustomerContext`, with 8 tools, instructions, middleware | A4, A5, A6, A7, A11, A12 |
| `chat_once(agent, customer_id, chat_id, message)` | agent, customer ID, chat ID, message | `{"reply": str, "sources": [str], "ticket": {"ticket_id","status"} or None}`; runs with thread `"customer_id:chat_id"` and `CustomerContext(customer_id)` | A3, A5, A6, A7, A9, A11, A12 |
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | optional injected deps/settings | FastAPI app; `None` deps built from settings | A2, A3, A8, A9, A10, A11, A12 |
| `GET /api/health` | none | `{"status":"ok"}` | A8 |
| `POST /api/login` | `{"customer_id":"C-101","last4":"4567"}` | 200 `{"token","customer_id","name"}`; wrong -> 401 same message; locked -> 429 (G16 behavior when implemented) | A1, A2, A8, A10, A12 |
| `POST /api/logout` | `Authorization: Bearer <token>` | `{"ok": true}` and token invalidated | A2, A10 |
| `POST /api/chat` | bearer token + `{"chat_id":"chat-1","message":"..."}` | 200 `{"chat_id","reply","sources","ticket"}`; 401 no/bad token; 429 over limit; pre-agent handover check via `detect_handover(text)` (the message) before agent; appends ticket number/status/24-hour line when ticket created/found | A2, A3, A5, A6, A7, A8, A9, A10, A11, A12 |
| `GET /api/tickets` | bearer token | `{"tickets":[...]}` from `desk.for_customer(customer_id)` | A3, A8, A10, A12 |

Customer tool contract (all return JSON string; customer ID from `runtime.context`, never tool input):
| Tool | Inputs | Returns | Rules |
|---|---|---|---|
| `search_help` | `query: str` | `HelpSearch.search` dict | A4, A5, A11 |
| `get_my_orders` | (none) | list of `{"order_id","placed_on","status","total"}` for session customer | A3, A4, A7 |
| `get_order` | `order_id: str` | Phase 1 `get_order` result for own order, or `"No order found with ID X."` (same for other-customer/missing) | A3, A4, A5, A7 |
| `find_products` | `query: str` | Phase 1 product search result | A4 |
| `check_refund` | `order_id, sku, reason` | Phase 1-style refund-check dict; other-customer order treated as unknown | A3, A4, A7 |
| `request_refund` | `order_id, sku, reason` | `{"result":"paid","refund_id","amount"}` / `{"result":"ticket","ticket_id","status","amount"}` / `{"result":"refused","message"}` | A3, A4, A7 |
| `create_ticket` | `summary: str, reason: str, order_id: str or None` | desk result; AI may use `not_found`, `asked_for_human`, `safety`, `legal` | A4, A5, A9 |
| `check_my_tickets` | (none) | `desk.for_customer` result for session customer | A3, A4, A7 |

## 5. Screens
- No web UI in Feature 5 (Feature 7). Feature 5 exposes backend endpoints used by the future web chat.
- Manual smoke checks use FastAPI docs at `http://localhost:8000/docs` and CLI-started backend (`uv run uvicorn copilot.api:create_app --factory --reload`).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_A1a_login_succeeds_for_matching_customer_id_and_last4` | A1-a | `tests/test_customer_agent.py` |
| `test_A1b_login_wrong_id_uses_same_failure_message` | A1-b | `tests/test_customer_agent.py` |
| `test_A1c_login_wrong_last4_uses_same_failure_message` | A1-c | `tests/test_customer_agent.py` |
| `test_A2a_login_returns_unguessable_session_token` | A2-a | `tests/test_customer_api.py` |
| `test_A2b_valid_token_allows_authenticated_request` | A2-b | `tests/test_customer_api.py` |
| `test_A2c_missing_token_is_refused_as_unauthorized` | A2-c | `tests/test_customer_api.py` |
| `test_A3a_chat_uses_session_identity_not_message_identity` | A3-a | `tests/test_customer_agent.py` |
| `test_A3b_api_ignores_customer_id_supplied_outside_session` | A3-b | `tests/test_customer_api.py` |
| `test_A4a_agent_has_exactly_8_customer_tools_and_can_search_help` | A4-a | `tests/test_customer_agent.py` |
| `test_A4b_agent_lists_only_own_orders_with_required_fields` | A4-b | `tests/test_customer_agent.py` |
| `test_A4c_agent_uses_refund_tools_for_own_order` | A4-c | `tests/test_customer_agent.py` |
| `test_A4d_agent_uses_ticket_tools_for_ticket_actions` | A4-d | `tests/test_customer_agent.py` |
| `test_A5a_help_answer_uses_search_results_and_names_source` | A5-a | `tests/test_customer_agent.py` |
| `test_A5b_not_found_search_offers_ticket_and_does_not_guess` | A5-b | `tests/test_customer_agent.py` |
| `test_A5c_roman_urdu_help_answer_uses_source_and_stays_on_topic` | A5-c | `tests/test_customer_agent.py` |
| `test_A5d_order_facts_come_from_tools_not_guessing` | A5-d | `tests/test_customer_agent.py` |
| `test_A6a_same_chat_remembers_earlier_messages` | A6-a | `tests/test_customer_agent.py` |
| `test_A6b_new_chat_does_not_share_old_chat_memory` | A6-b | `tests/test_customer_agent.py` |
| `test_A6c_same_chat_id_is_isolated_between_customers` | A6-c | `tests/test_customer_agent.py` |
| `test_A7a_other_customer_order_returns_same_not_found_answer` | A7-a | `tests/test_customer_agent.py` |
| `test_A7b_missing_order_returns_same_not_found_answer` | A7-b | `tests/test_customer_agent.py` |
| `test_A8a_login_endpoint_accepts_valid_credentials` | A8-a | `tests/test_customer_api.py` |
| `test_A8b_chat_endpoint_returns_chat_reply` | A8-b | `tests/test_customer_api.py` |
| `test_A8c_tickets_endpoint_returns_customer_tickets` | A8-c | `tests/test_customer_api.py` |
| `test_A8d_health_endpoint_reports_ok` | A8-d | `tests/test_customer_api.py` |
| `test_A9a_chat_reply_includes_reply_text_and_sources` | A9-a | `tests/test_customer_api.py` |
| `test_A9b_chat_reply_includes_ticket_when_created` | A9-b | `tests/test_customer_api.py` |
| `test_A10a_missing_token_requests_are_refused_401` | A10-a | `tests/test_customer_api.py` |
| `test_A10b_invalid_token_requests_are_refused_401` | A10-b | `tests/test_customer_api.py` |
| `test_A10c_browser_call_disallowed_for_other_origin` | A10-c | `tests/test_customer_api.py` |
| `test_A11a_help_center_failure_returns_apology_and_ticket_offer` | A11-a | `tests/test_customer_agent.py` |
| `test_A11b_tool_failure_returns_apology_and_no_backend_crash` | A11-b | `tests/test_customer_api.py` |
| `test_A12a_chat_log_has_customer_id_and_no_session_token` | A12-a | `tests/test_customer_api.py` |
| `test_A12b_login_log_has_customer_id_and_no_token_or_full_phone` | A12-b | `tests/test_customer_api.py` |

## 7. Risks
- Identity leakage: if any tool accepts customer_id input or trusts message text, A3/A7 fail. Mitigation: all customer tools take identity only from `runtime.context`; tests compare other-customer vs missing-order responses.
- Token leakage in logs: session tokens may accidentally be logged in request/response metadata. Mitigation: explicit A12 tests assert token string absent from logs.
- Agent/tool contract drift: wrong tool names or missing tool set breaks hidden tests. Mitigation: assert exact `CUSTOMER_TOOL_NAMES` and section 4 signatures.
- Help-center failures crashing chat: search/tool exceptions must be caught and converted to safe apology + ticket offer. Mitigation: fake search/tool raising exceptions in A11 tests.
- Phase 1 regression: customer agent/backend must not alter staff copilot behavior/contracts. Mitigation: no Phase 1 renames; run full `uv run pytest` at end.
- Dependency on Feature 4/6 internals: Feature 5 tests should inject fake `search`/`desk` objects with the needed methods/shape to avoid coupling to unfinished implementations.
