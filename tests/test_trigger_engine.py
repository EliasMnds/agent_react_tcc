"""Testes do TriggerEngine (E1-T3)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from simulation.engine import SimulationEngine, inject_for_tests
from simulation.models import PlantConfig, PlantProcessConfig
from tools.tool1_monitor_process.scenario_engine import normalize_process_id


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


@pytest.fixture(autouse=True)
def reset_simulation() -> None:
    SimulationEngine.reset()
    yield
    SimulationEngine.reset()


def _jump_to_step(sim: SimulationEngine, process_id: str, step_id: str) -> None:
    pid = normalize_process_id(process_id)
    sim.ensure_process(pid)
    steps = sim.scenario._flat_steps[pid]
    for index, flat in enumerate(steps):
        if flat.step.get("id") == step_id:
            sim.scenario._state[pid].step_index = index
            return
    raise ValueError(f"Passo {step_id} não encontrado em {pid}")


def test_fixed_time_on_ca01_a1_start() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    sim.tick_all()

    events = sim.get_pending_events("CA01")
    fixed = [event for event in events if event.event_type == "fixed_time"]
    assert len(fixed) == 1
    assert fixed[0].payload["step_id"] == "A.1"
    assert fixed[0].payload["scheduled_time"] == "06:00"

    monitor = sim.get_monitor_output("CA01")
    assert monitor.processes[0].pending_events[0].event_type == "fixed_time"


def test_step_completion_on_advance() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    sim.tick_all()

    clock.advance(13)
    sim.tick_all()

    events = sim.get_pending_events("CA01")
    completions = [event for event in events if event.event_type == "step_completion"]
    assert any(
        event.payload["previous_step_id"] == "A.1"
        and event.payload["current_step_id"] == "A.2"
        for event in completions
    )


def test_vehicle_event_ca01_b1_from_profile() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")

    for minutes in (13, 8, 15, 8, 5):
        clock.advance(minutes)
        sim.tick_all()

    monitor = sim.get_monitor_output("CA01")
    assert monitor.processes[0].current_step_id == "B.1"

    events = sim.get_pending_events("CA01")
    vehicle = [
        event
        for event in events
        if event.event_type == "vehicle_event" and event.payload.get("step_id") == "B.1"
    ]
    assert len(vehicle) == 1
    assert vehicle[0].payload["vehicle_number"] == 1
    assert "portaria" in vehicle[0].payload["description"].lower()

    pending_vehicle = [
        event
        for event in monitor.processes[0].pending_events
        if event.event_type == "vehicle_event"
    ]
    assert pending_vehicle


def test_sensor_alert_changes_status_and_event() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    plant = PlantConfig(
        processes=[
            PlantProcessConfig(
                process_id="CA01",
                status="active",
                profile="CA01/pm10_alert",
            )
        ]
    )
    sim = inject_for_tests(now_fn=clock.now, plant=plant)
    _jump_to_step(sim, "CA01", "E.3")
    sim.tick_all()

    sensors = sim.get_sensor_readings("CA01")
    pam = next(reading for reading in sensors.readings if reading.sensor_id == "SEN-PAM-01")
    assert pam.status == "warning"
    assert pam.value == 165.0

    events = sim.get_pending_events("CA01")
    alerts = [event for event in events if event.event_type == "sensor_alert"]
    assert len(alerts) == 1
    assert alerts[0].payload["sensor_id"] == "SEN-PAM-01"
    assert alerts[0].payload["status"] == "warning"


def test_trigger_dedup_does_not_repeat_events() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    sim.tick_all()
    sim.tick_all()

    events = sim.get_pending_events("CA01")
    fixed = [event for event in events if event.event_type == "fixed_time"]
    assert len(fixed) == 1
