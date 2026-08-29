"""Resolve conjunto de sensores expostos: passo IT + ambientes do processo."""

from __future__ import annotations

from simulation.sensor_catalog import SensorCatalog
from tools.tool1_monitor_process.scenario_engine import StepSnapshot


def _threshold_text(context_threshold: str, fallback: str) -> str:
    return context_threshold or fallback or ""


def resolve_exposed_sensors(
    snapshot: StepSnapshot,
    catalog: SensorCatalog,
) -> list[dict[str, str]]:
    """
    União ordenada: sensores do passo IT + sensores ambientes do processo.
    Metadados enriquecidos via step context ou catálogo global.
    """
    step_sensors = list(snapshot.expected_sensors)
    step_ids = {sensor.get("id", "") for sensor in step_sensors if sensor.get("id")}

    ambient_ids = catalog.get_process_sensor_ids(snapshot.process_id)
    ordered_ids: list[str] = []
    for sensor in step_sensors:
        sid = sensor.get("id", "")
        if sid and sid not in ordered_ids:
            ordered_ids.append(sid)
    for sensor_id in ambient_ids:
        if sensor_id not in ordered_ids:
            ordered_ids.append(sensor_id)

    exposed: list[dict[str, str]] = []
    for sensor_id in ordered_ids:
        if sensor_id in step_ids:
            base = next(s for s in step_sensors if s.get("id") == sensor_id)
            exposed.append(
                {
                    "id": sensor_id,
                    "role": base.get("role", ""),
                    "variable": base.get("variable", ""),
                    "threshold": base.get("threshold", ""),
                }
            )
            continue

        step_ctx = catalog.get_step_context(
            snapshot.process_id,
            snapshot.current_step_id,
            sensor_id,
        )
        entry = catalog.get(sensor_id)
        variable = step_ctx.variable if step_ctx else (entry.variable if entry else sensor_id)
        role = step_ctx.role if step_ctx else (entry.role if entry else "decision_reference")
        threshold_source = ""
        if step_ctx and step_ctx.thresholds_text:
            threshold_source = step_ctx.thresholds_text[0]
        elif entry and entry.thresholds_text:
            threshold_source = entry.thresholds_text[0]

        exposed.append(
            {
                "id": sensor_id,
                "role": role,
                "variable": variable,
                "threshold": _threshold_text(threshold_source, ""),
            }
        )

    return exposed
