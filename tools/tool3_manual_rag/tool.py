"""
Tool 3 — consult_manual.

Consulta o manual técnico via pipeline RAG (Chroma + DeepSeek API).
Acionada pelo reasoning do agente com process_id e query em texto.
"""

from __future__ import annotations

from rag.it_flatten import format_citation, truncate_chunk_text
from tools.base import BaseTool
from tools.tool3_manual_rag.prompt import DESCRIPTION
from tools.tool3_manual_rag.schema import ManualQueryInput, ManualQueryOutput, SourceChunk

CHUNK_TEXT_LIMIT = 200


def _rag_ask(question: str, *, show_sources: bool = True):
    from rag.query import ask

    return ask(question, show_sources=show_sources)


class ConsultManualTool(BaseTool):
    name = "consult_manual"
    description = DESCRIPTION
    args_schema = ManualQueryInput

    def run(self, process_id: str, query: str) -> ManualQueryOutput:
        try:
            result = _rag_ask(f"[{process_id}] {query}", show_sources=True)
        except FileNotFoundError as exc:
            return ManualQueryOutput(
                process_id=process_id,
                query=query,
                answer=f"Índice RAG indisponível: {exc}",
                source="error",
                citation="",
                source_chunks=[],
            )
        except Exception as exc:
            return ManualQueryOutput(
                process_id=process_id,
                query=query,
                answer=f"Erro ao consultar manual: {exc}",
                source="error",
                citation="",
                source_chunks=[],
            )

        chunks: list[SourceChunk] = []
        for source in result.sources:
            chunks.append(
                SourceChunk(
                    text=truncate_chunk_text(source.get("text") or "", CHUNK_TEXT_LIMIT),
                    score=float(source["score"]) if source.get("score") not in (None, "n/a") else None,
                    source_file=source.get("file"),
                    step_id=source.get("step_id") or None,
                )
            )

        citation = ""
        if result.sources:
            top = result.sources[0]
            citation = top.get("citation") or format_citation(
                file_name=top.get("file") or "",
                step_id=top.get("step_id") or "",
            )

        return ManualQueryOutput(
            process_id=process_id,
            query=query,
            answer=result.answer,
            source="rag",
            citation=citation,
            source_chunks=chunks,
        )
