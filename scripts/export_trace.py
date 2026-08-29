#!/usr/bin/env python3
"""Exporta um ciclo ReAct do JSONL para HTML auto-contido (E8-T2)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.audit import events_for_cycle, load_jsonl, render_trace_html


def main() -> None:
    parser = argparse.ArgumentParser(description="Exporta um ciclo do JSONL para HTML")
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--cycle", type=int, default=1)
    parser.add_argument("--format", choices=["html"], default="html")
    parser.add_argument("-o", "--output", type=Path, default=None)
    parser.add_argument("--title", default="Trace ReAct")
    args = parser.parse_args()
    if args.format != "html":
        raise SystemExit("Só --format html neste corte.")
    if not args.log.is_file():
        raise SystemExit(f"Arquivo não encontrado: {args.log}")
    events = events_for_cycle(load_jsonl(args.log), args.cycle)
    html = render_trace_html(events, title=args.title)
    out = args.output or Path(f"trace_cycle_{args.cycle}.html")
    out.write_text(html, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
