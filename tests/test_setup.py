"""Basic setup/contract smoke tests for Feature 1 scaffolding."""

from __future__ import annotations

import json
from pathlib import Path

from copilot.config import get_embeddings, get_model, get_vector_client, store_today
from copilot.safety import check_input, mask_pii
from copilot.store import Store, normalize_order_id
from tests.fakes import fake_embeddings, memory_pinecone


def test_setup_data_files_load() -> None:
    data_dir = Path("data")
    orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((data_dir / "products.json").read_text(encoding="utf-8"))
    assert len(orders) == 25
    assert len(products) == 20


def test_setup_contract_functions_exist() -> None:
    assert callable(get_model)
    assert callable(store_today)
    assert callable(mask_pii)
    assert callable(check_input)
    assert callable(normalize_order_id)
    assert Store("data", today="2026-12-21").today.isoformat() == "2026-12-21"


def test_setup_phase2_fake_embeddings_are_deterministic() -> None:
    embeddings = fake_embeddings()
    first = embeddings.embed_query("refund policy")
    second = embeddings.embed_query("refund policy")
    third = embeddings.embed_query("where is my order")

    assert len(first) == 64
    assert first == second
    assert first != third


def test_setup_phase2_memory_pinecone_upsert_and_query() -> None:
    index = memory_pinecone("quickbasket_help")
    index.upsert(
        [
            {
                "id": "chunk-1",
                "values": [1.0, 0.0, 0.0],
                "metadata": {"file": "07-refund-policy.md", "source": "Refund policy > Fresh items"},
            },
            {
                "id": "chunk-2",
                "values": [0.0, 1.0, 0.0],
                "metadata": {"file": "01-delivery.md", "source": "Delivery > Areas"},
            },
        ]
    )

    result = index.query(vector=[0.9, 0.1, 0.0], top_k=2, include_metadata=True)

    assert result["matches"][0]["id"] == "chunk-1"
    assert result["matches"][0]["metadata"]["file"] == "07-refund-policy.md"
    assert result["matches"][0]["score"] > result["matches"][1]["score"]
    assert index.describe_index_stats()["total_vector_count"] == 2


def test_setup_phase2_config_reads_pinecone_and_embedding_settings(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeEmbeddings:
        def __init__(self, **kwargs: object) -> None:
            captured["embeddings"] = kwargs

    class FakeIndex:
        def __init__(self, name: str) -> None:
            self.name = name

        def describe_index_stats(self) -> dict[str, int]:
            return {"total_vector_count": 0}

    class FakePinecone:
        def __init__(self, **kwargs: object) -> None:
            captured["pinecone"] = kwargs

        def Index(self, name: str) -> FakeIndex:  # noqa: N802 - Pinecone client shape
            captured["index_name"] = name
            return FakeIndex(name)

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")
    monkeypatch.setenv("PINECONE_API_KEY", "pinecone-test-key")
    monkeypatch.setenv("PINECONE_INDEX", "quickbasket_help")
    monkeypatch.delenv("PINECONE_HOST", raising=False)

    import langchain_google_genai
    import pinecone

    monkeypatch.setattr(langchain_google_genai, "GoogleGenerativeAIEmbeddings", FakeEmbeddings)
    monkeypatch.setattr(pinecone, "Pinecone", FakePinecone)

    embeddings = get_embeddings()
    index = get_vector_client()

    assert isinstance(embeddings, FakeEmbeddings)
    assert captured["embeddings"] == {
        "model": "gemini-embedding-001",
        "google_api_key": "test-key",
        "output_dimensionality": 768,
    }
    assert captured["pinecone"] == {"api_key": "pinecone-test-key"}
    assert captured["index_name"] == "quickbasket_help"
    assert isinstance(index, FakeIndex)
    assert index.name == "quickbasket_help"
