"""Command-line interface for QuickBasket support staff."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from copilot.agent import build_agent
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.logs import log_event, summarize_logs
from copilot.store import Store
from copilot.tickets import TicketDesk, approve_refund_ticket, reject_refund_ticket
import os
from dotenv import load_dotenv

LOG_PATH = "logs/copilot.jsonl"


def _reply_text(result: dict[str, Any]) -> str:
    """Return the last visible assistant message."""
    for message in reversed(result.get("messages", [])):
        if getattr(message, "type", None) == "ai" and not getattr(message, "tool_calls", None):
            return str(message.content)
    return "Sorry, I could not produce a reply."


def _run_chat(
    agent: Any,
    thread_id: str,
    text: str,
    resume: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run one chat turn (or resume an approval) and show tool steps."""
    config = {"configurable": {"thread_id": thread_id}}
    inp: Any = (
        Command(resume=resume)
        if resume is not None
        else {"messages": [HumanMessage(content=text)]}
    )
    final: dict[str, Any] = {"messages": []}
    for mode, payload in agent.stream(
        inp,
        config=config,
        stream_mode=["updates", "custom"],
    ):
        if mode != "updates" or not isinstance(payload, dict):
            continue
        if "__interrupt__" in payload:
            final["__interrupt__"] = payload["__interrupt__"]
            continue
        for node, state in payload.items():
            if not isinstance(state, dict):
                continue
            final.update(state)
            if node == "tools":
                for message in state.get("messages", []):
                    name = getattr(message, "name", None)
                    if name:
                        print(f"  [tool] {name}")
    return final


def _ask_approval(interrupts: Any) -> dict[str, Any]:
    """Show refund details and collect staff decisions for a pending interrupt."""
    actions: list[dict[str, Any]] = []
    if interrupts:
        value = getattr(interrupts[0], "value", {})
        actions = list(value.get("action_requests", []))

    decisions: list[dict[str, Any]] = []
    for action in actions:
        print("Refund approval needed:")
        print(f"  tool: {action.get('name', '')}")
        args = action.get("args", {})
        for key in ("order_id", "sku", "reason"):
            if key in args:
                print(f"  {key}: {args[key]}")
        while True:
            answer = input("Approve or reject? ").strip().lower()
            if answer in {"approve", "a", "yes", "y"}:
                decision = "approve"
                break
            if answer in {"reject", "r", "no", "n"}:
                decision = "reject"
                break
            print("Please type approve or reject.")
        reason = input("Reason: ").strip()
        decisions.append({"type": decision, "message": reason})
    return {"decisions": decisions}


def chat() -> None:
    """Start the interactive staff chat."""
    model = get_model()
    store = Store()
    agent = build_agent(model, store, log_path=LOG_PATH)
    thread_id = str(uuid.uuid4())
    print("QuickBasket Support Copilot. Type 'new' for a new chat, 'exit' to stop.")
    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return
        if text.lower() == "exit":
            print("Goodbye.")
            return
        if text.lower() == "new":
            thread_id = str(uuid.uuid4())
            print("Started a new chat.")
            continue

        log_event(LOG_PATH, "message_in", "INFO", text=text, chars=len(text), thread_id=thread_id)
        result = _run_chat(agent, thread_id, text)
        while result.get("__interrupt__"):
            decision = _ask_approval(result["__interrupt__"])
            result = _run_chat(agent, thread_id, text, resume=decision)
        reply = _reply_text(result)
        print(f"Copilot: {reply}")


def show_logs(last: int | None = None) -> None:
    """Print the log summary or the last readable log lines."""
    path = Path(LOG_PATH)
    if last is None:
        summary = summarize_logs(path)
        for key, value in summary.items():
            print(f"{key}: {value}")
        return
    if not path.exists():
        print("No logs yet.")
        return
    lines = path.read_text(encoding="utf-8").splitlines()[-last:]
    for line in lines:
        try:
            import json

            record = json.loads(line)
        except ValueError:
            print(line)
            continue
        thread = record.get("thread_id", "-")
        print(
            f"{record.get('time', '')} [{record.get('level', '')}] "
            f"{record.get('event', '')} thread={thread} "
            f"{record.get('text', record.get('tool', record.get('reason', '')))}"
        )


def rebuild_index() -> None:
    """Rebuild the Pinecone help index from data/help and print its counts."""
    from copilot.knowledge import build_index

    result = build_index(get_vector_client(), get_embeddings())
    print(f"Rebuilt help index: pages={result['pages']}, chunks={result['chunks']}")


def _default_db_path() -> str:
    load_dotenv()
    return os.getenv("DB_PATH", "db/quickbasket.db")


def _make_staff_store() -> Store:
    load_dotenv()
    return Store(data_dir="data", today=os.getenv("STORE_TODAY"), db_path=_default_db_path())


def _make_staff_desk() -> TicketDesk:
    return TicketDesk(db_path=_default_db_path(), log_path=LOG_PATH)


def staff_command(args: list[str]) -> None:
    """Handle staff desk commands (T11)."""
    if len(args) < 2:
        print("Usage: python -m copilot.cli staff {tickets|ticket|reply|status|approve|reject} ...")
        return
    sub = args[1]
    desk = _make_staff_desk()
    if sub == "tickets":
        tickets = desk.open_tickets()
        if not tickets:
            print("No open tickets.")
            return
        for ticket in tickets:
            print(
                f"{ticket['ticket_id']} [{ticket['priority']}] {ticket['status']} "
                f"{ticket.get('reason','')} {ticket.get('order_id') or '-'} - {ticket.get('summary','')}"
            )
        return
    if sub == "ticket":
        if len(args) < 3:
            print("Usage: python -m copilot.cli staff ticket T-0001")
            return
        ticket = desk.get(args[2])
        if ticket is None:
            print("Ticket not found.")
            return
        for key in [
            "ticket_id", "customer_id", "order_id", "category", "priority", "status", "reason",
            "summary", "chat_summary", "created_at", "updated_at", "staff_reply", "internal_note",
            "refund_sku", "refund_amount",
        ]:
            if key in ticket:
                print(f"{key}: {ticket.get(key)}")
        return
    if sub == "reply":
        if len(args) < 4:
            print('Usage: python -m copilot.cli staff reply T-0001 "Your rider is on the way"')
            return
        result = desk.reply(args[2], args[3])
        print(result.get("status") if result.get("ok") else result.get("error", "Could not reply."))
        return
    if sub == "status":
        if len(args) < 4:
            print("Usage: python -m copilot.cli staff status T-0001 resolved")
            return
        result = desk.set_status(args[2], args[3])
        print("ok" if result.get("ok") else result.get("error", "Could not update status."))
        return
    if sub == "approve":
        if len(args) < 3:
            print("Usage: python -m copilot.cli staff approve T-0001")
            return
        store = _make_staff_store()
        result = approve_refund_ticket(desk, store, args[2])
        if result.get("ok"):
            print(f"approved refund_id={result.get('refund_id')} amount={result.get('amount')}")
        else:
            print(result.get("error", "Could not approve refund."))
        return
    if sub == "reject":
        if len(args) < 4:
            print('Usage: python -m copilot.cli staff reject T-0001 "reason"')
            return
        result = reject_refund_ticket(desk, args[2], args[3])
        print("ok" if result.get("ok") else result.get("error", "Could not reject refund."))
        return
    print(f"Unknown staff command: {sub}")


def main(argv: list[str] | None = None) -> None:
    """Route CLI commands."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("Usage: python -m copilot.cli {chat|logs|triage|rebuild-index|staff}")
        return
    if args[0] == "chat":
        chat()
    elif args[0] == "rebuild-index":
        rebuild_index()
    elif args[0] == "staff":
        staff_command(args)
    elif args[0] == "logs":
        last: int | None = None
        if len(args) >= 3 and args[1] == "--last":
            try:
                last = int(args[2])
            except ValueError:
                print("--last needs a number")
                return
        show_logs(last)
    elif args[0] == "triage":
        print("Ticket triage is a bonus feature and is not enabled yet.")
    else:
        print(f"Unknown command: {args[0]}")


if __name__ == "__main__":
    main()
