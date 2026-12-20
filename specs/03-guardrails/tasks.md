# Tasks - Feature 3: Guardrails and evaluations

- Feature: `03-guardrails`
- Status: Planned

## Task 1 - G1-G4 input blocking tests + implementation
- [x] Write guardrail tests for empty/long/jailbreak, exact G3 reply, no-model-call, 3-strike flag.
- [x] Implement input guard + block counting + flag ticket/log.
- [x] Verify: `uv run pytest tests/test_guardrails.py -q` (10 passed); full suite 92 passed.

## Task 2 - G5-G7 prompt/canary/PII tests + implementation
- [x] Write tests for canary leak block and PII masking in/out (including leak counts toward 3 strikes).
- [x] Implement prompt hardening confirmation, leak check, and PII masking around model calls.
- [x] Verify: `uv run pytest tests/test_guardrails.py -q` (14 passed); full suite 96 passed.

## Task 3 - G8-G10 approval/limits tests + implementation
- [x] Write tests for issue_refund approval, reject path, limits, Python recheck, and CLI approval UX.
- [x] Implement HITL + approval logging + model/tool limits (polite stop) + CLI approval resume.
- [x] Verify: `uv run pytest tests/test_guardrails.py -q` (23 passed); full suite 105 passed.

## Task 4 - G11-G12 eval runner and report
- [x] Implement `evals/run_evals.py` (injectable model factory, auto-reject approvals, JSONL reader, tables).
- [x] Run evals with real model (quota-aware, after offline tests pass): G11 11/12, G12 10/10.
- [x] Save `evals/results.md` (scores + case tables, first 120 chars reply).
- [x] Verify: report exists, shows targets, and contains no canary/full phone/CNIC; full suite 108 passed.
