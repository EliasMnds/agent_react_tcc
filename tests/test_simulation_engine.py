"""Testes unitários do SimulationEngine."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from simulation.engine import SimulationEngine, inject_for_tests
from simulation.plant_config import load_plant_config
from tools.tool1_monitor_process.tool import MonitorProcessTool
from tools.tool2_sensors.tool import SensorsTool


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


def test_plant_config_loads_three_processes() -> None:
    plant = load_plant_config()
    ids = [entry.process_id for entry in plant.processes]
    assert ids == ["CA01", "CA02", "CA07"]
    assert plant.processes[1].profile == "CA02/bearing_overheat"


def test_ca01_step_a1_has_ambient_sensors() -> None:
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01", "active")

    output = sim.get_sensor_readings("CA01")
    ids = {reading.sensor_id for reading in output.readings}
    assert "SEN-PAM-01" in ids
    assert "SEN-PIL-P1" in ids
    assert all(reading.status == "normal" for reading in output.readings)


def test_ca01_step_a2_has_sen_bal_p1() -> None:
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01", "active")
    clock.advance(13)
    sim.tick_all()

    output = sim.get_sensor_readings("CA01")
    bal = next(r for r in output.readings if r.sensor_id == "SEN-BAL-P1")
    assert bal.sensor_name
    assert bal.status == "normal"


def test_expected_sensors_match_readings() -> None:
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01", "active")
    clock.advance(13)
    sim.tick_all()

    monitor = sim.get_monitor_output("CA01")
    sensors = sim.get_sensor_readings("CA01")

    expected_ids = {sensor.id for sensor in monitor.processes[0].expected_sensors}
    reading_ids = {reading.sensor_id for reading in sensors.readings}
    assert expected_ids == reading_ids


def test_step_advance_keeps_ambient_and_step_sensors() -> None:
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01", "active")

    step_a1 = sim.get_sensor_readings("CA01")
    a1_ids = {r.sensor_id for r in step_a1.readings}

    clock.advance(13)
    sim.tick_all()
    step_a2 = sim.get_sensor_readings("CA01")
    a2_ids = {r.sensor_id for r in step_a2.readings}

    assert "SEN-PAM-01" in a1_ids
    assert "SEN-PAM-01" in a2_ids
    assert "SEN-BAL-P1" in a2_ids
    assert len(a2_ids) >= len(a1_ids)


def test_ca02_profile_overheat_warning() -> None:
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA02", "active")

    sensors = sim.get_sensor_readings("CA02")
    brt02 = next(r for r in sensors.readings if r.sensor_id == "SEN-BRT-02")
    assert brt02.status == "warning"
    assert brt02.value == 71.0


def test_idle_process_no_tick_advance() -> None:
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA07", "idle")
    first = sim.get_monitor_output("CA07")
    assert first.processes[0].current_step_id == "A.1"

    clock.advance(30)
    sim.tick_all()
    second = sim.get_monitor_output("CA07")
    assert second.processes[0].current_step_id == "A.1"
    assert second.processes[0].status == "idle"


def test_tools_no_mock_data_at_runtime() -> None:
    import pathlib

    original_read_text = pathlib.Path.read_text
    root = pathlib.Path(__file__).resolve().parents[1]
    blocked = {
        root / "tools" / "tool1_monitor_process" / "mock_data.json",
        root / "tools" / "tool2_sensors" / "mock_data.json",
    }

    def _blocked_read_text(self, encoding="utf-8"):
        try:
            resolved = self.resolve()
        except OSError:
            resolved = self
        if resolved in blocked:
            raise AssertionError(f"Runtime não deve ler mock: {self}")
        return original_read_text(self, encoding=encoding)

    with patch.object(pathlib.Path, "read_text", _blocked_read_text):
        monitor_tool = MonitorProcessTool()
        sensors_tool = SensorsTool()
        monitor = monitor_tool.run()
        assert len(monitor.processes) >= 2
        ca01 = next(p for p in monitor.processes if p.process_id == "CA01")
        sensors = sensors_tool.run("CA01")
        assert sensors.process_id == "CA01"
        assert ca01.current_step_id == "A.1"
        assert len(sensors.readings) > 0


def test_monitor_process_tool_integration() -> None:
    tool = MonitorProcessTool()
    result = tool.run()
    assert len(result.processes) >= 2

    ca01 = next(p for p in result.processes if p.process_id == "CA01")
    assert ca01.current_step_id == "A.1"
    assert ca01.status == "active"
    assert len(ca01.expected_sensors) > 0

    ca07 = next(p for p in result.processes if p.process_id == "CA07")
    assert ca07.status == "idle"


def test_get_pending_events_after_fixed_time() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    assert sim.get_pending_events() == []
    sim.tick_all()
    assert len(sim.get_pending_events("CA01")) >= 1
