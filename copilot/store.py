"""Store data access and business rules for QuickBasket."""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii

_ORDER_ID_RE = re.compile(r"(?i)(?:^|[^A-Z0-9])QB[\s#-]*([0-9]{4})(?:[^A-Z0-9]|$)")
_ALLOWED_CATEGORIES = {
    "order_status",
    "refund",
    "delivery_problem",
    "product_question",
    "complaint",
    "other",
}
_ALLOWED_PRIORITIES = {"low", "normal", "high", "urgent"}
_ALLOWED_REASONS = {
    "damaged",
    "wrong_item",
    "missing",
    "expired",
    "not_working",
    "changed_mind",
}
_REASON_ALIASES = {
    "damaged": "damaged",
    "wrongitem": "wrong_item",
    "missing": "missing",
    "expired": "expired",
    "notworking": "not_working",
    "changedmind": "changed_mind",
}
_REASON_BY_CATEGORY: dict[str, set[str]] = {
    "fresh": {"damaged", "wrong_item", "missing", "expired"},
    "grocery": {"damaged", "wrong_item", "missing", "expired", "changed_mind"},
    "household": {"damaged", "wrong_item", "missing", "changed_mind"},
    "electronics": {"damaged", "wrong_item", "missing", "not_working"},
}


def normalize_order_id(text: str) -> str | None:
    """Normalize an order ID to QB-#### form, or return None."""
    if not text:
        return None
    match = _ORDER_ID_RE.search(text.strip())
    if not match:
        return None
    return f"QB-{match.group(1)}"


def _normalize_reason(reason: str) -> str | None:
    cleaned = re.sub(r"[\s-]+", "", reason.strip().lower())
    if not cleaned:
        return None
    canonical = _REASON_ALIASES.get(cleaned)
    if canonical:
        return canonical
    # Also accept already-normalized underscores.
    cleaned_us = reason.strip().lower().replace("-", "_").replace(" ", "_")
    if cleaned_us in _ALLOWED_REASONS:
        return cleaned_us
    return None


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def _mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 6:
        return mask_pii(phone)
    masked_digits = digits[:4] + ("*" * (len(digits) - 6)) + digits[-2:]
    # Preserve original separator style around the first group when possible.
    if "-" in phone and len(digits) >= 6:
        return f"{masked_digits[:4]}-{'*' * (len(digits) - 6)}{masked_digits[-2:]}"
    return masked_digits


@dataclass
class _RefundDecision:
    eligible: bool
    amount: int
    message: str
    order: dict[str, Any] | None = None
    item: dict[str, Any] | None = None
    reason: str | None = None


class Store:
    """Store backed by JSON fixtures, with optional SQLite persistence."""

    def __init__(self, data_dir: str = "data", today: str | None = None, db_path: str | None = None) -> None:
        self.data_dir = Path(data_dir)
        self.today = _parse_date(today) if today else date.fromisoformat("2026-12-21")
        self.db_path = db_path
        self._products = self._load_json("products.json")
        self._orders = self._load_json("orders.json")
        self._products_by_sku = {
            str(p["sku"]).upper(): p for p in self._products
        }
        self._orders_by_id = {str(o["order_id"]).upper(): o for o in self._orders}
        self._tickets: list[dict[str, Any]] = []
        self._refunds: list[dict[str, Any]] = []
        self._next_ticket = 1
        self._next_refund = 1
        self._refunded_keys: set[tuple[str, str]] = set()
        self._conn: sqlite3.Connection | None = None
        if db_path is not None:
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._init_db()
            self._load_persisted_state()

    def _load_json(self, name: str) -> list[dict[str, Any]]:
        path = self.data_dir / name
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, list):
            raise ValueError(f"{name} must contain a JSON list")
        return data

    def _init_db(self) -> None:
        assert self._conn is not None
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS store_refunds (
                num INTEGER PRIMARY KEY AUTOINCREMENT,
                refund_id TEXT UNIQUE NOT NULL,
                order_id TEXT NOT NULL,
                sku TEXT NOT NULL,
                reason TEXT NOT NULL,
                amount INTEGER NOT NULL
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS store_tickets (
                num INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT UNIQUE NOT NULL,
                summary TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                order_id TEXT
            )
            """
        )
        self._conn.commit()

    def _load_persisted_state(self) -> None:
        assert self._conn is not None
        cur = self._conn.execute("SELECT refund_id, order_id, sku, reason, amount, num FROM store_refunds ORDER BY num ASC")
        self._refunds = []
        self._refunded_keys = set()
        max_num = 0
        for row in cur.fetchall():
            rec = {
                "refund_id": str(row["refund_id"]),
                "order_id": str(row["order_id"]),
                "sku": str(row["sku"]).upper(),
                "reason": str(row["reason"]),
                "amount": int(row["amount"]),
            }
            self._refunds.append(rec)
            self._refunded_keys.add((rec["order_id"].upper(), rec["sku"]))
            max_num = max(max_num, int(row["num"]))
        self._next_refund = max_num + 1

        cur = self._conn.execute("SELECT ticket_id, summary, category, priority, order_id, num FROM store_tickets ORDER BY num ASC")
        self._tickets = []
        max_ticket = 0
        for row in cur.fetchall():
            self._tickets.append(
                {
                    "ticket_id": str(row["ticket_id"]),
                    "summary": str(row["summary"]),
                    "category": str(row["category"]),
                    "priority": str(row["priority"]),
                    "order_id": row["order_id"],
                }
            )
            max_ticket = max(max_ticket, int(row["num"]))
        self._next_ticket = max_ticket + 1

    def _get_order_record(self, order_id: str) -> dict[str, Any] | None:
        normalized = normalize_order_id(order_id)
        if not normalized:
            return None
        return self._orders_by_id.get(normalized)

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Return an order by ID with masked PII and enriched items."""
        order = self._get_order_record(order_id)
        if not order:
            return None
        items: list[dict[str, Any]] = []
        for item in order.get("items", []):
            sku = str(item["sku"]).upper()
            product = self._products_by_sku.get(sku, {})
            qty = int(item["qty"])
            price = int(item["price"])
            items.append(
                {
                    "sku": sku,
                    "name": str(product.get("name", "")),
                    "category": str(product.get("category", "")),
                    "qty": qty,
                    "price": price,
                    "line_total": qty * price,
                }
            )
        return {
            "order_id": str(order["order_id"]),
            "customer_name": str(order.get("customer_name", "")),
            "phone": _mask_phone(str(order.get("phone", ""))),
            "area": str(order.get("area", "")),
            "note": mask_pii(str(order.get("note", ""))),
            "status": str(order.get("status", "")),
            "placed_on": str(order.get("placed_on", "")),
            "delivered_on": order.get("delivered_on"),
            "items": items,
            "delivery_fee": int(order.get("delivery_fee", 0)),
            "total": int(order.get("total", 0)),
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Find up to 5 products by partial name or SKU."""
        q = (query or "").strip().lower()
        if not q:
            return []
        matches: list[dict[str, Any]] = []
        for product in self._products:
            sku = str(product.get("sku", ""))
            name = str(product.get("name", ""))
            hay = f"{sku} {name}".lower()
            if q in hay:
                matches.append(
                    {
                        "sku": sku,
                        "name": name,
                        "category": str(product.get("category", "")),
                        "price": int(product.get("price", 0)),
                        "in_stock": bool(product.get("in_stock", False)),
                    }
                )
            if len(matches) >= 5:
                break
        return matches

    def _find_order_item(self, order: dict[str, Any], sku: str) -> dict[str, Any] | None:
        sku_upper = sku.strip().upper()
        for item in order.get("items", []):
            if str(item.get("sku", "")).upper() == sku_upper:
                return item
        return None

    def _evaluate_refund(self, order_id: str, sku: str, reason: str) -> _RefundDecision:
        order = self._get_order_record(order_id)
        if not order:
            return _RefundDecision(False, 0, "Order not found.")
        normalized_reason = _normalize_reason(reason)
        if not normalized_reason:
            return _RefundDecision(False, 0, "Reason is not allowed.", order=order)

        item = self._find_order_item(order, sku)
        if not item:
            return _RefundDecision(False, 0, "Item SKU was not found in this order.", order=order, reason=normalized_reason)

        if str(order.get("status")) != "delivered":
            return _RefundDecision(False, 0, "Only delivered orders can be refunded.", order=order, item=item, reason=normalized_reason)

        sku_upper = str(item["sku"]).upper()
        product = self._products_by_sku.get(sku_upper)
        if not product:
            return _RefundDecision(False, 0, "Product was not found.", order=order, item=item, reason=normalized_reason)
        category = str(product.get("category", ""))

        allowed = _REASON_BY_CATEGORY.get(category, set())
        if normalized_reason not in allowed:
            return _RefundDecision(False, 0, "Reason is not allowed for this item category.", order=order, item=item, reason=normalized_reason)

        delivered_on = _parse_date(order.get("delivered_on"))
        if not delivered_on or not self.today:
            return _RefundDecision(False, 0, "Order delivery date is missing.", order=order, item=item, reason=normalized_reason)
        age_days = (self.today - delivered_on).days
        limit = 1 if category == "fresh" else 7
        if age_days < 0 or age_days > limit:
            return _RefundDecision(False, 0, "Refund request is outside the allowed time window.", order=order, item=item, reason=normalized_reason)

        refund_key = (str(order["order_id"]).upper(), sku_upper)
        if refund_key in self._refunded_keys:
            return _RefundDecision(False, 0, "This item line has already been refunded.", order=order, item=item, reason=normalized_reason)

        amount = int(item["qty"]) * int(item["price"])
        return _RefundDecision(True, amount, "Eligible for refund.", order=order, item=item, reason=normalized_reason)

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check refund eligibility for one order item line."""
        decision = self._evaluate_refund(order_id, sku, reason)
        return {
            "eligible": decision.eligible,
            "amount": decision.amount if decision.eligible else 0,
            "message": decision.message,
        }

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Issue a refund after rechecking all business rules."""
        decision = self._evaluate_refund(order_id, sku, reason)
        if not decision.eligible or not decision.order or not decision.item or not decision.reason:
            return {"ok": False, "error": decision.message}
        refund_id = f"RF-{self._next_refund:04d}"
        self._next_refund += 1
        record = {
            "refund_id": refund_id,
            "order_id": str(decision.order["order_id"]),
            "sku": str(decision.item["sku"]).upper(),
            "reason": decision.reason,
            "amount": decision.amount,
        }
        if self._conn is not None:
            self._conn.execute(
                "INSERT INTO store_refunds (num, refund_id, order_id, sku, reason, amount) VALUES (?, ?, ?, ?, ?, ?)",
                (int(refund_id.split("-")[1]), refund_id, record["order_id"], record["sku"], record["reason"], record["amount"]),
            )
            self._conn.commit()
        self._refunds.append(record)
        self._refunded_keys.add((record["order_id"].upper(), record["sku"]))
        return {"ok": True, "refund_id": refund_id, "amount": decision.amount}

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a support ticket after validating inputs."""
        clean_summary = (summary or "").strip()
        if len(clean_summary) < 1 or len(clean_summary) > 200:
            return {"ok": False, "error": "Summary must be 1 to 200 characters."}
        if category not in _ALLOWED_CATEGORIES:
            return {"ok": False, "error": "Invalid category."}
        if priority not in _ALLOWED_PRIORITIES:
            return {"ok": False, "error": "Invalid priority."}

        normalized_order_id: str | None = None
        if order_id is not None:
            normalized_order_id = normalize_order_id(order_id)
            if not normalized_order_id or not self._get_order_record(normalized_order_id):
                return {"ok": False, "error": "Order ID was not found."}

        ticket_id = f"T-{self._next_ticket:04d}"
        self._next_ticket += 1
        ticket = {
            "ticket_id": ticket_id,
            "summary": clean_summary,
            "category": category,
            "priority": priority,
            "order_id": normalized_order_id,
        }
        if self._conn is not None:
            self._conn.execute(
                "INSERT INTO store_tickets (num, ticket_id, summary, category, priority, order_id) VALUES (?, ?, ?, ?, ?, ?)",
                (int(ticket_id.split("-")[1]), ticket_id, clean_summary, category, priority, normalized_order_id),
            )
            self._conn.commit()
        self._tickets.append(ticket)
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return a copy of tickets for this store."""
        return [dict(ticket) for ticket in self._tickets]

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return a copy of refunds for this store."""
        return [dict(refund) for refund in self._refunds]
