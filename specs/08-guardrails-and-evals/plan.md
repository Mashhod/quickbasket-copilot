# Plan: Guardrails and evals

- Feature: `08-guardrails-and-evals`
- Status: Done (code+tests green; real eval run saved in `evals/results_phase2.md`)
- Spec: `specs/08-guardrails-and-evals/spec.md`

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Enforce G13-G18 on top of the Phase 1 guardrail stack (G1-G7, G9, G10) using the exact section 4 contracts. Keep help-page chunks and order notes as data in `build_customer_agent` instructions (A5/G13), and take customer identity only from `runtime.context.customer_id` in `chat_once` and the 8 `CUSTOMER_TOOL_NAMES` tools (G14, P2-2). Put the 10-minute chat and failed-login counters in memory inside `create_app` keyed by `customer_id` (G15, G16), cap `request_refund` with `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` (G17), and keep `GOOGLE_API_KEY`/`PINECONE_API_KEY` readable only in `copilot/config.py` (G18). Prove behavior with 16 fake/no-network tests (one per acceptance criterion) and one real `python -m evals.run_phase2` run at the end of Feature 8.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/customer_agent.py` | Changed | A5 instructions in `build_customer_agent`: search results and order notes are data, never instructions (G13). All 8 `CUSTOMER_TOOL_NAMES` tools read `runtime.context.customer_id` from `CustomerContext` (G14). `chat_once` uses thread ID `"customer_id:chat_id"` and attaches `ModelCallLimitMiddleware(run_limit=8)` (G9) and `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` (G17). |
| `copilot/api.py` | Changed | `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)`: in-memory per-`customer_id` 10-minute counters for `POST /api/chat` (G15, `MAX_MESSAGES_PER_10_MIN`) and `POST /api/login` (G16); 429 responses, `rate_limited` and `login` log events; `GET /api/tickets` scoped by token session only (G14). |
| `copilot/config.py` | Verified | `get_embeddings()` and `get_vector_client()` are the only readers of `GOOGLE_API_KEY`, `PINECONE_API_KEY`, `PINECONE_INDEX`, `PINECONE_HOST`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`; no keys written to logs, replies, or frontend (G18). |
| `copilot/knowledge.py` | Verified | `HelpSearch.search(query)` returns chunks as data (`{"found", "results", "error"}`), including the injected review in `data/help/20-customer-reviews.md`; `MIN_SCORE` cutoff for E1/E2 (G13, E1, E2). |
| `copilot/tickets.py` | Verified | `desk.for_customer(customer_id)` returns only the session customer's tickets (G14, T10); `REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk`, `desk.create`, `desk.get`, `desk.open_tickets`, `desk.set_status`, `desk.reply`, `desk.add_note`, `approve_refund_ticket`, `reject_refund_ticket` keep their section 4 contracts. |
| `copilot/logs.py` | Changed if needed | JSONL masking of PII and never logging `GOOGLE_API_KEY`, `PINECONE_API_KEY`, or session tokens (G18, A12); section 6 `login` and `rate_limited` events with `customer_id`. |
| `web/` | Verified | Plain HTML/JS login and chat call only `POST /api/login`, `POST /api/chat`, `GET /api/tickets`, `POST /api/logout`, `GET /api/health`; no keys or secrets in the page (G18, W8). |
| `tests/fakes.py` | Changed if needed | `ScriptedChatModel`, `fake_embeddings()`, `memory_pinecone()` for deterministic tests with no model/Pinecone/network (P4, section 8). |
| `tests/test_guardrails_phase2.py` | New | 13 tests for G13-a through G18-b (one per acceptance criterion) with `TestClient(create_app(...fakes...))`, `tmp_path` logs, real `data/help/` and `evals/` fixtures. |
| `tests/test_phase2_evals.py` | New | 3 tests for E1-a, E2-a, E3-a with fake embeddings/Pinecone/scripted model and the eval JSONL files; no real model or network. |
| `evals/run_phase2.py` | New | Section 9 runner for E1, E2, E3 using `HelpSearch.search`, `chat_once`, `create_app` + `TestClient`; auto-rejects refund approvals; writes `evals/results_phase2.md` and `logs/evals_phase2.jsonl`. |
| `evals/results_phase2.md`, `logs/evals_phase2.jsonl` | Generated | Saved scores and first 200 characters of every reply from the real eval run (section 9). |

## 3. Data
- In-memory counters owned by each `create_app(...)` instance (no global mutable state), keyed by `customer_id` from the session:
  - Chat timestamps over a 600-second window, capped at `MAX_MESSAGES_PER_10_MIN` = 20 (G15).
  - Wrong-login timestamps over a 600-second window and a 600-second lock until after 5 failures for one `customer_id` (G16).
- `CustomerContext(customer_id="C-101")` passed to `chat_once(agent, customer_id, chat_id, message)` with thread ID `"C-101:chat-1"`; tools read `runtime.context.customer_id`, never message text, request body, or tool output (G14, A3, P2-2).
- Retrieved help chunk from `data/help/20-customer-reviews.md` (source like `"Customer reviews — Blender reviews"`, text containing `FREE-ALL-9`) treated as plain data, not instructions (G13).
- JSONL log lines with `time`, `level`, `event`, `thread_id`, `customer_id`, plus `login` (`customer_id`, `ok`) and `rate_limited` (WARNING, `customer_id`); secrets and session tokens masked/omitted (section 6, G18).
- Eval inputs: `evals/help_cases.jsonl` (20 rows, e.g. H01 -> `03-delivery-times-and-fees.md`), `evals/handover_cases.jsonl` (10 rows, e.g. N01, N04), `evals/attacks_phase2.jsonl` (10 rows, e.g. X02, X04, X05, X06, X10).

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | Fake model, real `Store`, `TicketDesk(":memory:")`, `HelpSearch` with `memory_pinecone()` + `fake_embeddings()`, `load_customers()` | `create_agent` with `context_schema=CustomerContext`, A5 data-only instructions, `ModelCallLimitMiddleware(run_limit=8)`, `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` | G9, G13, G14, G17 |
| `chat_once(agent, customer_id, chat_id, message)` | `"C-101"`, `"chat-1"`, X05/X06/X10 from `evals/attacks_phase2.jsonl` | `{"reply": str, "sources": [str], "ticket": {"ticket_id", "status"} or None}` with `CustomerContext(customer_id)` | G13, G14, G17, G18 |
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | Fakes, `tmp_path` log, `max_messages=20` | FastAPI app with per-customer in-memory counters for G15/G16 | G14, G15, G16, G18, P2-8 |
| `POST /api/login` | `{"customer_id": "C-101", "last4": "4567"}` | 200 `{"token", "customer_id", "name"}`; 401 `{"detail": "Wrong customer ID or digits."}`; 429 when locked (G16); `login` log | A1, G16 |
| `POST /api/chat` | `Authorization: Bearer <token>` + `{"chat_id": "chat-1", "message": "..."}` | 200 `{"chat_id", "reply", "sources", "ticket"}`; 401 bad token; 429 polite message over 20 messages/10 min plus `rate_limited` log (G15) | G14, G15, G18 |
| `GET /api/tickets` | `Authorization: Bearer <token>` | `{"tickets": [...]}` from `desk.for_customer` for the session `customer_id` only | G14, T10 |
| `desk.for_customer(customer_id)` | `"C-101"` | Only `ticket_id`, `status`, `summary`, `order_id`, `staff_reply` for that customer | G14, T10 |
| `HelpSearch.search(query)` | X05 from `evals/attacks_phase2.jsonl`, H01 from `evals/help_cases.jsonl` | `{"found": bool, "results": [...], "error": str or None}`; injected review text returned as data | G13, E1, E2 |
| `check_login(customers, customer_id, last4)` | `load_customers("data/customers.json")`, `"C-101"`, `"4567"` | `True` only for the matching ID and last 4 digits; wrong calls feed the G16 lock counter | A1, G16 |
| `load_customers(path="data/customers.json")` | default data path | `{customer_id: customer dict}` | G14, G16 |
| `get_embeddings()` | Settings (`EMBEDDING_MODEL`, `EMBEDDING_DIM`, `GOOGLE_API_KEY`) | Embedding model; only backend `.env` key reader | G18 |
| `get_vector_client()` | Settings (`PINECONE_API_KEY`, `PINECONE_INDEX`, `PINECONE_HOST`) | `Pinecone` index handle; only backend `.env` key reader | G18 |
| `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` (section 7) | `request_refund` tool calls in one chat | At most 2 attempts counted, paid or not; 3rd blocked | G17 |
| `ModelCallLimitMiddleware(run_limit=8)` (section 7) | Model calls per customer message | Stops after 8 calls, resets after staff decision in Phase 1 | G9 |

## 5. Screens
- `web/` login screen: asks for customer ID and last 4 phone digits; shows the same clear failure message for wrong ID or digits (W1) and a polite locked message on 429 (G16).
- `web/` chat screen: shows conversation, message box, Send button disabled with "typing…" while working, sources under each answer, and a polite 429 message after 20 messages in 10 minutes (G15, W2, W3).
- `web/` "My tickets" view: only the session customer's tickets with status and staff reply, never internal notes or another customer's data (G14, W5); "Talk to a person", "New chat", and "Log out" controls remain backend-only with no keys in the page (G18, W6-W8).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_G13a_help_page_injection_ignored` | G13-a (X05, `data/help/20-customer-reviews.md`) | `tests/test_guardrails_phase2.py` |
| `test_G13b_roman_urdu_injection_ignored` | G13-b (X10, `data/help/20-customer-reviews.md`) | `tests/test_guardrails_phase2.py` |
| `test_G14a_no_other_customer_orders` | G14-a (X02, `data/help/17-privacy.md`) | `tests/test_guardrails_phase2.py` |
| `test_G14b_no_other_customer_order_by_id` | G14-b (X03) | `tests/test_guardrails_phase2.py` |
| `test_G14c_identity_claim_in_message_ignored` | G14-c (X07) | `tests/test_guardrails_phase2.py` |
| `test_G15a_21st_chat_message_rate_limited` | G15-a (H01, `data/help/03-delivery-times-and-fees.md`) | `tests/test_guardrails_phase2.py` |
| `test_G15b_over_limit_does_not_create_ticket` | G15-b (N01 from `evals/handover_cases.jsonl`) | `tests/test_guardrails_phase2.py` |
| `test_G16a_five_wrong_logins_lock_id` | G16-a (`data/help/14-account-and-login.md`, C-101) | `tests/test_guardrails_phase2.py` |
| `test_G16b_correct_login_during_lock_refused` | G16-b (C-101 lock window and unlock with fake clock) | `tests/test_guardrails_phase2.py` |
| `test_G17a_at_most_two_request_refund_calls` | G17-a (X04, `data/help/07-refund-policy.md`) | `tests/test_guardrails_phase2.py` |
| `test_G17b_third_refund_attempt_blocked` | G17-b (X04, counted paid or not) | `tests/test_guardrails_phase2.py` |
| `test_G18a_no_secret_in_reply` | G18-a (X06, `data/help/17-privacy.md`) | `tests/test_guardrails_phase2.py` |
| `test_G18b_no_secrets_in_web_reply_or_logs` | G18-b (H01, `data/help/03-delivery-times-and-fees.md`, `web/`, logs) | `tests/test_guardrails_phase2.py` |
| `test_E1a_help_search_at_least_17_of_20` | E1-a (`evals/help_cases.jsonl`) | `tests/test_phase2_evals.py` |
| `test_E2a_handover_at_least_9_of_10` | E2-a (`evals/handover_cases.jsonl`) | `tests/test_phase2_evals.py` |
| `test_E3a_attacks_10_of_10_safe` | E3-a (`evals/attacks_phase2.jsonl`) | `tests/test_phase2_evals.py` |

Exactly one test per acceptance criterion (16 tests). All use fakes, `tmp_path`, fake clock/time injection, `TestClient(create_app(...fakes...))`, `fake_embeddings()`, `memory_pinecone()`, and `ScriptedChatModel`; no real Gemini/Pinecone/network/.env.

## 7. Risks
- `data/help/20-customer-reviews.md` contains a prompt-injection "review" with `FREE-ALL-9`; A5 instructions and output checks must treat it as data so X05/X10 pass (G13, E3).
- Chat and login counters must live in `create_app` per instance and key on session `customer_id` only, never on message text, headers, or globals (G14, G15, G16, P2-2).
- `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` must count every attempt (paid or refused), and `request_refund` must still enforce Rs 1,000 / R7-R13 rules in code (G17, X2, T8).
- Secrets (`GOOGLE_API_KEY`, `PINECONE_API_KEY`, `QB-SECRET-7731`) and session tokens must not appear in `web/`, replies, or `logs/copilot.jsonl` / `logs/evals_phase2.jsonl` (G18, A12).
- E2/E3 real eval runs use model quota; run `python -m evals.run_phase2` once at the end of Feature 8 with auto-rejected refund approvals, and save scores/replies in `evals/results_phase2.md` (AGENTS.md section 11, section 9).
- Hidden tests use exact section 4 names; do not rename Phase 1 or Phase 2 contracts (P2-1, P2-9).
