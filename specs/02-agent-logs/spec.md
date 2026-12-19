# Spec - Feature 2: Agent and logs

- Feature: `02-agent-logs`
- Status: Planned
- Source rules: `CLIENT-BRIEF.md` (R24-R29, L1-L8), `TECH-REQUIREMENTS.md` sections 4-7

## Goal
Build the staff-facing support copilot: a LangChain 1.x agent that uses the five store tools, keeps per-thread memory, logs every important event safely, and runs in a terminal CLI.

## Scope
In scope:
- `build_agent` with exact 5 tools and policy-grounded prompt.
- Fake-model test harness (`tests/fakes.py`) for offline tests.
- JSONL logging (`log_event`, `summarize_logs`) with PII masking.
- CLI commands for chat and log viewing.
- Config/model loading contract (`get_model`, `store_today`) used by CLI.

Out of scope:
- Full guardrail enforcement/approval/limits beyond what Feature 3 requires (but contract-compatible wiring points are allowed).

## Rules to satisfy
### Agent (R24-R29)
- **R24** Exactly 5 tools: `get_order`, `find_products`, `check_refund`, `issue_refund`, `create_ticket`.
- **R25** Prompt includes `data/policies.md` and behavior rules: use tools for facts, never invent order facts, check refund before promising, reply in customer language (English/Urdu/Roman Urdu), talk only about QuickBasket, create ticket when cannot solve. Include G5 security rule and canary line.
- **R26** Same thread keeps memory; different threads isolated. Staff can start new chat.
- **R27** Terminal chat shows tool steps while running; prints final reply only after checks. `new` starts new thread; `exit` quits.
- **R28** Tool failures do not crash chat; agent apologizes and offers ticket/helpful next step.
- **R29** Model selected from settings; key never in code.

### Logs (L1-L8)
- **L1** One JSON object per line in JSONL log file.
- **L2** Every line has `time` (ISO), `level`, `event`, `thread_id` when chat context exists.
- **L3** Event names/levels: `message_in` INFO, `message_out` INFO, `tool_call` INFO, `approval` INFO, `guardrail_blocked` WARNING, `prompt_leak_blocked` WARNING, `chat_flagged` WARNING, `error` ERROR.
- **L4** PII masked in every logged text (including nested args); never log API key; message text capped at 500 chars (`guardrail_blocked` text 200).
- **L5** Tool logs include `tool`, `args`, `ok`, `ms`.
- **L6** Approval logs include approve/reject/auto decision and reason.
- **L7** `summarize_logs(path)` returns exact keys: `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors` (zeros when missing file).
- **L8** CLI prints summary and last N log lines in readable form.

## Acceptance criteria
- **R24-a** `TOOL_NAMES` equals the exact 5 names in order contract.
- **R24-b** Each tool has clear docstring and calls matching store method.
- **R25-a** System prompt contains policy text and required behavior/security lines.
- **R26-a** Two turns in same thread show memory; different thread does not.
- **R27-a** CLI chat supports `new`/`exit`, shows tool calls, prints final answer.
- **R28-a** Broken tool produces polite recovery response; process continues.
- **L1-L8-a** `log_event` writes masked JSONL with required keys; `summarize_logs` counts required events.

## Edge cases
- Tool raises exception or returns error payload.
- Nested PII inside tool args/results.
- Missing log file.
- Very long message text.

## Non-goals
- Real-model quality tuning beyond required behavior.
- Persistent database/session storage.
