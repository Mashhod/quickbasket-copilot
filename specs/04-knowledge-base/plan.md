# Plan: Help center knowledge base

- Spec: specs/04-knowledge-base/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build Feature 4 as a small offline-testable knowledge module in `copilot/knowledge.py` (no model calls, no web code). Load help Markdown pages from `data/help/`, split into heading-based chunks (then size-limited chunks), embed with the configured embeddings, and store/search vectors in the configured Pinecone index through injected client/embeddings. Add `rebuild-index` CLI support and write tests first using fake embeddings + in-memory fake Pinecone (no real Gemini/Pinecone/network). Phase 1 behavior stays unchanged.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/knowledge.py` | new | Loads help pages, splits chunks, builds Pinecone index, and searches help chunks (`load_help_pages`, `split_pages`, `build_index`, `HelpSearch.search`). |
| `copilot/cli.py` | changed | Adds `rebuild-index` command that builds the help index and prints page/chunk counts. |
| `copilot/config.py` | existing (Phase 2 setup) | Provides `get_embeddings()` and `get_vector_client()` used by rebuild-index/real runs; no feature logic added here. |
| `tests/test_knowledge.py` | new | Offline tests for K1-K8 acceptance criteria (one test per criterion) using fake embeddings + in-memory fake Pinecone. |
| `tests/fakes.py` | existing (Phase 2 setup) | Provides `fake_embeddings()` and in-memory fake Pinecone helpers used by knowledge tests. |
| `specs/04-knowledge-base/spec.md` | changed later | Status updated to Done only after all tests pass. |

## 3. Data
Help page (loaded):
```json
{
  "page_content": "# Refund policy\n\n## How refunds are paid\nApproved refunds reach you in 3 to 5 working days. The delivery fee is not refunded.\n",
  "metadata": {"file": "07-refund-policy.md", "title": "Refund policy"}
}
```

Chunk (indexed):
```json
{
  "text": "Approved refunds reach you in 3 to 5 working days. The delivery fee is not refunded.",
  "metadata": {
    "file": "07-refund-policy.md",
    "title": "Refund policy",
    "heading": "How refunds are paid",
    "source": "Refund policy > How refunds are paid"
  }
}
```

Search result:
```json
{
  "found": true,
  "results": [
    {"text": "...", "source": "Delivery areas > Areas we deliver to", "file": "02-delivery-areas.md", "score": 0.91}
  ],
  "error": null
}
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_help_pages(folder="data/help")` | folder path | One LangChain `Document` per `.md` file with metadata `file` and `title` | K1, K2 |
| `split_pages(pages, max_chars=800)` | pages, max chunk chars | Chunk `Document`s with metadata `file`, `title`, `heading`, `source` (`"Title > Heading"`) | K1, K2 |
| `build_index(client, embeddings, collection="quickbasket_help", folder="data/help")` | Pinecone client/index handle, embeddings, collection name, folder | `{"pages": int, "chunks": int}` after clearing and rebuilding index | K1, K3, K4, K5 |
| `HelpSearch(client, embeddings, collection="quickbasket_help", min_score=0.6)` | client/index handle, embeddings, collection name, score cutoff | `HelpSearch` object configured for search | K4, K6, K7, K8 |
| `HelpSearch.search(query)` | query text | `{"found": bool, "results": [{"text","source","file","score"}], "error": str or None}` (max 3, best first; below cutoff => not found; errors => clear error, no crash) | K6, K7, K8 |

## 5. Screens
- Terminal/CLI command: `uv run python -m copilot.cli rebuild-index` (or pip equivalent) rebuilds the help index and prints page/chunk counts (e.g. pages and chunks). No web screen in Feature 4.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|---|
| `test_K1a_help_answers_use_only_data_help_source` | K1-a | `tests/test_knowledge.py` |
| `test_K2a_split_pages_keeps_title_and_heading_metadata` | K2-a | `tests/test_knowledge.py` |
| `test_K2b_split_pages_splits_long_sections_with_overlap_and_max_chars` | K2-b | `tests/test_knowledge.py` |
| `test_K3a_build_and_search_use_same_embedding_model` | K3-a | `tests/test_knowledge.py` |
| `test_K4a_build_index_stores_chunks_in_configured_pinecone_index` | K4-a | `tests/test_knowledge.py` |
| `test_K4b_search_uses_configured_server_side_pinecone_setup` | K4-b | `tests/test_knowledge.py` |
| `test_K5a_rebuild_index_clears_and_reports_pages_and_chunks` | K5-a | `tests/test_knowledge.py` |
| `test_K5b_rebuild_index_twice_gives_same_counts_no_duplicates` | K5-b | `tests/test_knowledge.py` |
| `test_K6a_search_returns_top_3_with_text_source_and_score` | K6-a | `tests/test_knowledge.py` |
| `test_K6b_search_finds_login_help_chunk` | K6-b | `tests/test_knowledge.py` |
| `test_K7a_below_cutoff_returns_not_found` | K7-a | `tests/test_knowledge.py` |
| `test_K8a_search_error_returns_clear_error_no_crash` | K8-a | `tests/test_knowledge.py` |

## 7. Risks
- Pinecone contract mismatch vs old TECH-REQ Qdrant wording: follow AGENTS/client change request (Pinecone only) and use section 4 function names (`get_vector_client`, `build_index(client, ...)`, `HelpSearch(client, ...)`) with Pinecone-compatible fake client/index in tests.
- Chunking may lose heading metadata or create oversize chunks: test real `data/help/07-refund-policy.md` headings and enforce max 800 chars in split tests.
- Duplicate vectors on rebuild: rebuild must clear/delete existing index contents before upsert; verify by running twice.
- Score/cutoff edge case: exact `MIN_SCORE` must be treated as a match (per client answer).
- Search backend failures: catch client/query exceptions and return `found=False`, clear `error`, no crash.
- Phase 1 regression: do not touch Phase 1 contracts/commands; run full `uv run pytest` after feature tasks.
