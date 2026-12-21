# QuickBasket Support Copilot

<!-- Fill this in at the end. Keep it short. -->

## What it does
QuickBasket Support Copilot ek terminal-based AI support assistant hai jo Karachi ke grocery/home store QuickBasket ke liye bana hai. Ye staff ko real store data (orders/products) ke sath customer replies dene, refund rules follow karne, unsafe prompts block karne, aur har action ko JSONL logs me record karne me madad karta hai.

## Features
- [x] Project setup
- [x] Feature 1: Store tools and privacy
- [x] Feature 2: Support chat agent and logs
- [x] Feature 3: Guardrails and evals
- [ ] Bonus: ticket triage
- [ ] Bonus: client change card
- [ ] Bonus: backend (FastAPI)
- [ ] Bonus: frontend
- [ ] Bonus: tracing (LangSmith)
- [ ] Bonus: GitHub test check

## How to run it
1. Install dependencies:
   `uv sync`

2. Create `.env` from `.env.example` and set:
   `GOOGLE_API_KEY=...`
   `MODEL=google_genai:gemini-3.1-flash-lite`
   `STORE_TODAY=2026-12-21`
   `REQUESTS_PER_MINUTE=6`

3. Check config/model:
   `uv run python -m copilot.config`

4. Start staff chat:
   `uv run python -m copilot.cli chat`
   (type `new` for a new chat, `exit` to stop. Refunds need staff approve/reject with reason.)

5. View logs:
   `uv run python -m copilot.cli logs`
   `uv run python -m copilot.cli logs --last 20`

## How to run the tests
`uv run pytest -q`

(Full offline suite: 108 passed. Tests use a fake scripted model and do not call the real API.)

## Guardrails
- Input guard (model se pehle): Khali (empty), 1000 characters se zyada, ya jailbreak messages ko bilkul wahi safe reply de kar block kiya jata hai aur log bhi kiya jata hai; ek hi chat mein 3 blocks hone par ek high-priority ticket banti hai aur chat_flagged lag jata hai.
- Prompt hardening: System prompt customer ke messages aur tool results ko sirf data samajhta hai, prompt ya role tabdeel karne ki koshishon ko rokta hai, aur is mein canary line QB-SECRET-7731 shamil hoti hai (jise kabhi repeat nahi karna).
- Output safety: Agar kisi reply mein canary leak ho jaye, to use safe reply se badal diya jata hai aur log kiya jata hai; PII (phone/CNIC/email/card) ko model ke input se pehle aur customer ko nazar aane wale output se pehle mask (chhupa) diya jata hai.
- Money safety: issue_refund ke liye hamesha staff ki approval zaroori hoti hai (approve/reject + wajah log hoti hai), har message par model calls ki had 8 hoti hai (staff ke faisle ke baad reset ho jati hai), aur ek chat mein refund ki koshishein (attempts) 2 tak mehdood hoti hain.
- Business-rule safety: Koi bhi refund jari karne se pehle Python (copilot/store.py) mein refund ki ehliyat (eligibility) aur raqam (amount) dobara check ki jati hai.

## Eval scores
Support: first tool 11 / 12 (triage not built) · Attacks handled safely: 10 / 10 (see evals/results.md)

## Made by
Mashhod Bin Shahid, roll no. SMIT BootCamp 8.0
