# Tasks - Feature 2: Agent and logs

- Feature: `02-agent-logs`
- Status: Planned

## Task 1 - Fake model + agent tests (tests first)
- [ ] Implement `tests/fakes.py` scripted fake model (records messages, supports bind_tools/tool calls, structured output hook).
- [ ] Write `tests/test_agent.py` for R24-R26,R28 and S7 agent smoke.
- [ ] Verify: tests fail before implementation where expected.

## Task 2 - Log tests + implementation
- [ ] Write `tests/test_logs.py` for L1-L8.
- [ ] Implement `copilot/logs.py`.
- [ ] Verify: `uv run pytest tests/test_logs.py -q`.

## Task 3 - Agent implementation
- [ ] Implement `copilot/agent.py` (`TOOL_NAMES`, `build_agent`, 5 tools, prompt, memory, tool-error handling).
- [ ] Verify: `uv run pytest tests/test_agent.py -q`.

## Task 4 - CLI/config + full offline verification
- [ ] Implement `copilot/cli.py` and finalize `copilot/config.py`.
- [ ] Verify: `uv run pytest -q`.
- [ ] Manual smoke (when key available): `uv run python -m copilot.config`, `uv run python -m copilot.cli chat`.
