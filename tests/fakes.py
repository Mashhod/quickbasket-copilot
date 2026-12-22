"""Offline scripted chat model for tests.

Returns replies queued in advance (plain text, AIMessage, or tool-call specs),
records every messages list it receives, and works with LangChain's
``create_agent`` including ``bind_tools``. Never uses the network.
"""

from __future__ import annotations

from typing import Any

from langchain_core.embeddings import DeterministicFakeEmbedding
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


def fake_embeddings(size: int = 64) -> DeterministicFakeEmbedding:
    """Return deterministic offline embeddings for tests."""
    return DeterministicFakeEmbedding(size=size)


class FakePineconeIndex:
    """In-memory Pinecone-like index for tests (no network)."""

    def __init__(self) -> None:
        self.vectors: dict[str, dict[str, Any]] = {}

    def upsert(self, vectors: list[dict[str, Any]] | tuple[dict[str, Any], ...]) -> dict[str, int]:
        items = list(vectors)
        for item in items:
            vector_id = str(item["id"])
            self.vectors[vector_id] = {
                "id": vector_id,
                "values": list(item.get("values", [])),
                "metadata": dict(item.get("metadata", {})),
            }
        return {"upserted_count": len(items)}

    def query(
        self,
        *,
        vector: list[float],
        top_k: int = 3,
        include_metadata: bool = True,
        filter: dict[str, Any] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        scored: list[dict[str, Any]] = []
        for item in self.vectors.values():
            metadata = item.get("metadata", {})
            if filter and not all(metadata.get(k) == v for k, v in filter.items()):
                continue
            values = list(item.get("values", []))
            score = sum(a * b for a, b in zip(vector, values))
            match: dict[str, Any] = {"id": item["id"], "score": float(score)}
            if include_metadata:
                match["metadata"] = dict(metadata)
            scored.append(match)
        scored.sort(key=lambda row: row["score"], reverse=True)
        return {"matches": scored[:top_k]}

    def delete(self, ids: list[str] | None = None, delete_all: bool = False) -> dict[str, bool]:
        if delete_all:
            self.vectors.clear()
        elif ids:
            for vector_id in ids:
                self.vectors.pop(str(vector_id), None)
        return {"ok": True}

    def describe_index_stats(self) -> dict[str, Any]:
        return {"total_vector_count": len(self.vectors), "namespaces": {}}


class FakePineconeClient:
    """Minimal in-memory Pinecone-like client for config/tests."""

    def __init__(self) -> None:
        self.indexes: dict[str, FakePineconeIndex] = {}

    def Index(self, name: str) -> FakePineconeIndex:  # noqa: N802 - Pinecone client shape
        if name not in self.indexes:
            self.indexes[name] = FakePineconeIndex()
        return self.indexes[name]

    def list_indexes(self) -> list[dict[str, str]]:
        return [{"name": name} for name in self.indexes]


def memory_pinecone(index_name: str = "quickbasket_help") -> FakePineconeIndex:
    """Return an in-memory fake Pinecone index (no network)."""
    return FakePineconeClient().Index(index_name)


# Keep a short alias commonly used in tests.
FakeModel = ScriptedChatModel
