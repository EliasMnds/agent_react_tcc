#!/usr/bin/env python3
"""CLI para fazer perguntas ao índice RAG."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from _cli_output import print_query_result
from rag.query import ask


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Consulta o índice RAG via DeepSeek API.")
    parser.add_argument("question", help="Pergunta em linguagem natural")
    parser.add_argument(
        "--show-sources",
        action="store_true",
        help="Exibe trechos recuperados do Chroma",
    )
    args = parser.parse_args()

    try:
        result = ask(args.question, show_sources=args.show_sources)
    except FileNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print_query_result(result, show_sources=args.show_sources)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
