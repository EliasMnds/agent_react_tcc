"""Saída compartilhada das CLIs de consulta RAG."""

from __future__ import annotations

from rag.result import QueryResult


def print_query_result(result: QueryResult, *, show_sources: bool) -> None:
    print("\n=== Resposta ===\n")
    print(result.answer)

    if show_sources:
        if result.scope:
            scope_label = ", ".join(result.scope)
            print(f"\n=== Escopo: {scope_label} (fonte: {result.scope_source}) ===\n")
        elif result.scope_source == "none":
            print("\n=== Escopo: busca global (nenhum filtro de procedimento) ===\n")

    if show_sources and result.sources:
        print("=== Fontes ===\n")
        for idx, source in enumerate(result.sources, start=1):
            print(
                f"[{idx}] score={source['score']} | "
                f"procedimento={source['procedimento']} | arquivo={source['file']}"
            )
            print(source["text"][:500])
            if len(source["text"]) > 500:
                print("...")
            print()
