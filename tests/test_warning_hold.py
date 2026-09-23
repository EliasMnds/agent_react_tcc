"""Warning em aberto segura o passo; resolve e bypass são decisões registradas."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from simulation.engine import SimulationEngine, inject_for_tests
from simulation.plant_config import load_plant_config, resolve_plant_config_path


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


def _banca_on_ca02(clock: FixedClock) -> SimulationEngine:
    plant = load_plant_config(resolve_plant_config_path("banca"))
    sim = inject_for_tests(now_fn=clock.now, plant=plant)
    for entry in plant.processes:
        sim.ensure_process(entry.process_id, entry.status)
    sim.place_on_chain("CA02")
    return sim


def test_open_warning_holds_step_and_clock_keeps_running() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = _banca_on_ca02(clock)
    step = sim.scenario.get_current_step_id("CA02")
    clock.advance(100000)
    sim.tick_all()
    assert sim.scenario.get_current_step_id("CA02") == step
    info = sim.get_monitor_output("CA02").processes[0]
    assert info.step_held is True
    assert info.elapsed_in_step_minutes > 0
    warning = next(item for item in info.warnings if item.sensor_id == "SEN-BRT-02")
    assert warning.disposition == "open"
    assert warning.unit


def test_resolve_clears_profile_warning_and_releases_step() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = _banca_on_ca02(clock)
    held = sim.scenario.get_current_step_id("CA02")
    sim.acknowledge_warning("CA02", "SEN-BRT-02", "resolve", "mancal trocado")
    info = sim.get_monitor_output("CA02").processes[0]
    assert info.step_held is False
    assert info.warnings == []
    reading = next(
        item for item in sim.get_sensor_readings("CA02").readings if item.sensor_id == "SEN-BRT-02"
    )
    assert reading.status == "normal"
    clock.advance(100000)
    sim.tick_all()
    assert sim.scenario.get_current_step_id("CA02") != held


def test_bypass_keeps_warning_and_releases_step() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = _banca_on_ca02(clock)
    held = sim.scenario.get_current_step_id("CA02")
    sim.acknowledge_warning("CA02", "SEN-BRT-02", "bypass", "seguir mesmo assim")
    info = sim.get_monitor_output("CA02").processes[0]
    assert info.step_held is False
    warning = next(item for item in info.warnings if item.sensor_id == "SEN-BRT-02")
    assert warning.disposition == "bypassed"
    reading = next(
        item for item in sim.get_sensor_readings("CA02").readings if item.sensor_id == "SEN-BRT-02"
    )
    assert reading.status == "warning"
    clock.advance(100000)
    sim.tick_all()
    assert sim.scenario.get_current_step_id("CA02") != held


def test_critical_does_not_hold_step() -> None:
    clock = FixedClock(datetime(2026, 7, 12, 8, 0, 0))
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01", "active")
    step = sim.scenario.get_current_step_id("CA01")
    sim.set_sensor("CA01", "SEN-PAM-01", 900.0, "critical")
    clock.advance(100000)
    sim.tick_all()
    info = sim.get_monitor_output("CA01").processes[0]
    assert info.step_held is False
    assert sim.scenario.get_current_step_id("CA01") != step
