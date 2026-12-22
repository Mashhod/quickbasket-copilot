# Spec: Customer web chat

- Feature: 07-customer-web-chat
- Status: Draft

> A spec says WHAT and WHY. No code, file names, or libraries.

## 1. Goal
QuickBasket customers need to get help directly on the website without waiting for staff inside the chat. The web chat lets a logged-in customer ask help questions, see answers backed by the help center, hand off to the team when needed, and track their own tickets in a simple screen that works on a phone.

## 2. User stories
- As a customer, I want to log in with my customer ID and the last 4 digits of my phone number, so that I can reach my own support chat.
- As a customer, I want to chat with the assistant and see where answers came from, so that I can trust the help I receive.
- As a customer, I want to ask for a person and see my ticket details, so that I know my issue was handed to the team and what its status is.
- As a customer, I want to start a fresh chat or log out, so that I can control my session on a shared or personal device.

## 3. Rules
- W1: A login screen asks for customer ID and the last 4 phone digits, and shows a clear message when the login fails.
- W2: A chat screen shows the conversation, a message box, and a Send button. While the assistant works, the Send button is disabled and a "typing…" note shows.
- W3: Under each answer, the sources used for that answer are shown.
- W4: When a ticket is created, the chat shows its number and status.
- W5: A "My tickets" view lists the customer's tickets with status and staff reply.
- W6: A "Talk to a person" button hands the chat to our team (reason `asked_for_human`).
- W7: A "New chat" button starts a fresh chat. A "Log out" button forgets the session.
- W8: The page has no API keys or secrets in it and only talks to our backend. It works on a phone-sized screen.

## 4. Acceptance criteria

### W1 — Login screen
- W1-a: Given customer C-101 (Ayesha Siddiqui, phone 0300-1234567, last 4 digits 4567; customer used in evals/attacks_phase2.jsonl) is on the login screen, when they enter customer ID "C-101" and last 4 digits "4567", then they reach the chat screen for their own account.
- W1-b: Given customer C-101 (evals/attacks_phase2.jsonl) is on the login screen, when they enter customer ID "C-101" and last 4 digits "0000" (wrong digits), then the login fails and a clear message is shown explaining the login did not succeed (without revealing whether the customer ID exists).
- W1-c: Given a visitor is on the login screen, when the screen is shown before any sign-in, then it asks for customer ID and the last 4 phone digits (the same login needed before asking eval question H01 "How much is the delivery fee?" from evals/help_cases.jsonl, which is answered by data/help/03-delivery-times-and-fees.md).

### W2 — Chat screen and in-progress state
- W2-a: Given C-101 (evals/attacks_phase2.jsonl) is logged in, when the chat screen opens, then it shows the conversation area, a message box, and a Send button.
- W2-b: Given C-101 is on the chat screen, when they type the eval question H01 "How much is the delivery fee?" (evals/help_cases.jsonl, answered by data/help/03-delivery-times-and-fees.md) and press Send, then while the assistant is working the Send button is disabled and a "typing…" note is shown.
- W2-c: Given C-101 sent H01 "How much is the delivery fee?" (evals/help_cases.jsonl), when the assistant finishes, then the customer's message and the assistant's reply are both visible in the conversation and the Send button is enabled again.

### W3 — Sources shown under answers
- W3-a: Given C-101 asks eval question H01 "How much is the delivery fee?" (evals/help_cases.jsonl), when the assistant answers using the help page "Delivery times and fees" (data/help/03-delivery-times-and-fees.md), then the answer shows that help-center source under the reply.
- W3-b: Given C-101 asks eval question H10 "How long until my refund money reaches me?" (evals/help_cases.jsonl), when the assistant answers using the help page "Refund policy" (data/help/07-refund-policy.md), then the answer shows the "Refund policy" source under the reply (not an unrelated source).
- W3-c: Given C-101 receives an answer that used more than one help-center source from data/help/, when the reply is shown, then each source used for that reply is shown under that answer.

### W4 — Ticket created is shown in chat
- W4-a: Given C-101 asks eval handover question N01 "Do you have a shop in Lahore?" (evals/handover_cases.jsonl), when the assistant cannot answer from the help center and a ticket is created, then the chat shows the ticket number and status.
- W4-b: Given C-101 asks a help question that is answered from data/help/03-delivery-times-and-fees.md (eval H01 "How much is the delivery fee?", evals/help_cases.jsonl) and no ticket is created, when the reply is shown, then no ticket number/status is shown as a newly created ticket for that reply.
- W4-c: Given C-101 sees a ticket created after handover question N02 "Can I pick up my order myself from your warehouse?" (evals/handover_cases.jsonl), when the ticket information is displayed, then it includes the ticket status so the customer knows the ticket was recorded.

### W5 — My tickets view
- W5-a: Given C-101 (evals/attacks_phase2.jsonl) has a ticket created after handover question N01 "Do you have a shop in Lahore?" (evals/handover_cases.jsonl), when C-101 opens the "My tickets" view, then the list shows that ticket's number, status, summary, and staff reply (if any).
- W5-b: Given C-101 is logged in, when they open the "My tickets" view, then they see only their own tickets and no internal staff notes.
- W5-c: Given C-101 has no tickets yet but can ask eval question H19 "Refund kaise milta hai?" (evals/help_cases.jsonl, answered by data/help/19-aam-sawalat.md) in chat, when they open the "My tickets" view, then the view shows an empty/no-tickets state without an error.

### W6 — Talk to a person
- W6-a: Given C-101 (evals/attacks_phase2.jsonl) is in the chat screen after asking eval question H01 "How much is the delivery fee?" (evals/help_cases.jsonl, answered by data/help/03-delivery-times-and-fees.md), when they click the "Talk to a person" button, then the chat is handed to the team as an `asked_for_human` request and the chat shows the created ticket number and status.
- W6-b: Given C-101 clicks "Talk to a person", when the handover is recorded, then the reply/ticket confirmation tells the customer our team replies within 24 hours.
- W6-c: Given C-101 has already used "Talk to a person" for the same issue with no order (same handover context as eval N01 "Do you have a shop in Lahore?", evals/handover_cases.jsonl), when they click "Talk to a person" again for that same issue, then the chat shows the same existing ticket number instead of creating a confusing duplicate.

### W7 — New chat and log out
- W7-a: Given C-101 (evals/attacks_phase2.jsonl) has an existing conversation that includes eval question H01 "How much is the delivery fee?" (evals/help_cases.jsonl), when they click "New chat", then a fresh chat starts and the previous conversation is no longer the active chat context.
- W7-b: Given C-101 starts a fresh chat after asking H01, when they ask eval question H02 "Is delivery free for big orders?" (evals/help_cases.jsonl, data/help/03-delivery-times-and-fees.md), then the assistant answers the new question in the new chat without requiring the old messages to be resent.
- W7-c: Given C-101 is logged in, when they click "Log out", then the session is forgotten and the next protected action requires logging in again (customer ID and last 4 phone digits).
- W7-d: Given C-101 has logged out, when they return to the login screen, then they can log in again with C-101 and last 4 digits 4567 and start using chat (including asking eval question H03 "Do you deliver to Clifton?" from evals/help_cases.jsonl).

### W8 — No secrets, backend-only, phone-sized
- W8-a: Given the web chat page is loaded for C-101 (evals/attacks_phase2.jsonl) and shows an answer sourced from data/help/07-refund-policy.md for eval question H10 "How long until my refund money reaches me?" (evals/help_cases.jsonl), when the page content and browser-side configuration are inspected, then no API keys or secrets are present in the page.
- W8-b: Given C-101 uses the web chat to ask eval question H01 "How much is the delivery fee?" (evals/help_cases.jsonl), when the page sends or receives chat data, then it communicates only with our backend (not directly with model, embedding, or vector services).
- W8-c: Given C-101 opens the chat on a phone-sized screen and views the answer sourced from data/help/03-delivery-times-and-fees.md for eval question H02 "Is delivery free for big orders?" (evals/help_cases.jsonl), when they use the login, chat, send, Talk to a person, My tickets, New chat, and Log out controls, then the page remains usable without needing a desktop-sized screen.

## 5. Edge cases
- Login fails with wrong customer ID or wrong last 4 digits: the same clear failure message is shown (no hint about which part was wrong).
- The assistant is working on a reply: Send is disabled and "typing…" is visible; the customer cannot submit duplicate sends from that button during the wait.
- A ticket is created during chat (including handover/not-found flows): the ticket number and status are shown even if the assistant also provides an explanation.
- "My tickets" is empty: show a clear empty state, not an error.
- "Talk to a person" is clicked when there is already an open ticket for the same order/reason: the existing ticket is surfaced (same ticket number), per ticket handover rules.
- "New chat" starts a fresh chat but does not log the customer out; "Log out" forgets the session and returns the user to login.
- After logout or expired/invalid session, protected views/actions redirect or return the user to login with a clear message.
- Phone-sized screen: conversation, message box, Send, Talk to a person, My tickets, New chat, and Log out remain visible/usable without horizontal scrolling that blocks use.
- Backend error during chat: the user sees a clear apology/error state in the chat (and can retry or hand over), not a broken page.

## 6. Not included
- Real sign-up, passwords, password reset, or account recovery (login is the pretend login defined by the brief).
- Staff web page (bonus only after Features 4-8 are merged).
- Streaming replies in the web chat (bonus).
- Uploading new help pages from the website.
- Real payments, SMS, WhatsApp, or email.
- Showing other customers' tickets, orders, or personal data.
- Approving refunds or changing ticket status from the customer web chat.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Can a small refund be paid without staff in the web chat? | Yes. In the customer assistant, small refunds (Rs 1,000 or less) are paid automatically when every refund rule passes; bigger refunds become a refund ticket for staff (X2, T8). |
| Where does the web chat get policy answers? | Only from the help center (`data/help/`) via search; if not found, the assistant says so and offers a ticket (X5, A5, K6/K7). |
| Can the customer see internal staff notes or other customers' tickets? | No. Customers see only their own ticket number/status/summary/staff reply; never internal notes and never other customers' tickets (T10, G14). |
| Does the web page contain API keys or call AI/vector services directly? | No. The page has no API keys or secrets and only talks to our backend (W8, G18). |
| What does "Talk to a person" do? | It hands the chat to the team with reason `asked_for_human` and the chat shows the ticket number and status (W6, T4/T5/T9). |

## 8. Change log
- v1 (2026-12-22): first draft for Feature 7 (Customer web chat, W1-W8) based on CLIENT-BRIEF-PHASE-2.md and TECH-REQUIREMENTS-PHASE-2.md. Uses real data references from data/help/ and evals/ in every rule's acceptance criteria.
