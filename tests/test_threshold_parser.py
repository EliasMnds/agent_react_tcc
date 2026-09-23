"""Testes do parser de thresholds (E1-T2)."""

from __future__ import annotations

import pytest

from simulation.threshold_parser import (
    compute_status,
    nominal_in_normal_zone,
    parse_thresholds,
)


@pytest.mark.parametrize(
    ("texts", "variable", "expected_range", "unit"),
    [
        (["30–60% faixa ideal"], "Nível hopper (%)", "30-60 %", "%"),
        (["< 40 °C antes do start-up: normal"], "Temperatura (°C)", "< 40 C", "C"),
        (["Alerta < 4 h"], "Nível estoque (h)", "< 4 h", "h"),
        (
            ["≥ 65 °C (alerta) / ≥ 80 °C (crítico — parar britador)"],
            "Temperatura mancal (°C)",
            "0-65 C",
            "C",
        ),
        (
            ["≥ 150 μg/m³ por 2 leituras consecutivas de 5 min"],
            "Material particulado (PM10)",
            "0-150 ug/m3",
            "ug/m3",
        ),
        (["< 7,5"], "pH", "< 7.5", ""),
    ],
)
def test_parse_threshold_formats(
    texts: list[str],
    variable: str,
    expected_range: str,
    unit: str,
) -> None:
    parsed = parse_thresholds(thresholds_text=texts, variable=variable)
    assert expected_range in parsed.expected_range or parsed.expected_range == expected_range
    if unit:
        assert parsed.unit == unit


def test_nominal_in_normal_zone_range() -> None:
    parsed = parse_thresholds(thresholds_text=["30–60% faixa ideal"], variable="Hopper (%)")
    value = nominal_in_normal_zone(parsed)
    assert 30 <= value <= 60


def test_nominal_in_normal_zone_alert_pair() -> None:
    parsed = parse_thresholds(
        thresholds_text=["≥ 65 °C (alerta) / ≥ 80 °C (crítico)"],
        variable="Temperatura (°C)",
    )
    value = nominal_in_normal_zone(parsed)
    assert value < 65


def test_compute_status_warning_and_critical() -> None:
    parsed = parse_thresholds(
        thresholds_text=["≥ 65 °C (alerta) / ≥ 80 °C (crítico)"],
        variable="Temperatura (°C)",
    )
    assert compute_status(55.0, parsed=parsed) == "normal"
    assert compute_status(66.0, parsed=parsed) == "warning"
    assert compute_status(81.0, parsed=parsed) == "critical"


def test_alerta_below_is_floor_not_ceiling() -> None:
    parsed = parse_thresholds(thresholds_text=["Alerta < 4 h"], variable="Nível estoque (h)")
    assert compute_status(5.8, parsed=parsed) == "normal"
    assert compute_status(3.0, parsed=parsed) == "warning"


def test_compute_status_explicit_override() -> None:
    parsed = parse_thresholds(thresholds_text=["≥ 65 °C"], variable="Temperatura (°C)")
    assert compute_status(90.0, explicit_status="warning", parsed=parsed) == "warning"
