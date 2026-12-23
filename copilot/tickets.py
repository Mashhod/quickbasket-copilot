"""Ticket desk for Feature 6: tickets, handover, and staff actions."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from copilot.logs import log_event

REASONS = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}

STATUSES = ["open", "in_progress", "waiting_on_customer", "resolved", "closed"]
MOVES = {
    "open": {"in_progress", "waiting_on_customer", "resolved"},
    "in_progress": {"waiting_on_customer", "resolved"},
    "waiting_on_customer": {"in_progress", "resolved"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
}

_PRIORITY_RANK = {"low": 0, "normal": 1, "high": 2, "urgent": 3}

_SAFETY_PATTERNS = [
    r"\bshock\b",
    r"\bsmoke\b",
    r"\bspark(?:ing|s)?\b",
    r"\bfire\b",
    r"\bburn(?:ing|t)?\b",
    r"\binjury\b",
    r"\belectric shock\b",
]
_LEGAL_PATTERNS = [
    r"\blawyer\b",
    r"\blegal\b",
    r"\bcourt\b",
    r"\bpolice\b",
    r"\bconsumer court\b",
    r"\bcomplaint\b",
]
_ASKED_FOR_HUMAN_PATTERNS = [
    r"\bhuman\b",
    r"\breal person\b",
    r"\btalk to\s+someone\b",
    r"\btalk to\s+a person\b",
    r"\bcustomer care\b",
    r"\bmanager\b",
    r"\bagent\s+se\s+baat\b",
    r"\binsaan\s+se\s+baat\b",
    r"\bkisi\s+se\s+baat\b",
    r"\bbanday\s+se\s+baat\b",
]


def _norm_text(text: str) -> str:
    return " ".join((text or "").lower().split())


def detect_handover(text: str) -> str | None:
    """Return handover reason for T4/T5 keywords, or None."""
    lowered = _norm_text(text)
    if not lowered:
        return None
    for reason, patterns in (
        ("safety", _SAFETY_PATTERNS),
        ("legal", _LEGAL_PATTERNS),
        ("asked_for_human", _ASKED_FOR_HUMAN_PATTERNS),
    ):
        for pattern in patterns:
            if re.search(pattern, lowered):
                return reason
    return None


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _ticket_id(num: int) -> str:
    return f"T-{num:04d}"


def _coerce_summary(summary: str) -> str:
    return " ".join(str(summary or "").split()).strip()


def _coerce_chat_summary(chat_summary: str) -> str:
    text = str(chat_summary or "").strip()
    return text[:500]


class TicketDesk:
    """SQLite-backed ticket desk."""

    def __init__(
        self,
        db_path: str = ":memory:",
        log_path: str | None = None,
        triage: Callable[[str], dict[str, Any]] | None = None,
    ) -> None:
        self.db_path = db_path
        self.log_path = log_path
        self._triage = triage
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                num INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT UNIQUE NOT NULL,
                customer_id TEXT NOT NULL,
                order_id TEXT,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                reason TEXT NOT NULL,
                summary TEXT NOT NULL,
                chat_summary TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                staff_reply TEXT,
                internal_note TEXT NOT NULL DEFAULT '',
                refund_sku TEXT,
                refund_amount INTEGER,
                refund_reason TEXT,
                language TEXT,
                needs_human INTEGER
            )
            """
        )
        self._conn.commit()

    def _next_ticket_id(self) -> str:
        cur = self._conn.execute("SELECT COALESCE(MAX(num), 0) + 1 AS n FROM tickets")
        row = cur.fetchone()
        return _ticket_id(int(row["n"]))

    def _row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        data = dict(row)
        data.pop("num", None)
        if data.get("needs_human") is not None:
            data["needs_human"] = bool(data["needs_human"])
        # keep stable field names; internal_note should be string
        data["internal_note"] = data.get("internal_note") or ""
        return data

    def _log(self, event: str, level: str = "INFO", **fields: Any) -> None:
        if self.log_path:
            log_event(self.log_path, event, level, **fields)

    def _find_open_duplicate(self, customer_id: str, reason: str, order_id: str | None) -> dict[str, Any] | None:
        if order_id:
            cur = self._conn.execute(
                """
                SELECT * FROM tickets
                WHERE customer_id = ? AND order_id = ? AND status = 'open'
                ORDER BY num DESC LIMIT 1
                """,
                (customer_id, order_id),
            )
        else:
            cur = self._conn.execute(
                """
                SELECT * FROM tickets
                WHERE customer_id = ? AND order_id IS NULL AND reason = ? AND status = 'open'
                ORDER BY num DESC LIMIT 1
                """,
                (customer_id, reason),
            )
        return self._row_to_dict(cur.fetchone())

    def _run_triage(self, message: str) -> dict[str, Any] | None:
        fn = self._triage
        if fn is None:
            try:
                from copilot.triage import triage_message  # type: ignore

                fn = triage_message
            except Exception:
                return None
        try:
            result = fn(message)
            return result if isinstance(result, dict) else None
        except Exception:
            return None

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
        note: str | None = None,
        triage_message: str | None = None,
        triage: Callable[[str], dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if reason not in REASONS:
            return {"ok": False, "error": "Invalid reason."}
        clean_summary = _coerce_summary(summary)
        if len(clean_summary) < 1 or len(clean_summary) > 200:
            return {"ok": False, "error": "Summary must be 1 to 200 characters."}
        clean_chat = _coerce_chat_summary(chat_summary)
        if len(str(chat_summary or "")) > 500:
            clean_chat = str(chat_summary)[:500]
        allowed_categories = {"order_status", "refund", "delivery_problem", "product_question", "complaint", "other"}
        if category not in allowed_categories:
            return {"ok": False, "error": "Invalid category."}
        default_priority = REASONS[reason]
        chosen_priority = priority or default_priority
        if chosen_priority not in _PRIORITY_RANK:
            return {"ok": False, "error": "Invalid priority."}

        refund_sku = None
        refund_amount = None
        refund_reason = None
        if refund is not None:
            refund_sku = str(refund.get("sku", "")).upper().strip() or None
            amount_raw = refund.get("amount", None)
            refund_reason = str(refund.get("refund_reason", "")).strip() or None
            if refund_sku is None or amount_raw is None:
                return {"ok": False, "error": "Refund ticket requires sku and amount."}
            try:
                refund_amount = int(amount_raw)
            except Exception:
                return {"ok": False, "error": "Refund amount must be an integer."}

        existing = self._find_open_duplicate(customer_id, reason, order_id)
        if existing is not None:
            note_text = note or f"Customer reported the same issue again: {clean_summary}"
            self.add_note(existing["ticket_id"], note_text)
            return {"ok": True, "ticket_id": existing["ticket_id"], "status": existing["status"], "existing": True}

        # T6 triage for new tickets
        triage_payload = None
        if triage is not None:
            old = self._triage
            self._triage = triage
            triage_payload = self._run_triage(triage_message or clean_summary)
            self._triage = old
        else:
            triage_payload = self._run_triage(triage_message or clean_summary)

        language = None
        needs_human = None
        if isinstance(triage_payload, dict):
            triaged_category = triage_payload.get("category")
            if isinstance(triaged_category, str) and triaged_category in allowed_categories:
                category = triaged_category
            triaged_priority = triage_payload.get("priority")
            if isinstance(triaged_priority, str) and triaged_priority in _PRIORITY_RANK:
                if _PRIORITY_RANK[triaged_priority] > _PRIORITY_RANK[chosen_priority]:
                    chosen_priority = triaged_priority
            if isinstance(triage_payload.get("language"), str):
                language = triage_payload["language"]
            if triage_payload.get("order_id"):
                order_id = str(triage_payload["order_id"])
            triaged_summary = triage_payload.get("summary")
            if isinstance(triaged_summary, str) and triaged_summary.strip():
                clean_summary = _coerce_summary(triaged_summary)[:200]
            if isinstance(triage_payload.get("needs_human"), bool):
                needs_human = triage_payload["needs_human"]

        # reason default priority should win over lower triage/arg? keep higher of reason default and chosen
        if _PRIORITY_RANK[default_priority] > _PRIORITY_RANK[chosen_priority]:
            chosen_priority = default_priority

        ticket_id = self._next_ticket_id()
        now = _now()
        self._conn.execute(
            """
            INSERT INTO tickets (
                ticket_id, customer_id, order_id, category, priority, status, reason,
                summary, chat_summary, created_at, updated_at, staff_reply, internal_note,
                refund_sku, refund_amount, refund_reason, language, needs_human
            ) VALUES (?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, NULL, '', ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                customer_id,
                order_id,
                category,
                chosen_priority,
                reason,
                clean_summary,
                clean_chat,
                now,
                now,
                refund_sku,
                refund_amount,
                refund_reason,
                language,
                1 if needs_human is True else 0 if needs_human is False else None,
            ),
        )
        self._conn.commit()
        self._log("ticket_created", "INFO", ticket_id=ticket_id, reason=reason, priority=chosen_priority, customer_id=customer_id)
        self._log("escalated", "INFO", reason=reason, ticket_id=ticket_id, customer_id=customer_id)
        if reason == "refund_review" and refund_amount is not None:
            self._log("refund_ticket", "INFO", ticket_id=ticket_id, amount=refund_amount, customer_id=customer_id)
        return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        cur = self._conn.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,))
        return self._row_to_dict(cur.fetchone())

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        cur = self._conn.execute(
            """
            SELECT ticket_id, status, summary, order_id, staff_reply
            FROM tickets WHERE customer_id = ? ORDER BY num ASC
            """,
            (customer_id,),
        )
        return [dict(row) for row in cur.fetchall()]

    def open_tickets(self) -> list[dict[str, Any]]:
        cur = self._conn.execute("SELECT * FROM tickets WHERE status NOT IN ('resolved', 'closed')")
        rows = [self._row_to_dict(row) for row in cur.fetchall()]
        rows = [r for r in rows if r is not None]
        rows.sort(key=lambda r: (-_PRIORITY_RANK.get(str(r.get("priority", "normal")), 1), str(r.get("created_at", "")), str(r.get("ticket_id", ""))))
        return rows

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Ticket not found."}
        current = str(ticket["status"])
        if status not in MOVES:
            return {"ok": False, "error": "Invalid status."}
        if status == current:
            return {"ok": True}
        if status not in MOVES.get(current, set()):
            return {"ok": False, "error": f"Status change not allowed: {current} -> {status}."}
        now = _now()
        self._conn.execute(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE ticket_id = ?",
            (status, now, ticket_id),
        )
        self._conn.commit()
        self._log("ticket_updated", "INFO", ticket_id=ticket_id, status=status, customer_id=ticket.get("customer_id"))
        return {"ok": True}

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Ticket not found."}
        current = str(ticket["status"])
        target = "waiting_on_customer"
        if target != current and target not in MOVES.get(current, set()):
            return {"ok": False, "error": f"Status change not allowed: {current} -> {target}."}
        now = _now()
        self._conn.execute(
            "UPDATE tickets SET staff_reply = ?, status = ?, updated_at = ? WHERE ticket_id = ?",
            (text, target, now, ticket_id),
        )
        self._conn.commit()
        self._log("ticket_updated", "INFO", ticket_id=ticket_id, status=target, customer_id=ticket.get("customer_id"))
        return {"ok": True, "ticket_id": ticket_id, "status": target}

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": "Ticket not found."}
        existing = str(ticket.get("internal_note") or "").strip()
        note = str(text or "").strip()
        combined = note if not existing else existing + "\n" + note
        now = _now()
        self._conn.execute(
            "UPDATE tickets SET internal_note = ?, updated_at = ? WHERE ticket_id = ?",
            (combined, now, ticket_id),
        )
        self._conn.commit()
        return {"ok": True, "ticket_id": ticket_id}


def approve_refund_ticket(desk: TicketDesk, store: Any, ticket_id: str) -> dict[str, Any]:
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": "Ticket not found."}
    if ticket.get("reason") != "refund_review":
        return {"ok": False, "error": "Ticket is not a refund review ticket."}
    order_id = ticket.get("order_id")
    sku = ticket.get("refund_sku")
    amount = ticket.get("refund_amount")
    if not order_id or not sku or amount is None:
        return {"ok": False, "error": "Refund ticket is missing order, SKU, or amount."}
    refund_reason = str(ticket.get("refund_reason") or "").strip()
    if not refund_reason:
        # Backward-safe fallback: try to infer from summary; default to not_working.
        refund_reason = "not_working"
    issued = store.issue_refund(str(order_id), str(sku), refund_reason)
    if not issued.get("ok"):
        return {"ok": False, "error": issued.get("error", "Refund could not be approved.")}
    desk.set_status(ticket_id, "resolved")
    desk._log("refund_paid", "INFO", refund_id=issued.get("refund_id"), amount=issued.get("amount"), customer_id=ticket.get("customer_id"), ticket_id=ticket_id)
    return {"ok": True, "refund_id": issued.get("refund_id"), "amount": issued.get("amount")}


def reject_refund_ticket(desk: TicketDesk, ticket_id: str, reason: str) -> dict[str, Any]:
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": "Ticket not found."}
    reply_result = desk.reply(ticket_id, reason)
    if not reply_result.get("ok"):
        # if cannot move to waiting_on_customer, still try to resolve directly
        pass
    status_result = desk.set_status(ticket_id, "resolved")
    if not status_result.get("ok"):
        # try from waiting_on_customer
        ticket2 = desk.get(ticket_id)
        if ticket2 and ticket2.get("status") == "waiting_on_customer":
            status_result = desk.set_status(ticket_id, "resolved")
    if not status_result.get("ok"):
        return status_result
    # ensure reason is recorded as staff reply
    desk._conn.execute(
        "UPDATE tickets SET staff_reply = ?, updated_at = ? WHERE ticket_id = ?",
        (reason, _now(), ticket_id),
    )
    desk._conn.commit()
    return {"ok": True}
