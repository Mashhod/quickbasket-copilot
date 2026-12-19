"""Feature 2 tests: masked JSONL logs and summaries (L1-L8)."""

from __future__ import annotations

import json
from pathlib import Path

from copilot.logs import log_event, summarize_logs


def read_lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_L1_L2_log_event_writes_json_line(tmp_path: Path) -> None:
    path = tmp_path / "logs" / "copilot.jsonl"
    event = log_event(path, "message_in", "INFO", text="hello", chars=5, thread_id="t1")
    assert event["level"] == "INFO"
    assert event["event"] == "message_in"
    assert event["thread_id"] == "t1"
    assert "time" in event
    lines = read_lines(path)
    assert len(lines) == 1
    assert lines[0] == event


def test_L4_mask_pii_in_log_event_text_and_nested_args(tmp_path: Path) -> None:
    path = tmp_path / "logs.jsonl"
    log_event(
        path,
        "tool_call",
        "INFO",
        args={"note": "call 0300-1234567", "items": ["a@b.com", "12345-1234567-1"]},
        thread_id="t2",
    )
    line = read_lines(path)[0]
    dumped = json.dumps(line)
    assert "[PHONE]" in dumped
    assert "[EMAIL]" in dumped
    assert "[CNIC]" in dumped
    assert "0300-1234567" not in dumped
    assert "a@b.com" not in dumped
    assert "12345-1234567-1" not in dumped


def test_L4_message_text_is_capped(tmp_path: Path) -> None:
    path = tmp_path / "logs.jsonl"
    long_text = "x" * 700
    event = log_event(path, "message_in", "INFO", text=long_text, thread_id="t3")
    assert len(event["text"]) == 500
    blocked = log_event(
        path, "guardrail_blocked", "WARNING", text="y" * 300, rule="jailbreak", thread_id="t3"
    )
    assert len(blocked["text"]) == 200


def test_L3_all_event_names_and_levels_are_written(tmp_path: Path) -> None:
    path = tmp_path / "logs.jsonl"
    events = [
        ("message_in", "INFO"),
        ("message_out", "INFO"),
        ("tool_call", "INFO"),
        ("approval", "INFO"),
        ("guardrail_blocked", "WARNING"),
        ("prompt_leak_blocked", "WARNING"),
        ("chat_flagged", "WARNING"),
        ("error", "ERROR"),
    ]
    for name, level in events:
        log_event(path, name, level, thread_id="t4")
    lines = read_lines(path)
    assert [(line["event"], line["level"]) for line in lines] == events


def test_L5_tool_call_fields(tmp_path: Path) -> None:
    path = tmp_path / "logs.jsonl"
    log_event(
        path,
        "tool_call",
        "INFO",
        tool="get_order",
        args={"order_id": "QB-1001"},
        ok=True,
        ms=12,
        thread_id="t5",
    )
    line = read_lines(path)[0]
    assert line["tool"] == "get_order"
    assert line["args"] == {"order_id": "QB-1001"}
    assert line["ok"] is True
    assert line["ms"] == 12


def test_L6_approval_decision_and_reason(tmp_path: Path) -> None:
    path = tmp_path / "logs.jsonl"
    log_event(
        path,
        "approval",
        "INFO",
        tool="issue_refund",
        decision="reject",
        reason="Not approved by staff",
        thread_id="t6",
    )
    line = read_lines(path)[0]
    assert line["decision"] == "reject"
    assert line["reason"] == "Not approved by staff"


def test_L7_summary_counts_events(tmp_path: Path) -> None:
    path = tmp_path / "logs.jsonl"
    log_event(path, "message_in", "INFO", thread_id="s")
    log_event(path, "message_in", "INFO", thread_id="s")
    log_event(path, "message_out", "INFO", thread_id="s")
    log_event(path, "tool_call", "INFO", tool="get_order", ok=True, thread_id="s")
    log_event(path, "tool_call", "INFO", tool="get_order", ok=False, thread_id="s")
    log_event(path, "guardrail_blocked", "WARNING", thread_id="s")
    log_event(path, "prompt_leak_blocked", "WARNING", thread_id="s")
    log_event(
        path, "approval", "INFO", tool="issue_refund", decision="approve", thread_id="s"
    )
    log_event(
        path, "approval", "INFO", tool="issue_refund", decision="auto", thread_id="s"
    )
    log_event(
        path, "approval", "INFO", tool="issue_refund", decision="reject", thread_id="s"
    )
    log_event(path, "error", "ERROR", where="tool", error="boom", thread_id="s")

    summary = summarize_logs(path)
    assert summary == {
        "messages_in": 2,
        "messages_out": 1,
        "tool_calls": 2,
        "tool_errors": 1,
        "blocked": 2,
        "refunds_approved": 2,
        "refunds_rejected": 1,
        "errors": 1,
    }


def test_L7_missing_log_file_returns_zeros(tmp_path: Path) -> None:
    assert summarize_logs(tmp_path / "missing.jsonl") == {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }
