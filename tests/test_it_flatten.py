"""Flatten de IT JSON por passo — sem Chroma (E5-T2)."""

from __future__ import annotations

from pathlib import Path

from rag.it_flatten import chunk_by_step_id, flatten_docs_dir, flatten_it_json

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "data" / "processo_ouro"
CENARIOS = ROOT / "CENARIOS_0_10"


def test_ca01_a2_contains_balance_sensor() -> None:
    chunks = flatten_it_json(DOCS / "CA01" / "IT_CA01.json")
    a2 = chunk_by_step_id(chunks, "A.2")
    assert a2 is not None
    assert "SEN-BAL-P1" in a2.text
    assert "A.2" in a2.text
    assert a2.procedimento == "CA01"
    assert a2.file_name == "IT_CA01.json"


def test_flatten_all_ten_processes() -> None:
    chunks = flatten_docs_dir(DOCS)
    procs = {c.procedimento for c in chunks}
    assert procs == {f"CA{i:02d}" for i in range(1, 11)}
    assert len(chunks) > 40


def test_its_exist_in_rag_and_runtime_dirs() -> None:
    for i in range(1, 11):
        pid = f"CA{i:02d}"
        rag = DOCS / pid / f"IT_{pid}.json"
        runtime = CENARIOS / f"IT_{pid}.json"
        assert rag.is_file(), rag
        assert runtime.is_file(), runtime


def test_b1_ticket_and_citation_helper() -> None:
    from rag.it_flatten import format_citation, flatten_it_json, chunk_by_step_id

    chunks = flatten_it_json(DOCS / "CA01" / "IT_CA01.json")
    b1 = chunk_by_step_id(chunks, "B.1")
    assert b1 is not None
    assert "SB-10" in b1.text
    assert format_citation(file_name="IT_CA01.json", step_id="A.2") == "IT_CA01.json · A.2"
