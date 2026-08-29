"""Carrega e executa 1 tick em cada IT CA01–CA10."""

from __future__ import annotations

from simulation.it_validation import validate_all


def test_all_scenarios_load() -> None:
    report = validate_all()
    fails = [item for item in report["findings"] if item["level"] == "fail"]
    assert report["passed"] == 10, fails
    assert report["ok"] is True, fails
