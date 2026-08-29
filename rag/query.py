"""Consulta RAG: retrieval no Chroma + geração via DeepSeek API."""

from __future__ import annotations

from dataclasses import dataclass, field

import chromadb
from llama_index.core import VectorStoreIndex
from llama_index.core.schema import NodeWithScore
from llama_index.core.vector_stores import MetadataFilters
from llama_index.vector_stores.chroma import ChromaVectorStore

from rag.config import get_settings
from rag.embeddings import get_embed_model
from rag.it_flatten import format_citation
from rag.llm import DeepSeekLLM, get_rag_llm
from rag.procedimento import (
    ScopeSource,
    build_procedimento_filters,
    extract_procedimentos_from_question,
    load_procedimentos_catalog,
    normalize_procedimento,
    resolve_scope_with_llm,
)

TEXT_QA_TEMPLATE = """\
Você é um assistente de documentação interna e procedimentos operacionais.
Responda em português, de forma objetiva, usando exclusivamente os trechos numerados abaixo.

Regras:
- Use somente o contexto fornecido; não invente passos, códigos ou parâmetros.
- Se houver informação parcial, responda com o que consta e cite o trecho [N].
- Mencione o código do procedimento (ex.: CA-01) e o tipo de documento (RT, FP, PDS ou IT) quando aparecer no contexto.
- Só diga que não há informação suficiente se nenhum trecho for relevante para a pergunta.
{scope_note}
Trechos recuperados:
{context_str}

Pergunta: {query_str}

Resposta:"""


@dataclass
class QueryResult:
    answer: str
    sources: list[dict[str, str]] = field(default_factory=list)
    scope: list[str] = field(default_factory=list)
    scope_source: ScopeSource = "none"


def _load_index() -> VectorStoreIndex:
    settings = get_settings()
    if not settings.chroma_path.exists():
        raise FileNotFoundError(
            f"Índice não encontrado em {settings.chroma_path}. "
            "Execute primeiro: python scripts/ingest.py --docs data/processo_ouro --reset"
        )

    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    try:
        collection = client.get_collection(settings.chroma_collection)
    except Exception as exc:
        raise FileNotFoundError(
            f"Coleção '{settings.chroma_collection}' não encontrada. "
            "Execute a ingestão antes de consultar."
        ) from exc

    vector_store = ChromaVectorStore(chroma_collection=collection)
    return VectorStoreIndex.from_vector_store(
        vector_store,
        embed_model=get_embed_model(),
    )


def _resolve_scope(question: str, llm: DeepSeekLLM) -> tuple[list[str], ScopeSource]:
    settings = get_settings()
    procedimentos = extract_procedimentos_from_question(question)
    if procedimentos:
        return procedimentos, "regex"

    if settings.scope_llm_fallback:
        catalog = load_procedimentos_catalog(settings.chroma_path)
        procedimentos = resolve_scope_with_llm(
            question,
            llm,
            catalog=catalog,
        )
        if procedimentos:
            return procedimentos, "llm"

    return [], "none"


def _scope_note(procedimentos: list[str], scope_source: ScopeSource) -> str:
    if not procedimentos:
        return ""
    codes = ", ".join(procedimentos)
    if scope_source == "regex":
        return f"- Escopo da consulta (código na pergunta): {codes}.\n"
    if scope_source == "llm":
        return f"- Escopo da consulta (inferido): {codes}.\n"
    return ""


def _node_file_name(node: NodeWithScore) -> str:
    metadata = node.metadata or {}
    return str(metadata.get("file_name", metadata.get("filename", "desconhecido")))


def _node_procedimento(node: NodeWithScore) -> str:
    metadata = node.metadata or {}
    return str(metadata.get("procedimento", "desconhecido"))


def _node_doc_type(node: NodeWithScore) -> str:
    metadata = node.metadata or {}
    return str(metadata.get("doc_type", "desconhecido"))


def _node_step_id(node: NodeWithScore) -> str:
    metadata = node.metadata or {}
    return str(metadata.get("step_id") or "")


def _format_context(nodes: list[NodeWithScore]) -> str:
    if not nodes:
        return "(nenhum trecho recuperado)"

    blocks: list[str] = []
    for idx, node in enumerate(nodes, start=1):
        citation = format_citation(file_name=_node_file_name(node), step_id=_node_step_id(node))
        blocks.append(
            f"[{idx}] ({_node_procedimento(node)} | {_node_doc_type(node)} | {citation})\n"
            f"{node.get_content().strip()}"
        )
    return "\n\n".join(blocks)


def _nodes_to_sources(nodes: list[NodeWithScore]) -> list[dict[str, str]]:
    sources: list[dict[str, str]] = []
    for node in nodes:
        step_id = _node_step_id(node)
        file_name = _node_file_name(node)
        sources.append(
            {
                "score": f"{node.score:.4f}" if node.score is not None else "n/a",
                "procedimento": _node_procedimento(node),
                "doc_type": _node_doc_type(node),
                "file": file_name,
                "step_id": step_id,
                "citation": format_citation(file_name=file_name, step_id=step_id),
                "text": node.get_content(),
            }
        )
    return sources


def retrieve(
    question: str,
    *,
    process_id: str | None = None,
    top_k: int | None = None,
) -> list[dict[str, str]]:
    """Retrieval sem LLM — usado pelo eval de hit@k."""
    settings = get_settings()
    index = _load_index()
    procedimentos: list[str] = []
    if process_id:
        try:
            procedimentos = [normalize_procedimento(process_id)]
        except ValueError:
            procedimentos = []
    if not procedimentos:
        procedimentos = extract_procedimentos_from_question(question)

    filters: MetadataFilters | None = build_procedimento_filters(procedimentos)
    retriever = index.as_retriever(
        similarity_top_k=top_k or settings.similarity_top_k,
        filters=filters,
    )
    return _nodes_to_sources(retriever.retrieve(question))


def ask(question: str, *, show_sources: bool = False) -> QueryResult:
    llm = get_rag_llm()
    settings = get_settings()
    index = _load_index()

    procedimentos, scope_source = _resolve_scope(question, llm)
    filters: MetadataFilters | None = build_procedimento_filters(procedimentos)

    retriever = index.as_retriever(
        similarity_top_k=settings.similarity_top_k,
        filters=filters,
    )
    nodes = retriever.retrieve(question)

    context_str = _format_context(nodes)
    prompt = TEXT_QA_TEMPLATE.format(
        scope_note=_scope_note(procedimentos, scope_source),
        context_str=context_str,
        query_str=question,
    )
    answer = llm.complete(prompt)

    return QueryResult(
        answer=answer.strip(),
        sources=_nodes_to_sources(nodes) if show_sources else [],
        scope=procedimentos,
        scope_source=scope_source,
    )
