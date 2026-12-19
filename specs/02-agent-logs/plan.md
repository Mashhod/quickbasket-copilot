# Plan - Feature 2: Agent and logs

- Feature: `02-agent-logs`
- Status: Planned

## Files to create/change
- `copilot/agent.py` - `TOOL_NAMES`, `build_agent`, prompt builder, tool wrappers.
- `copilot/logs.py` - `log_event`, `summarize_logs`, masking/capping helpers.
- `copilot/cli.py` - `chat`, `logs`, command entrypoint.
- `copilot/config.py` - real env-backed `get_model()` and `store_today()`.
- `tests/fakes.py` - scripted fake chat model compatible with `create_agent`.
- `tests/test_agent.py` - agent behavior tests.
- `tests/test_logs.py` - log schema/masking/summary tests.
- `tests/test_setup.py` - add fake-model-inside-agent smoke (S7).

## Design
- Use `create_agent(model=..., tools=..., system_prompt=..., checkpointer=...)`.
- Default checkpointer: LangGraph in-memory saver when `checkpointer is None`.
- Wrap store calls as tool functions with exact names/signatures/docstrings; return JSON strings.
- Add safe tool error handling so tool exceptions become tool error messages the model can recover from (R28).
- Logging helpers recursively mask strings in dict/list structures before writing.
- CLI manages thread IDs (`uuid`), displays tool-call events from agent stream/updates, prints final reply after run completes.

## Test plan (tests first)
- Fake model scripted to emit tool call then final answer.
- Same-thread vs different-thread memory assertions.
- Tool error recovery assertion.
- Log event JSONL line shape, masking, caps, summary counts.

## Risks/notes
- Keep agent construction compatible with installed LangChain 1.7+ API (inspect docs locally if needed).
- Do not create real model outside config.
- Ensure logs never include secrets/PII.
