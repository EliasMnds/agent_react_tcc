"""Eval RAG: ouro no flatten em memória, sem embed (E5-T3)."""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from eval_rag import flatten_gold_hit, load_queries  # noqa: E402
from rag.it_flatten import flatten_docs_dir  # noqa: E402

DOCS = ROOT / "data" / "processo_ouro"


def test_twenty_queries_file() -> None:
    queries = load_queries()
    assert len(queries) == 20
    procs = {q["process_id"] for q in queries}
    assert procs == {f"CA{i:02d}" for i in range(1, 11)}


def test_two_queries_hit_flatten_without_embed() -> None:
    queries = {q["id"]: q for q in load_queries()}
    chunks = flatten_docs_dir(DOCS)
    by_proc: dict[str, list] = defaultdict(list)
    for chunk in chunks:
        by_proc[chunk.procedimento].append(chunk)

    for query_id in ("ca01-a2-balanca", "ca01-b1-ticket"):
        assert flatten_gold_hit(queries[query_id], by_proc)


def test_all_eval_queries_match_flatten_gold() -> None:
    queries = load_queries()
    chunks = flatten_docs_dir(DOCS)
    by_proc: dict[str, list] = defaultdict(list)
    for chunk in chunks:
        by_proc[chunk.procedimento].append(chunk)
    misses = [q["id"] for q in queries if not flatten_gold_hit(q, by_proc)]
    assert misses == []
