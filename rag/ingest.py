"""Pipeline de ingestão: leitura, chunking semântico e indexação no Chroma."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import chromadb
from llama_index.core import SimpleDirectoryReader, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import SemanticSplitterNodeParser
from llama_index.vector_stores.chroma import ChromaVectorStore

from rag.config import get_settings
from rag.embeddings import get_embed_model
from rag.procedimento import (
    PROCEDIMENTO_DESCONHECIDO,
    document_file_path,
    resolve_document_procedimento,
    save_procedimentos_catalog,
)
from rag.sentence_splitter import split_portuguese_sentences

SUPPORTED_EXTENSIONS = [".pdf", ".txt", ".docx"]


def _build_semantic_splitter() -> SemanticSplitterNodeParser:
    return SemanticSplitterNodeParser(
        buffer_size=1,
        breakpoint_percentile_threshold=95,
        embed_model=get_embed_model(),
        sentence_splitter=split_portuguese_sentences,
    )


def _get_chroma_collection(*, reset: bool = False):
    settings = get_settings()

    if reset and settings.chroma_path.exists():
        shutil.rmtree(settings.chroma_path)

    settings.chroma_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    return client.get_or_create_collection(settings.chroma_collection)


def load_documents(docs_dir: Path):
    reader = SimpleDirectoryReader(
        input_dir=str(docs_dir),
        required_exts=SUPPORTED_EXTENSIONS,
        recursive=True,
    )
    return reader.load_data()


def _enrich_documents_with_procedimento(documents):
    procedimentos: list[str] = []
    for document in documents:
        metadata = document.metadata or {}
        file_path = document_file_path(metadata)
        procedimento = resolve_document_procedimento(
            file_path=file_path,
            text=document.text or "",
        )
        if procedimento == PROCEDIMENTO_DESCONHECIDO:
            label = file_path.name if file_path else "documento sem arquivo"
            print(
                f"Aviso: procedimento não identificado em {label}; "
                f"usando {PROCEDIMENTO_DESCONHECIDO}.",
                file=sys.stderr,
            )
        metadata["procedimento"] = procedimento
        document.metadata = metadata
        procedimentos.append(procedimento)
    return procedimentos


def ingest_documents(docs_dir: Path, *, reset: bool = False) -> int:
    """Indexa documentos do diretório informado. Retorna quantidade de chunks."""
    docs_dir = docs_dir.resolve()
    if not docs_dir.is_dir():
        raise FileNotFoundError(f"Diretório de documentos não encontrado: {docs_dir}")

    documents = load_documents(docs_dir)
    if not documents:
        raise ValueError(
            f"Nenhum documento encontrado em {docs_dir}. "
            f"Formatos suportados: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    procedimentos = _enrich_documents_with_procedimento(documents)

    collection = _get_chroma_collection(reset=reset)
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    splitter = _build_semantic_splitter()
    nodes = splitter.get_nodes_from_documents(documents, show_progress=True)
    if not nodes:
        raise ValueError("Chunking semântico não produziu nós para indexação.")

    for node in nodes:
        if "procedimento" not in (node.metadata or {}):
            node.metadata = node.metadata or {}
            node.metadata["procedimento"] = PROCEDIMENTO_DESCONHECIDO

    VectorStoreIndex(
        nodes,
        storage_context=storage_context,
        embed_model=get_embed_model(),
        show_progress=True,
    )

    settings = get_settings()
    save_procedimentos_catalog(settings.chroma_path, procedimentos)

    return len(nodes)
