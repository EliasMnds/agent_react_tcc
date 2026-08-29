"""Resultado de uma consulta RAG — sem dependência de Chroma/LlamaIndex."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

ScopeSource = Literal["regex", "llm", "none"]


@dataclass
class QueryResult:
    answer: str
    sources: list[dict[str, str]] = field(default_factory=list)
    scope: list[str] = field(default_factory=list)
    scope_source: ScopeSource = "none"
