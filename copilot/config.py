"""Configuration and model creation for QuickBasket copilot."""

from __future__ import annotations

import os
from datetime import date
from typing import Any

from dotenv import load_dotenv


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


def store_today() -> str:
    """Return the configured store date as YYYY-MM-DD text."""
    load_dotenv()
    value = os.getenv("STORE_TODAY")
    if value:
        return value.strip()
    return date.today().isoformat()


if __name__ == "__main__":
    model = get_model()
    response = model.invoke("Reply with exactly: QuickBasket config OK")
    content = getattr(response, "content", response)
    print(content)
