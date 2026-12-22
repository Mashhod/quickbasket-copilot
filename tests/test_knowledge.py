"""Feature 4 tests: help center knowledge base (K1-K8)."""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from copilot.knowledge import HelpSearch, build_index, load_help_pages, split_pages
from tests.fakes import FakePineconeClient, fake_embeddings, memory_pinecone


def test_K1a_help_answers_use_only_data_help_source() -> None:
    pages = load_help_pages("data/help")

    files = {page.metadata["file"] for page in pages}
    assert len(pages) == 20
    assert files == {path.name for path in Path("data/help").glob("*.md")}

    delivery = next(page for page in pages if page.metadata["file"] == "03-delivery-times-and-fees.md")
    assert delivery.metadata["title"] == "Delivery times and fees"
    assert (
        "The delivery fee is Rs 150 per order. Delivery is free when the items in your order cost Rs 5,000 or more."
        in delivery.page_content
    )
    assert all(page.metadata["file"].endswith(".md") for page in pages)


def test_K2a_split_pages_keeps_title_and_heading_metadata() -> None:
    pages = load_help_pages("data/help")
    refund = next(page for page in pages if page.metadata["file"] == "07-refund-policy.md")

    chunks = split_pages([refund])

    headings = {chunk.metadata["heading"] for chunk in chunks}
    assert {
        "Who can get a refund",
        "Reasons we accept",
        "How refunds are approved",
        "How refunds are paid",
    }.issubset(headings)
    assert all(chunk.metadata["title"] == "Refund policy" for chunk in chunks)
    assert all(chunk.metadata["file"] == "07-refund-policy.md" for chunk in chunks)

    paid = next(chunk for chunk in chunks if chunk.metadata["heading"] == "How refunds are paid")
    assert paid.metadata["source"] == "Refund policy > How refunds are paid"
    assert "Approved refunds reach you in 3 to 5 working days." in paid.page_content


def test_K2b_split_pages_splits_long_sections_with_overlap_and_max_chars() -> None:
    long_text = " ".join(
        [f"Sentence {i}: QuickBasket delivers groceries and home items across Karachi." for i in range(60)]
    )
    page = Document(
        page_content="# Test Help Page\n\n## Long Section\n" + long_text,
        metadata={"file": "test-long.md", "title": "Test Help Page"},
    )

    chunks = split_pages([page], max_chars=800)

    assert len(chunks) > 1
    assert all(len(chunk.page_content) <= 800 for chunk in chunks)
    assert all(chunk.metadata["file"] == "test-long.md" for chunk in chunks)
    assert all(chunk.metadata["title"] == "Test Help Page" for chunk in chunks)
    assert all(chunk.metadata["heading"] == "Long Section" for chunk in chunks)
    assert all(chunk.metadata["source"] == "Test Help Page > Long Section" for chunk in chunks)
    assert all(chunk.page_content.strip() for chunk in chunks)

    for first, second in zip(chunks, chunks[1:]):
        tail = first.page_content[-60:].strip()
        assert any(tail[-n:] in second.page_content for n in (60, 40, 25, 15))


def test_K3a_build_and_search_use_same_embedding_model() -> None:
    embeddings = fake_embeddings()
    index = memory_pinecone("quickbasket_help")
    calls: dict[str, list[str]] = {"documents": [], "queries": []}

    class SpyEmbeddings:
        """Record which texts are embedded while delegating to the fake model."""

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            calls["documents"].extend(texts)
            return embeddings.embed_documents(texts)

        def embed_query(self, text: str) -> list[float]:
            calls["queries"].append(text)
            return embeddings.embed_query(text)

    spy = SpyEmbeddings()
    build_index(index, spy, collection="quickbasket_help", folder="data/help")

    fee_text = (
        "The delivery fee is Rs 150 per order. Delivery is free when the items in your order "
        "cost Rs 5,000 or more."
    )
    HelpSearch(index, spy).search("Is delivery free for big orders?")
    exact = HelpSearch(index, spy).search(fee_text)

    assert fee_text in calls["documents"]
    assert calls["queries"] == ["Is delivery free for big orders?", fee_text]
    assert exact["found"] is True
    assert exact["results"][0]["source"] == "Delivery times and fees > Delivery fee"


def test_K4a_build_index_stores_chunks_in_configured_pinecone_index() -> None:
    client = FakePineconeClient()
    embeddings = fake_embeddings()
    pages = load_help_pages("data/help")
    chunks = split_pages(pages)

    result = build_index(client, embeddings, collection="quickbasket_help", folder="data/help")

    index = client.indexes["quickbasket_help"]
    assert result == {"pages": len(pages), "chunks": len(chunks)}
    assert len(pages) == 20
    assert index.describe_index_stats()["total_vector_count"] == len(chunks)
    vectors = list(index.vectors.values())
    assert all(len(vector["values"]) == 64 for vector in vectors)
    assert all(vector["metadata"]["text"] for vector in vectors)
    assert "Delivery times and fees > Delivery fee" in {
        vector["metadata"]["source"] for vector in vectors
    }
    match = index.query(vector=embeddings.embed_query(chunks[0].page_content), top_k=1)[
        "matches"
    ][0]
    assert match["score"] > 0.99
    assert match["metadata"]["text"] == chunks[0].page_content


def test_K4b_search_uses_configured_server_side_pinecone_setup(monkeypatch) -> None:
    import langchain_google_genai
    import pinecone

    from copilot.config import get_embeddings, get_vector_client

    captured: dict[str, object] = {}
    client = FakePineconeClient()

    class FakePinecone:
        """Stand-in for the server-side Pinecone client."""

        def __init__(self, **kwargs: object) -> None:
            captured["credentials"] = kwargs

        def Index(self, name: str):  # noqa: N802 - Pinecone client shape
            captured["index_name"] = name
            return client.Index(name)

    class FakeEmbeddings:
        """Stand-in for the configured Gemini embeddings model."""

        def __init__(self, **kwargs: object) -> None:
            captured["embeddings"] = kwargs

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return fake_embeddings().embed_documents(texts)

        def embed_query(self, text: str) -> list[float]:
            return fake_embeddings().embed_query(text)

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key")
    monkeypatch.setenv("EMBEDDING_MODEL", "gemini-embedding-001")
    monkeypatch.setenv("EMBEDDING_DIM", "768")
    monkeypatch.setenv("PINECONE_API_KEY", "pinecone-test-key")
    monkeypatch.setenv("PINECONE_INDEX", "quickbasket_help")
    monkeypatch.delenv("PINECONE_HOST", raising=False)
    monkeypatch.setattr(langchain_google_genai, "GoogleGenerativeAIEmbeddings", FakeEmbeddings)
    monkeypatch.setattr(pinecone, "Pinecone", FakePinecone)

    embeddings = get_embeddings()
    index = get_vector_client()
    assert build_index(index, embeddings)["pages"] == 20

    result = HelpSearch(index, embeddings).search(
        "The delivery fee is Rs 150 per order. Delivery is free when the items in your order "
        "cost Rs 5,000 or more."
    )

    assert captured["credentials"] == {"api_key": "pinecone-test-key"}
    assert captured["index_name"] == "quickbasket_help"
    assert captured["embeddings"] == {
        "model": "gemini-embedding-001",
        "google_api_key": "test-key",
        "output_dimensionality": 768,
    }
    assert result["found"] is True
    assert result["results"][0]["file"] == "03-delivery-times-and-fees.md"
