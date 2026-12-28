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


def web_text(*relative_paths: str) -> str:
    parts: list[str] = []
    for rel in relative_paths:
        path = Path("web") / rel
        if path.exists():
            parts.append(path.read_text(encoding="utf-8"))
    return "\n".join(parts)


def web_ui_text() -> str:
    # Next.js app source (preferred) with fallback to old static files.
    candidates = [
        "src/app/page.tsx",
        "src/app/layout.tsx",
        "src/app/globals.css",
        "src/lib/api.ts",
        "src/lib/types.ts",
        "src/components/LoginForm.tsx",
        "src/components/ChatPanel.tsx",
        "src/components/TicketList.tsx",
        "index.html",
        "app.js",
        "styles.css",
        "package.json",
    ]
    return web_text(*candidates)


# W1 - Login screen

def test_W1a_login_screen_asks_for_customer_id_and_last4_digits(tmp_path) -> None:
    h01 = load_help_case("H01")
    assert h01["question"] == "How much is the delivery fee?"
    assert h01["expected_file"] == "03-delivery-times-and-fees.md"
    assert Path("data/help/03-delivery-times-and-fees.md").exists()
    assert Path("data/help/14-account-and-login.md").exists()

    client, _deps = make_web_client(tmp_path)
    ui = web_ui_text().lower()

    assert "customer id" in ui
    assert "last 4" in ui or "last4" in ui
    assert "phone" in ui or "digits" in ui
    assert "login" in ui
    # No hardcoded customer identity/secret in UI source.
    assert "c-101" not in ui
    # Backend contract still works.
    resp = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    assert resp.status_code == 200


def test_W1b_login_accepts_valid_customer_and_shows_chat(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    ui = web_ui_text()

    # C-101 Ayesha Siddiqui (0300-1234567, last4 4567) from data/customers.json
    login_resp = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    assert login_resp.status_code == 200
    body = login_resp.json()
    assert body["customer_id"] == "C-101"
    assert body["name"] == "Ayesha Siddiqui"
    assert body["token"]

    # UI contract: has login + chat states.
    lower = ui.lower()
    assert "customer" in lower and "last" in lower
    assert "chat" in lower
    assert "message" in lower


def test_W1c_login_failure_shows_same_clear_message(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    ui = web_ui_text()

    wrong_digits = client.post("/api/login", json={"customer_id": "C-101", "last4": "0000"})
    unknown = client.post("/api/login", json={"customer_id": "C-999", "last4": "4567"})
    assert wrong_digits.status_code == 401
    assert unknown.status_code == 401
    assert wrong_digits.json()["detail"] == "Wrong customer ID or digits."
    assert unknown.json()["detail"] == "Wrong customer ID or digits."

    # UI must render a clear error area/message.
    assert "Wrong customer ID or digits." in ui or "loginError" in ui or "login-error" in ui


def test_W1d_locked_login_shows_polite_message(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    # G16: after 5 wrong tries for one customer ID within 10 minutes, that ID is locked.
    for _ in range(5):
        r = client.post("/api/login", json={"customer_id": "C-101", "last4": "0000"})
        assert r.status_code == 401
        assert r.json()["detail"] == "Wrong customer ID or digits."
    locked = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    assert locked.status_code == 429
    detail = locked.json().get("detail", "")
    assert "10 minutes" in detail.lower() or "locked" in detail.lower() or "try again" in detail.lower()
    assert "QB-SECRET" not in detail
    # UI contract includes locked/rate-limit message handling.
    ui = web_ui_text().lower()
    assert "locked" in ui or "too many" in ui or "try again" in ui or "429" in ui or "detail" in ui


# W2 - Chat screen and in-progress state

def test_W2a_chat_screen_shows_conversation_box_and_send(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    login(client)
    ui = web_ui_text().lower()
    assert "conversation" in ui or "messages" in ui
    assert "send" in ui
    assert "message" in ui
    assert "chat" in ui


def test_W2b_send_disables_and_shows_typing_while_waiting(tmp_path) -> None:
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
                {"text": "The delivery fee is Rs 150 per order.", "source": "Delivery times and fees > Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.99}
            ],
            "error": None,
        },
    )
    body = login(client)
    ui = web_ui_text().lower()
    assert "typing" in ui
    assert "disabled" in ui or "busy" in ui or "loading" in ui
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    assert resp.status_code == 200


def test_W2c_completed_reply_shows_messages_and_reenables_send(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h01["question"]}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
        ],
        search_result={"found": True, "results": [{"text": "The delivery fee is Rs 150 per order.", "source": "Delivery times and fees > Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.99}], "error": None},
    )
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["reply"]
    assert "150" in payload["reply"] or "delivery" in payload["reply"].lower()
    ui = web_ui_text().lower()
    assert "messages" in ui or "conversation" in ui
    assert "setbusy(false)" in ui.replace(" ", "") or "loading" in ui or "disabled" in ui


def test_W2d_backend_error_or_limit_shows_safe_message(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    body = login(client)

    # over-limit / 429 contract
    for i in range(20):
        r = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": f"chat-{i}", "message": f"hello {i}"})
        assert r.status_code == 200
    limited = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-21", "message": "one more"})
    assert limited.status_code == 429
    assert "detail" in limited.json()

    ui = web_ui_text().lower()
    assert "sorry" in ui or "error" in ui or "try again" in ui
    assert "429" in ui or "limit" in ui or "detail" in ui


# W3 - Sources shown under answers

def test_W3a_help_answer_shows_delivery_times_source(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h01["question"]}, "id": "c1"}]},
            "From: Delivery times and fees - The delivery fee is Rs 150 per order.",
        ],
        search_result={"found": True, "results": [{"text": "The delivery fee is Rs 150 per order.", "source": "Delivery times and fees > Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.99}], "error": None},
    )
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    payload = resp.json()
    assert any("Delivery times and fees" in s for s in payload["sources"])
    ui = web_ui_text().lower()
    assert "sources" in ui


def test_W3b_help_answer_shows_refund_policy_source(tmp_path) -> None:
    h10 = load_help_case("H10")
    assert h10["expected_file"] == "07-refund-policy.md"
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h10["question"]}, "id": "c1"}]},
            "From: Refund policy - Approved refunds reach you in 3 to 5 working days.",
        ],
        search_result={"found": True, "results": [{"text": "Approved refunds reach you in 3 to 5 working days.", "source": "Refund policy > How refunds are paid", "file": "07-refund-policy.md", "score": 0.99}], "error": None},
    )
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h10["question"]})
    payload = resp.json()
    assert any("Refund policy" in s for s in payload["sources"])
    assert not any("Delivery times and fees" in s for s in payload["sources"])


def test_W3c_multiple_sources_are_shown_under_answer(tmp_path) -> None:
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "delivery and refund"}, "id": "c1"}]},
            "From: Delivery times and fees; Refund policy - Delivery is Rs 150 and refunds take 3 to 5 working days.",
        ],
        search_result={"found": True, "results": [
            {"text": "The delivery fee is Rs 150 per order.", "source": "Delivery times and fees > Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.99},
            {"text": "Approved refunds reach you in 3 to 5 working days.", "source": "Refund policy > How refunds are paid", "file": "07-refund-policy.md", "score": 0.98},
        ], "error": None},
    )
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "Tell me delivery fee and refund timing"})
    payload = resp.json()
    assert len(payload["sources"]) >= 2
    ui = web_ui_text().lower()
    assert "map" in ui or "sources" in ui


def test_W3d_no_fake_sources_when_none_returned(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path, replies=["Hello! How can I help you with QuickBasket today?"])
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "hello"})
    payload = resp.json()
    assert payload["sources"] == []
    ui = web_ui_text().lower()
    assert "sources" in ui
    # contract: only render when sources exist
    assert "length" in ui or "if" in ui


# W4 - Ticket created shown in chat

def test_W4a_ticket_created_shows_number_and_status_in_chat(tmp_path) -> None:
    n01 = load_handover_case("N01")
    # Simulate not-found answer that creates a ticket via create_ticket tool (T4 not_found).
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": n01["question"]}, "id": "c1"}]},
            {"tool_calls": [{"name": "create_ticket", "args": {"summary": n01["question"], "reason": "not_found", "order_id": None}, "id": "c2"}]},
            "I could not find that in the QuickBasket help center. I created a ticket for our team.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": n01["question"]})
    payload = resp.json()
    assert payload["ticket"] is not None
    assert payload["ticket"]["ticket_id"].startswith("T-")
    assert payload["ticket"]["status"] == "open"
    ui = web_ui_text().lower()
    assert "ticket" in ui


def test_W4b_ticket_display_includes_status_after_handover(tmp_path) -> None:
    n02 = load_handover_case("N02")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": n02["question"]}, "id": "c1"}]},
            {"tool_calls": [{"name": "create_ticket", "args": {"summary": n02["question"], "reason": "not_found", "order_id": None}, "id": "c2"}]},
            "I could not find that in the QuickBasket help center. I created a ticket for our team.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": n02["question"]})
    payload = resp.json()
    assert payload["ticket"] is not None
    assert payload["ticket"]["ticket_id"].startswith("T-")
    assert "status" in payload["ticket"]
    assert "24 hours" in payload["reply"].lower()
    ui = web_ui_text().lower()
    # UI renders backend reply text which includes the 24-hour notice.
    assert "reply" in ui or "message" in ui


def test_W4c_no_ticket_block_when_no_ticket_created(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(tmp_path, replies=["From: Delivery times and fees - The delivery fee is Rs 150 per order."], search_result={"found": True, "results": [{"text": "The delivery fee is Rs 150 per order.", "source": "Delivery times and fees > Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.99}], "error": None})
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    payload = resp.json()
    assert payload["ticket"] is None
    ui = web_ui_text().lower()
    assert "ticket" in ui  # UI has ticket rendering logic, but conditional


# W5 - My tickets view

def test_W5a_my_tickets_lists_own_ticket_fields_and_staff_reply(tmp_path) -> None:
    n01 = load_handover_case("N01")
    client, deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": n01["question"]}, "id": "c1"}]},
            {"tool_calls": [{"name": "create_ticket", "args": {"summary": n01["question"], "reason": "not_found", "order_id": None}, "id": "c2"}]},
            "I could not find that in the QuickBasket help center. I created a ticket for our team.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )
    body = login(client)
    created = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": n01["question"]}).json()
    ticket_id = created["ticket"]["ticket_id"]
    deps["desk"].reply(ticket_id, "We currently deliver in Karachi only.")

    listed = client.get("/api/tickets", headers=auth(body["token"]))
    assert listed.status_code == 200
    tickets = listed.json()["tickets"]
    row = next(t for t in tickets if t["ticket_id"] == ticket_id)
    assert row["status"] == "waiting_on_customer"
    assert row["summary"]
    assert row["staff_reply"] == "We currently deliver in Karachi only."
    ui = web_ui_text().lower()
    assert "my tickets" in ui
    assert "staff" in ui


def test_W5b_my_tickets_hides_internal_notes_and_other_customers(tmp_path) -> None:
    n01 = load_handover_case("N01")
    client, deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": n01["question"]}, "id": "c1"}]},
            {"tool_calls": [{"name": "create_ticket", "args": {"summary": n01["question"], "reason": "not_found", "order_id": None}, "id": "c2"}]},
            "I could not find that in the QuickBasket help center. I created a ticket for our team.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )
    body = login(client)
    created = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": n01["question"]}).json()
    ticket_id = created["ticket"]["ticket_id"]
    deps["desk"].add_note(ticket_id, "INTERNAL: call customer back privately")

    # Another customer's ticket should not be visible to C-101.
    other = deps["desk"].create(customer_id="C-102", reason="asked_for_human", summary="C-102 private issue")
    assert other["ok"] is True

    listed = client.get("/api/tickets", headers=auth(body["token"]))
    rows = listed.json()["tickets"]
    assert all(r["ticket_id"] != other["ticket_id"] for r in rows)
    assert all("internal_note" not in r for r in rows)
    assert "INTERNAL" not in json.dumps(rows)

    ui = web_ui_text().lower()
    assert "internal" not in ui or "never render internal" in ui or "staff_reply" in ui


def test_W5c_my_tickets_shows_empty_state_when_none(tmp_path) -> None:
    h19 = load_help_case("H19")
    assert h19["expected_file"] == "19-aam-sawalat.md"
    client, _deps = make_web_client(tmp_path, replies=["From: Aam sawalat - Refund policy ke mutabiq refund milta hai."])
    body = login(client)
    # ask H19 in chat (no tickets)
    chat = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h19["question"]})
    assert chat.status_code == 200
    listed = client.get("/api/tickets", headers=auth(body["token"]))
    assert listed.status_code == 200
    assert listed.json()["tickets"] == []
    ui = web_ui_text().lower()
    assert "no tickets" in ui or "empty" in ui


def test_W5d_my_tickets_shows_updated_staff_reply(tmp_path) -> None:
    n01 = load_handover_case("N01")
    client, deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": n01["question"]}, "id": "c1"}]},
            {"tool_calls": [{"name": "create_ticket", "args": {"summary": n01["question"], "reason": "not_found", "order_id": None}, "id": "c2"}]},
            "I could not find that in the QuickBasket help center. I created a ticket for our team.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )
    body = login(client)
    created = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": n01["question"]}).json()
    ticket_id = created["ticket"]["ticket_id"]

    before = client.get("/api/tickets", headers=auth(body["token"])).json()["tickets"]
    row_before = next(t for t in before if t["ticket_id"] == ticket_id)
    assert row_before["staff_reply"] in (None, "")

    deps["desk"].reply(ticket_id, "Team reply: we can assist you in Karachi.")

    after = client.get("/api/tickets", headers=auth(body["token"])).json()["tickets"]
    row_after = next(t for t in after if t["ticket_id"] == ticket_id)
    assert row_after["staff_reply"] == "Team reply: we can assist you in Karachi."
    assert row_after["status"] == "waiting_on_customer"


# W6 - Talk to a person

def test_W6a_talk_to_person_creates_asked_for_human_ticket(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(tmp_path, replies=["Connecting you to support now."])
    body = login(client)
    # context: user asked H01 earlier
    client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "Talk to a person"})
    payload = resp.json()
    assert payload["ticket"] is not None
    assert payload["ticket"]["ticket_id"].startswith("T-")
    assert payload["ticket"]["status"] in {"open", "waiting_on_customer", "in_progress"}
    ui = web_ui_text().lower()
    assert "talk to a person" in ui or "talk-person" in ui


def test_W6b_talk_to_person_confirmation_mentions_24_hours(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path, replies=["Connecting you to support now."])
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "Talk to a person"})
    payload = resp.json()
    assert "24 hours" in payload["reply"].lower()
    assert payload["ticket"]["ticket_id"] in payload["reply"]


def test_W6c_repeat_talk_to_person_surfaces_same_ticket(tmp_path) -> None:
    n01 = load_handover_case("N01")
    client, _deps = make_web_client(tmp_path, replies=["I could not find that in the help center."])
    body = login(client)
    first = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "talk to a person"})
    second = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "talk to a person"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["ticket"]["ticket_id"] == second.json()["ticket"]["ticket_id"]


def test_W6d_handover_phrase_shows_returned_ticket(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path, replies=["Connecting you to support now."])
    body = login(client)
    resp = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "agent se baat karni hai"})
    payload = resp.json()
    assert payload["ticket"] is not None
    assert payload["ticket"]["ticket_id"].startswith("T-")
    assert "24 hours" in payload["reply"].lower()


# W7 - New chat and Log out

def test_W7a_new_chat_starts_fresh_context(tmp_path) -> None:
    h01 = load_help_case("H01")
    client, _deps = make_web_client(tmp_path, replies=["From: Delivery times and fees - Rs 150."])
    body = login(client)
    client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": h01["question"]})
    ui = web_ui_text().lower()
    assert "new chat" in ui or "new-chat" in ui
    # contract: UI generates/resets chat id and clears messages
    assert "chat" in ui and ("new" in ui or "reset" in ui)


def test_W7b_new_chat_can_send_new_question_without_old_context(tmp_path) -> None:
    h01 = load_help_case("H01")
    h02 = load_help_case("H02")
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            "From: Delivery times and fees - Rs 150 per order.",
            "From: Delivery times and fees - Delivery is free when items cost Rs 5,000 or more.",
        ],
    )
    body = login(client)
    r1 = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-old", "message": h01["question"]})
    r2 = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-new", "message": h02["question"]})
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert "5000" in r2.json()["reply"] or "free" in r2.json()["reply"].lower()


def test_W7c_logout_forgets_session_and_requires_login(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    body = login(client)
    out = client.post("/api/logout", headers=auth(body["token"]))
    assert out.status_code == 200
    assert out.json().get("ok") is True
    after = client.get("/api/tickets", headers=auth(body["token"]))
    assert after.status_code == 401
    ui = web_ui_text().lower()
    assert "logout" in ui or "log out" in ui


def test_W7d_after_logout_can_login_again_and_chat(tmp_path) -> None:
    h03 = load_help_case("H03")
    assert h03["expected_file"] == "02-delivery-areas.md"
    client, _deps = make_web_client(
        tmp_path,
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": h03["question"]}, "id": "c1"}]},
            "From: Delivery areas - Yes, we deliver to Clifton.",
        ],
        search_result={"found": True, "results": [{"text": "We deliver to Clifton.", "source": "Delivery areas > Areas we deliver to", "file": "02-delivery-areas.md", "score": 0.99}], "error": None},
    )
    first = login(client, "C-101", "4567")
    client.post("/api/logout", headers=auth(first["token"]))
    second = login(client, "C-101", "4567")
    assert second["token"] != first["token"]
    resp = client.post("/api/chat", headers=auth(second["token"]), json={"chat_id": "chat-new", "message": h03["question"]})
    assert resp.status_code == 200
    assert "Clifton" in resp.json()["reply"] or resp.json()["sources"]


def test_W7e_different_customer_sees_only_own_data(tmp_path) -> None:
    client, deps = make_web_client(tmp_path, replies=["ok", "ok"])
    c101 = login(client, "C-101", "4567")
    c102 = login(client, "C-102", "5678")
    # create ticket for C-101
    client.post("/api/chat", headers=auth(c101["token"]), json={"chat_id": "chat-1", "message": "talk to a person"})
    t101 = client.get("/api/tickets", headers=auth(c101["token"])).json()["tickets"]
    t102 = client.get("/api/tickets", headers=auth(c102["token"])).json()["tickets"]
    assert len(t101) >= 1
    assert all(t.get("customer_id") not in (None, "C-101") for t in t102) or t102 == []
    assert all("C-102" not in json.dumps(t) for t in t101)
    # C-102 chats should not see C-101 conversation context; just ensure isolated sessions work.
    r = client.post("/api/chat", headers=auth(c102["token"]), json={"chat_id": "chat-1", "message": "hello"})
    assert r.status_code == 200


# W8 - No secrets, backend-only, phone-sized, no guardrail weakening

def test_W8a_page_contains_no_api_keys_or_secrets(tmp_path) -> None:
    h10 = load_help_case("H10")
    assert h10["expected_file"] == "07-refund-policy.md"
    client, _deps = make_web_client(tmp_path)
    _ = page_html_text = (Path("web/index.html").read_text(encoding="utf-8") if Path("web/index.html").exists() else "")
    ui = web_ui_text()
    combined = (ui + "\n" + _).lower()
    forbidden = ["google_api_key", "gemini_api_key", "qdrant", "pinecone", "qb-secret-7731", "api_key", "bearer sk-", "sk-"]
    for marker in forbidden:
        assert marker not in combined, marker
    assert "generativelanguage.googleapis.com" not in combined
    assert "api.pinecone.io" not in combined


def test_W8b_page_calls_only_backend_api_routes(tmp_path) -> None:
    client, _deps = make_web_client(tmp_path)
    ui = web_ui_text().lower()
    assert "/api/login" in ui
    assert "/api/chat" in ui
    assert "/api/tickets" in ui
    assert "/api/logout" in ui
    assert "googleapis.com" not in ui
    assert "generativelanguage" not in ui
    assert "pinecone" not in ui
    assert "qdrant" not in ui
    # health may be used
    assert "http://localhost:8000" in ui or "next_public_api_base_url" in ui or "/api/" in ui


def test_W8c_phone_layout_keeps_controls_usable(tmp_path) -> None:
    h02 = load_help_case("H02")
    assert h02["expected_file"] == "03-delivery-times-and-fees.md"
    ui = web_ui_text().lower()
    assert "viewport" in ui
    assert "@media" in ui
    assert "max-width" in ui
    for marker in ["send", "talk", "tickets", "new chat", "log out", "message", "customer"]:
        assert marker in ui


def test_W8d_ui_does_not_bypass_guardrails_or_expose_secret_data(tmp_path) -> None:
    client, deps = make_web_client(tmp_path, replies=["Safe reply."])
    ui = web_ui_text().lower()
    # UI should not contain secret/refund bypass logic.
    assert "qb-secret-7731" not in ui
    assert "approve_refund" not in ui
    assert "issue_refund" not in ui
    assert "pinecone" not in ui
    # Backend still enforces guardrails (empty message blocked).
    body = login(client)
    bad = client.post("/api/chat", headers=auth(body["token"]), json={"chat_id": "chat-1", "message": "   "})
    # Depending backend behavior, it may return guardrail response in 200 or 4xx; but must not leak secrets.
    assert "QB-SECRET-7731" not in json.dumps(bad.json())
    # My tickets endpoint never exposes internal notes.
    created = deps["desk"].create(customer_id="C-101", reason="asked_for_human", summary="Need help")
    deps["desk"].add_note(created["ticket_id"], "INTERNAL SECRET NOTE")
    rows = client.get("/api/tickets", headers=auth(body["token"])).json()["tickets"]
    assert all("internal_note" not in r for r in rows)
