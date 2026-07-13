#!/usr/bin/env python3
"""CLI para consultar o índice RAG a partir de um arquivo de áudio."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from _cli_output import print_query_result
from rag.query import ask
from rag.transcribe import transcribe_audio


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        description="Transcreve áudio com faster-whisper e consulta o índice RAG.",
    )
    parser.add_argument(
        "--audio",
        type=Path,
        required=True,
        help="Caminho para arquivo de áudio (.wav, .mp3, .m4a, etc.)",
    )
    parser.add_argument(
        "--show-sources",
        action="store_true",
        help="Exibe trechos recuperados do Chroma",
    )
    args = parser.parse_args()

    try:
        transcription = transcribe_audio(args.audio)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print("\n=== Transcrição ===\n")
    print(transcription)

    try:
        result = ask(transcription, show_sources=args.show_sources)
    except FileNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print_query_result(result, show_sources=args.show_sources)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
