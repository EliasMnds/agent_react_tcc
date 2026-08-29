"""Testes do schema gold (E6-T1) — sem LLM."""

from __future__ import annotations

from evaluation.gold import EXPECTATION_TYPES, load_all_gold


def test_eight_gold_scenarios() -> None:
    scenarios = load_all_gold()
    ids = [s["id"] for s in scenarios]
    assert len(scenarios) == 8
    assert len(set(ids)) == 8
    expected = {
        "CA02_bearing_warning",
        "CA02_no_duplicate",
        "CA07_idle",
        "CA01_step_advanced",
        "CA01_fp_auto",
        "CA01_section_d",
        "CA01_manual_a2",
        "CA03_oil_overheat",
    }
    assert set(ids) == expected
    for scenario in scenarios:
        assert scenario["it_ref"]
        assert scenario["plant"]
        assert scenario["expectations"]
        for exp in scenario["expectations"]:
            assert exp["type"] in EXPECTATION_TYPES
