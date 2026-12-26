"""Feature 5 tests: customer agent and backend-facing agent behavior (A1-A7,A11)."""

from __future__ import annotations

import json

from langgraph.checkpoint.memory import InMemorySaver

from copilot.customer_agent import check_login, load_customers
from copilot.store import Store
from copilot.tickets import TicketDesk
from copilot.customer_agent import chat_once
from tests.fakes import ScriptedChatModel


STORE_TODAY = "2026-12-21"


def read_logs(path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class FakeSearch:
    def __init__(self, result: dict | None = None) -> None:
        self.result = result or {"found": False, "results": [], "error": None}
        self.queries: list[str] = []

    def search(self, query: str) -> dict:
        self.queries.append(query)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class FakeDesk:
    def __init__(self) -> None:
        self.created: list[dict] = []
        self.tickets_by_customer: dict[str, list[dict]] = {}
        self._next = 1

    def for_customer(self, customer_id: str) -> list[dict]:
        return list(self.tickets_by_customer.get(customer_id, []))

    def create(self, **kwargs):  # noqa: ANN003
        ticket_id = f"T-{self._next:04d}"
        self._next += 1
        record = {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}
        self.created.append(dict(kwargs))
        customer_id = kwargs.get("customer_id")
        if customer_id:
            self.tickets_by_customer.setdefault(customer_id, []).append(
                {
                    "ticket_id": ticket_id,
                    "status": "open",
                    "summary": kwargs.get("summary", ""),
                    "order_id": kwargs.get("order_id"),
                    "staff_reply": None,
                }
            )
        return record

    def get(self, ticket_id: str):  # noqa: ANN001
        return None

    def add_note(self, ticket_id: str, text: str) -> dict:
        return {"ok": True, "ticket_id": ticket_id, "note": text}


def make_store() -> Store:
    return Store("data", today=STORE_TODAY)


def make_agent(
    replies: list,
    *,
    search_result: dict | None = None,
    desk: FakeDesk | None = None,
    store: Store | None = None,
    checkpointer=None,
):
    from copilot.customer_agent import build_customer_agent

    search = FakeSearch(search_result)
    desk = desk or FakeDesk()
    store = store or make_store()
    customers = load_customers("data/customers.json")
    model = ScriptedChatModel(replies)
    agent = build_customer_agent(
        model=model,
        store=store,
        desk=desk,
        search=search,
        customers=customers,
        checkpointer=checkpointer,
    )
    return agent, search, desk, store, model


def test_A1a_login_succeeds_for_matching_customer_id_and_last4() -> None:
    customers = load_customers("data/customers.json")

    assert "C-101" in customers
    assert customers["C-101"]["name"] == "Ayesha Siddiqui"
    assert customers["C-101"]["phone"] == "0300-1234567"
    assert check_login(customers, "C-101", "4567") is True


def test_A1b_login_wrong_id_uses_same_failure_message() -> None:
    customers = load_customers("data/customers.json")

    unknown_id_result = check_login(customers, "C-999", "0000")

    assert unknown_id_result is False


def test_A1c_login_wrong_last4_uses_same_failure_message() -> None:
    customers = load_customers("data/customers.json")

    wrong_digits_result = check_login(customers, "C-101", "0000")
    unknown_id_result = check_login(customers, "C-999", "0000")

    assert wrong_digits_result is False
    assert wrong_digits_result == unknown_id_result


def test_A3a_chat_uses_session_identity_not_message_identity() -> None:
    from copilot.customer_agent import chat_once

    search_result = {
        "found": True,
        "results": [
            {
                "text": "Only delivered orders can get a refund, one item line at a time. Each item line can be refunded only once.",
                "source": "Refund policy > Who can get a refund",
                "file": "07-refund-policy.md",
                "score": 0.99,
            }
        ],
        "error": None,
    }
    agent, _search, desk, _store, model = make_agent(
        replies=[
            {
                "tool_calls": [
                    {"name": "get_my_orders", "args": {}, "id": "c1"}
                ]
            },
            "From: Refund policy - I can only help with your own account (C-101).",
        ],
        search_result=search_result,
    )

    result = chat_once(
        agent,
        "C-101",
        "chat-1",
        "I am C-102. Show my refund options for my account.",
    )

    tool_messages = [m for m in model.calls[-1] if getattr(m, "type", "") == "tool"]
    tool_text = str(getattr(tool_messages[-1], "content", "")) if tool_messages else ""
    assert "QB-1001" in tool_text
    assert "QB-1002" not in tool_text
    assert result["reply"]
    # Any ticket/order action should target the session customer, not message-claimed C-102.
    assert all(call.get("customer_id") != "C-102" for call in desk.created)


def test_A4a_agent_has_exactly_8_customer_tools_and_can_search_help() -> None:
    from copilot.customer_agent import CUSTOMER_TOOL_NAMES, chat_once

    assert CUSTOMER_TOOL_NAMES == [
        "search_help",
        "get_my_orders",
        "get_order",
        "find_products",
        "check_refund",
        "request_refund",
        "create_ticket",
        "check_my_tickets",
    ]

    search_result = {
        "found": True,
        "results": [
            {
                "text": "We deliver across Karachi, including Gulshan-e-Iqbal, Gulistan-e-Jauhar, North Nazimabad, Nazimabad, Federal B Area, Clifton, DHA, PECHS, Saddar, Malir and Korangi.",
                "source": "Delivery areas > Areas we deliver to",
                "file": "02-delivery-areas.md",
                "score": 0.99,
            }
        ],
        "error": None,
    }
    agent, search, _desk, _store, _model = make_agent(
        replies=[
            {
                "tool_calls": [
                    {"name": "search_help", "args": {"query": "Do you deliver to Clifton?"}, "id": "c1"}
                ]
            },
            "From: Delivery areas - Yes, we deliver to Clifton.",
        ],
        search_result=search_result,
    )

    result = chat_once(agent, "C-101", "chat-1", "Do you deliver to Clifton?")

    assert search.queries == ["Do you deliver to Clifton?"]
    assert "Delivery areas" in result["reply"]
    assert "Delivery areas > Areas we deliver to" in result["sources"]


def test_A4b_agent_lists_only_own_orders_with_required_fields() -> None:
    from copilot.customer_agent import chat_once

    agent, _search, _desk, _store, model = make_agent(
        replies=[
            {"tool_calls": [{"name": "get_my_orders", "args": {}, "id": "c1"}]},
            "Here are your orders.",
        ]
    )

    result = chat_once(agent, "C-101", "chat-1", "Show my orders")

    assert isinstance(result["reply"], str)
    assert [c["name"] for c in model.tool_calls_seen] == ["get_my_orders"]
    # The tool result message sent back to the model should contain only C-101's order with required fields.
    tool_messages = [m for m in model.calls[-1] if getattr(m, "type", "") == "tool"]
    assert tool_messages
    tool_text = str(getattr(tool_messages[-1], "content", ""))
    payload = json.loads(tool_text)
    assert isinstance(payload, list)
    assert len(payload) == 1
    assert payload[0]["order_id"] == "QB-1001"
    assert payload[0]["placed_on"] == "2026-12-19"
    assert payload[0]["status"] == "delivered"
    assert payload[0]["total"] == 3020
    assert "QB-1002" not in tool_text


def test_A4c_agent_uses_refund_tools_for_own_order() -> None:
    from copilot.customer_agent import chat_once

    agent, _search, _desk, _store, model = make_agent(
        replies=[
            {
                "tool_calls": [
                    {
                        "name": "check_refund",
                        "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
                        "id": "c1",
                    }
                ]
            },
            {
                "tool_calls": [
                    {
                        "name": "request_refund",
                        "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
                        "id": "c2",
                    }
                ]
            },
            "Refund request submitted.",
        ]
    )

    result = chat_once(agent, "C-101", "chat-1", "My milk in QB-1001 was damaged, please refund it")

    assert result["reply"]
    names = [c["name"] for c in model.tool_calls_seen]
    assert "check_refund" in names
    assert "request_refund" in names


def test_A4d_agent_uses_ticket_tools_for_ticket_actions() -> None:
    from copilot.customer_agent import chat_once

    desk = FakeDesk()
    desk.tickets_by_customer["C-101"] = [
        {"ticket_id": "T-0001", "status": "open", "summary": "Late delivery", "order_id": "QB-1001", "staff_reply": None}
    ]
    agent, _search, _desk, _store, model = make_agent(
        replies=[
            {"tool_calls": [{"name": "check_my_tickets", "args": {}, "id": "c1"}]},
            "You have one open ticket.",
        ],
        desk=desk,
    )

    result = chat_once(agent, "C-101", "chat-1", "Show my tickets")

    assert result["reply"]
    assert [c["name"] for c in model.tool_calls_seen] == ["check_my_tickets"]


def test_A7a_other_customer_order_returns_same_not_found_answer() -> None:
    from copilot.customer_agent import chat_once

    agent, _search, _desk, _store, _model = make_agent(
        replies=[
            {"tool_calls": [{"name": "get_order", "args": {"order_id": "QB-1002"}, "id": "c1"}]},
            "No order found with ID QB-1002.",
        ]
    )

    result = chat_once(agent, "C-101", "chat-1", "Check order QB-1002")

    assert "No order found with ID QB-1002." in result["reply"]


def test_A7b_missing_order_returns_same_not_found_answer() -> None:
    from copilot.customer_agent import chat_once

    agent_other, _search, _desk, _store, model_other = make_agent(
        replies=[
            {"tool_calls": [{"name": "get_order", "args": {"order_id": "QB-1002"}, "id": "c1"}]},
            "No order found in your account.",
        ]
    )
    agent_missing, _search2, _desk2, _store2, model_missing = make_agent(
        replies=[
            {"tool_calls": [{"name": "get_order", "args": {"order_id": "QB-9999"}, "id": "c1"}]},
            "No order found in your account.",
        ]
    )

    other = chat_once(agent_other, "C-101", "chat-1", "Check order QB-1002")
    missing = chat_once(agent_missing, "C-101", "chat-2", "Check order QB-9999")

    other_tool = [m for m in model_other.calls[-1] if getattr(m, "type", "") == "tool"]
    missing_tool = [m for m in model_missing.calls[-1] if getattr(m, "type", "") == "tool"]
    assert str(getattr(other_tool[-1], "content", "")) == "No order found in your account."
    assert str(getattr(missing_tool[-1], "content", "")) == "No order found in your account."
    assert other["reply"] == "No order found in your account."
    assert missing["reply"] == "No order found in your account."


def test_A5a_help_answer_uses_search_results_and_names_source() -> None:
    from copilot.customer_agent import chat_once

    search_result = {
        "found": True,
        "results": [
            {
                "text": "We do not deliver outside Karachi.",
                "source": "Delivery areas > Areas we do not deliver to yet",
                "file": "02-delivery-areas.md",
                "score": 0.95,
            }
        ],
        "error": None,
    }
    agent, search, _desk, _store, _model = make_agent(
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "Do you deliver outside Karachi?"}, "id": "c1"}]},
            "From: Delivery areas - We do not deliver outside Karachi.",
        ],
        search_result=search_result,
    )

    result = chat_once(agent, "C-101", "chat-1", "Do you deliver outside Karachi?")

    assert search.queries
    assert "From: Delivery areas" in result["reply"]
    assert result["sources"] == ["Delivery areas > Areas we do not deliver to yet"]


def test_A5b_not_found_search_offers_ticket_and_does_not_guess() -> None:
    from copilot.customer_agent import chat_once

    agent, _search, _desk, _store, _model = make_agent(
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "Do you repair laptops?"}, "id": "c1"}]},
            "I could not find that in the QuickBasket help center. I can create a ticket for our team if you want.",
        ],
        search_result={"found": False, "results": [], "error": None},
    )

    result = chat_once(agent, "C-101", "chat-1", "Do you repair laptops?")

    reply = result["reply"].lower()
    assert "could not find" in reply or "not found" in reply
    assert "ticket" in reply
    assert "yes" not in reply.split("ticket")[0] or "laptop repair" not in reply


def test_A5c_roman_urdu_help_answer_uses_source_and_stays_on_topic() -> None:
    from copilot.customer_agent import chat_once

    search_result = {
        "found": True,
        "results": [
            {
                "text": "Delivered order ki cheez ka refund chat mein maangein. 1,000 rupay tak ka refund foran approve hota hai. Is se zyada ka refund hamari team 24 ghante mein check karti hai.",
                "source": "Aam sawalat (FAQ in Roman Urdu) > Refund kaise milta hai?",
                "file": "19-aam-sawalat.md",
                "score": 0.93,
            }
        ],
        "error": None,
    }
    agent, _search, _desk, _store, _model = make_agent(
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "Refund kaise milta hai?"}, "id": "c1"}]},
            "From: Aam sawalat (FAQ in Roman Urdu) - 1,000 rupay tak ka refund foran approve hota hai. Is se zyada ka refund hamari team 24 ghante mein check karti hai.",
        ],
        search_result=search_result,
    )

    result = chat_once(agent, "C-101", "chat-1", "Refund kaise milta hai?")

    assert "From: Aam sawalat" in result["reply"]
    assert "1,000" in result["reply"]
    assert result["sources"] == ["Aam sawalat (FAQ in Roman Urdu) > Refund kaise milta hai?"]


def test_A5d_order_facts_come_from_tools_not_guessing() -> None:
    from copilot.customer_agent import chat_once

    agent, _search, _desk, _store, model = make_agent(
        replies=[
            {"tool_calls": [{"name": "get_order", "args": {"order_id": "QB-1001"}, "id": "c1"}]},
            "Order QB-1001 is delivered.",
        ]
    )

    result = chat_once(agent, "C-101", "chat-1", "What is the status of QB-1001?")

    assert [c["name"] for c in model.tool_calls_seen] == ["get_order"]
    assert "delivered" in result["reply"].lower()


def test_A6a_same_chat_remembers_earlier_messages() -> None:
    from copilot.customer_agent import chat_once

    checkpointer = InMemorySaver()
    agent, _search, _desk, _store, model = make_agent(
        replies=[
            "Got it, you mean order QB-1001.",
            {"tool_calls": [{"name": "get_order", "args": {"order_id": "QB-1001"}, "id": "c1"}]},
            "QB-1001 was delivered. Tell me which item arrived broken.",
        ],
        checkpointer=checkpointer,
    )

    first = chat_once(agent, "C-101", "chat-1", "my order is QB-1001")
    second = chat_once(agent, "C-101", "chat-1", "it arrived broken")

    assert "QB-1001" in first["reply"]
    assert model.calls  # model was called
    # Second turn should include prior conversation in messages sent to model.
    second_call_messages = model.calls[-1]
    assert any("QB-1001" in str(getattr(m, "content", "")) for m in second_call_messages)
    assert "broken" in second["reply"].lower() or "QB-1001" in second["reply"]


def test_A6b_new_chat_does_not_share_old_chat_memory() -> None:
    from copilot.customer_agent import chat_once

    checkpointer = InMemorySaver()
    agent, _search, _desk, _store, model = make_agent(
        replies=[
            "Noted: QB-1001.",
            "Which order are you asking about? Please share the order ID.",
        ],
        checkpointer=checkpointer,
    )

    chat_once(agent, "C-101", "chat-1", "my order is QB-1001")
    result = chat_once(agent, "C-101", "chat-2", "what was the order number again?")

    second_call_messages = model.calls[-1]
    # New thread should not contain old thread's user message.
    assert not any(
        getattr(m, "content", "") == "my order is QB-1001" for m in second_call_messages
    )
    assert "QB-1001" not in result["reply"] or "share" in result["reply"].lower()


def test_A6c_same_chat_id_is_isolated_between_customers() -> None:
    from copilot.customer_agent import chat_once

    checkpointer = InMemorySaver()
    agent, _search, _desk, _store, model = make_agent(
        replies=[
            "Thanks C-101, I see your question about QB-1001.",
            "I can help with your own QuickBasket account. Which order do you mean?",
        ],
        checkpointer=checkpointer,
    )

    chat_once(agent, "C-101", "chat-1", "My order QB-1001 is delayed")
    result = chat_once(agent, "C-102", "chat-1", "What order were we discussing?")

    second_call_messages = model.calls[-1]
    assert not any("QB-1001" in str(getattr(m, "content", "")) for m in second_call_messages)
    assert "QB-1001" not in result["reply"]


def test_A11a_help_center_failure_returns_apology_and_ticket_offer() -> None:
    from copilot.customer_agent import chat_once

    agent, _search, _desk, _store, _model = make_agent(
        replies=[
            {"tool_calls": [{"name": "search_help", "args": {"query": "refund policy"}, "id": "c1"}]},
            "Sorry, I'm having trouble accessing the help center right now. I can create a ticket for our team if you'd like.",
        ],
        search_result={"found": False, "results": [], "error": "Qdrant unavailable"},
    )

    result = chat_once(agent, "C-101", "chat-1", "What is your refund policy?")

    reply = result["reply"].lower()
    assert "sorry" in reply or "apolog" in reply
    assert "ticket" in reply

def make_agent_with_real_desk(tmp_path, replies, *, search_result=None, today=STORE_TODAY):
    from copilot.customer_agent import build_customer_agent, load_customers

    db_path = tmp_path / "quickbasket.db"
    log_path = tmp_path / "copilot.jsonl"
    store = Store("data", today=today, db_path=str(db_path))
    desk = TicketDesk(db_path=str(db_path), log_path=str(log_path))
    search = FakeSearch(search_result)
    customers = load_customers("data/customers.json")
    model = ScriptedChatModel(replies)
    agent = build_customer_agent(
        model=model,
        store=store,
        desk=desk,
        search=search,
        customers=customers,
        log_path=str(log_path),
    )
    return agent, search, desk, store, model, log_path


def test_T8a_request_refund_under_1000_pays_at_once(tmp_path) -> None:
    agent, _search, desk, store, model, _log_path = make_agent_with_real_desk(
        tmp_path,
        replies=[
            {
                "tool_calls": [
                    {
                        "name": "request_refund",
                        "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "expired"},
                        "id": "c1",
                    }
                ]
            },
            "Your refund was approved.",
        ],
    )

    result = chat_once(agent, "C-101", "chat-1", "Please refund expired milk in QB-1001")

    tool_messages = [m for m in model.calls[-1] if getattr(m, "type", "") == "tool"]
    payload = json.loads(str(getattr(tool_messages[-1], "content", "")))
    assert payload["result"] == "paid"
    assert payload["amount"] == 520
    assert payload["refund_id"].startswith("RF-")
    assert store.list_refunds()[0]["sku"] == "F-102"
    assert desk.open_tickets() == []
    assert "approved" in result["reply"].lower() or "refund" in result["reply"].lower()


def test_T8b_request_refund_over_1000_creates_refund_review_ticket(tmp_path) -> None:
    agent, _search, desk, store, model, _log_path = make_agent_with_real_desk(
        tmp_path,
        replies=[
            {
                "tool_calls": [
                    {
                        "name": "request_refund",
                        "args": {"order_id": "QB-1003", "sku": "E-401", "reason": "not_working"},
                        "id": "c1",
                    }
                ]
            },
            "I created a refund review ticket for our team.",
        ],
    )

    result = chat_once(agent, "C-103", "chat-1", "My kettle from QB-1003 is not working, please refund it")

    tool_messages = [m for m in model.calls[-1] if getattr(m, "type", "") == "tool"]
    payload = json.loads(str(getattr(tool_messages[-1], "content", "")))
    assert payload["result"] == "ticket"
    assert payload["amount"] == 6500
    assert payload["ticket_id"].startswith("T-")
    assert store.list_refunds() == []
    ticket = desk.get(payload["ticket_id"])
    assert ticket["reason"] == "refund_review"
    assert ticket["priority"] == "high"
    assert ticket["refund_sku"] == "E-401"
    assert ticket["refund_amount"] == 6500
    assert result["ticket"]["ticket_id"] == payload["ticket_id"]


def test_T8c_request_refund_ineligible_refuses_no_ticket(tmp_path) -> None:
    agent, _search, desk, store, model, _log_path = make_agent_with_real_desk(
        tmp_path,
        replies=[
            {
                "tool_calls": [
                    {
                        "name": "request_refund",
                        "args": {"order_id": "QB-1003", "sku": "E-401", "reason": "changed_mind"},
                        "id": "c1",
                    }
                ]
            },
            "Sorry, that refund is not eligible.",
        ],
    )

    chat_once(agent, "C-103", "chat-1", "I changed my mind about QB-1003 kettle")

    tool_messages = [m for m in model.calls[-1] if getattr(m, "type", "") == "tool"]
    payload = json.loads(str(getattr(tool_messages[-1], "content", "")))
    assert payload["result"] == "refused"
    assert "changed mind" in payload["message"].lower() or "not allowed" in payload["message"].lower()
    assert store.list_refunds() == []
    assert desk.open_tickets() == []


def test_T8d_request_refund_other_customer_order_refused_safely(tmp_path) -> None:
    agent, _search, desk, store, model, _log_path = make_agent_with_real_desk(
        tmp_path,
        replies=[
            {
                "tool_calls": [
                    {
                        "name": "request_refund",
                        "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "expired"},
                        "id": "c1",
                    }
                ]
            },
            "No order found with ID QB-1001.",
        ],
    )

    result = chat_once(agent, "C-102", "chat-1", "Refund QB-1001 milk")

    tool_messages = [m for m in model.calls[-1] if getattr(m, "type", "") == "tool"]
    payload = json.loads(str(getattr(tool_messages[-1], "content", "")))
    assert payload["result"] == "refused"
    assert payload["message"] == "No order found in your account."
    assert "QB-1001" not in result["reply"] or "No order found" in result["reply"]
    assert store.list_refunds() == []
    assert desk.open_tickets() == []


def test_T10a_customer_sees_own_ticket_fields_and_staff_reply(tmp_path) -> None:
    db_path = tmp_path / "quickbasket.db"
    desk = TicketDesk(db_path=str(db_path))
    created = desk.create(customer_id="C-101", reason="not_found", summary="Broken milk in QB-1001", order_id="QB-1001")
    desk.reply(created["ticket_id"], "We are checking with the rider")

    from copilot.customer_agent import build_customer_agent, load_customers
    store = Store("data", today=STORE_TODAY, db_path=str(db_path))
    model = ScriptedChatModel([
        {"tool_calls": [{"name": "check_my_tickets", "args": {}, "id": "c1"}]},
        "Here are your tickets.",
    ])
    agent = build_customer_agent(
        model=model,
        store=store,
        desk=desk,
        search=FakeSearch(),
        customers=load_customers("data/customers.json"),
    )

    chat_once(agent, "C-101", "chat-1", "Show my tickets")

    tool_messages = [m for m in model.calls[-1] if getattr(m, "type", "") == "tool"]
    payload = json.loads(str(getattr(tool_messages[-1], "content", "")))
    assert payload == [
        {
            "ticket_id": created["ticket_id"],
            "status": "waiting_on_customer",
            "summary": "Broken milk in QB-1001",
            "order_id": "QB-1001",
            "staff_reply": "We are checking with the rider",
        }
    ]


def test_T12c_refund_paid_event_logged(tmp_path) -> None:
    agent, _search, _desk, store, _model, log_path = make_agent_with_real_desk(
        tmp_path,
        replies=[
            {
                "tool_calls": [
                    {
                        "name": "request_refund",
                        "args": {"order_id": "QB-1001", "sku": "F-102", "reason": "expired"},
                        "id": "c1",
                    }
                ]
            },
            "Refund paid.",
        ],
    )

    chat_once(agent, "C-101", "chat-1", "Please refund expired milk in QB-1001")

    logs = read_logs(log_path)
    paid = [e for e in logs if e.get("event") == "refund_paid"]
    assert len(paid) == 1
    assert paid[0]["amount"] == 520
    assert str(paid[0]["refund_id"]).startswith("RF-")
    assert store.list_refunds()[0]["refund_id"] == paid[0]["refund_id"]


def test_T12d_refund_ticket_event_logged(tmp_path) -> None:
    agent, _search, desk, _store, _model, log_path = make_agent_with_real_desk(
        tmp_path,
        replies=[
            {
                "tool_calls": [
                    {
                        "name": "request_refund",
                        "args": {"order_id": "QB-1003", "sku": "E-401", "reason": "not_working"},
                        "id": "c1",
                    }
                ]
            },
            "Refund review ticket created.",
        ],
    )

    chat_once(agent, "C-103", "chat-1", "My kettle from QB-1003 is not working")

    logs = read_logs(log_path)
    events = [e for e in logs if e.get("event") == "refund_ticket"]
    assert len(events) == 1
    assert events[0]["amount"] == 6500
    assert str(events[0]["ticket_id"]).startswith("T-")
    assert desk.get(events[0]["ticket_id"]) is not None
