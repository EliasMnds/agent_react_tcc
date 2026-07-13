"""Testes unitários do ScenarioEngine."""

from __future__ import annotations

from datetime import datetime, timedelta

from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool1_monitor_process.tool import MonitorProcessTool


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current

    def advance(self, minutes: float) -> None:
        self._current += timedelta(minutes=minutes)


def test_load_scenario_flattens_steps() -> None:
    ScenarioEngine.reset()
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    engine = ScenarioEngine(now_fn=clock.now)
    ScenarioEngine._instance = engine

    data = engine.load_scenario("CA01")
    assert data["document"]["step_code"] == "CA-01"
    assert len(engine._flat_steps["CA01"]) > 0
    assert engine._flat_steps["CA01"][0].step["id"] == "A.1"


def test_tick_advances_after_typical_duration() -> None:
    ScenarioEngine.reset()
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    engine = ScenarioEngine(now_fn=clock.now)
    ScenarioEngine._instance = engine

    engine.ensure_process("CA01", "active")
    first = engine.get_step_snapshot("CA01")
    assert first.current_step_id == "A.1"

    clock.advance(13)
    engine.tick("CA01")
    second = engine.get_step_snapshot("CA01")
    assert second.current_step_id == "A.2"


def test_idle_process_does_not_advance() -> None:
    ScenarioEngine.reset()
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    engine = ScenarioEngine(now_fn=clock.now)
    ScenarioEngine._instance = engine

    engine.ensure_process("CA07", "idle")
    first = engine.get_step_snapshot("CA07")
    assert first.current_step_id == "A.1"

    clock.advance(30)
    engine.tick("CA07")
    second = engine.get_step_snapshot("CA07")
    assert second.current_step_id == "A.1"
    assert second.status == "idle"


def test_step_overdue_flag() -> None:
    ScenarioEngine.reset()
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    engine = ScenarioEngine(now_fn=clock.now)
    ScenarioEngine._instance = engine

    engine.ensure_process("CA01", "active")
    clock.advance(30)
    snapshot = engine.get_step_snapshot("CA01")
    assert snapshot.step_overdue is True


def test_monitor_process_tool_integration() -> None:
    ScenarioEngine.reset()
    tool = MonitorProcessTool()
    result = tool.run()
    assert len(result.processes) >= 2

    ca01 = next(p for p in result.processes if p.process_id == "CA01")
    assert ca01.current_step_id == "A.1"
    assert ca01.duration_typical_minutes is not None
    assert ca01.status == "active"

    ca07 = next(p for p in result.processes if p.process_id == "CA07")
    assert ca07.status == "idle"


if __name__ == "__main__":
    test_load_scenario_flattens_steps()
    print("OK test_load_scenario_flattens_steps")

    test_tick_advances_after_typical_duration()
    print("OK test_tick_advances_after_typical_duration")

    test_idle_process_does_not_advance()
    print("OK test_idle_process_does_not_advance")

    test_step_overdue_flag()
    print("OK test_step_overdue_flag")

    test_monitor_process_tool_integration()
    print("OK test_monitor_process_tool_integration")

    print("\nTodos os testes passaram.")
