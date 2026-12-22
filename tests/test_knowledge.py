"""Feature 4 tests: help center knowledge base (K1-K8)."""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from copilot.knowledge import load_help_pages, split_pages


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
