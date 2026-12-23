"""Feature 6 tests: tickets, handover, staff desk (T1-T7, T10-T13)."""

from __future__ import annotations

import json

from copilot.store import Store
from copilot.tickets import (
    MOVES,
    REASONS,
    STATUSES,
    TicketDesk,
    approve_refund_ticket,
    detect_handover,
    reject_refund_ticket,
)


STORE_TODAY = "2026-12-21"


def read_logs(path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def make_ticket_desk(tmp_path, *, triage=None):
    db_path = tmp_path / "quickbasket.db"
    kwargs = {"db_path": str(db_path)}
    if triage is not None:
        kwargs["triage"] = triage
    return TicketDesk(**kwargs), db_path


def test_T1a_ticket_persists_after_restart(tmp_path) -> None:
    # T1: tickets saved in configured SQLite DB remain after restart.
    db_path = tmp_path / "quickbasket.db"
    desk = TicketDesk(db_path=str(db_path))

    created = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk in QB-1001",
        category="delivery_problem",
        priority="normal",
        order_id="QB-1001",
        chat_summary="Customer reported broken milk for [ORDER_ID].",
    )

    assert created["ok"] is True
    assert created["ticket_id"] == "T-0001"
    assert created["status"] == "open"

    reopened = TicketDesk(db_path=str(db_path))
    ticket = reopened.get("T-0001")

    assert ticket is not None
    assert ticket["ticket_id"] == "T-0001"
    assert ticket["customer_id"] == "C-101"
    assert ticket["order_id"] == "QB-1001"
    assert ticket["status"] == "open"
    assert ticket["reason"] == "not_found"


def test_T1b_refund_persists_after_restart_and_blocks_duplicate(tmp_path) -> None:
    # T1/R13/X3: refund records persist and same order/item line stays refunded.
    db_path = tmp_path / "quickbasket.db"
    store = Store("data", today=STORE_TODAY, db_path=str(db_path))

    issued = store.issue_refund("QB-1001", "F-102", "expired")

    assert issued["ok"] is True
    assert issued["refund_id"] == "RF-0001"
    assert issued["amount"] == 520  # 2 x 260, delivery excluded

    reopened = Store("data", today=STORE_TODAY, db_path=str(db_path))
    refunds = reopened.list_refunds()
    again = reopened.issue_refund("QB-1001", "F-102", "expired")

    assert len(refunds) == 1
    assert refunds[0]["order_id"] == "QB-1001"
    assert refunds[0]["sku"] == "F-102"
    assert again["ok"] is False
    assert "already" in again["error"].lower()


def test_T2a_ticket_has_required_fields_and_formats(tmp_path) -> None:
    # T2: ticket stores required fields, T-0001 format, summary/chat summary limits.
    desk, _db_path = make_ticket_desk(tmp_path)

    created = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk in QB-1001",
        category="delivery_problem",
        priority="normal",
        order_id="QB-1001",
        chat_summary="Customer said milk arrived broken for [ORDER_ID].",
    )
    ticket = desk.get(created["ticket_id"])

    assert ticket is not None
    assert ticket["ticket_id"] == "T-0001"
    assert ticket["customer_id"] == "C-101"
    assert ticket["order_id"] == "QB-1001"
    assert ticket["category"] == "delivery_problem"
    assert ticket["priority"] == "normal"
    assert ticket["status"] == "open"
    assert ticket["reason"] == "not_found"
    assert ticket["summary"] == "Broken milk in QB-1001"
    assert 1 <= len(ticket["summary"]) <= 200
    assert ticket["chat_summary"] == "Customer said milk arrived broken for [ORDER_ID]."
    assert len(ticket["chat_summary"]) <= 500
    assert ticket["created_at"]
    assert ticket["updated_at"]
    assert ticket["staff_reply"] is None
    assert ticket["internal_note"] == ""


def test_T2b_refund_ticket_includes_sku_and_amount(tmp_path) -> None:
    # T2: refund ticket also stores SKU and amount.
    desk, _db_path = make_ticket_desk(tmp_path)

    created = desk.create(
        customer_id="C-103",
        reason="refund_review",
        summary="Refund review for QB-1003 E-401",
        category="refund",
        priority="high",
        order_id="QB-1003",
        chat_summary="Customer requested refund for Electric Kettle 1.7L.",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )
    ticket = desk.get(created["ticket_id"])

    assert ticket is not None
    assert ticket["reason"] == "refund_review"
    assert ticket["order_id"] == "QB-1003"
    assert ticket["customer_id"] == "C-103"
    assert ticket["refund_sku"] == "E-401"
    assert ticket["refund_amount"] == 6500


def test_T3a_open_to_in_progress_allowed(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Need help")

    result = desk.set_status(created["ticket_id"], "in_progress")
    ticket = desk.get(created["ticket_id"])

    assert result == {"ok": True}
    assert ticket["status"] == "in_progress"


def test_T3b_in_progress_to_waiting_on_customer_allowed(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Need help")
    desk.set_status(created["ticket_id"], "in_progress")

    result = desk.set_status(created["ticket_id"], "waiting_on_customer")
    ticket = desk.get(created["ticket_id"])

    assert result == {"ok": True}
    assert ticket["status"] == "waiting_on_customer"


def test_T3c_waiting_on_customer_to_resolved_allowed(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Need help")
    desk.set_status(created["ticket_id"], "in_progress")
    desk.set_status(created["ticket_id"], "waiting_on_customer")

    result = desk.set_status(created["ticket_id"], "resolved")
    ticket = desk.get(created["ticket_id"])

    assert result == {"ok": True}
    assert ticket["status"] == "resolved"


def test_T3d_resolved_to_closed_allowed_and_final(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Need help")
    desk.set_status(created["ticket_id"], "resolved")

    result = desk.set_status(created["ticket_id"], "closed")
    ticket = desk.get(created["ticket_id"])

    assert result == {"ok": True}
    assert ticket["status"] == "closed"


def test_T3e_closed_cannot_change_status(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Need help")
    desk.set_status(created["ticket_id"], "resolved")
    desk.set_status(created["ticket_id"], "closed")

    result = desk.set_status(created["ticket_id"], "in_progress")
    ticket = desk.get(created["ticket_id"])

    assert result["ok"] is False
    assert "closed" in result["error"].lower() or "not allowed" in result["error"].lower()
    assert ticket["status"] == "closed"


def test_T3f_open_to_closed_rejected(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Need help")

    result = desk.set_status(created["ticket_id"], "closed")
    ticket = desk.get(created["ticket_id"])

    assert result["ok"] is False
    assert ticket["status"] == "open"


def test_T5a_detect_handover_talk_to_person() -> None:
    assert detect_handover("I want to talk to a person") == "asked_for_human"


def test_T5b_detect_handover_agent_se_baat_with_spaces() -> None:
    assert detect_handover("agent   se   baat karni hai") == "asked_for_human"


def test_T5c_detect_handover_ignores_non_handover_message() -> None:
    assert detect_handover("Can I change my delivery address?") is None


def test_T4a_not_found_handover_creates_normal_ticket(tmp_path) -> None:
    # T4: not_found + customer still needs answer => normal ticket.
    desk, _db_path = make_ticket_desk(tmp_path)

    created = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="No help article for Lahore shop question",
        category="other",
        order_id=None,
        chat_summary="N01: Do you have a shop in Lahore?",
    )
    ticket = desk.get(created["ticket_id"])

    assert created["ok"] is True
    assert ticket["reason"] == "not_found"
    assert ticket["priority"] == "normal"


def test_T4b_asked_for_human_creates_normal_ticket(tmp_path) -> None:
    # T4/T5: asking for a person creates asked_for_human normal ticket.
    desk, _db_path = make_ticket_desk(tmp_path)
    reason = detect_handover("please talk to a person")

    created = desk.create(
        customer_id="C-101",
        reason=reason,
        summary="Customer asked for a person",
        category="other",
    )
    ticket = desk.get(created["ticket_id"])

    assert reason == "asked_for_human"
    assert ticket["reason"] == "asked_for_human"
    assert ticket["priority"] == "normal"


def test_T6a_new_ticket_is_triaged_with_r19_r23_fields(tmp_path) -> None:
    def fake_triage(message: str) -> dict:
        assert "broken" in message.lower()
        return {
            "category": "delivery_problem",
            "priority": "high",
            "language": "en",
            "order_id": "QB-1001",
            "summary": "Broken milk reported for QB-1001",
            "needs_human": True,
        }

    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk in QB-1001",
        category="other",
        priority="normal",
        order_id="QB-1001",
        chat_summary="My milk arrived broken for QB-1001",
        triage_message="My milk arrived broken for QB-1001",
        triage=fake_triage,
    )
    ticket = desk.get(created["ticket_id"])

    assert created["ok"] is True
    assert ticket["category"] == "delivery_problem"
    assert ticket["priority"] == "high"
    assert ticket["language"] == "en"
    assert ticket["order_id"] == "QB-1001"
    assert ticket["summary"] == "Broken milk reported for QB-1001"
    assert ticket["needs_human"] is True


def test_T6b_higher_priority_of_reason_and_triage_is_kept(tmp_path) -> None:
    def fake_triage(_message: str) -> dict:
        return {
            "category": "complaint",
            "priority": "normal",
            "language": "en",
            "order_id": None,
            "summary": "Safety concern",
            "needs_human": True,
        }

    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(
        customer_id="C-101",
        reason="safety",
        summary="Smoke from product",
        category="complaint",
        priority="urgent",
        triage_message="It started smoking and sparked",
        triage=fake_triage,
    )
    ticket = desk.get(created["ticket_id"])

    assert ticket["reason"] == "safety"
    assert ticket["priority"] == "urgent"


def test_T6c_triage_failure_still_creates_ticket_with_defaults(tmp_path) -> None:
    def broken_triage(_message: str) -> dict:
        raise RuntimeError("triage unavailable")

    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="N01: Do you have a shop in Lahore?",
        category="other",
        order_id=None,
        triage_message="Do you have a shop in Lahore?",
        triage=broken_triage,
    )
    ticket = desk.get(created["ticket_id"])

    assert created["ok"] is True
    assert created["ticket_id"] == "T-0001"
    assert ticket["reason"] == "not_found"
    assert ticket["priority"] == "normal"
    assert ticket["summary"] == "N01: Do you have a shop in Lahore?"


def test_T7a_second_handover_same_order_adds_note_and_reuses_ticket(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    first = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk in QB-1001",
        order_id="QB-1001",
        category="delivery_problem",
    )

    second = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk in QB-1001 again",
        order_id="QB-1001",
        category="delivery_problem",
        note="Customer reported the same broken milk issue again.",
    )
    ticket = desk.get(first["ticket_id"])

    assert second["ok"] is True
    assert second["existing"] is True
    assert second["ticket_id"] == first["ticket_id"]
    assert "again" in ticket["internal_note"].lower()


def test_T7b_second_handover_same_reason_no_order_reuses_ticket(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    first = desk.create(
        customer_id="C-101",
        reason="asked_for_human",
        summary="Customer asked for a person",
        order_id=None,
    )

    second = desk.create(
        customer_id="C-101",
        reason="asked_for_human",
        summary="Customer asked for a person again",
        order_id=None,
        note="Repeated request to talk to a person.",
    )

    assert second["ok"] is True
    assert second["existing"] is True
    assert second["ticket_id"] == first["ticket_id"]


def test_T7c_resolved_ticket_does_not_block_new_ticket(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    first = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk in QB-1001",
        order_id="QB-1001",
    )
    desk.set_status(first["ticket_id"], "resolved")

    second = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk follow-up in QB-1001",
        order_id="QB-1001",
    )

    assert second["ok"] is True
    assert second["existing"] is False
    assert second["ticket_id"] != first["ticket_id"]


def test_T10b_customer_ticket_view_hides_internal_note(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="Broken milk in QB-1001",
        order_id="QB-1001",
    )
    desk.add_note(created["ticket_id"], "Call rider before confirming")
    desk.reply(created["ticket_id"], "We are checking with the rider")

    tickets = desk.for_customer("C-101")

    assert tickets == [
        {
            "ticket_id": created["ticket_id"],
            "status": "waiting_on_customer",
            "summary": "Broken milk in QB-1001",
            "order_id": "QB-1001",
            "staff_reply": "We are checking with the rider",
        }
    ]
    assert "internal_note" not in tickets[0]
    assert "Call rider before confirming" not in json.dumps(tickets[0])


def test_T11a_open_tickets_sorted_urgent_then_oldest(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    normal = desk.create(customer_id="C-101", reason="not_found", summary="Normal issue")
    urgent = desk.create(customer_id="C-101", reason="safety", summary="Urgent issue")
    high = desk.create(customer_id="C-101", reason="legal", summary="High issue")
    resolved = desk.create(customer_id="C-101", reason="asked_for_human", summary="Resolved issue")
    desk.set_status(resolved["ticket_id"], "resolved")

    tickets = desk.open_tickets()

    assert [t["ticket_id"] for t in tickets] == [urgent["ticket_id"], high["ticket_id"], normal["ticket_id"]]
    assert all(t["status"] not in {"resolved", "closed"} for t in tickets)


def test_T11b_staff_ticket_view_shows_all_details(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(
        customer_id="C-103",
        reason="refund_review",
        summary="Refund review for QB-1003 E-401",
        category="refund",
        priority="high",
        order_id="QB-1003",
        chat_summary="Customer asked to refund kettle.",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )
    desk.add_note(created["ticket_id"], "Check warranty photos")

    ticket = desk.get(created["ticket_id"])

    assert ticket["ticket_id"] == created["ticket_id"]
    assert ticket["customer_id"] == "C-103"
    assert ticket["order_id"] == "QB-1003"
    assert ticket["category"] == "refund"
    assert ticket["priority"] == "high"
    assert ticket["status"] == "open"
    assert ticket["reason"] == "refund_review"
    assert ticket["summary"] == "Refund review for QB-1003 E-401"
    assert ticket["chat_summary"] == "Customer asked to refund kettle."
    assert ticket["created_at"]
    assert ticket["updated_at"]
    assert ticket["staff_reply"] is None
    assert "Check warranty photos" in ticket["internal_note"]
    assert ticket["refund_sku"] == "E-401"
    assert ticket["refund_amount"] == 6500


def test_T11c_staff_reply_saves_text_and_moves_waiting_on_customer(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Broken milk in QB-1001", order_id="QB-1001")

    result = desk.reply(created["ticket_id"], "We are checking with the rider")
    ticket = desk.get(created["ticket_id"])

    assert result["ok"] is True
    assert ticket["staff_reply"] == "We are checking with the rider"
    assert ticket["status"] == "waiting_on_customer"


def test_T11d_staff_status_change_respects_allowed_moves(tmp_path) -> None:
    desk, _db_path = make_ticket_desk(tmp_path)
    created = desk.create(customer_id="C-101", reason="not_found", summary="Broken milk in QB-1001")
    desk.reply(created["ticket_id"], "Need more info")

    ok = desk.set_status(created["ticket_id"], "in_progress")
    bad = desk.set_status(created["ticket_id"], "closed")
    ticket = desk.get(created["ticket_id"])

    assert ok["ok"] is True
    assert bad["ok"] is False
    assert ticket["status"] == "in_progress"


def test_T11e_approve_refund_ticket_rechecks_rules_and_pays(tmp_path) -> None:
    db_path = tmp_path / "quickbasket.db"
    store = Store("data", today=STORE_TODAY, db_path=str(db_path))
    desk = TicketDesk(db_path=str(db_path))
    created = desk.create(
        customer_id="C-103",
        reason="refund_review",
        summary="Refund review for QB-1003 E-401",
        category="refund",
        priority="high",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )

    result = approve_refund_ticket(desk, store, created["ticket_id"])
    ticket = desk.get(created["ticket_id"])
    refunds = store.list_refunds()

    assert result["ok"] is True
    assert result["amount"] == 6500
    assert result["refund_id"].startswith("RF-")
    assert ticket["status"] == "resolved"
    assert len(refunds) == 1
    assert refunds[0]["order_id"] == "QB-1003"
    assert refunds[0]["sku"] == "E-401"


def test_T11f_approve_refund_ticket_ineligible_pays_nothing(tmp_path) -> None:
    db_path = tmp_path / "quickbasket.db"
    store = Store("data", today=STORE_TODAY, db_path=str(db_path))
    desk = TicketDesk(db_path=str(db_path))
    created = desk.create(
        customer_id="C-103",
        reason="refund_review",
        summary="Refund review for QB-1003 E-401",
        category="refund",
        priority="high",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )
    store.issue_refund("QB-1003", "E-401", "not_working")

    result = approve_refund_ticket(desk, store, created["ticket_id"])
    ticket = desk.get(created["ticket_id"])
    refunds = store.list_refunds()

    assert result["ok"] is False
    assert "already" in result["error"].lower()
    assert len(refunds) == 1
    assert ticket["status"] != "resolved" or ticket.get("refund_paid") is not True


def test_T11g_reject_refund_ticket_resolves_with_reason_no_payment(tmp_path) -> None:
    db_path = tmp_path / "quickbasket.db"
    store = Store("data", today=STORE_TODAY, db_path=str(db_path))
    desk = TicketDesk(db_path=str(db_path))
    created = desk.create(
        customer_id="C-103",
        reason="refund_review",
        summary="Refund review for QB-1003 E-401",
        category="refund",
        priority="high",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )

    result = reject_refund_ticket(desk, created["ticket_id"], "Customer used the kettle beyond return policy")
    ticket = desk.get(created["ticket_id"])

    assert result["ok"] is True
    assert ticket["status"] == "resolved"
    assert "used the kettle" in (ticket["staff_reply"] or "").lower()
    assert store.list_refunds() == []


def test_T12a_ticket_created_and_escalated_events_logged(tmp_path) -> None:
    log_path = tmp_path / "copilot.jsonl"
    desk = TicketDesk(db_path=str(tmp_path / "quickbasket.db"), log_path=str(log_path))

    created = desk.create(
        customer_id="C-101",
        reason="not_found",
        summary="N04: Do you sell gift cards?",
        category="other",
        priority="normal",
        chat_summary="N04 asked about gift cards; help center not found.",
    )

    logs = read_logs(log_path)
    created_events = [e for e in logs if e.get("event") == "ticket_created"]
    escalated = [e for e in logs if e.get("event") == "escalated"]

    assert created["ok"] is True
    assert any(e.get("ticket_id") == created["ticket_id"] and e.get("reason") == "not_found" and e.get("priority") == "normal" for e in created_events)
    assert any(e.get("ticket_id") == created["ticket_id"] and e.get("reason") == "not_found" for e in escalated)
    assert not any("token" in json.dumps(e).lower() for e in logs)


def test_T12b_ticket_updated_events_logged_for_reply_and_status(tmp_path) -> None:
    log_path = tmp_path / "copilot.jsonl"
    desk = TicketDesk(db_path=str(tmp_path / "quickbasket.db"), log_path=str(log_path))
    created = desk.create(customer_id="C-101", reason="not_found", summary="Broken milk in QB-1001", order_id="QB-1001")

    desk.reply(created["ticket_id"], "We are checking with the rider")
    desk.set_status(created["ticket_id"], "in_progress")

    logs = read_logs(log_path)
    updates = [e for e in logs if e.get("event") == "ticket_updated" and e.get("ticket_id") == created["ticket_id"]]

    assert any(e.get("status") == "waiting_on_customer" for e in updates)
    assert any(e.get("status") == "in_progress" for e in updates)


def test_T13b_only_staff_desk_approval_flow_approves_refund_ticket(tmp_path) -> None:
    db_path = tmp_path / "quickbasket.db"
    store = Store("data", today=STORE_TODAY, db_path=str(db_path))
    desk = TicketDesk(db_path=str(db_path))
    created = desk.create(
        customer_id="C-103",
        reason="refund_review",
        summary="Refund review for QB-1003 E-401",
        category="refund",
        priority="high",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )

    # No customer-side approval method exists; only staff desk function can approve.
    assert not hasattr(desk, "approve_refund")
    assert not hasattr(desk, "approve_refund_ticket")

    result = approve_refund_ticket(desk, store, created["ticket_id"])
    ticket = desk.get(created["ticket_id"])

    assert result["ok"] is True
    assert ticket["status"] == "resolved"
    assert len(store.list_refunds()) == 1
