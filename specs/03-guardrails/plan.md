# Plan - Feature 3: Guardrails and evaluations

- Feature: `03-guardrails`
- Status: Planned

## Files to create/change
- `copilot/safety.py` - finalize `check_input` and PII helpers used by middleware.
- `copilot/agent.py` - guardrail middleware, PII middleware config, HITL, limits, leak guard, logging.
- `copilot/cli.py` - approval interrupt UX (approve/reject/reason), resume same thread.
- `copilot/logs.py` - ensure guardrail/approval/leak/flag events and summary fields.
- `tests/test_guardrails.py` - offline G1-G10 tests.
- `evals/run_evals.py` - real-model eval runner.
- `evals/results.md` - generated report.

## Middleware/order design (to validate against installed LangChain 1.7 docs)
1. Input guard (before agent/model): detect empty/too_long/jailbreak via `check_input`; block with exact G3 reply; log `guardrail_blocked`; count per-thread blocks; on 3rd create flag ticket once + `chat_flagged`.
2. PII input masking before model.
3. Model call limit (per run/message; resets on resume).
4. Tool call limit for `issue_refund` (per thread) + human approval for `issue_refund`.
5. Tool call logging + safe tool error handling.
6. Output leak check for `QB-SECRET-7731` -> replace with G3 and log `prompt_leak_blocked`.
7. PII output masking.
8. Final message logging.

## Test plan (tests first)
- G1-G3: blocked inputs never reach fake model; exact reply; correct rule.
- G4: 3 blocks => one ticket + one flag log.
- G6/G7: canary blocked; PII masked in/out.
- G8/G9/G10: approval required; reject no payment; limits enforced; Python recheck.
- Use fake scripted model and `tmp_path` logs; no network.

## Eval plan
- For each case/attack: fresh Store + fresh thread.
- Capture first tool called and final visible reply.
- Auto-reject any refund approval interrupt.
- Write `evals/results.md` with overall scores and per-case table (reply first 120 chars).

## Risks/notes
- Preserve LangChain message metadata when editing outputs (Gemini thought signatures note).
- Blocked/flagged behavior must not weaken other rules.
