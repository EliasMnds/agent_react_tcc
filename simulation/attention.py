"""Deriva needs_attention a partir do snapshot, eventos e leituras."""

from __future__ import annotations

from simulation.models import RuntimeSensorReading, SimEvent
from tools.tool1_monitor_process.scenario_engine import StepSnapshot

_PRIORITY = (
    "sensor_critical",
    "sensor_warning",
    "pending_event",
    "step_advanced",
    "step_overdue",
)

# fixed_time / step_completion disparam em quase todo A.1 — não pedem sensors().
_ACTIONABLE_EVENTS = frozenset({"sensor_alert", "vehicle_event"})


def compute_attention(
    snapshot: StepSnapshot,
    *,
    pending_events: list[SimEvent],
    readings: list[RuntimeSensorReading],
) -> tuple[bool, str]:
    """
    Idle/finished não pedem sensors no ciclo padrão.
    Prioridade: critical > warning > evento > avanço de passo > overdue.
    """
    if snapshot.status in {"idle", "finished", "queued"}:
        return False, ""

    reasons: list[str] = []
    if any(reading.status == "critical" for reading in readings):
        reasons.append("sensor_critical")
    if any(reading.status == "warning" for reading in readings):
        reasons.append("sensor_warning")
    if any(event.event_type in _ACTIONABLE_EVENTS for event in pending_events):
        reasons.append("pending_event")
    if snapshot.step_advanced:
        reasons.append("step_advanced")
    if snapshot.step_overdue:
        reasons.append("step_overdue")

    for key in _PRIORITY:
        if key in reasons:
            return True, key
    return False, ""
