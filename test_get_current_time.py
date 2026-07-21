"""Testes unitários da Tool 5 — get_current_time."""

from __future__ import annotations

from datetime import datetime

from tools.tool1_monitor_process.scenario_engine import ScenarioEngine
from tools.tool5_get_current_time.tool import GetCurrentTimeTool


class FixedClock:
    def __init__(self, start: datetime) -> None:
        self._current = start

    def now(self) -> datetime:
        return self._current


def test_get_current_time_uses_scenario_engine_clock() -> None:
    ScenarioEngine.reset()
    start = datetime(2026, 7, 12, 8, 0, 0)
    clock = FixedClock(start)
    engine = ScenarioEngine(now_fn=clock.now)
    ScenarioEngine._instance = engine

    result = GetCurrentTimeTool().run()

    assert result.iso_datetime == "2026-07-12T08:00:00"
    assert result.date == "2026-07-12"
    assert result.time == "08:00:00"
    assert result.weekday == "domingo"


if __name__ == "__main__":
    test_get_current_time_uses_scenario_engine_clock()
    print("OK test_get_current_time_uses_scenario_engine_clock")
    print("\nTodos os testes passaram.")
