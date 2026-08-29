"""evaluate_fp precision/recall (E4-T4 / E6-T4)."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.fp_metrics import evaluate_fp

GT = Path(__file__).resolve().parents[1] / "evaluation" / "ground_truth" / "fp" / "CA01_shift1.json"


def test_evaluate_fp_perfect_match() -> None:
    expected = json.loads(GT.read_text(encoding="utf-8"))
    result = evaluate_fp(expected, expected)
    assert result["precision"] == 1.0
    assert result["recall"] == 1.0
    assert result["missing"] == []
    assert result["extra"] == []


def test_evaluate_fp_missing_and_extra() -> None:
    expected = json.loads(GT.read_text(encoding="utf-8"))
    actual = {
        "fields": [
            expected["fields"][0],
            {"section": "A", "field": "Data", "value": "12/07/2026", "row_id": 0},
        ]
    }
    result = evaluate_fp(actual, expected)
    assert result["missing"]
    assert result["extra"]
    assert result["recall"] < 1.0
    assert result["precision"] < 1.0
