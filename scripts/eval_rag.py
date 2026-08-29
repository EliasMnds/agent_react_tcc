#!/usr/bin/env python3
"""Eval de retrieval RAG (hit@k / MRR) — sem LLM."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rag.it_flatten import chunk_by_step_id, flatten_docs_dir

QUERIES_PATH = ROOT / "evaluation" / "rag" / "queries.jsonl"
REPORT_PATH = ROOT / "output" / "evaluation" / "rag_report.json"
DOCS_DIR = ROOT / "data" / "processo_ouro"
DEFAULT_TOP_K = 3
HIT_AT_3_TARGET = 0.70


def load_queries(path: Path = QUERIES_PATH) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        rows.append(json.loads(stripped))
    return rows


def keywords_hit(text: str, keywords: list[str]) -> bool:
    if not keywords:
        return False
    haystack = text or ""
    return all(keyword in haystack for keyword in keywords)


def first_hit_rank(sources: list[dict[str, Any]], keywords: list[str]) -> int | None:
    for idx, source in enumerate(sources, start=1):
        if keywords_hit(str(source.get("text") or ""), keywords):
            return idx
    return None


def flatten_gold_hit(query: dict[str, Any], chunks_by_proc: dict[str, list]) -> bool:
    process_id = str(query.get("process_id") or "")
    step_id = str(query.get("expected_step") or "")
    keywords = list(query.get("expected_keywords") or [])
    chunk = chunk_by_step_id(chunks_by_proc.get(process_id, []), step_id)
    if chunk is None:
        return False
    return keywords_hit(chunk.text, keywords)


def evaluate_retrieval(queries: list[dict[str, Any]], *, top_k: int) -> dict[str, Any]:
    from rag.query import retrieve
    details: list[dict[str, Any]] = []
    hits = 0
    rr_sum = 0.0
    for query in queries:
        pid = query.get("process_id")
        sources = retrieve(
            str(query["query"]),
            process_id=str(pid) if pid else None,
            top_k=top_k,
        )
        rank = first_hit_rank(sources, list(query.get("expected_keywords") or []))
        hit = rank is not None
        if hit:
            hits += 1
            rr_sum += 1.0 / rank
        details.append(
            {
                "id": query.get("id"),
                "process_id": query.get("process_id"),
                "expected_step": query.get("expected_step"),
                "hit": hit,
                "rank": rank,
                "top_citations": [s.get("citation") for s in sources],
            }
        )
    n = len(queries) or 1
    return {
        "n": len(queries),
        "top_k": top_k,
        "hit_at_k": hits / n,
        "mrr": rr_sum / n,
        "target_hit_at_3": HIT_AT_3_TARGET,
        "details": details,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Eval de retrieval RAG (sem LLM).")
    parser.add_argument("--queries", type=Path, default=QUERIES_PATH)
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--out", type=Path, default=REPORT_PATH)
    parser.add_argument(
        "--flatten-only",
        action="store_true",
        help="Só confere o ouro no flatten em memória (sem Chroma).",
    )
    args = parser.parse_args()

    queries = load_queries(args.queries)
    if len(queries) != 20:
        print(f"Aviso: esperado 20 queries, encontrado {len(queries)}", file=sys.stderr)

    if args.flatten_only:
        all_chunks = flatten_docs_dir(DOCS_DIR)
        by_proc: dict[str, list] = {}
        for chunk in all_chunks:
            by_proc.setdefault(chunk.procedimento, []).append(chunk)
        misses = [q["id"] for q in queries if not flatten_gold_hit(q, by_proc)]
        if misses:
            print("Ouro do flatten falhou:", ", ".join(misses), file=sys.stderr)
            return 1
        print(f"OK: {len(queries)} queries batem no flatten (passo esperado).")
        return 0

    try:
        report = evaluate_retrieval(queries, top_k=args.top_k)
    except FileNotFoundError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    hit = report["hit_at_k"]
    mrr = report["mrr"]
    print(f"hit@{args.top_k}={hit:.1%}  MRR={mrr:.3f}  n={report['n']}")
    print(f"Relatório: {args.out}")
    if args.top_k == DEFAULT_TOP_K and hit < HIT_AT_3_TARGET:
        print(
            f"Abaixo do alvo hit@3 ≥ {HIT_AT_3_TARGET:.0%}. Ajuste o flatten, não o LLM.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
