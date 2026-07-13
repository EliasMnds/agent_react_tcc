"""Divisor de sentenças em português para o SemanticSplitterNodeParser."""

from __future__ import annotations

import re

_SENTENCE_BOUNDARY = re.compile(
    r"(?<=[.!?])\s+(?=[A-ZÁÀÂÃÉÊÍÓÔÕÚÇ\"'(])"
)


def split_portuguese_sentences(text: str) -> list[str]:
    """Quebra texto em sentenças coerentes para documentos em português."""
    normalized = re.sub(r"\s+", " ", text.strip())
    if not normalized:
        return []

    parts = _SENTENCE_BOUNDARY.split(normalized)
    sentences = [part.strip() for part in parts if part.strip()]
    return sentences if sentences else [normalized]
