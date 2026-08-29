"""Pipeline de ingestão: IT JSON por passo + PDF/DOCX opcionais no Chroma."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import chromadb
from llama_index.core import SimpleDirectoryReader, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import SemanticSplitterNodeParser
from llama_index.core.schema import TextNode
from llama_index.vector_stores.chroma import ChromaVectorStore

from rag.config import get_settings
from rag.corpus_catalog import build_corpus_catalog, save_corpus_catalog
from rag.document_meta import DOC_TYPE_IT, resolve_document_metadata
from rag.embeddings import get_embed_model
from rag.it_flatten import StepChunk, flatten_docs_dir
from rag.procedimento import (
    PROCEDIMENTO_DESCONHECIDO,
    document_file_path,
    save_procedimentos_catalog,
)
from rag.sentence_splitter import split_portuguese_sentences

READER_EXTENSIONS = [".pdf", ".txt", ".docx"]
SUPPORTED_EXTENSIONS = [*READER_EXTENSIONS, ".json"]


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
    """Carrega PDF/TXT/DOCX. IT JSON entra por flatten, não por este reader."""
    reader = SimpleDirectoryReader(
        input_dir=str(docs_dir),
        required_exts=READER_EXTENSIONS,
        recursive=True,
    )
    try:
        return reader.load_data()
    except ValueError:
        return []


def _enrich_documents_with_metadata(documents, *, docs_root: Path):
    procedimentos: list[str] = []
    indexed_files: list[Path] = []

    for document in documents:
        metadata = document.metadata or {}
        file_path = document_file_path(metadata)
        meta = resolve_document_metadata(
            file_path=file_path,
            text=document.text or "",
            docs_root=docs_root,
        )

        if meta.procedimento == PROCEDIMENTO_DESCONHECIDO:
            label = file_path.name if file_path else "documento sem arquivo"
            print(
                f"Aviso: procedimento não identificado em {label}; "
                f"usando {PROCEDIMENTO_DESCONHECIDO}.",
                file=sys.stderr,
            )

        metadata["procedimento"] = meta.procedimento
        metadata["doc_type"] = meta.doc_type
        metadata["process_name"] = meta.process_name
        metadata["file_name"] = meta.file_name
        document.metadata = metadata
        procedimentos.append(meta.procedimento)
        if file_path is not None:
            indexed_files.append(file_path)

    return procedimentos, indexed_files


def _propagate_metadata_to_nodes(nodes) -> None:
    for node in nodes:
        node.metadata = node.metadata or {}
        if "procedimento" not in node.metadata:
            node.metadata["procedimento"] = PROCEDIMENTO_DESCONHECIDO
        if "doc_type" not in node.metadata:
            node.metadata["doc_type"] = "DESCONHECIDO"
        if "process_name" not in node.metadata:
            node.metadata["process_name"] = node.metadata.get(
                "procedimento", PROCEDIMENTO_DESCONHECIDO
            )
        if "file_name" not in node.metadata:
            file_name = node.metadata.get("file_name") or node.metadata.get("filename")
            if file_name:
                node.metadata["file_name"] = str(file_name)


def _chunk_to_node(chunk: StepChunk) -> TextNode:
    return TextNode(
        text=chunk.text,
        metadata={
            "procedimento": chunk.procedimento,
            "doc_type": DOC_TYPE_IT,
            "process_name": chunk.process_name,
            "file_name": chunk.file_name,
            "step_id": chunk.step_id,
            "step_name": chunk.step_name,
        },
    )


def ingest_documents(docs_dir: Path, *, reset: bool = False) -> int:
    """Indexa documentos do diretório informado. Retorna quantidade de chunks."""
    docs_dir = docs_dir.resolve()
    if not docs_dir.is_dir():
        raise FileNotFoundError(f"Diretório de documentos não encontrado: {docs_dir}")

    it_chunks = flatten_docs_dir(docs_dir)
    it_nodes = [_chunk_to_node(chunk) for chunk in it_chunks]
    it_files = sorted({chunk.file_path for chunk in it_chunks})
    it_procedimentos = [chunk.procedimento for chunk in it_chunks]

    documents = load_documents(docs_dir)
    extra_nodes = []
    extra_procedimentos: list[str] = []
    extra_files: list[Path] = []
    if documents:
        extra_procedimentos, extra_files = _enrich_documents_with_metadata(
            documents,
            docs_root=docs_dir,
        )
        splitter = _build_semantic_splitter()
        extra_nodes = splitter.get_nodes_from_documents(documents, show_progress=True)
        _propagate_metadata_to_nodes(extra_nodes)

    nodes = it_nodes + list(extra_nodes)
    if not nodes:
        raise ValueError(
            f"Nenhum documento encontrado em {docs_dir}. "
            "Coloque IT_CAxx.json (e opcionalmente PDF/DOCX) nas pastas CAxx. "
            f"Extensões: {', '.join(SUPPORTED_EXTENSIONS)}"
        )

    collection = _get_chroma_collection(reset=reset)
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    VectorStoreIndex(
        nodes,
        storage_context=storage_context,
        embed_model=get_embed_model(),
        show_progress=True,
    )

    settings = get_settings()
    save_procedimentos_catalog(settings.chroma_path, it_procedimentos + extra_procedimentos)

    catalog = build_corpus_catalog(docs_dir, indexed_files=it_files + extra_files)
    save_corpus_catalog(settings.chroma_path, catalog)

    return len(nodes)
