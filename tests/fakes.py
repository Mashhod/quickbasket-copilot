"""Offline scripted chat model for tests.

Returns replies queued in advance (plain text, AIMessage, or tool-call specs),
records every messages list it receives, and works with LangChain's
``create_agent`` including ``bind_tools``. Never uses the network.
"""

from __future__ import annotations

from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolCall
from langchain_core.outputs import ChatGeneration, ChatResult


class ScriptedChatModel(BaseChatModel):
    """A chat model that returns pre-scripted replies in order."""

    replies: list[Any]
    calls: list[list[BaseMessage]]
    bound_tools: list[Any]
    structured_schema: Any
    tool_calls_seen: list[dict[str, Any]]

    def __init__(self, replies: list[Any] | None = None, **kwargs: Any) -> None:
        super().__init__(
            replies=list(replies or []),
            calls=[],
            bound_tools=[],
            structured_schema=None,
            tool_calls_seen=[],
            **kwargs,
        )

    @property
    def _llm_type(self) -> str:
        return "scripted-fake"

    def bind_tools(
        self,
        tools: Any,
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> "ScriptedChatModel":
        """Record tools and return self so create_agent can call tools."""
        self.bound_tools = list(tools)
        return self

    def with_structured_output(self, schema: Any, **kwargs: Any) -> "ScriptedChatModel":
        """Support structured-output scripting for the triage bonus."""
        clone = ScriptedChatModel(replies=self.replies)
        clone.structured_schema = schema
        return clone

    def _next_reply(self) -> AIMessage:
        if not self.replies:
            return AIMessage(content="")
        item = self.replies.pop(0)
        if isinstance(item, AIMessage):
            return item
        if isinstance(item, str):
            return AIMessage(content=item)
        if isinstance(item, dict):
            if "tool_calls" in item:
                calls = []
                for index, call in enumerate(item["tool_calls"]):
                    calls.append(
                        ToolCall(
                            name=call["name"],
                            args=call.get("args", {}),
                            id=call.get("id", f"call_{index}"),
                        )
                    )
                return AIMessage(content=item.get("content", ""), tool_calls=calls)
            raise ValueError("dict reply must contain 'tool_calls'")
        return AIMessage(content=str(item))

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(list(messages))
        reply = self._next_reply()
        if self.structured_schema is not None and isinstance(reply, AIMessage):
            # Structured output tests use a scripted object as content.
            return ChatResult(generations=[ChatGeneration(message=reply)])
        for call in getattr(reply, "tool_calls", []):
            if isinstance(call, dict):
                self.tool_calls_seen.append(
                    {"name": call.get("name"), "args": call.get("args", {})}
                )
            else:
                self.tool_calls_seen.append({"name": call.name, "args": call.args})
        return ChatResult(generations=[ChatGeneration(message=reply)])


def scripted_structured_reply(value: Any) -> AIMessage:
    """Wrap a scripted object for structured-output fakes."""
    return AIMessage(content="", additional_kwargs={"structured": value})


# Keep a short alias commonly used in tests.
FakeModel = ScriptedChatModel
