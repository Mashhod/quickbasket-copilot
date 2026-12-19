# Tasks - Feature 2: Agent and logs

- Feature: `02-agent-logs`
- Status: In progress

## Task 1 - Fake model + agent tests (tests first)
- [x] Implement `tests/fakes.py` scripted fake model (bind_tools/create_agent compatible).
- [x] Write `tests/test_agent.py` for R24-R26,R28 and S7 agent smoke.
- [x] Verify tests failed before implementation, then pass.
- [x] Commit (`55fa27f`).

## Task 2 - Log tests + implementation
- [x] Write `tests/test_logs.py` for L1-L8.
- [x] Implement `copilot/logs.py`.
- [x] Verify: `uv run pytest tests/test_logs.py -q` (8 passed).
- [x] Commit (`89814f7`, `eadc92e`).

## Task 3 - Agent implementation
- [x] Implement `copilot/agent.py` (`TOOL_NAMES`, `build_agent`, 5 tools, prompt, memory, tool-error handling).
- [x] Verify: `uv run pytest tests/test_agent.py -q` (6 passed).
- [x] Commit (`4189ec7`).

## Task 4 - CLI/config + full offline verification
- [x] Implement `copilot/cli.py` (chat/logs/triage placeholder).
- [x] Fix `store_today()` default to the project date 2026-12-21.
- [x] Verify: `uv run pytest -q` all passes (82 passed).
- [x] CLI `logs` and `logs --last 5` run.
- [ ] Commit.

## Deferred to Feature 3
- G1-G10 guardrails (input block, canary, PII middleware, HITL approval, limits).
- Real model/config smoke requires API key (not run offline).
