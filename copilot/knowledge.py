"""Help center knowledge base: load, split, index and search help pages."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterator

from langchain_core.documents import Document

DEFAULT_FOLDER = "data/help"
DEFAULT_COLLECTION = "quickbasket_help"
DEFAULT_MAX_CHARS = 800
OVERLAP_CHARS = 100
FALLBACK_HEADING = "Overview"


def _title_from_content(content: str) -> str | None:
    """Return the page's level-one Markdown title, if present."""
    for line in content.splitlines():
        if line.startswith("# ") and not line.startswith("## "):
            return line[2:].strip()
    return None


def load_help_pages(folder: str | Path = DEFAULT_FOLDER) -> list[Document]:
    """Load every Markdown help page in ``folder`` as a LangChain Document.

    Each document carries ``file`` (the file name) and ``title`` (its ``# `` heading).
    Only files in this help folder are ever used as help-center source content.
    """
    path = Path(folder)
    if not path.is_dir():
        raise FileNotFoundError(f"Help folder not found: {path}")

    pages: list[Document] = []
    for file in sorted(path.glob("*.md")):
        content = file.read_text(encoding="utf-8")
        title = _title_from_content(content) or file.stem.replace("-", " ").strip()
        pages.append(
            Document(page_content=content, metadata={"file": file.name, "title": title})
        )
    return pages


def _sections(content: str) -> Iterator[tuple[str, str]]:
    """Yield ``(heading, body)`` pairs split at level-two Markdown headings."""
    heading = FALLBACK_HEADING
    lines: list[str] = []

    def body_text() -> str:
        return "\n".join(lines).strip()

    for line in content.splitlines():
        if line.startswith("## ") and not line.startswith("### "):
            body = body_text()
            if body:
                yield heading, body
            heading = line[3:].strip()
            lines = []
        elif line.startswith("# ") and not line.startswith("## "):
            continue
        else:
            lines.append(line)

    body = body_text()
    if body:
        yield heading, body


def _split_text(text: str, max_chars: int) -> list[str]:
    """Split ``text`` into pieces of at most ``max_chars`` with a small overlap."""
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    overlap = min(OVERLAP_CHARS, max(0, max_chars // 8))
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    pieces: list[str] = []
    remaining = text
    while len(remaining) > max_chars:
        cut = remaining.rfind(" ", overlap, max_chars)
        if cut <= overlap:
            cut = max_chars
        pieces.append(remaining[:cut].strip())
        remaining = remaining[cut - overlap :].lstrip()
    if remaining.strip():
        pieces.append(remaining.strip())
    return pieces


def split_pages(pages: list[Document], max_chars: int = DEFAULT_MAX_CHARS) -> list[Document]:
    """Split each help page at ``## `` headings, then by size with overlap.

    Every returned chunk keeps ``file``, ``title``, ``heading`` and ``source``
    (``"Title > Heading"``) in its metadata.
    """
    chunks: list[Document] = []
    for page in pages:
        title = str(page.metadata.get("title") or _title_from_content(page.page_content) or "Help")
        file_name = str(page.metadata.get("file", ""))
        for heading, body in _sections(page.page_content):
            for piece in _split_text(body, max_chars):
                chunks.append(
                    Document(
                        page_content=piece,
                        metadata={
                            "file": file_name,
                            "title": title,
                            "heading": heading,
                            "source": f"{title} > {heading}",
                        },
                    )
                )
    return chunks


def _normalize(values: list[float]) -> list[float]:
    """Return a unit-length vector so dot-product scores behave like cosine scores."""
    magnitude = sum(value * value for value in values) ** 0.5
    if magnitude == 0:
        return list(values)
    return [value / magnitude for value in values]
