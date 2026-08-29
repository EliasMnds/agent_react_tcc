"""Schemas de entrada e saída da Tool 3 — consult_manual."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ManualQueryInput(BaseModel):
    process_id: str = Field(description="Código do processo a consultar (ex: 'CA01').")
    query: str = Field(description="Pergunta ou tópico a pesquisar no manual do processo.")


class SourceChunk(BaseModel):
    text: str
    score: float | None = None
    source_file: str | None = None
    step_id: str | None = None


class ManualQueryOutput(BaseModel):
    process_id: str
    query: str
    answer: str
    source: str = Field(description="'rag' quando integrado ao RAG real; 'stub' nesta versão inicial.")
    citation: str = Field(
        default="",
        description="Melhor fonte recuperada, ex.: 'IT_CA01.json · A.2'. Repetir na fala final.",
    )
    source_chunks: list[SourceChunk] = Field(default_factory=list)
