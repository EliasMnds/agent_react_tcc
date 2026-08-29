"""Citation e truncamento de consult_manual (E5-T4)."""

from __future__ import annotations

from unittest.mock import patch

from core.ui.programador import format_consult_manual_log, is_consult_manual_observation
from rag.result import QueryResult
from tools.tool3_manual_rag.schema import ManualQueryOutput
from tools.tool3_manual_rag.tool import CHUNK_TEXT_LIMIT, ConsultManualTool


def test_consult_manual_fills_citation_and_truncates() -> None:
    long_text = "SEN-BAL-P1 " + ("x" * 400)
    fake = QueryResult(
        answer="Use SEN-BAL-P1 no zero da balança.",
        sources=[
            {
                "score": "0.9100",
                "procedimento": "CA01",
                "doc_type": "IT",
                "file": "IT_CA01.json",
                "step_id": "A.2",
                "citation": "IT_CA01.json · A.2",
                "text": long_text,
            }
        ],
        scope=["CA01"],
        scope_source="regex",
    )
    tool = ConsultManualTool()
    with patch("tools.tool3_manual_rag.tool._rag_ask", return_value=fake):
        result = tool.run("CA01", "sensores A.2")

    assert isinstance(result, ManualQueryOutput)
    assert result.citation == "IT_CA01.json · A.2"
    assert result.source == "rag"
    assert result.source_chunks[0].step_id == "A.2"
    assert len(result.source_chunks[0].text) <= CHUNK_TEXT_LIMIT
    assert "SEN-BAL-P1" in result.source_chunks[0].text


def test_programador_log_is_citation_not_full_json() -> None:
    parsed = {
        "process_id": "CA01",
        "query": "sensores A.2",
        "answer": "texto longo que o programador não precisa dumpado",
        "source": "rag",
        "citation": "IT_CA01.json · A.2",
        "source_chunks": [
            {"text": "SEN-BAL-P1 ...", "source_file": "IT_CA01.json", "step_id": "A.2"}
        ],
    }
    assert is_consult_manual_observation(parsed)
    log = format_consult_manual_log(parsed)
    assert "IT_CA01.json · A.2" in log
    assert "SEN-BAL-P1" not in log
    assert "texto longo" not in log
