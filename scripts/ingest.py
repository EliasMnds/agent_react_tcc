#!/usr/bin/env python3
"""CLI para indexar documentos no Chroma."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rag.config import get_settings
from rag.ingest import ingest_documents


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Indexa documentos no Chroma (RAG).")
    parser.add_argument(
        "--docs",
        type=Path,
        default=settings.docs_dir,
        help="Diretório com IT_CAxx.json (e, opcionalmente, PDF/DOCX)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Apaga o índice Chroma existente antes de reindexar",
    )
    args = parser.parse_args()

    print(f"Embeddings: {settings.embed_model}")
    print(f"Chroma: {settings.chroma_path} (coleção: {settings.chroma_collection})")
    print(f"Documentos: {args.docs.resolve()}")

    try:
        node_count = ingest_documents(args.docs, reset=args.reset)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print(f"Ingestão concluída: {node_count} chunks indexados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
