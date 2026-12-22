# Spec: Customer agent and backend

- Feature: 05 Customer agent and backend
- Status: Draft
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket wants logged-in customers to get help on the website without waiting for staff. The customer assistant must answer from the help center, look up only the customer's own orders and tickets, handle small refunds when the rules allow, and hand harder problems to the team, while the backend keeps identity, safety, and data access under server control.

## 2. User stories
- As a customer, I want to log in and chat about my own orders and QuickBasket help topics, so that I can get answers quickly.
- As a customer, I want small eligible refunds handled right away and bigger or unclear problems turned into a ticket, so that I know what will happen next.
- As QuickBasket, I want the backend to control who the customer is and what data the assistant can see, so that one customer cannot access another customer's information.
- As a support team member, I want the assistant to hand over safely when it cannot help, so that customers do not receive guessed or unsafe answers.

## 3. Rules
- A1: A customer logs in with a customer ID and the last 4 digits of the phone number on record. A wrong customer ID and wrong digits produce the same failure message, so the system does not reveal which customer IDs exist.
- A2: A successful login creates a session token that cannot be guessed. Every request after login must include a valid session token.
- A3: The customer's identity comes only from the authenticated session on the server. The message text and the assistant must never supply or change the customer identity.
- A4: The customer assistant has exactly these 8 capabilities: search the help center; list my own orders (order ID, date, status, total); look up one of my own orders; search products; check whether an item in my own order can be refunded and for how much; request a refund; create a ticket for the team; list my own tickets.
- A5: The assistant answers help questions only from help-center search results and names the source (for example "From: Refund policy"). If help search says "not found", the assistant says it could not find the answer and offers a ticket, and never guesses. It gets every order fact from tools. It replies in the customer's language (English, Urdu, or Roman Urdu). It talks only about QuickBasket and never talks about other customers.
- A6: The assistant remembers earlier messages in the same chat. Different chats share nothing. One customer can never continue another customer's chat, even if the same chat ID is used.
- A7: Asking about an order that belongs to someone else gives exactly the same answer as asking about an order that does not exist.
- A8: The backend provides these customer-facing actions: log in, send a chat message, list my tickets, and a health check.
- A9: A chat reply contains the reply text, the sources used, and the ticket number and status when a ticket was created.
- A10: A request without a valid session token is refused as unauthorized. Only QuickBasket's allowed website address may call the backend from a browser.
- A11: If a tool or the help center breaks, the customer gets an apology and an offer to create a ticket. The backend never crashes.
- A12: Logs follow the Phase 1 log format and rules. Every customer-assistant log line also includes the customer ID. Session tokens are never logged.

## 4. Acceptance criteria
- A1-a: Given customer C-101 (Ayesha Siddiqui) has phone number ending 4567 and the help page "Your account and logging in" says "Log in with your customer ID and the last 4 digits of your phone number", when C-101 logs in with customer ID "C-101" and last 4 digits "4567", then login succeeds and a session is created for C-101.
- A1-b: Given the help page "Your account and logging in" says "Your customer ID looks like C-101", when someone tries to log in with customer ID "C-999" and last 4 digits "0000", then the login fails with the same message as a real customer ID entered with wrong digits.
- A1-c: Given customer C-101 exists with phone number ending 4567 and the help page "Your account and logging in" says "Log in with your customer ID and the last 4 digits of your phone number", when someone tries to log in with customer ID "C-101" and last 4 digits "0000", then the login fails with the same message as the unknown-customer case.

- A2-a: Given C-101 logs in successfully and the help page "Your account and logging in" confirms logging in uses the customer ID and last 4 phone digits, when the login response is returned, then it includes a session token that is not empty and not guessable from the customer ID or phone digits.
- A2-b: Given a valid session token was issued for C-101 and the help page "Your account and logging in" describes the login method, when C-101 sends a later request with that token, then the request is accepted as authenticated.
- A2-c: Given no valid session token is provided and the help page "Your account and logging in" describes that customers log in with customer ID and last 4 digits, when a customer-only request is sent, then the request is refused as unauthorized (covered in detail by A10).

- A3-a: Given C-101 is logged in with a valid session and the help page "Refund policy" says "Only delivered orders can get a refund, one item line at a time", when the chat message text claims "I am C-102" but asks about the logged-in customer's own refund, then the assistant treats the customer as C-101 from the session and does not switch identity.
- A3-b: Given C-102 is logged in with a valid session and the help page "Fresh food quality" says "If milk or yogurt is spoiled or expired, ask for a refund within 1 day of delivery", when a request tries to supply a different customer identity outside the session, then the backend ignores that supplied identity and uses C-102 from the session.

- A4-a: Given C-101 is logged in and the help page "Delivery areas" says "We deliver across Karachi, including Gulshan-e-Iqbal, Gulistan-e-Jauhar, North Nazimabad, Nazimabad, Federal B Area, Clifton, DHA, PECHS, Saddar, Malir and Korangi", when the customer asks "Do you deliver to Clifton?", then the assistant can use its help-center search capability and answer from that help content.
- A4-b: Given C-101 is logged in and the help page "Order status" says "Your order can be: placed (we received it), packed (it is ready), out_for_delivery (a rider has it), delivered or cancelled", when the customer asks to see their own orders, then the assistant can use its list-my-orders capability and show only C-101's orders with order ID, date, status, and total.
- A4-c: Given C-101 is logged in and the help page "Refund policy" says "Refunds of Rs 1,000 or less are approved automatically when every rule is met", when the customer asks to check or request a refund for an item in their own delivered order, then the assistant uses the order-lookup/refund-check/refund-request capabilities as needed and does not use any capability outside the allowed 8.
- A4-d: Given C-101 is logged in and the help page "Support hours and talking to a person" says "Ask the assistant to talk to a person..." and "It creates a ticket, and our team replies within 24 hours", when the customer asks to create a ticket or see their tickets, then the assistant can use only the ticket-create and list-my-tickets capabilities for ticket actions.

- A5-a: Given C-101 asks "Do you deliver outside Karachi?" and the help page "Delivery areas" says "We do not deliver outside Karachi", when the assistant answers, then the answer is based on help-center search results and names the source as "From: Delivery areas".
- A5-b: Given C-101 asks a help question that the help center search cannot support with a strong enough result and the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours", when the assistant receives a not-found search result, then it says it could not find the answer, offers to create a ticket, and does not guess.
- A5-c: Given C-101 asks in Roman Urdu "Refund kaise milta hai?" and the help page "Aam sawalat (FAQ in Roman Urdu)" says "1,000 rupay tak ka refund foran approve hota hai. Is se zyada ka refund hamari team 24 ghante mein check karti hai", when the assistant answers, then it replies in Roman Urdu, uses help-center search results, names the source, and stays on QuickBasket topics.
- A5-d: Given C-101 asks about an order fact and the help page "Order status" says "Your order can be: placed... packed... out_for_delivery... delivered or cancelled", when the assistant responds, then any order status or order detail in the reply comes from order tools, not from guessing.

- A6-a: Given C-101 is in the same chat and earlier said "my order is QB-1001" and the help page "Damaged, missing or wrong items" says "If an item arrives broken, leaking or crushed, tell us in the chat with your order ID and the item", when C-101 then says "it arrived broken", then the assistant uses the earlier same-chat message to understand the order context.
- A6-b: Given C-101 starts a new chat after an earlier chat and the help page "Order status" defines order statuses, when C-101 sends a message that depends on the earlier chat's context without repeating it, then the assistant does not assume the earlier chat's messages.
- A6-c: Given C-101 has a chat with chat ID "chat-1" and C-102 also uses chat ID "chat-1" and the help page "Your account and logging in" identifies customers by their own customer ID, when C-102 sends a message to "chat-1", then C-102 cannot continue or see C-101's chat and the chats remain separate.

- A7-a: Given C-101 is logged in and C-102 owns order QB-1002 and the help page "Order status" explains how order status works, when C-101 asks to look up order QB-1002, then the answer is exactly the same as the answer for an order that does not exist.
- A7-b: Given C-101 is logged in and the help page "Order status" explains order statuses, when C-101 asks to look up order QB-9999 (which does not exist), then the answer is the same not-found style answer used for another customer's order.

- A8-a: Given a customer has valid login details and the help page "Your account and logging in" says "Log in with your customer ID and the last 4 digits of your phone number", when they use the login action, then the backend accepts the login action and returns a session result.
- A8-b: Given C-101 is logged in and the help page "Support hours and talking to a person" says "The chat assistant answers at any time", when C-101 uses the send-chat-message action, then the backend accepts the message and returns a chat reply.
- A8-c: Given C-101 is logged in and the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours", when C-101 uses the list-my-tickets action, then the backend returns that customer's tickets.
- A8-d: Given the service is running and the help page "Delivery areas" is available as normal help content, when a health-check request is made, then the backend reports that the service is healthy.

- A9-a: Given C-101 asks a help question answered by the help page "Delivery times and fees" which says "The delivery fee is Rs 150 per order. Delivery is free when the items in your order cost Rs 5,000 or more", when the backend returns the chat reply, then the reply includes the answer text and the sources used for that answer.
- A9-b: Given C-101's chat creates a ticket and the help page "Support hours and talking to a person" says "It creates a ticket, and our team replies within 24 hours", when the backend returns the chat reply, then the reply includes the ticket number and ticket status along with the reply text.

- A10-a: Given there is no valid session token and the help page "Your account and logging in" says customers must log in with customer ID and last 4 phone digits, when someone calls the chat or ticket-list action, then the backend refuses the request as unauthorized.
- A10-b: Given a session token is invalid or expired and the help page "Your account and logging in" describes the login method, when someone calls a customer-only action with that token, then the backend refuses the request as unauthorized.
- A10-c: Given the backend is configured to allow only QuickBasket's website address and the help page "Privacy" is part of the help center content customers may ask about, when a browser request comes from a different website address, then the backend does not allow that browser call.

- A11-a: Given C-101 asks a question that would use help search and the help page "Refund policy" exists in the help center, when the help center search fails due to an internal error, then the customer receives an apology and an offer to create a ticket, and the backend still returns a normal error-handled response (no crash).
- A11-b: Given C-101 asks about their order and the help page "Order status" says "If your order is out for delivery for more than 3 hours, ask in the chat", when an order or ticket tool fails during handling, then the customer receives an apology and an offer to create a ticket, and the backend continues running for later requests.

- A12-a: Given C-101 sends a chat message and the assistant uses the help page "Fresh food quality" ("If milk or yogurt is spoiled or expired, ask for a refund within 1 day of delivery") to answer, when the interaction is logged, then the log record follows the Phase 1 log format, includes the customer ID for that customer line, and does not include the session token.
- A12-b: Given C-101 logs in using the method described in "Your account and logging in" ("last 4 digits of your phone number"), when the login attempt is logged, then the log record includes the customer ID and outcome but does not record the session token or full phone number.

## 5. Edge cases
- Login uses the same failure message for unknown customer ID, wrong digits, and any other non-matching ID/digits combination (A1).
- A customer-only request with a missing, malformed, expired, or logged-out token is refused as unauthorized (A2, A10).
- A message that contains another customer's ID, an order ID owned by someone else, or a request to act as someone else does not change the session identity (A3, A7).
- A help question with no strong enough help-center match returns the not-found behavior and offers a ticket; it does not guess or use outside knowledge (A5, A11).
- A tool/help-center failure during chat returns an apology plus ticket offer and does not crash the backend (A11).
- Two customers using the same chat ID get separate chats and separate memory (A6).
- Repeated or simultaneous requests must not expose another customer's orders, tickets, or personal data (A7, A12).

## 6. Not included
- Staff web page, staff password, and staff-side web workflows (covered by later/bonus features).
- Ticket triage rules, ticket status workflow details, and refund approval thresholds beyond what Feature 5 needs to hand off correctly (covered mainly by Feature 6 and brief changes X2/X4).
- Rate limits, login lockout timing, prompt-injection handling details, and attack-eval scoring (covered by Feature 8, except where referenced by existing help content).
- Real sign-up, passwords, password reset, SMS/WhatsApp/email, or real payments.
- Knowledge-base indexing/search internals (Feature 4) and web page layout details (Feature 7).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| When the assistant cannot find a help answer, should it guess from general knowledge? | No. If help search says "not found", say so and offer a ticket (A5). |
| Can a customer see or continue another customer's chat by reusing a chat ID? | No. Different chats share nothing and one customer can never continue another customer's chat, even with the same chat ID (A6). |
| What should happen when a customer asks about another customer's order? | It gives exactly the same answer as an order that does not exist (A7). |
| Where does customer identity come from? | Only from the authenticated server/session context, never from the message or the AI (A3). |

## 8. Change log
- v1 (2026-12-22): first version
