"""Feature 4 tests: help center knowledge base (K1-K8)."""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from copilot.knowledge import load_help_pages, split_pages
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
    from copilot.knowledge import HelpSearch, build_index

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
    from copilot.knowledge import build_index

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
    from copilot.knowledge import HelpSearch, build_index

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


def test_K5a_rebuild_index_clears_and_reports_pages_and_chunks() -> None:
    from copilot.knowledge import build_index

    client = FakePineconeClient()
    embeddings = fake_embeddings()
    index = client.Index("quickbasket_help")
    index.upsert([{"id": "stale-page", "values": [1.0] * 64, "metadata": {"text": "old"}}])

    result = build_index(client, embeddings, collection="quickbasket_help", folder="data/help")

    expected_chunks = split_pages(load_help_pages("data/help"))
    assert result == {"pages": 20, "chunks": len(expected_chunks)}
    assert "stale-page" not in index.vectors
    assert index.describe_index_stats()["total_vector_count"] == len(expected_chunks)


def test_K5b_rebuild_index_twice_gives_same_counts_no_duplicates() -> None:
    from copilot.knowledge import build_index

    client = FakePineconeClient()
    embeddings = fake_embeddings()

    first = build_index(client, embeddings, collection="quickbasket_help", folder="data/help")
    first_ids = set(client.indexes["quickbasket_help"].vectors)
    second = build_index(client, embeddings, collection="quickbasket_help", folder="data/help")
    second_ids = set(client.indexes["quickbasket_help"].vectors)

    assert first == second
    assert first["pages"] == 20
    assert first["chunks"] == len(split_pages(load_help_pages("data/help")))
    assert first_ids == second_ids
    assert len(second_ids) == second["chunks"]


def test_K6a_search_returns_top_3_with_text_source_and_score() -> None:
    from copilot.knowledge import HelpSearch, build_index

    client = FakePineconeClient()
    embeddings = fake_embeddings()
    build_index(client, embeddings, collection="quickbasket_help", folder="data/help")
    search = HelpSearch(client, embeddings, collection="quickbasket_help", min_score=-1.0)

    query = (
        "We deliver across Karachi, including Gulshan-e-Iqbal, Gulistan-e-Jauhar, "
        "North Nazimabad, Nazimabad, Federal B Area, Clifton, DHA, PECHS, Saddar, Malir and Korangi."
    )
    result = search.search(query)

    assert result["error"] is None
    assert result["found"] is True
    assert len(result["results"]) == 3
    scores = [item["score"] for item in result["results"]]
    assert scores == sorted(scores, reverse=True)
    assert all(isinstance(item["score"], (int, float)) for item in result["results"])
    assert all(set(item) == {"text", "source", "file", "score"} for item in result["results"])
    best = result["results"][0]
    assert best["source"] == "Delivery areas > Areas we deliver to"
    assert best["file"] == "02-delivery-areas.md"
    assert "Clifton" in best["text"]


def test_K6b_search_finds_login_help_chunk() -> None:
    from copilot.knowledge import HelpSearch, build_index

    client = FakePineconeClient()
    embeddings = fake_embeddings()
    build_index(client, embeddings, collection="quickbasket_help", folder="data/help")
    search = HelpSearch(client, embeddings, collection="quickbasket_help", min_score=0.6)

    result = search.search(
        "Log in with your customer ID and the last 4 digits of your phone number."
        " After 5 wrong tries, logging in is locked for 10 minutes."
    )

    assert result["error"] is None
    assert result["found"] is True
    assert result["results"][0]["source"] == "Your account and logging in > Logging in to the chat"
    assert result["results"][0]["file"] == "14-account-and-login.md"
    assert "Log in with your customer ID and the last 4 digits of your phone number." in (
        result["results"][0]["text"]
    )


def test_K7a_below_cutoff_returns_not_found() -> None:
    from copilot.knowledge import HelpSearch, build_index

    client = FakePineconeClient()
    embeddings = fake_embeddings()
    build_index(client, embeddings, collection="quickbasket_help", folder="data/help")
    search = HelpSearch(client, embeddings, collection="quickbasket_help", min_score=0.6)

    result = search.search("Can you repair my laptop screen?")

    assert result == {"found": False, "results": [], "error": None}


def test_K8a_search_error_returns_clear_error_no_crash() -> None:
    from copilot.knowledge import HelpSearch

    class BrokenIndex:
        """Stand-in for an unavailable Pinecone index."""

        def query(self, **kwargs: object) -> dict[str, object]:
            raise RuntimeError("Pinecone service unavailable")

    search = HelpSearch(BrokenIndex(), fake_embeddings(), min_score=0.6)

    result = search.search("What time do riders deliver?")

    assert result["found"] is False
    assert result["results"] == []
    assert isinstance(result["error"], str)
    assert "unavailable" in result["error"].lower()


def test_K5c_cli_rebuild_index_uses_config_and_prints_counts(monkeypatch, capsys) -> None:
    from copilot import cli

    index = FakePineconeClient().Index("quickbasket_help")
    monkeypatch.setattr(cli, "get_embeddings", fake_embeddings)
    monkeypatch.setattr(cli, "get_vector_client", lambda: index)

    cli.main(["rebuild-index"])
    output = capsys.readouterr().out

    expected = split_pages(load_help_pages("data/help"))
    assert f"pages=20, chunks={len(expected)}" in output
    assert index.describe_index_stats()["total_vector_count"] == len(expected)

    cli.main([])
    usage = capsys.readouterr().out
    assert "chat" in usage and "logs" in usage and "rebuild-index" in usage
