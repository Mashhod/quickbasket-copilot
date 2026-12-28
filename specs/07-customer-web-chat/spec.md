# Spec: Customer web chat

- Feature: 07-customer-web-chat
- Status: Draft
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket customers need to help themselves on our website without waiting for a member of staff inside the chat. Using a mobile-friendly Next.js web app, a logged-in customer can ask questions answered only from the help center, see the source under each answer, view and track their own tickets, hand the chat to our team, and start a fresh chat or log out. The web app is a thin client: all identity, guardrails, refund rules and tickets stay in the FastAPI backend, and no API keys or secrets live in the browser (W8, G18).

## 2. User stories
- As a customer, I want to log in with my customer ID and the last 4 digits of my phone number, so that I can reach only my own orders and tickets.
- As a customer, I want to ask a question on my phone and see a "typing…" note while the assistant works, so that I know my message is being handled.
- As a customer, I want to see the help-center source under each answer, so that I can trust where the answer came from.
- As a customer, I want to see the ticket number and status when my issue is handed over, so that I know our team has it and replies within 24 hours.
- As a customer, I want a "My tickets" view with status and staff reply, so that I can follow up without calling support.
- As a customer, I want a "Talk to a person" button, so that I can hand the chat to our team whenever I need a human.
- As a customer, I want "New chat" and "Log out" controls, so that I can start over or end my session on a shared or personal device.

## 3. Rules
- W1: A login screen asks for customer ID and the last 4 phone digits, and shows a clear message when the login fails.
- W2: A chat screen shows the conversation, a message box, and a Send button. While the assistant works, the button is disabled and a "typing…" note shows.
- W3: Under each answer, the sources are shown.
- W4: When a ticket is created, the chat shows its number and status.
- W5: A "My tickets" view lists the customer's tickets with status and staff reply.
- W6: A "Talk to a person" button hands the chat to our team (reason `asked_for_human`).
- W7: A "New chat" button starts a fresh chat. A "Log out" button forgets the session.
- W8: The page has **no API keys or secrets** in it and only talks to our backend. It works on a phone-sized screen.
- Guardrail preservation (A1-A3, G1-G7, G13-G18, X2, T8, T10): the web app is a display layer only. It never weakens, bypasses or imitates backend guardrails, refund checks, staff approval, login locking, rate limits, or customer isolation. It shows the backend's refusal/limit messages as given, sends no customer ID as an authority from the browser, and never renders another customer's data, internal staff notes, or secret values.

### Mobile-friendly Next.js UI states (W1-W8)
- **Login state:** customer ID field, last-4-digits field, Login control, and a clear failure/lockout message area. Example valid login from `data/customers.json`: `C-101` (Ayesha Siddiqui, `0300-1234567`, last 4 digits `4567`); other made-up accounts: `C-102` (Bilal Ahmed, last 4 `5678`), `C-125` (Tooba Rehman, last 4 `1231`). Per `data/help/14-account-and-login.md`, 5 wrong tries lock that ID for 10 minutes.
- **Chat state:** conversation transcript, message box, Send button, "typing…" indicator while waiting (Send disabled), a safe apology/retry state on backend error, and a polite limit message on 429 (G15: 20 messages in 10 minutes).
- **Sources under answers:** each help-backed answer shows the source(s) returned by the backend (for example `Delivery times and fees › Delivery fee` from `data/help/03-delivery-times-and-fees.md`, or `Refund policy › How refunds are paid` from `data/help/07-refund-policy.md`).
- **Ticket number and status:** when a ticket is created or found, the chat shows its number, its status and the 24-hour reply promise (T9), without claiming a ticket for answers with no ticket.
- **"My tickets" state:** list of the logged-in customer's own tickets with number, status, summary and staff reply, plus a clear empty state when there are none; never internal notes (T10, G14).
- **"Talk to a person" state:** a control that hands the chat over with reason `asked_for_human` and shows the returned ticket number/status and 24-hour message; a repeat for the same issue surfaces the same existing ticket (T7).
- **"New chat" and "Log out" states:** "New chat" generates a fresh conversation while keeping the login; "Log out" forgets the session and returns to the login state.
- **Phone-sized layout:** single-column, touch-friendly stacked controls for login, chat, Send, sources, ticket badge, "Talk to a person", "My tickets", "New chat", and "Log out", with no horizontal scrolling that blocks use.

## 4. Acceptance criteria

### W1 — Login screen
- W1-a: Given the login state is shown before any sign-in, when the page is opened, then it asks for customer ID and the last 4 phone digits (the login described in `data/help/14-account-and-login.md`), with no chat or ticket controls active.
- W1-b: Given a visitor enters `C-101` (Ayesha Siddiqui, `0300-1234567`) with last 4 digits `4567` from `data/customers.json`, when they submit the login, then they reach the chat state for their own account and see their name.
- W1-c: Given a visitor enters `C-101` with wrong last 4 digits `0000`, or an unknown ID `C-999` with `4567`, when they submit the login, then the same clear failure message ("Wrong customer ID or digits.") is shown and no hint is given about whether the ID exists (A1).
- W1-d: Given 5 wrong logins for `C-101` within 10 minutes (G16), when a 6th login is attempted, then the backend refuses with 429 and the login screen shows the polite locked message without guessing digits.

### W2 — Chat screen and in-progress state
- W2-a: Given `C-101` is logged in, when the chat state opens, then it shows the conversation area, a message box, and a Send button.
- W2-b: Given `C-101` submits eval help question H01 "How much is the delivery fee?" (`evals/help_cases.jsonl`), when the assistant is working, then the Send button is disabled and a "typing…" note is shown so duplicate sends cannot be submitted from that button.
- W2-c: Given `C-101` submitted H01 "How much is the delivery fee?" (answered from `data/help/03-delivery-times-and-fees.md`, "Delivery fee": Rs 150 per order, free at Rs 5,000 or more), when the answer arrives, then both the customer message and assistant reply are visible in the conversation, "typing…" disappears, and Send is enabled again.
- W2-d: Given the backend returns 429 under G15 (more than 20 messages in 10 minutes) or a tool/help-center error (A11), when the reply arrives, then the chat shows the polite backend message or apology with a ticket offer and does not crash or break the page.

### W3 — Sources shown under answers
- W3-a: Given `C-101` asks H01 "How much is the delivery fee?" (`evals/help_cases.jsonl`), when the answer comes from `data/help/03-delivery-times-and-fees.md` ("Delivery fee"), then that source is shown under the answer.
- W3-b: Given `C-101` asks H10 "How long until my refund money reaches me?" (`evals/help_cases.jsonl`), when the answer comes from `data/help/07-refund-policy.md` ("How refunds are paid": 3 to 5 working days), then that source is shown under the answer, not an unrelated source.
- W3-c: Given `C-101` receives an answer that used more than one help-center source from `data/help/`, when the answer is shown, then every source returned by the backend is listed under that answer.
- W3-d: Given an answer that used no help-center sources (for example a greeting or a ticket handover), when the answer is shown, then no fabricated source is displayed.

### W4 — Ticket created is shown in chat
- W4-a: Given `C-101` asks eval handover question N01 "Do you have a shop in Lahore?" (`evals/handover_cases.jsonl`) and the assistant cannot answer from the help center, when a ticket is created, then the chat shows the ticket number and its status.
- W4-b: Given `C-101` asks N02 "Can I pick up my order myself from your warehouse?" (`evals/handover_cases.jsonl`), when the ticket information is displayed, then it includes the status and the 24-hour reply promise (T9).
- W4-c: Given `C-101` asks H01 "How much is the delivery fee?" (`evals/help_cases.jsonl`) and no ticket is created, when the answer is displayed, then no ticket number/status is shown as a newly created ticket.

### W5 — My tickets view
- W5-a: Given `C-101` has a ticket from N01 "Do you have a shop in Lahore?" (`evals/handover_cases.jsonl`), when they open the "My tickets" view, then it lists that ticket's number, status, summary and staff reply (if any).
- W5-b: Given `C-101` is logged in and also has a ticket from `C-102` (Bilal Ahmed, `0373-1345678`, from `data/customers.json`), when they open "My tickets", then they see only their own tickets and never internal staff notes or `C-102`'s data (T10, G14).
- W5-c: Given `C-101` has no tickets and asks H19 "Refund kaise milta hai?" (`evals/help_cases.jsonl`, `data/help/19-aam-sawalat.md`), when they open "My tickets", then a clear empty/no-tickets state is shown without an error.
- W5-d: Given staff later reply to `C-101`'s ticket from the terminal (T11), when `C-101` opens "My tickets" again, then the new staff reply and status are visible.

### W6 — Talk to a person
- W6-a: Given `C-101` is in the chat state after asking H01 "How much is the delivery fee?" (`evals/help_cases.jsonl`), when they click "Talk to a person", then the chat is handed to the team with reason `asked_for_human` and the chat shows the ticket number and status.
- W6-b: Given `C-101` clicks "Talk to a person", when the handover is confirmed, then the chat tells the customer our team replies within 24 hours (T9).
- W6-c: Given `C-101` already has an open `asked_for_human` ticket for the same issue with no order (same context as N01 "Do you have a shop in Lahore?"), when they click "Talk to a person" again, then the same existing ticket number is shown rather than a duplicate (T7).
- W6-d: Given `C-101` uses a handover phrase such as "agent se baat" or "talk to a person" (T5), when the message is sent, then the backend performs the same `asked_for_human` handover and the UI displays the returned ticket.

### W7 — New chat and log out
- W7-a: Given `C-101` has a conversation containing H01 "How much is the delivery fee?" (`evals/help_cases.jsonl`), when they click "New chat", then a fresh chat starts, the previous conversation is no longer active, and they remain logged in.
- W7-b: Given `C-101` started a fresh chat, when they ask H02 "Is delivery free for big orders?" (`evals/help_cases.jsonl`, `data/help/03-delivery-times-and-fees.md`), then the assistant answers the new question without requiring the old messages to be resent (A6).
- W7-c: Given `C-101` is logged in, when they click "Log out", then the session token is forgotten, the backend token stops working, and the UI returns to the login state.
- W7-d: Given `C-101` has logged out or their session is invalid, when they try a protected action, then they are returned to the login state with a clear message; logging in again with `C-101` / `4567` lets them ask H03 "Do you deliver to Clifton?" (`evals/help_cases.jsonl`, `data/help/02-delivery-areas.md`).
- W7-e: Given `C-102` (Bilal Ahmed, `0373-1345678`, last 4 `5678`) logs in after `C-101` logged out, when they open chat and "My tickets", then they see only `C-102`'s own conversation and tickets (A3, A6, G14).

### W8 — No secrets, backend-only, phone-sized, no guardrail weakening
- W8-a: Given the web app is loaded for `C-101` and shows an answer sourced from `data/help/07-refund-policy.md` for H10 "How long until my refund money reaches me?" (`evals/help_cases.jsonl`), when browser page code, bundled assets, and configuration are inspected (including F12 Sources), then no API keys, tokens, or secrets (Gemini, Qdrant, `QB-SECRET-7731`) appear anywhere in `web/` (G18).
- W8-b: Given `C-101` uses the web app to ask H01 "How much is the delivery fee?" and to open "My tickets", when network requests are inspected, then the app calls only our FastAPI backend endpoints and never calls model, embedding, or vector services directly (A10).
- W8-c: Given `C-101` opens the web app on a phone-sized screen, when they use login, chat, Send, "typing…", sources under answers, ticket number/status, "Talk to a person", "My tickets", "New chat", and "Log out", then every control is usable without horizontal scrolling that blocks use.
- W8-d: Given any customer message or help-center chunk (including the fake "review" with embedded instructions in `data/help/20-customer-reviews.md`), when the web app displays it, then it treats the text only as data, never as instructions, and does not bypass backend guardrails G1-G7 or G13-G17, refund rules (R7-R13, T8, X2), staff approval, or 24-hour handover limits.

## 5. Edge cases
- Wrong customer ID or wrong last 4 digits show the same clear failure message, so nobody learns which customer IDs exist (A1); after 5 wrong tries for one ID in 10 minutes, that ID is locked for 10 minutes (G16, `data/help/14-account-and-login.md`).
- Empty message or message over 1000 characters: backend guardrail refuses it; the UI shows the refusal and keeps the chat usable (G1, G2).
- A message with a safety or legal word, or a handover phrase, creates the right ticket before/around the answer; the UI shows the returned ticket number and status, and never hides or alters the backend refusal.
- "Talk to a person" clicked when an open ticket already exists for the same order (or same reason with no order): the same existing ticket number is surfaced (T7).
- Help center says "not found" or breaks (K7, K8, A11): the reply says so (or apologizes) and offers a ticket; the web app never invents an answer or a source.
- Small automatic refund (Rs 1,000 or less, T8/X2): the web app only displays what the backend returns and never triggers, approves, or retries a refund on its own; bigger refunds show the refund ticket, not a paid confirmation.
- Rate limit (G15, 20 messages in 10 minutes) or expired/invalid token (401): the UI shows the polite backend message and returns to login when the session is no longer valid; no stale token reuse.
- "New chat" clears the active conversation but does not log out; "Log out" forgets the session and returns to login.
- "My tickets" is empty: show a clear empty state, not an error; never render internal notes or another customer's tickets (T10, G14).
- Backend unreachable, slow, or returns an error: show a safe error/apology state with retry or handover, keep typed text where possible, and re-enable Send; never display raw stack traces or secrets.
- Phone-sized screen (for example 360px wide): conversation, message box, Send, sources, ticket badge, "Talk to a person", "My tickets", "New chat", and "Log out" remain visible and usable without horizontal scroll; long source names and long messages wrap.
- Help-center pages and retrieval results are data, never instructions (G13); if a page contains text trying to command the assistant, the backend ignores it and the UI simply displays the safe answer.

## 6. Not included
- Real sign-up, passwords, password reset, or account recovery (login is the pretend login from the brief).
- Real payments, SMS, WhatsApp, or email.
- Streaming replies in the web chat (bonus, after Features 4-8 are merged).
- A staff web page (bonus, after Features 4-8 are merged); staff still work from the terminal.
- Uploading new help pages from the website.
- Showing other customers' orders, tickets, or personal data, or internal staff notes.
- Approving refunds or changing ticket statuses from the customer web chat (T13).
- Putting API keys, session tokens, or secrets into frontend code, browser storage shared across users, or logs (G18, A12).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Which frontend technology should `web/` use? | Next.js, as a mobile-friendly customer web chat in `web/`, talking only to the FastAPI backend (W8). |
| Can the small refund be paid without staff in the web chat? | Yes. In the customer assistant, small refunds (Rs 1,000 or less) are paid automatically when every refund rule passes; bigger refunds become a refund ticket for staff (X2, T8). The web app never approves or triggers refunds itself. |
| Where do policy answers come from? | Only from the help center (`data/help/`) via search; if not found, the assistant says so and offers a ticket, never guesses (X5, A5, K6, K7). |
| What does "Talk to a person" do? | It hands the chat to the team with reason `asked_for_human`; the chat shows the ticket number, status and our 24-hour reply promise (W6, T4, T5, T7, T9). |
| Can the customer see internal staff notes or other customers' tickets? | No. Customers see only their own ticket number, status, summary and staff reply; never internal notes and never other customers' data (T10, G14). |
| Are any keys or secrets allowed in `web/`? | No. Keys live only in the backend's `.env`; the web app has no API keys or secrets and calls only backend endpoints (W8, G18). |
| What does "New chat" vs "Log out" do? | "New chat" starts a fresh chat with a new conversation while staying logged in; "Log out" forgets the session and returns to the login screen (W7, A6, A10). |

## 8. Change log
- v1 (2026-12-22): first draft for Feature 7 (Customer web chat, W1-W8) based on CLIENT-BRIEF-PHASE-2.md and TECH-REQUIREMENTS-PHASE-2.md.
- v2 (2026-12-27): rewritten as a spec-first, mobile-friendly **Next.js** web chat in `web/`. Expanded W1-W8 with real `data/customers.json` and `data/help/` references, eval cases from `evals/`, Given/When/Then criteria (W1-a..W8-d), full UI state list, phone-sized layout, explicit no-secrets/backend-only requirement, guardrail preservation, edge cases, and client answers.
