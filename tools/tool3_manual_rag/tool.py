"""
Tool 3 — consult_manual.

Consulta o manual técnico via pipeline RAG (Chroma + DeepSeek API).
Acionada pelo reasoning do agente com process_id e query em texto.
"""

from __future__ import annotations

from tools.base import BaseTool
from tools.tool3_manual_rag.prompt import DESCRIPTION
from tools.tool3_manual_rag.schema import ManualQueryInput, ManualQueryOutput, SourceChunk


class ConsultManualTool(BaseTool):
    name = "consult_manual"
    description = DESCRIPTION
    args_schema = ManualQueryInput

    def run(self, process_id: str, query: str) -> ManualQueryOutput:
        from rag.query import ask as rag_ask

        try:
            result = rag_ask(f"[{process_id}] {query}", show_sources=True)
        except FileNotFoundError as exc:
            return ManualQueryOutput(
                process_id=process_id,
                query=query,
                answer=f"Índice RAG indisponível: {exc}",
                source="error",
                source_chunks=[],
            )
        except Exception as exc:
            return ManualQueryOutput(
                process_id=process_id,
                query=query,
                answer=f"Erro ao consultar manual: {exc}",
                source="error",
                source_chunks=[],
            )

        return ManualQueryOutput(
            process_id=process_id,
            query=query,
            answer=result.answer,
            source="rag",
            source_chunks=[
                SourceChunk(
                    text=s["text"],
                    score=float(s["score"]) if s["score"] != "n/a" else None,
                    source_file=s["file"],
                )
                for s in result.sources
            ],
        )
