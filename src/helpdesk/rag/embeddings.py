"""Shared embedding provider supporting free local `fastembed` (ONNX) or OpenAI."""

from __future__ import annotations

import logging
from functools import lru_cache

from helpdesk.config import get_settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_fastembed_model(model_name: str):
    from fastembed import TextEmbedding

    logger.info("Loading local fastembed model: %s", model_name)
    return TextEmbedding(model_name=model_name)


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a batch of strings using local fastembed (default, free) or OpenAI."""
    if not texts:
        return []
    settings = get_settings()
    if settings.embedding_provider == "local":
        model = _get_fastembed_model(settings.local_embedding_model)
        return [vec.tolist() for vec in model.embed(texts)]

    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    response = client.embeddings.create(
        model=settings.openai_embedding_model,
        input=texts,
    )
    return [item.embedding for item in response.data]
