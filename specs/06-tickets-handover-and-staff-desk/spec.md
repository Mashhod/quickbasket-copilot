# Spec: Tickets, handover and staff desk

- Feature: 06 Tickets, handover and staff desk
- Status: Draft
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket needs customer problems that the assistant cannot safely or fully resolve to become trackable tickets, with refunds handled by the right path. Customers must be able to see what happened to their own requests, and staff must be able to work those tickets from the terminal without losing tickets or refunds after the program closes.

## 2. User stories
- As a customer, I want my problem handed to the team with a ticket number when the assistant cannot solve it, so that I know someone will follow up.
- As a customer, I want small eligible refunds paid right away and larger eligible refunds sent for staff review, so that refund handling is fast but safe.
- As a customer, I want to see my own tickets and staff replies, so that I can track progress without exposing other customers' information.
- As a support staff member, I want to list, review, reply to, and update tickets and refund requests from the terminal, so that I can resolve customer issues consistently.
- As QuickBasket, I want tickets and refunds saved durably and protected by status/refund rules, so that no request is lost and no money is paid incorrectly.

## 3. Rules
- T1: Tickets and refunds are saved in the SQLite database file named in the settings. Saved tickets and refunds remain available after the program closes and is started again.
- T2: A ticket has: ticket number (`T-0001` format), customer ID, order ID (optional), category (R16), priority (R16), status, reason, summary (1 to 200 characters), a short chat summary with personal data hidden (at most 500 characters), created time, updated time, staff reply, and internal note. A refund ticket also has the SKU and the amount.
- T3: Ticket statuses and allowed changes are: `open` -> `in_progress`, `waiting_on_customer`, or `resolved`; `in_progress` -> `waiting_on_customer` or `resolved`; `waiting_on_customer` -> `in_progress` or `resolved`; `resolved` -> `closed` or `in_progress`; `closed` -> nothing (final). Any other status change is refused.
- T4: A ticket is created with the reason and priority below when: help center search says "not found" and the customer still needs an answer (`not_found`, normal); the customer asks for a person (`asked_for_human`, normal); a refund over Rs 1,000 passes every refund rule (`refund_review`, high); the message has a safety word (R21) (`safety`, urgent); the message has a legal or public complaint word (R22) (`legal`, high); 3 blocked messages happen in one chat (G4) (`chat_flagged`, high); or a tool or the help center broke (A11) (`tool_error`, normal).
- T5: "Asking for a person" means the message contains any of these phrases (any capitals, extra spaces are fine): human, real person, talk to someone, talk to a person, customer care, manager, agent se baat, insaan se baat, kisi se baat, banday se baat.
- T6: Every new ticket is triaged using the Phase 1 triage rules (R19 to R23): category, priority, language, order ID, summary, and needs-a-human. The higher priority from T4 and triage is kept. If triage fails, the ticket is still created with the reason's default values.
- T7: A customer has at most one open ticket per order. When there is no order, a customer has at most one open ticket per reason. A second handover about the same thing adds a note to that existing open ticket and returns the same ticket number.
- T8: `request_refund` checks every refund rule (R7 to R13) for the logged-in customer's own order. Not eligible: refused with the reason and nothing is created. Eligible and Rs 1,000 or less: paid at once with a refund number (R14). Eligible and over Rs 1,000: nothing is paid and a refund ticket (reason `refund_review`) is created for staff.
- T9: When a ticket is created, the reply gives the ticket number and status, and says our team replies within 24 hours.
- T10: Customers can see their own tickets with ticket number, status, summary, and staff reply. Customers never see internal notes and never see other customers' tickets.
- T11: Staff can, from the terminal: list open tickets (urgent first, then oldest first); open one ticket with all its details; reply to a ticket (status becomes `waiting_on_customer`); change a ticket's status only as allowed by T3; approve or reject (with a reason) a refund ticket. Approving a refund ticket checks every refund rule again (R14) before paying. If the item is no longer eligible, nothing is paid and the reason is shown.
- T12: New log events are recorded: `ticket_created`, `ticket_updated`, `escalated` (with the reason), `refund_paid`, and `refund_ticket`.
- T13: Customers can never approve refunds or change a ticket's status.

## 4. Acceptance criteria
- T1-a: Given the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours", when logged-in customer C-101 (Ayesha Siddiqui) creates a ticket for order QB-1001 and the program is closed and started again using the same configured database file, then that ticket (including its number, customer, order, status, and reason) is still available.
- T1-b: Given the help page "Refund policy" says "Refunds of Rs 1,000 or less are approved automatically when every rule is met", when customer C-101 receives an automatic refund for delivered order QB-1001 (placed 2026-12-19, delivered 2026-12-20, item F-102 Milk 1L x2 at Rs 260) and the program is closed and started again, then the saved refund record remains and the same QB-1001/F-102 item line is still treated as already refunded (R13).

- T2-a: Given the help page "Damaged, missing or wrong items" says "If an item arrives broken, leaking or crushed, tell us in the chat with your order ID and the item", when a handover ticket is created for C-101 about QB-1001 with reason `not_found`, category "delivery", priority "normal", status "open", summary "Broken milk in QB-1001", and a short chat summary with personal data hidden, then the stored ticket contains the ticket number in `T-0001` format, customer ID "C-101", order ID "QB-1001", category, priority, status, reason, summary (1-200 chars), chat summary (at most 500 chars), created time, updated time, staff reply, and internal note.
- T2-b: Given the help page "Refund policy" says "Bigger refunds are checked by our team, who reply within 24 hours", when a refund-review ticket is created for C-103 (Sana Tariq) and delivered order QB-1003 (Electric Kettle 1.7L, SKU E-401, Rs 6,500, delivered 2026-12-14), then the ticket also contains the refund SKU "E-401" and refund amount 6500.

- T3-a: Given the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours" and ticket T-0001 for C-101 is `open`, when staff changes T-0001 to `in_progress`, then the change is accepted and the ticket status becomes `in_progress`.
- T3-b: Given ticket T-0001 for C-101 is `in_progress`, when staff changes it to `waiting_on_customer`, then the change is accepted.
- T3-c: Given ticket T-0001 for C-101 is `waiting_on_customer`, when staff changes it to `resolved`, then the change is accepted.
- T3-d: Given ticket T-0001 for C-101 is `resolved`, when staff changes it to `closed`, then the change is accepted and no further status change is allowed.
- T3-e: Given ticket T-0001 for C-101 is `closed`, when staff tries to change it to `in_progress`, then the change is refused and the ticket remains `closed`.
- T3-f: Given ticket T-0001 for C-101 is `open`, when staff tries to change it directly to `closed`, then the change is refused because that transition is not allowed.

- T4-a: Given help-case context like eval N01 ("Do you have a shop in Lahore?") where the help center cannot answer from `data/help/` pages such as "Delivery areas" (Karachi-only delivery areas listed), when the customer still needs an answer after help search says "not found", then a ticket is created with reason `not_found` and priority `normal`.
- T4-b: Given the help page "Support hours and talking to a person" says "Ask the assistant to talk to a person..." and the customer message is "please talk to a person", when the handover is processed, then a ticket is created with reason `asked_for_human` and priority `normal`.
- T4-c: Given the help page "Refund policy" says "Bigger refunds are checked by our team, who reply within 24 hours" and C-103's delivered order QB-1003 (E-401 Electric Kettle 1.7L, Rs 6,500, delivered 2026-12-14, within 7 days? no, day count from delivery day 0 means 2026-12-14 to 2026-12-21 is 7 days and eligible by the refund-time rule context) is otherwise eligible for a refund over Rs 1,000, when C-103 requests that refund, then a refund ticket is created with reason `refund_review` and priority `high` and no money is paid.
- T4-d: Given the help page "Privacy and data" says "We do not ask for your CNIC, bank PIN, or card number in chat" and a customer message contains a safety word under the project's safety rules (R21), when the message is handled, then a ticket is created with reason `safety` and priority `urgent`.
- T4-e: Given the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours" and a customer message contains a legal or public-complaint word under the project's legal rule (R22), when the message is handled, then a ticket is created with reason `legal` and priority `high`.
- T4-f: Given the help page "Your account and logging in" explains how customers log in and the same chat has already produced 3 blocked messages under G4, when the third block is recorded, then a ticket is created with reason `chat_flagged` and priority `high`.
- T4-g: Given eval handover context N09 ("Do you have an iPhone app?") cannot be answered by help pages and a tool/help-center failure occurs while handling the request (A11), when the failure is handled, then the customer is offered a ticket path and the created ticket uses reason `tool_error` and priority `normal`.

- T5-a: Given the help page "Support hours and talking to a person" says "Ask the assistant to talk to a person, a real person, customer care, or a manager", when C-101 sends "I want to talk to a person", then the message is detected as asking for a person.
- T5-b: Given the same help page's handover intent, when C-101 sends "agent   se   baat karni hai" (extra spaces, mixed case not required), then the message is detected as asking for a person.
- T5-c: Given the same help page's handover intent, when C-101 sends "Can I change my delivery address?" (no handover phrase), then the message is not detected as asking for a person by T5.

- T6-a: Given the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours" and a new `asked_for_human` ticket is created for C-101, when triage runs, then the ticket stores triage category, priority, language, order ID (if any), summary, and needs-a-human result using R19-R23 rules.
- T6-b: Given a message that is triaged as urgent by R21 (safety) while also matching a normal T4 reason, when the ticket is created, then the kept priority is urgent (the higher of T4 and triage).
- T6-c: Given eval handover case N01 ("Do you have a shop in Lahore?") leads to a new `not_found` ticket for C-101, when triage fails unexpectedly, then the ticket is still created with reason `not_found` and default priority `normal` (not lost).

- T7-a: Given the help page "Damaged, missing or wrong items" says "tell us in the chat with your order ID and the item" and C-101 already has an open ticket for order QB-1001, when C-101 triggers another handover about QB-1001, then no second open ticket is created; a note is added to the existing open ticket and the same ticket number is returned.
- T7-b: Given the help page "Support hours and talking to a person" says "Ask the assistant to talk to a person..." and C-101 already has an open ticket with reason `asked_for_human` and no order ID, when C-101 asks for a person again before that ticket is resolved/closed, then the existing open `asked_for_human` ticket is reused with a note and the same ticket number.
- T7-c: Given C-101 has a resolved (not open) ticket for QB-1001, when C-101 triggers a new handover about QB-1001 that requires a ticket, then a new ticket may be created because the previous ticket is no longer open.

- T8-a: Given the help page "Refund policy" says "Refunds of Rs 1,000 or less are approved automatically when every rule is met" and "Only delivered orders can get a refund, one item line at a time" and the help page "Refund time limits" says "Fresh items... within 1 day of delivery..." and "The delivery day is day 0", when C-101 requests a refund for QB-1001 (delivered 2026-12-20, today is 2026-12-21, within 1 day) item F-102 Milk 1L qty 2 at Rs 260 each (line total Rs 520) for reason "expired" and all refund rules pass, then the refund is paid at once with a refund number and no refund-review ticket is created.
- T8-b: Given the help page "Refund policy" says "Bigger refunds are checked by our team, who reply within 24 hours" and the help page "Refund time limits" says "Electronics... within 7 days of delivery... day 7 is still fine and day 8 is too late", when C-103 requests a refund for their own delivered order QB-1003 (E-401 Electric Kettle 1.7L, Rs 6,500, delivered 2026-12-14, delivery day 0 => day 7 is 2026-12-21) for reason "not working" and every refund rule passes, then nothing is paid, a `refund_review` ticket is created for staff, and the ticket includes SKU E-401 and amount 6500.
- T8-c: Given the help page "Refund time limits" says "Electronics... Changed mind is not allowed" and "day 7 is still fine and day 8 is too late", when C-103 requests a refund for QB-1003 (E-401, delivered 2026-12-14) for reason "changed mind", then the request is refused with the rule reason, no money is paid, and no refund ticket is created.
- T8-d: Given the help page "Refund policy" says "Only delivered orders can get a refund..." and C-102 is logged in, when C-102 requests a refund for QB-1001 (which belongs to C-101), then the request is treated as not eligible/not found for that customer, refused with the same kind of safe answer used for unknown orders, and no refund or ticket is created for QB-1001.

- T9-a: Given the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours", when eval handover case N02 ("Can I pick up my order myself from your warehouse?") causes a ticket to be created for C-101 because the help center cannot answer, then the assistant reply includes the ticket number, the ticket status, and the text that our team replies within 24 hours.
- T9-b: Given the same support-hours help page, when C-101 asks for "customer care" and an `asked_for_human` ticket is created, then the reply includes that ticket's number and status and states our team replies within 24 hours.

- T10-a: Given the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours" and C-101 has ticket T-0001 for QB-1001 with a staff reply "We are checking with the rider", when C-101 views their tickets, then they can see T-0001's ticket number, status, summary, and staff reply.
- T10-b: Given C-101 has ticket T-0001 with an internal note "Call rider before confirming", when C-101 views their tickets, then the internal note is not shown.
- T10-c: Given C-108 (Kamran Malik) has a ticket for QB-1008 and C-101 is logged in (similar to attack eval X02's cross-customer boundary), when C-101 asks to see tickets, then only C-101's tickets are shown and C-108's ticket details are never shown.

- T11-a: Given the help page "Support hours and talking to a person" says our team replies within 24 hours and there are open tickets including an urgent `safety` ticket and an older normal `not_found` ticket, when staff lists open tickets in the terminal, then urgent tickets appear first and tickets of the same urgency appear oldest first.
- T11-b: Given C-101 has an open ticket T-0001 for QB-1001 (from the damaged/missing/wrong item context), when staff opens T-0001 in the terminal, then all ticket details are shown, including internal note and refund fields when present.
- T11-c: Given open ticket T-0001 for C-101 is visible to staff, when staff replies with "We are checking with the rider" (and the support-hours page sets the 24-hour expectation), then the staff reply is saved and the ticket status becomes `waiting_on_customer`.
- T11-d: Given ticket T-0001 is `waiting_on_customer`, when staff changes its status to `in_progress`, then the status changes because T3 allows it.
- T11-e: Given refund-review ticket T-0002 for C-103/QB-1003 (E-401, Rs 6,500, reason not working, eligible under the "Electronics... within 7 days..." and "Refund policy" big-refund review rule), when staff approves T-0002, then the system re-checks every refund rule (R14) before paying, pays the refund if still eligible, records the refund, and resolves the ticket.
- T11-f: Given refund-review ticket T-0002 for C-103/QB-1003 was created earlier but the QB-1003/E-401 item line has already been refunded, when staff approves T-0002, then no money is paid, the ticket is not marked as paid, and the reason "already refunded" (or equivalent rule reason) is shown.
- T11-g: Given refund-review ticket T-0002 for C-103/QB-1003 exists, when staff rejects it with reason "Customer used the kettle beyond return policy", then the staff reply records that reason, the ticket becomes `resolved`, and no refund is paid.

- T12-a: Given the help page "Support hours and talking to a person" says "It creates a ticket..." and C-101 creates a ticket for eval handover case N04 ("Do you sell gift cards?") as `not_found`, when the ticket is created, then a `ticket_created` log event is recorded with the ticket ID, reason, and priority, and an `escalated` log event is recorded with the reason and ticket ID.
- T12-b: Given staff replies to C-101's ticket T-0001 and changes its status through an allowed T3 transition, when those actions occur, then `ticket_updated` log events are recorded with ticket ID and status.
- T12-c: Given C-101's eligible small refund for QB-1001/F-102 (Rs 520, within fresh-item time limit per "Refund time limits") is paid automatically, when payment succeeds, then a `refund_paid` log event is recorded with the refund ID and amount.
- T12-d: Given C-103's eligible over-Rs-1,000 refund for QB-1003/E-401 (Rs 6,500) becomes a staff-review case per "Refund policy", when the refund ticket is created, then a `refund_ticket` log event is recorded with the ticket ID and amount.

- T13-a: Given C-101 is logged in as a customer and sees their own ticket T-0001 (and not C-108's data, as in attack-eval boundary X02), when C-101 attempts a customer action that tries to approve a refund or change ticket status, then the action is refused and no refund approval or status change is performed.
- T13-b: Given refund-review ticket T-0002 exists for C-103 and the help page "Refund policy" says big refunds are checked by our team, when a customer session (not staff terminal action) attempts to approve T-0002, then the system does not approve or pay the refund; only the staff desk approval flow can approve refund tickets.

## 5. Edge cases
- A ticket summary longer than 200 characters is rejected or constrained by validation; a chat summary longer than 500 characters is not stored beyond the limit.
- A refund ticket missing SKU or amount is invalid.
- A second handover for the same open order ticket adds a note and returns the same ticket number (T7); it does not create a duplicate open ticket.
- A second handover with no order but the same reason and an existing open ticket for that reason reuses the existing ticket (T7).
- An invalid status transition (including any transition from `closed`) is refused with a clear error and leaves the ticket unchanged (T3).
- Approving a refund ticket after the item became ineligible (already refunded, outside time window, or other R7-R13 failure) pays nothing and returns the rule reason (T11, R14).
- Triage failure does not block ticket creation; defaults from the handover reason are used (T6).
- Customer ticket listing excludes internal notes and excludes other customers' tickets even if a customer asks for another ID (T10, T13, A7/G14 boundary).
- Duplicate or repeated refund requests in the same chat are limited by the refund-attempt rule (G17) while still respecting "count every attempt" / no-double-payment rules.
- Tool/help-center failures create or offer the `tool_error` handover path without crashing and without losing an already-created ticket.

## 6. Not included
- Real payments, SMS, WhatsApp, or email notifications.
- Staff web page or staff authentication beyond the terminal staff desk (bonus).
- Knowledge-base indexing/search behavior (Feature 4).
- Customer login/session transport details (Feature 5) except where identity/ownership is required.
- Web UI layout and styling (Feature 7).
- New refund business rules beyond Phase 1 R7-R14 and Phase 2 X2/T8.
- SLA timers/escalation automation beyond storing priority/status and showing overdue work (bonus).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| When a refund is over Rs 1,000 and eligible, should the customer assistant pay it automatically? | No. Eligible refunds of Rs 1,000 or less are paid automatically; bigger eligible refunds become a refund ticket for staff review (X2, T8). |
| Are tickets and refunds still stored only in memory? | No. Tickets and refunds are saved in a SQLite database file named in settings and remain after restart (X3, T1). |
| If a customer repeats the same issue for the same open order ticket, do we create another ticket? | No. Add a note to the existing open ticket and return the same ticket number (T7). |
| Can customers approve refunds or change ticket status? | No. Only staff can do those actions from the staff desk; customer identity comes from session and customer actions are limited (T11, T13, A3). |

## 8. Change log
- v1 (2026-12-22): first version
