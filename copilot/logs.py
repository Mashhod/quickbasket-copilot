"""Safe JSON Lines logging for the QuickBasket copilot."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii

SUMMARY_KEYS = (
    "messages_in",
    "messages_out",
    "tool_calls",
    "tool_errors",
    "blocked",
    "refunds_approved",
    "refunds_rejected",
    "errors",
)

TEXT_LIMIT = 500
GUARDRAIL_TEXT_LIMIT = 200


def _mask_value(value: Any) -> Any:
    """Recursively mask strings in nested dict/list values."""
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, dict):
        return {str(key): _mask_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask_value(item) for item in value]
    return value


def _cap_text(event: str, key: str, value: Any) -> Any:
    if not isinstance(value, str):
        return value
    limit = GUARDRAIL_TEXT_LIMIT if event == "guardrail_blocked" and key == "text" else TEXT_LIMIT
    return value[:limit]


def log_event(
    path: str | Path,
    event: str,
    level: str = "INFO",
    **fields: Any,
) -> dict[str, Any]:
    """Append one masked JSON line to ``path`` and return the event dict."""
    record: dict[str, Any] = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "event": event,
    }
    for key, value in fields.items():
        record[key] = _cap_text(event, key, _mask_value(value))

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def summarize_logs(path: str | Path) -> dict[str, int]:
    """Count required log events; return zeros when the file is missing."""
    summary = {key: 0 for key in SUMMARY_KEYS}
    target = Path(path)
    if not target.exists():
        return summary
    for line in target.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        event = record.get("event")
        if event == "message_in":
            summary["messages_in"] += 1
        elif event == "message_out":
            summary["messages_out"] += 1
        elif event == "tool_call":
            summary["tool_calls"] += 1
            if record.get("ok") is False:
                summary["tool_errors"] += 1
        elif event in {"guardrail_blocked", "prompt_leak_blocked"}:
            summary["blocked"] += 1
        elif event == "approval":
            tool = record.get("tool")
            decision = record.get("decision")
            if tool == "issue_refund" and decision in {"approve", "auto"}:
                summary["refunds_approved"] += 1
            elif tool == "issue_refund" and decision == "reject":
                summary["refunds_rejected"] += 1
        elif event == "error" or record.get("level") == "ERROR":
            summary["errors"] += 1
    return summary
