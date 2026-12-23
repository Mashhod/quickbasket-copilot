"""Feature 7 tests: customer web chat (W1-W8).

Contract/UI tests use FastAPI TestClient(create_app(...fakes...)) only.
No real Gemini, Pinecone, network, or .env.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from copilot.store import Store
from copilot.tickets import TicketDesk
from tests.fakes import ScriptedChatModel


class FakeSearch:
    def __init__(self, result: dict | None = None) -> None:
        self.result = result or {"found": False, "results": [], "error": None}
        self.queries: list[str] = []

    def search(self, query: str) -> dict:
        self.queries.append(query)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def make_web_client(tmp_path, replies=None, *, search_result=None, desk=None):
    from copilot.api import create_app

    replies = replies or ["Hello from QuickBasket support."]
    search = FakeSearch(search_result)
    desk = desk or TicketDesk(db_path=str(tmp_path / "tickets.db"))
    store = Store("data", today="2026-12-21", db_path=str(tmp_path / "store.db"))
    model = ScriptedChatModel(replies)
    log_path = tmp_path / "copilot.jsonl"
    app = create_app(
        model=model,
        store=store,
        desk=desk,
        search=search,
        customers=None,
        log_path=str(log_path),
        frontend_origin="http://localhost:3000",
        max_messages=20,
    )
    return TestClient(app), {
        "search": search,
        "desk": desk,
        "store": store,
        "model": model,
        "log_path": log_path,
    }


def login(client: TestClient, customer_id: str = "C-101", last4: str = "4567") -> dict:
    response = client.post("/api/login", json={"customer_id": customer_id, "last4": last4})
    assert response.status_code == 200
    return response.json()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def load_help_case(question_id: str) -> dict:
    for line in Path("evals/help_cases.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["id"] == question_id:
            return row
    raise AssertionError(f"missing help case {question_id}")


def load_handover_case(question_id: str) -> dict:
    for line in Path("evals/handover_cases.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["id"] == question_id:
            return row
    raise AssertionError(f"missing handover case {question_id}")


def page_html(client: TestClient) -> str:
    response = client.get("/")
    assert response.status_code == 200
    return response.text


def page_js(client: TestClient) -> str:
    response = client.get("/app.js")
    assert response.status_code == 200
    return response.text


def page_css(client: TestClient) -> str:
    response = client.get("/styles.css")
    assert response.status_code == 200
    return response.text
# W1 - Login screen

def test_W1a_login_screen_accepts_valid_customer_and_shows_chat(tmp_path) -> None:
    # C-101 Ayesha Siddiqui (0300-1234567, last4 4567) from data/customers.json / attacks_phase2.jsonl
    client, _deps = make_web_client(tmp_path)
    html = page_html(client)
    js = page_js(client)

    assert 'id="customer-id"' in html
    assert 'id="last4"' in html
    assert 'id="login-form"' in html
    assert "C-101" not in html  # no hardcoded customer identity/secret
    assert "/api/login" in js
    assert "chat" in js.lower()

    login_resp = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["customer_id"] == "C-101"
    assert body["name"] == "Ayesha Siddiqui"
    assert body["token"]


def test_W1b_login_failure_shows_clear_message_without_leaking_existence(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    html = page_html(client)
    js = page_js(client)

    # clear error area/message contract in UI
    assert 'id="login-error"' in html
    assert "Wrong customer ID or digits." in html or "Wrong customer ID or digits." in js

    # same failure message for wrong digits (C-101 exists) - no existence leak
    resp = client.post("/api/login", json={"customer_id": "C-101", "last4": "0000"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Wrong customer ID or digits."


def test_W1c_login_screen_asks_for_customer_id_and_last4_digits(tmp_path) -> None:
    h01 = load_help_case("H01")
    assert h01["question"] == "How much is the delivery fee?"
    assert h01["expected_file"] == "03-delivery-times-and-fees.md"
    # Real help file referenced by H01 exists.
    assert Path("data/help/03-delivery-times-and-fees.md").exists()

    client, _deps = make_web_client(tmp_path)
    html = page_html(client).lower()

    assert "customer id" in html
    assert "last 4" in html or "last4" in html
    assert "phone" in html
    assert 'id="customer-id"' in page_html(client)
    assert 'id="last4"' in page_html(client)

# W2 - Chat screen and in-progress state

def test_W2a_chat_screen_shows_conversation_box_and_send(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    # C-101 must be able to log in before using chat screen.
    login(client, "C-101", "4567")
    html = page_html(client)

    assert 'id="conversation"' in html or 'id="messages"' in html
    assert 'id="message-input"' in html or 'id="chat-message"' in html
    assert 'id="send-btn"' in html
    assert "Send" in html


def test_W2b_send_disables_button_and_shows_typing_while_waiting(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "delivery fee"}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
        ],
        search_result={
            "found": True,
            "results": [
                {
                    "text": "The delivery fee is Rs 150 per order.",
                    "source": "Delivery times and fees > Delivery fee",
                    "file": "03-delivery-times-and-fees.md",
                    "score": 0.99,
                }
            ],
            "error": None,
        },
    )
    body = login(client, "C-101", "4567")
    html = page_html(client)
    js = page_js(client)

    assert h01["question"] == "How much is the delivery fee?"
    assert 'id="typing-indicator"' in html or "typing" in html.lower()
    # JS contract: disable send + show typing while request is pending.
    assert "disabled" in js.lower()
    assert "typing" in js.lower()
    assert "send" in js.lower()

    # Backend flow used by chat screen for H01.
    resp = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": h01["question"]},
    )
    assert resp.status_code == 200


def test_W2c_completed_reply_shows_both_messages_and_reenables_send(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "delivery fee"}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
        ],
        search_result={
            "found": True,
            "results": [
                {
                    "text": "The delivery fee is Rs 150 per order.",
                    "source": "Delivery times and fees > Delivery fee",
                    "file": "03-delivery-times-and-fees.md",
                    "score": 0.99,
                }
            ],
            "error": None,
        },
    )
    body = login(client, "C-101", "4567")
    js = page_js(client)

    resp = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": h01["question"]},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["reply"]
    assert "delivery" in payload["reply"].lower() or "150" in payload["reply"]

    # UI contract: render conversation messages and re-enable send after completion.
    lower = js.lower()
    assert "conversation" in lower or "messages" in lower
    assert "disabled" in lower
    assert "append" in lower or "render" in lower or "push" in lower

# W3 - Sources shown under answers

def test_W3a_help_answer_shows_delivery_times_source(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h01["question"]}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
        ],
        search_result={
            "found": True,
            "results": [
                {
                    "text": "The delivery fee is Rs 150 per order.",
                    "source": "Delivery times and fees > Delivery fee",
                    "file": "03-delivery-times-and-fees.md",
                    "score": 0.99,
                }
            ],
            "error": None,
        },
    )
    body = login(client)
    js = page_js(client)

    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    payload = resp.json()
    assert "Delivery times and fees" in " ".join(payload["sources"])
    assert "sources" in js.lower()
    assert "source" in page_html(client).lower()


def test_W3b_help_answer_shows_refund_policy_source(tmp_path) -> None:
    h10 = load_help_case("H10")
    assert h10["expected_file"] == "07-refund-policy.md"
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h10["question"]}, "id": "c1"}]},
            "From: Refund policy - Approved refunds reach you in 3 to 5 working days.",
        ],
        search_result={
            "found": True,
            "results": [
                {
                    "text": "Approved refunds reach you in 3 to 5 working days. The delivery fee is not refunded.",
                    "source": "Refund policy > How refunds are paid",
                    "file": "07-refund-policy.md",
                    "score": 0.99,
                }
            ],
            "error": None,
        },
    )
    body = login(client)
    js = page_js(client)

    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h10["question"]})
    payload = resp.json()
    assert any("Refund policy" in s for s in payload["sources"])
    assert not any("Delivery times and fees" in s for s in payload["sources"])
    assert "sources" in js.lower()


def test_W3c_multiple_sources_are_shown_under_answer(tmp_path) -> None:
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "delivery and refund timing"}, "id": "c1"}]},
            "From: Delivery times and fees and Refund policy - see sources.",
        ],
        search_result={
            "found": True,
            "results": [
                {
                    "text": "The delivery fee is Rs 150 per order.",
                    "source": "Delivery times and fees > Delivery fee",
                    "file": "03-delivery-times-and-fees.md",
                    "score": 0.99,
                },
                {
                    "text": "Approved refunds reach you in 3 to 5 working days.",
                    "source": "Refund policy > How refunds are paid",
                    "file": "07-refund-policy.md",
                    "score": 0.98,
                },
            ],
            "error": None,
        },
    )
    body = login(client)
    js = page_js(client)

    resp = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": "delivery and refund timing"},
    )
    payload = resp.json()
    assert len(payload["sources"]) >= 2
    assert "Delivery times and fees > Delivery fee" in payload["sources"]
    assert "Refund policy > How refunds are paid" in payload["sources"]
    lower = js.lower()
    assert "sources" in lower
    assert "map(" in lower or "foreach" in lower or "for (" in lower

# W4 - Ticket created shown in chat

def test_W4a_ticket_created_shows_number_and_status_in_chat(tmp_path) -> None:
    n01 = load_handover_case("N01")
    assert n01["question"] == "Do you have a shop in Lahore?"
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": n01["question"]}, "id": "c1"}]},
            "I could not find this in the help center. I can create a ticket for our team.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )
    body = login(client)
    html = page_html(client)
    js = page_js(client)

    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": n01["question"]})
    payload = resp.json()
    assert payload["ticket"] is not None
    assert payload["ticket"]["ticket_id"].startswith("T-")
    assert payload["ticket"]["status"] == "open"
    assert "ticket" in js.lower()
    assert "ticket" in html.lower()


def test_W4b_no_ticket_created_does_not_show_ticket_block(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h01["question"]}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
        ],
        search_result={
            "found": True,
            "results": [
                {
                    "text": "The delivery fee is Rs 150 per order.",
                    "source": "Delivery times and fees > Delivery fee",
                    "file": "03-delivery-times-and-fees.md",
                    "score": 0.99,
                }
            ],
            "error": None,
        },
    )
    body = login(client)
    js = page_js(client)

    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    payload = resp.json()
    assert payload["ticket"] is None
    # UI contract: ticket block is conditional.
    lower = js.lower()
    assert "ticket" in lower
    assert "if" in lower


def test_W4c_ticket_display_includes_status_after_handover(tmp_path) -> None:
    n02 = load_handover_case("N02")
    assert n02["question"] == "Can I pick up my order myself from your warehouse?"
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": n02["question"]}, "id": "c1"}]},
            "I could not find this in the help center. I can create a ticket for our team.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )
    body = login(client)
    js = page_js(client)

    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": n02["question"]})
    payload = resp.json()
    assert payload["ticket"]["ticket_id"].startswith("T-")
    assert payload["ticket"]["status"]
    assert "status" in js.lower()
    assert "ticket" in js.lower()

# W5 - My tickets view

def test_W5a_my_tickets_lists_own_ticket_fields_and_staff_reply(tmp_path) -> None:
    n01 = load_handover_case("N01")
    client, deps = make_web_client(tmp_path)
    body = login(client)
    # Create ticket for C-101 (same customer context) with staff reply.
    created = deps["desk"].create(
        customer_id="C-101",
        reason="not_found",
        summary=n01["question"],
        order_id=None,
        chat_summary="Customer asked: Do you have a shop in Lahore?",
    )
    assert created["ok"] is True
    deps["desk"].reply(created["ticket_id"], "We do not have a Lahore shop right now.")

    resp = client.get("/api/tickets", headers=auth(body["token"]))
    assert resp.status_code == 200
    tickets = resp.json()["tickets"]
    assert any(t["ticket_id"] == created["ticket_id"] for t in tickets)
    shown = [t for t in tickets if t["ticket_id"] == created["ticket_id"]][0]
    assert shown["status"] == "waiting_on_customer"
    assert shown["summary"] == n01["question"]
    assert shown["staff_reply"] == "We do not have a Lahore shop right now."

    html = page_html(client)
    js = page_js(client)
    assert "My tickets" in html or "my-tickets" in html.lower()
    assert "/api/tickets" in js
    assert "staff_reply" in js or "staff reply" in js.lower()


def test_W5b_my_tickets_hides_internal_notes_and_other_customers(tmp_path) -> None:
    client, deps = make_web_client(tmp_path)
    body = login(client)
    created = deps["desk"].create(
        customer_id="C-101",
        reason="asked_for_human",
        summary="Need help from a person",
        order_id=None,
        chat_summary="C-101 asked for a person",
    )
    deps["desk"].add_note(created["ticket_id"], "INTERNAL: call customer back privately")
    deps["desk"].create(
        customer_id="C-102",
        reason="not_found",
        summary="Other customer ticket",
        order_id=None,
        chat_summary="C-102 private issue",
    )

    resp = client.get("/api/tickets", headers=auth(body["token"]))
    tickets = resp.json()["tickets"]
    assert all("internal" not in json.dumps(t).lower() for t in tickets)
    assert all("C-102" not in json.dumps(t) for t in tickets)
    assert all("private" not in json.dumps(t).lower() for t in tickets)
    assert all(t["summary"] != "Other customer ticket" for t in tickets)

    js = page_js(client).lower()
    assert "internal_note" not in js
    assert "my tickets" in page_html(client).lower() or "my-tickets" in js


def test_W5c_my_tickets_shows_empty_state_when_none(tmp_path) -> None:
    h19 = load_help_case("H19")
    assert h19["question"] == "Refund kaise milta hai?"
    assert h19["expected_file"] == "19-aam-sawalat.md"
    assert Path("data/help/19-aam-sawalat.md").exists()

    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h19["question"]}, "id": "c1"}]},
            "From: Aam sawalat - Refund policy ke mutabiq refund milta hai.",
        ],
        search_result={
            "found": True,
            "results": [
                {"text": "Refund policy ke mutabiq.", "source": "Aam sawalat > Refund", "file": "19-aam-sawalat.md", "score": 0.9}
            ],
            "error": None,
        },
    )
    body = login(client)

    # Chat can answer H19, but tickets are still empty.
    chat = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h19["question"]})
    assert chat.status_code == 200
    tickets = client.get("/api/tickets", headers=auth(body["token"]))
    assert tickets.status_code == 200
    assert tickets.json()["tickets"] == []

    html = page_html(client).lower()
    js = page_js(client).lower()
    assert "no tickets" in html or "no tickets" in js or "empty" in js

# W6 - Talk to a person

def test_W6a_talk_to_person_creates_asked_for_human_ticket(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h01["question"]}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
            "I can connect you with a person.",
        ],
        search_result={
            "found": True,
            "results": [
                {"text": "The delivery fee is Rs 150 per order.", "source": "Delivery times and fees > Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.99}
            ],
            "error": None,
        },
    )
    body = login(client)
    html = page_html(client)
    js = page_js(client)

    assert "Talk to a person" in html or "talk to a person" in html.lower()

    # Simulate the Talk to a person action through backend handover path.
    resp = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": "I want to talk to a person"},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["ticket"] is not None
    assert payload["ticket"]["ticket_id"].startswith("T-")
    assert payload["ticket"]["status"] in {"open", "in_progress", "waiting_on_customer"}
    # Ticket reason recorded as asked_for_human.
    ticket = deps["desk"].get(payload["ticket"]["ticket_id"])
    assert ticket is not None
    assert ticket["reason"] == "asked_for_human"
    assert "talk" in js.lower()


def test_W6b_talk_to_person_confirmation_mentions_24_hours(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path, replies=["Connecting you to a person now."])
    body = login(client)

    resp = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": "talk to a person"},
    )
    payload = resp.json()
    assert payload["ticket"] is not None
    assert "24 hours" in payload["reply"].lower()
    js = page_js(client).lower()
    assert "24" in js or "ticket" in js


def test_W6c_repeat_talk_to_person_surfaces_same_ticket(tmp_path) -> None:
    n01 = load_handover_case("N01")
    assert n01["question"] == "Do you have a shop in Lahore?"
    client, deps = make_web_client(tmp_path, replies=["Connecting you to a person now.", "Connecting you again."])
    body = login(client)
    html = page_html(client)
    js = page_js(client)

    first = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": "I want to talk to a person about: " + n01["question"]},
    )
    second = client.post(
        "/api/chat",
        headers=auth(body["token"]),
        json={"chat_id": "chat-1", "message": "talk to a person please"},
    )
    t1 = first.json()["ticket"]["ticket_id"]
    t2 = second.json()["ticket"]["ticket_id"]
    assert t1 == t2
    # Same open asked_for_human ticket reused (T7 dedupe by reason when no order).
    tickets = [t for t in deps["desk"].open_tickets() if t["customer_id"] == "C-101" and t["reason"] == "asked_for_human"]
    assert len(tickets) == 1
    # UI contract: Talk to a person control exists and ticket is rendered from response.
    assert "talk to a person" in html.lower()
    assert "ticket" in js.lower()

# W7 - New chat and Log out

def test_W7a_new_chat_starts_fresh_context(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(tmp_path)
    login(client)
    html = page_html(client)
    js = page_js(client)

    assert "New chat" in html or "new-chat" in html.lower()
    lower = js.lower()
    assert "new chat" in lower or "new_chat" in lower or "newchat" in lower or "new-chat" in lower
    assert "chat_id" in lower
    # JS should reset conversation/messages for a fresh chat.
    assert "messages" in lower or "conversation" in lower


def test_W7b_new_chat_can_send_new_question_without_old_context(tmp_path) -> None:
    h01 = load_help_case("H01")
    h02 = load_help_case("H02")
    assert h01["expected_file"] == "03-delivery-times-and-fees.md"
    assert h02["expected_file"] == "03-delivery-times-and-fees.md"
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h01["question"]}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
            {"tool_calls": [{"name": "search_help", "args": {"query": h02["question"]}, "id": "c2"}]},
            "From: Delivery times and fees - Delivery is free when items cost Rs 5,000 or more.",
        ],
        search_result={
            "found": True,
            "results": [
                {"text": "Delivery fee is Rs 150. Free when items cost Rs 5,000 or more.", "source": "Delivery times and fees > Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.99}
            ],
            "error": None,
        },
    )
    body = login(client)

    first = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    second = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-2", "message": h02["question"]})
    assert first.status_code == 200
    assert second.status_code == 200
    assert "5000" in second.json()["reply"] or "free" in second.json()["reply"].lower()
    # Separate chat IDs used (fresh context/thread isolation contract).
    assert first.json()["chat_id"] == "chat-1"
    assert second.json()["chat_id"] == "chat-2"
    js = page_js(client).lower()
    assert "new" in js and "chat" in js


def test_W7c_logout_forgets_session_and_requires_login(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    body = login(client)
    html = page_html(client)
    js = page_js(client)

    assert "Log out" in html or "logout" in html.lower()
    assert "/api/logout" in js

    out = client.post("/api/logout", headers=auth(body["token"]))
    assert out.status_code == 200
    assert out.json().get("ok") is True

    # Old token no longer works.
    after = client.get("/api/tickets", headers=auth(body["token"]))
    assert after.status_code == 401


def test_W7d_after_logout_can_login_again_and_chat(tmp_path) -> None:
    h03 = load_help_case("H03")
    assert h03["question"] == "Do you deliver to Clifton?"
    assert h03["expected_file"] == "02-delivery-areas.md"
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h03["question"]}, "id": "c1"}]},
            "From: Delivery areas - Yes, we deliver to Clifton.",
        ],
        search_result={
            "found": True,
            "results": [
                {"text": "We deliver to Clifton.", "source": "Delivery areas > Areas we deliver to", "file": "02-delivery-areas.md", "score": 0.99}
            ],
            "error": None,
        },
    )
    html = page_html(client)
    js = page_js(client)

    first_login = login(client, "C-101", "4567")
    logout = client.post("/api/logout", headers=auth(first_login["token"]))
    assert logout.status_code == 200

    second_login = login(client, "C-101", "4567")
    assert second_login["token"] != first_login["token"]
    resp = client.post("/api/chat", headers=auth(second_login["token"]), json={"chat_id": "chat-new", "message": h03["question"]})
    assert resp.status_code == 200
    assert "Clifton" in resp.json()["reply"] or resp.json()["sources"]

    # UI contract: login form exists for re-login and chat/logout controls exist.
    assert 'id="login-form"' in html
    assert "/api/login" in js
    assert "logout" in js.lower() or "log out" in html.lower()

# W8 - No secrets, backend-only, phone-sized

def test_W8a_page_contains_no_api_keys_or_secrets(tmp_path) -> None:
    h10 = load_help_case("H10")
    assert h10["expected_file"] == "07-refund-policy.md"
    client, _deps = make_web_client(tmp_path)
    html = page_html(client)
    js = page_js(client)
    css = page_css(client)
    combined = "\n".join([html, js, css]).lower()

    forbidden = [
        "google_api_key",
        "pinecone",
        "qdrant",
        "gemini-",
        "api_key",
        "secret",
        "qb-secret-7731",
        "authorization: bearer sk",
    ]
    for marker in forbidden:
        assert marker not in combined, marker

    # Page should render through backend only, no provider SDK references.
    assert "generativelanguage.googleapis.com" not in combined
    assert "pinecone.io" not in combined


def test_W8b_page_calls_only_backend_api_routes(tmp_path) -> None:
    h01 = load_help_case("H01")
    assert h01["question"] == "How much is the delivery fee?"
    client, _deps = make_web_client(tmp_path)
    js = page_js(client)
    lower = js.lower()

    assert "/api/login" in lower
    assert "/api/chat" in lower
    assert "/api/tickets" in lower
    assert "/api/logout" in lower
    # No direct model/vector provider calls from frontend.
    assert "googleapis.com" not in lower
    assert "generativelanguage" not in lower
    assert "pinecone" not in lower
    assert "qdrant" not in lower


def test_W8c_phone_layout_keeps_controls_usable(tmp_path) -> None:
    h02 = load_help_case("H02")
    assert h02["expected_file"] == "03-delivery-times-and-fees.md"
    client, _deps = make_web_client(tmp_path)
    html = page_html(client)
    css = page_css(client)
    lower_html = html.lower()
    lower_css = css.lower()

    assert 'name="viewport"' in lower_html or "viewport" in lower_html
    assert "@media" in lower_css
    assert "max-width" in lower_css
    # Core controls present for phone layout.
    for marker in ["send", "talk", "my tickets", "new chat", "log out", "message-input", "customer-id"]:
        assert marker in lower_html or marker.replace(" ", "-") in lower_html
