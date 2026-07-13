"""Embeddings locais via HuggingFace (sentence-transformers)."""

from __future__ import annotations

from functools import lru_cache

from llama_index.embeddings.huggingface import HuggingFaceEmbedding

from rag.config import get_settings


@lru_cache(maxsize=1)
def get_embed_model() -> HuggingFaceEmbedding:
    settings = get_settings()
    return HuggingFaceEmbedding(model_name=settings.embed_model)
