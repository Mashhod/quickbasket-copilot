"""Configuration and model creation for QuickBasket copilot."""

from __future__ import annotations

import os
import sys
from typing import Any

from dotenv import load_dotenv

STORE_DATE = "2026-12-21"
DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
DEFAULT_EMBEDDING_DIM = 768
DEFAULT_PINECONE_INDEX = "quickbasket_help"


def get_model() -> Any:
    """Create and return the configured chat model.

    This is the only place in copilot code that creates a real model.
    """
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    model_name = os.getenv("MODEL")
    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is missing. Add it to .env (see .env.example)."
        )
    if not model_name:
        raise RuntimeError("MODEL is missing. Add it to .env (see .env.example).")

    from langchain.chat_models import init_chat_model
    from langchain_core.rate_limiters import InMemoryRateLimiter

    rpm = int(os.getenv("REQUESTS_PER_MINUTE", "6"))
    requests_per_second = max(rpm, 1) / 60
    rate_limiter = InMemoryRateLimiter(
        requests_per_second=requests_per_second,
        check_every_n_seconds=0.1,
        max_bucket_size=1,
    )
    return init_chat_model(model_name, api_key=api_key, rate_limiter=rate_limiter)


def get_embeddings() -> Any:
    """Create the configured embeddings model (chunk and query use the same one)."""
    load_dotenv()
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GOOGLE_API_KEY is missing. Add it to .env (see .env.example)."
        )
    model_name = os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
    dimension = int(os.getenv("EMBEDDING_DIM", str(DEFAULT_EMBEDDING_DIM)))

    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    return GoogleGenerativeAIEmbeddings(
        model=model_name,
        google_api_key=api_key,
        output_dimensionality=dimension,
    )


def get_vector_client() -> Any:
    """Return the configured server-side Pinecone index handle."""
    load_dotenv()
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        raise RuntimeError(
            "PINECONE_API_KEY is missing. Add it to .env (see .env.example)."
        )
    index_name = os.getenv("PINECONE_INDEX", DEFAULT_PINECONE_INDEX)
    host = os.getenv("PINECONE_HOST")

    import pinecone

    client = pinecone.Pinecone(api_key=api_key)
    return client.Index(index_name, host=host) if host else client.Index(index_name)


def store_today() -> str:
    """Return the configured store date as YYYY-MM-DD text."""
    load_dotenv()
    value = os.getenv("STORE_TODAY")
    if value:
        return value.strip()
    return STORE_DATE


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rag":
        embeddings = get_embeddings()
        vector = embeddings.embed_query("QuickBasket help center check")
        index = get_vector_client()
        stats = index.describe_index_stats()
        print(f"Embedding length: {len(vector)}")
        print(f"Pinecone OK (index vectors: {stats.get('total_vector_count', 0)})")
    else:
        model = get_model()
        response = model.invoke("Reply with exactly: QuickBasket config OK")
        content = getattr(response, "content", response)
        print(content)
