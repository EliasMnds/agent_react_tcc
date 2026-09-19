"""Proposta de valor para campos auto_validated da FP (E4-T1)."""

from __future__ import annotations

from typing import Any

from core.turn_memory import extract_sensor_id

_CONFIRM = frozenset({"s", "sim", "yes", "y", "ok", "confirma"})
_DENY = frozenset({"n", "nao", "não", "no"})


def extract_sensor_id_from_spec(spec: dict[str, Any]) -> str:
    """SEN-* no spec.sensor_id, note ou descrição — os ITs não versionam sensor_id no campo."""
    explicit = (spec.get("sensor_id") or "").strip()
    if explicit:
        return extract_sensor_id(explicit) or explicit.upper()
    blobs = [
        spec.get("note") or "",
        spec.get("fill_trigger_description") or "",
        spec.get("field") or "",
    ]
    for text in blobs:
        found = extract_sensor_id(str(text))
        if found:
            return found
    return ""


def format_proposed_value(value: float, unit: str = "") -> str:
    if value == int(value):
        number = str(int(value))
    else:
        number = f"{value:.4g}".replace(".", ",")
    unit = (unit or "").strip()
    return f"{number} {unit}".strip() if unit else number


def propose_value(process_id: str, spec: dict[str, Any]) -> dict[str, str] | None:
    """Retorna {value, sensor_id, unit} ou None."""
    fill_type = spec.get("fill_type") or ""
    field_name = spec.get("field") or ""
    
    if fill_type == "checkbox":
        return {"value": "sim", "sensor_id": "", "unit": ""}

    # NOVA LÓGICA: Proposta automática para campos de data
    if field_name == "Data" and fill_type == "manual":
        from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
        current_time = ScenarioEngine.get().now()
        formatted_date = current_time.strftime("%d/%m/%Y")
        return {"value": formatted_date, "sensor_id": "system_clock", "unit": ""}

    sensor_id = extract_sensor_id_from_spec(spec)
    if fill_type != "auto_validated" or not sensor_id:
        return None

    from simulation.engine import SimulationEngine
    from tools.tool1_monitor_process.scenario_engine import normalize_process_id

    sim = SimulationEngine._instance
    if sim is None:
        return None

    pid = normalize_process_id(process_id)
    readings = sim.get_sensor_readings(pid)
    match = next((r for r in readings.readings if r.sensor_id == sensor_id), None)
    if match is None:
        match = sim._sensor_store.get_reading(pid, sensor_id)
    if match is None:
        return None
    return {
        "value": format_proposed_value(match.value, match.unit),
        "sensor_id": sensor_id,
        "unit": match.unit,
    }


def interpret_fp_reply(raw: str, proposed: str) -> tuple[str, str | None]:
    """s/sim/ok aceita proposta; n recusa; outro texto substitui."""
    text = (raw or "").strip()
    low = text.lower()
    if low in _DENY:
        return "skipped", None
    if not text or low in _CONFIRM:
        return "answered", proposed if proposed else (text or "sim")
    return "answered", text
