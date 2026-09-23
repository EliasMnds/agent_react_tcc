"""Testes do controle manual de simulação (E1-T4)."""

from __future__ import annotations

import queue
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from core.user_input import UserInputBroker
from simulation.control import SimCommand, SimCommandResult, execute_command, parse_command_line
from simulation.engine import SimulationEngine, inject_for_tests
from simulation.models import PlantConfig, PlantProcessConfig


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


@pytest.fixture(autouse=True)
def reset_simulation() -> None:
    from core.turn_memory import TurnMemory

    SimulationEngine.reset()
    TurnMemory.reset()
    yield
    SimulationEngine.reset()
    TurnMemory.reset()


def test_parse_operador_prefix() -> None:
    cmd = parse_command_line("/sim status CA01", ui_mode="operador")
    assert cmd is not None
    assert cmd.subcommand == "status"
    assert cmd.process_id == "CA01"


def test_parse_operador_rejects_without_prefix() -> None:
    assert parse_command_line("sim status CA01", ui_mode="operador") is None


def test_parse_programador_no_prefix() -> None:
    cmd = parse_command_line("sim set CA02 SEN-BRT-02 71 warning", ui_mode="programador")
    assert cmd is not None
    assert cmd.subcommand == "set"
    assert cmd.process_id == "CA02"
    assert cmd.args == ("SEN-BRT-02", "71", "warning")


def test_parse_advance_minutes() -> None:
    cmd = parse_command_line("sim advance CA01 --minutes 12", ui_mode="programador")
    assert cmd is not None
    assert cmd.subcommand == "advance"
    assert cmd.minutes == 12.0


def test_set_reflects_in_sensors() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA02")

    cmd = SimCommand(subcommand="set", process_id="CA02", args=("SEN-BRT-02", "71", "warning"))
    result = execute_command(cmd, sim)
    assert result.ok

    sim.tick_all()
    sensors = sim.get_sensor_readings("CA02")
    brt = next(r for r in sensors.readings if r.sensor_id == "SEN-BRT-02")
    assert brt.value == 71.0
    assert brt.status == "warning"


def test_advance_moves_step() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")
    assert sim.scenario.get_current_step_id("CA01") == "A.1"

    cmd = SimCommand(subcommand="advance", process_id="CA01", minutes=13.0)
    result = execute_command(cmd, sim)
    assert result.ok
    assert sim.scenario.get_current_step_id("CA01") == "A.2"


def test_inject_event_pending() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")

    cmd = SimCommand(subcommand="event", process_id="CA01", args=("vehicle_arrived", "3"))
    result = execute_command(cmd, sim)
    assert result.ok

    monitor = sim.get_monitor_output("CA01")
    vehicle = [
        event for event in monitor.processes[0].pending_events if event.event_type == "vehicle_event"
    ]
    assert len(vehicle) == 1
    assert vehicle[0].payload["vehicle_number"] == 3


def test_command_queue_drained_on_tick() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA02")

    sim.enqueue_command(
        SimCommand(subcommand="set", process_id="CA02", args=("SEN-BRT-02", "71", "warning"))
    )
    sim.tick_all()

    sensors = sim.get_sensor_readings("CA02")
    brt = next(r for r in sensors.readings if r.sensor_id == "SEN-BRT-02")
    assert brt.status == "warning"


def test_non_sim_line_still_routes_to_agent() -> None:
    event_queue: queue.Queue = queue.Queue()
    broker = UserInputBroker(event_queue)
    broker.route_line("mensagem livre do operador")
    assert event_queue.get_nowait() == "mensagem livre do operador"


def test_sim_line_not_routed_to_agent() -> None:
    event_queue: queue.Queue = queue.Queue()
    results: list[SimCommandResult] = []

    broker = UserInputBroker(
        event_queue,
        on_sim_result=lambda result: results.append(result),
    )

    with patch("config.UI_MODE", "programador"):
        broker.route_line("sim status CA01")

    with pytest.raises(queue.Empty):
        event_queue.get_nowait()
    assert results
    assert results[0].ok


def test_parse_status_plant_wide() -> None:
    cmd = parse_command_line("sim status", ui_mode="programador")
    assert cmd is not None
    assert cmd.subcommand == "status"
    assert cmd.process_id == ""
    cmd_all = parse_command_line("sim status ALL", ui_mode="programador")
    assert cmd_all is not None
    assert cmd_all.process_id == ""


def test_status_command_returns_details() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    sim.ensure_process("CA01")

    cmd = SimCommand(subcommand="status", process_id="CA01")
    result = execute_command(cmd, sim)
    assert result.ok
    assert result.details["current_step_id"] == "A.1"


def test_plant_status_lists_processes() -> None:
    start = datetime(2026, 7, 12, 6, 0, 0)
    clock = FixedClock(start)
    sim = inject_for_tests(now_fn=clock.now)
    cmd = SimCommand(subcommand="status", process_id="")
    result = execute_command(cmd, sim)
    assert result.ok
    assert result.details["count"] == 10
    ids = [row["process_id"] for row in result.details["processes"]]
    assert "CA07" in ids
    ca07 = next(row for row in result.details["processes"] if row["process_id"] == "CA07")
    assert ca07["status"] == "queued"


def test_invalid_set_status_rejected_by_parser() -> None:
    assert parse_command_line("sim set CA02 SEN-BRT-02 71 invalid", ui_mode="programador") is None


def test_parse_and_execute_reset_turn() -> None:
    from core.turn_memory import TurnMemory
    from tools.tool6_full_FP.fp_store import FpStore

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        FpStore.reset()
        FpStore._instance = FpStore(output_dir=tmp_dir)
        (tmp_dir / "CA01.json").write_text("{}", encoding="utf-8")
        TurnMemory.get().record_alert("CA02", "SEN-BRT-02", "warning")
        cmd = parse_command_line("sim reset-turn", ui_mode="programador")
        assert cmd is not None
        assert cmd.subcommand == "reset-turn"
        result = execute_command(cmd, SimulationEngine.get())
        assert result.ok
        assert TurnMemory.get().should_notify_alert("CA02", "SEN-BRT-02", "warning")
        assert FpStore._instance is None
        assert not (tmp_dir / "CA01.json").exists()
