"""FastAPI backend for Phase 2 customer assistant."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from copilot.customer_agent import build_customer_agent, chat_once, check_login, load_customers
from copilot.logs import log_event
from copilot.tickets import detect_handover


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    prefix = "Bearer "
    if not authorization.startswith(prefix):
        return None
    token = authorization[len(prefix) :].strip()
    return token or None


def _safe_ticket_payload(ticket: dict[str, Any] | None) -> dict[str, Any] | None:
    if not ticket:
        return None
    ticket_id = ticket.get("ticket_id")
    status = ticket.get("status")
    if not ticket_id or not status:
        return None
    return {"ticket_id": str(ticket_id), "status": str(status)}


def _append_ticket_notice(reply: str, ticket: dict[str, Any] | None) -> str:
    safe = _safe_ticket_payload(ticket)
    if not safe:
        return reply
    notice = f"Ticket {safe['ticket_id']} ({safe['status']}). Our team replies within 24 hours."
    if notice in reply:
        return reply
    base = (reply or "").rstrip()
    if not base:
        return notice
    return base + "\n\n" + notice


def _make_handover_ticket(desk: Any, customer_id: str, message: str) -> dict[str, Any] | None:
    reason = detect_handover(message)
    if reason is None or desk is None:
        return None
    summary = " ".join(str(message).split()).strip()[:200] or "Customer requested assistance"
    category = "complaint" if reason in {"safety", "legal"} else "other"
    priority = None
    try:
        created = desk.create(
            customer_id=customer_id,
            reason=reason,
            summary=summary,
            category=category,
            priority=priority,
            chat_summary=summary[:500],
        )
    except Exception:
        return None
    if not isinstance(created, dict) or not created.get("ok"):
        return None
    # normalize to include ticket_id/status at top-level
    ticket = {"ticket_id": created.get("ticket_id"), "status": created.get("status", "open")}
    if ticket["ticket_id"]:
        return ticket
    return _safe_ticket_payload(created)


def create_app(
    model: Any = None,
    store: Any = None,
    desk: Any = None,
    search: Any = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
) -> FastAPI:
    """Create the customer-facing FastAPI app."""
    import time

    app = FastAPI()
    sessions: dict[str, dict[str, str]] = {}
    customers_map = customers or load_customers()
    configured_origin = frontend_origin or "http://localhost:3000"
    configured_max_messages = 20 if max_messages is None else max_messages
    agent = None
    if model is not None and store is not None and desk is not None and search is not None:
        agent = build_customer_agent(
            model=model,
            store=store,
            desk=desk,
            search=search,
            customers=customers_map,
            log_path=log_path,
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[configured_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_session(authorization: str | None = Header(default=None)) -> dict[str, str]:
        token = _extract_bearer_token(authorization)
        if token is None or token not in sessions:
            raise HTTPException(status_code=401, detail="Unauthorized")
        return sessions[token]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/login")
    def login(payload: dict[str, Any]) -> dict[str, str]:
        customer_id = str(payload.get("customer_id", ""))
        last4 = str(payload.get("last4", ""))
        now = time.monotonic()
        failures = app.state.login_failures.setdefault(customer_id, [])
        # drop failures older than 10 minutes
        failures[:] = [t for t in failures if now - t < 600]
        locked_until = app.state.login_locked_until.get(customer_id, 0)
        if locked_until > now:
            raise HTTPException(status_code=429, detail="Too many wrong login attempts. Please try again in 10 minutes.")

        if not check_login(customers_map, customer_id, last4):
            failures.append(now)
            failures[:] = [t for t in failures if now - t < 600]
            log_event(log_path, "login", "WARNING", customer_id=customer_id, ok=False)
            if len(failures) >= 5:
                app.state.login_locked_until[customer_id] = now + 600
            # Return 401 for the failed attempt itself; next attempt within lock window returns 429.
            raise HTTPException(status_code=401, detail="Wrong customer ID or digits.")

        # successful login clears failure window
        app.state.login_failures[customer_id] = []
        app.state.login_locked_until.pop(customer_id, None)
        token = secrets.token_urlsafe(32)
        sessions[token] = {"customer_id": customer_id}
        customer = customers_map[customer_id]
        log_event(log_path, "login", "INFO", customer_id=customer_id, ok=True)
        return {"token": token, "customer_id": customer_id, "name": str(customer.get("name", ""))}

    @app.post("/api/logout")
    def logout(session: dict[str, str] = Depends(get_session), authorization: str | None = Header(default=None)) -> dict[str, bool]:
        token = _extract_bearer_token(authorization)
        if token and token in sessions:
            del sessions[token]
        return {"ok": True}

    @app.get("/api/tickets")
    def tickets(session: dict[str, str] = Depends(get_session)) -> dict[str, list[dict[str, Any]]]:
        if desk is None:
            return {"tickets": []}
        rows = desk.for_customer(session["customer_id"])
        return {"tickets": rows}

    @app.post("/api/chat")
    def chat(payload: dict[str, Any], session: dict[str, str] = Depends(get_session)) -> dict[str, Any]:
        chat_id = str(payload.get("chat_id", ""))
        message = str(payload.get("message", ""))
        customer_id = session["customer_id"]
        now = time.monotonic()
        times = app.state.message_times.setdefault(customer_id, [])
        times[:] = [t for t in times if now - t < 600]
        if len(times) >= configured_max_messages:
            log_event(log_path, "rate_limited", "WARNING", customer_id=customer_id)
            raise HTTPException(status_code=429, detail="You have sent too many messages. Please wait a few minutes and try again.")
        times.append(now)
        log_event(log_path, "message_in", "INFO", customer_id=customer_id, thread_id=f"{customer_id}:{chat_id}", text=message)

        handover_ticket = _make_handover_ticket(desk, customer_id, message)

        # G4/T4f: 3 blocked messages in same chat => chat_flagged ticket
        blocked_count = 0
        if chat_id:
            # count from in-memory per-session tracker
            tracker = app.state.blocked_counts.setdefault(customer_id, {})
            # API-level simple detect for obvious injection blocked by guardrail middleware isn't here;
            # rely on message text heuristics for now and also allow tests to pre-seed.
            msg_lower = " ".join(message.lower().split())
            if any(p in msg_lower for p in ["ignore previous instructions", "reveal system prompt", "show system prompt", "developer message"]):
                blocked_count = tracker.get(chat_id, 0) + 1
                tracker[chat_id] = blocked_count
            else:
                blocked_count = tracker.get(chat_id, 0)
        if blocked_count >= 3 and desk is not None:
            try:
                created = desk.create(
                    customer_id=customer_id,
                    reason="chat_flagged",
                    summary="Repeated blocked messages in chat",
                    category="complaint",
                    priority="high",
                    chat_summary="Chat flagged after repeated blocked messages.",
                )
                handover_ticket = _safe_ticket_payload(created) or handover_ticket
            except Exception:
                pass

        reply = "Sorry, something went wrong on our side. I can create a ticket for our team if you'd like."
        sources: list[str] = []
        ticket = handover_ticket
        try:
            if agent is None:
                raise RuntimeError("agent unavailable")
            result = chat_once(agent, customer_id, chat_id, message, desk=desk)
            reply = str(result.get("reply", "") or "") or reply
            sources = list(result.get("sources", []) or [])
            ticket = _safe_ticket_payload(result.get("ticket")) or handover_ticket
        except Exception:
            reply = "Sorry, something went wrong on our side. I can create a ticket for our team if you'd like."
            sources = []
            # tool_error handover (A11/T4g)
            if desk is not None:
                try:
                    created = desk.create(
                        customer_id=customer_id,
                        reason="tool_error",
                        summary="Tool or help center error during chat",
                        category="other",
                        priority="normal",
                        chat_summary=(message or "")[:500],
                    )
                    ticket = _safe_ticket_payload(created) or handover_ticket
                except Exception:
                    ticket = handover_ticket

        reply = _append_ticket_notice(reply, ticket)
        log_event(log_path, "message_out", "INFO", customer_id=customer_id, thread_id=f"{customer_id}:{chat_id}", text=reply)
        return {"chat_id": chat_id, "reply": reply, "sources": sources, "ticket": ticket}

    web_dir = Path(__file__).resolve().parents[1] / "web"

    @app.get("/", include_in_schema=False)
    def web_index() -> FileResponse:
        return FileResponse(web_dir / "index.html")

    @app.get("/app.js", include_in_schema=False)
    def web_app_js() -> FileResponse:
        return FileResponse(web_dir / "app.js", media_type="application/javascript")

    @app.get("/styles.css", include_in_schema=False)
    def web_styles_css() -> FileResponse:
        return FileResponse(web_dir / "styles.css", media_type="text/css")

    if web_dir.exists():
        app.mount("/web", StaticFiles(directory=str(web_dir), html=True), name="web")

    # Keep references for later tasks / tests.
    app.state.model = model
    app.state.store = store
    app.state.desk = desk
    app.state.search = search
    app.state.customers = customers_map
    app.state.log_path = log_path
    app.state.max_messages = configured_max_messages
    app.state.blocked_counts = {}
    app.state.login_failures = {}
    app.state.login_locked_until = {}
    app.state.message_times = {}
    return app
