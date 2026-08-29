"""Contexto de sensor por passo IT (thresholds do passo corrente)."""

from __future__ import annotations

from typing import Any

from simulation.models import StepSensorContext


def collect_step_sensor_texts(
    sensor: dict[str, Any],
    checks: list[dict[str, Any]],
) -> list[str]:
    texts: list[str] = []
    for key in ("decision_threshold", "alert_threshold", "use"):
        value = sensor.get(key)
        if isinstance(value, str) and value.strip():
            texts.append(value.strip())

    sensor_id = sensor.get("id", "")
    for check in checks:
        expected = check.get("expected")
        item = check.get("item", "")
        if isinstance(expected, str) and sensor_id and sensor_id in item:
            texts.append(expected.strip())
        deviation = check.get("deviation") or {}
        condition = deviation.get("condition")
        if isinstance(condition, str) and sensor_id and sensor_id in item:
            texts.append(condition.strip())
    return texts


def build_step_sensor_context(
    *,
    process_id: str,
    step_id: str,
    sensor: dict[str, Any],
    checks: list[dict[str, Any]],
) -> StepSensorContext:
    sensor_id = str(sensor.get("id", ""))
    threshold = (
        sensor.get("decision_threshold")
        or sensor.get("alert_threshold")
        or (sensor.get("use") or "")[:120]
    )
    texts = collect_step_sensor_texts(sensor, checks)
    if isinstance(threshold, str) and threshold.strip() and threshold not in texts:
        texts.insert(0, threshold.strip())

    return StepSensorContext(
        sensor_id=sensor_id,
        process_id=process_id,
        step_id=step_id,
        variable=str(sensor.get("variable", "")),
        role=str(sensor.get("role", "")),
        thresholds_text=texts,
    )
