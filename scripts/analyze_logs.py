#!/usr/bin/env python3
"""Estatísticas básicas do JSONL de auditoria (E8-T1)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.audit import analyze_jsonl


def main() -> None:
    parser = argparse.ArgumentParser(description="Analisa output/logs/agent_YYYY-MM-DD.jsonl")
    parser.add_argument("log", type=Path, help="Caminho do JSONL")
    parser.add_argument("--json", action="store_true", help="Imprime JSON em vez de texto")
    args = parser.parse_args()
    if not args.log.is_file():
        raise SystemExit(f"Arquivo não encontrado: {args.log}")
    stats = analyze_jsonl(args.log)
    if args.json:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return
    avg = stats["duration_ms_avg"]
    avg_s = f"{avg:.0f} ms" if avg is not None else "—"
    print(f"arquivo     {stats['path']}")
    print(f"ciclos      {stats['cycles']}")
    print(f"eventos     {stats['events']}")
    print(f"tool_calls  {stats['tool_calls']}")
    print(f"notifies    {stats['notifies']}")
    print(f"ask_user    {stats['ask_user']}")
    print(f"erros       {stats['errors']}")
    print(f"duração méd {avg_s}")


if __name__ == "__main__":
    main()
