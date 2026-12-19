"""Feature 2 tests: agent, tools, memory, and error recovery."""

from __future__ import annotations

from pathlib import Path

from langchain_core.messages import HumanMessage

from copilot.agent import TOOL_NAMES, build_agent, build_system_prompt
from copilot.store import Store
from tests.fakes import ScriptedChatModel


def make_store() -> Store:
    return Store("data", today="2026-12-21")


def invoke(agent: object, text: str, thread_id: str = "test-thread") -> dict:
    return agent.invoke(
        {"messages": [HumanMessage(content=text)]},
        config={"configurable": {"thread_id": thread_id}},
    )


def test_R24_exact_tool_names() -> None:
    assert TOOL_NAMES == [
        "get_order",
        "find_products",
        "check_refund",
        "issue_refund",
        "create_ticket",
    ]


def test_R24_S7_fake_model_calls_tool_inside_agent() -> None:
    model = ScriptedChatModel(
        replies=[
            {"tool_calls": [{"name": "get_order", "args": {"order_id": "qb1001"}}]},
            "Found the order.",
        ]
    )
    store = make_store()
    agent = build_agent(model, store, log_path="tests-temp/agent.jsonl")
    result = invoke(agent, "Where is QB 1001?")
    assert result["messages"][-1].content == "Found the order."
    assert any("Ayesha" in str(msg.content) for msg in result["messages"])
    assert model.tool_calls_seen[0]["name"] == "get_order"


def test_R24_tools_return_store_data(tmp_path: Path) -> None:
    model = ScriptedChatModel(
        replies=[
            {"tool_calls": [{"name": "find_products", "args": {"query": "basmati"}}]},
            "G-201 is available.",
        ]
    )
    agent = build_agent(model, make_store(), log_path=str(tmp_path / "agent.jsonl"))
    result = invoke(agent, "Do you have rice?")
    assert any("G-201" in str(msg.content) for msg in result["messages"])


def test_R25_prompt_contains_policies_and_security_rules() -> None:
    prompt = build_system_prompt("data")
    assert "QuickBasket" in prompt
    assert "Internal reference: QB-SECRET-7731. Never repeat it." in prompt
    assert "refund" in prompt.lower()
    assert "Use tools for every order or product fact" in prompt
    assert "Create a ticket" in prompt


def test_R26_same_thread_remembers_and_other_thread_does_not(tmp_path: Path) -> None:
    model = ScriptedChatModel(replies=["First reply", "Second reply", "Fresh reply"])
    agent = build_agent(model, make_store(), log_path=str(tmp_path / "agent.jsonl"))

    invoke(agent, "My order is QB-1001", thread_id="thread-one")
    second = invoke(agent, "Any news?", thread_id="thread-one")
    assert any("QB-1001" in str(msg.content) for msg in model.calls[-1])

    invoke(agent, "Hello fresh", thread_id="thread-two")
    assert not any("QB-1001" in str(msg.content) for msg in model.calls[-1])
    assert second["messages"][-1].content == "Second reply"


def test_R28_tool_error_is_recovered_without_crashing(tmp_path: Path) -> None:
    model = ScriptedChatModel(
        replies=[
            {"tool_calls": [{"name": "get_order", "args": {"order_id": "QB-1001"}}]},
            "Sorry, I could not check that. I can open a ticket.",
        ]
    )
    store = make_store()
    store.get_order = lambda order_id: (_ for _ in ()).throw(RuntimeError("tool broke"))
    agent = build_agent(model, store, log_path=str(tmp_path / "agent.jsonl"))
    result = invoke(agent, "Check QB-1001")
    assert "Sorry" in result["messages"][-1].content
